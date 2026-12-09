Floatingdream6
drama-watcher
Repository navigation
Code
Issues
Pull requests
Agents
Actions
Projects
Wiki
Security and quality
Insights
Settings
Files
Go to file
t
T
.github
fetchers
README.md
config.yaml
dramas.ics
main.py
notifier.py
requirements.txt
state.json
drama-watcher
/
main.py
in
main

Edit

Preview
Indent mode

Spaces
Indent size

4
Line wrap mode

No wrap
Editing main.py file contents
Loading editor
1
2
3
4
5
6
7
8
9
10
11
12
13
14
15
16
17
18
19
20
21
22
23
24
25
26
27
28
29
30
31
32
33
34
35
36
37
38
39
40
41
42
43
44
45
46
47
48
49
50
51
52
53
54
55
56
57
58
59
60
61
62
63
64
65
66
67
68
69
70
71
72
73
74
75
76
77
78
79
80
81
82
83
84
85
86
87
88
89
90
91
92
93
94
95
96
97
98
99
100
101
102
103
104
105
106
107
108
109
110
111
112
113
114
115
116
117
118
119
120
121
122
123
124
125
126
127
128
129
130
131
132
133
134
135
136
137
138
139
140
141
142
143
144
145
146
147
148
149
150
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import yaml

from fetchers.tmdb import discover, fetch_details, _get
from fetchers.douban import get_douban_pending
from notifier import send_notification

STATE_FILE = "state.json"
ICS_FILE = "dramas.ics"

def load_state() -> dict:
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError:
            pass
    return {}

def save_state(state: dict):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)

def escape_ical_text(text: str) -> str:
    if not text: return ""
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

def fold_line(line: str) -> str:
    encoded = line.encode("utf-8")
    if len(encoded) <= 75: return line
    result, current_line, current_bytes = [], "", 0
    for char in line:
        char_bytes = len(char.encode("utf-8"))
        if current_bytes + char_bytes > 74:
            result.append(current_line)
            current_line = " " + char
            current_bytes = 1 + char_bytes
        else:
            current_line += char
            current_bytes += char_bytes
    if current_line: result.append(current_line)
    return "\r\n".join(result)

def generate_ics(notified: dict, old_notified: dict):
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Drama Watcher//CN",
        "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "X-WR-CALNAME:新剧定档追踪",
        "X-WR-TIMEZONE:Asia/Shanghai"
    ]
    
    # 🌟 1. 生成当前要保留的事件
    for key, data in notified.items():
        detail = data.get("detail")
        if not detail or not detail.get("release_date"): continue
        date_str = detail["release_date"].replace("-", "")
        source_url = detail.get("source_url", "")
        country = detail.get("country", "未知")
        
        # 🌟 核心修改：判断是韩剧还是国产剧，并拼接到日历标题最前面
        kind_label = "韩剧" if detail.get("kind") == "kr" else "国产剧"
        summary_text = f"[{kind_label}] {detail['name']} 首播"
        
        # 简介中保留地区说明，去掉原生的 LOCATION 属性
        desc_parts = [
            f"🏷️ 类型：{kind_label}（{country}）",
            f"📺 平台：{detail.get('platform', '未知')}",
            f"🎭 演员：{', '.join(detail.get('cast', []))}",
            "",
            f"📝 简介：\n{detail.get('summary', '暂无')}"
        ]
        if source_url:
            desc_parts.append(f"\n🔗 详情链接：{source_url}")
            
        desc = "\n".join(desc_parts)
        
        event_lines = [
            "BEGIN:VEVENT", 
            f"UID:{key}@drama-watcher",
            f"DTSTAMP:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
            "SEQUENCE:0",
            f"DTSTART;TZID=Asia/Shanghai:{date_str}T200000",
            f"DTEND;TZID=Asia/Shanghai:{date_str}T220000",
            fold_line(f"SUMMARY:{escape_ical_text(summary_text)}"),
            # 🌟 删除了 LOCATION 属性，不再触发 iOS 地图
            fold_line(f"DESCRIPTION:{escape_ical_text(desc)}")
        ]
        
        if source_url:
            event_lines.append(fold_line(f"URL:{source_url}"))
            
        event_lines.append("END:VEVENT")
        lines.extend(event_lines)

    # 🌟 2. 找出已开播/被剔除的旧剧，发送 CANCEL 信号
    for key, data in old_notified.items():
        if key not in notified:
            detail = data.get("detail")
            if not detail or not detail.get("release_date"): continue
            date_str = detail["release_date"].replace("-", "")
            
            # 同样加上类型前缀
            kind_label = "韩剧" if detail.get("kind") == "kr" else "国产剧"
            summary_text = f"[{kind_label}] {detail['name']} 首播"
            
            lines.extend([
                "BEGIN:VEVENT", 
                f"UID:{key}@drama-watcher",
                f"DTSTAMP:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
                "SEQUENCE:1",
                "STATUS:CANCELLED",
                f"DTSTART;TZID=Asia/Shanghai:{date_str}T200000",
                f"DTEND;TZID=Asia/Shanghai:{date_str}T220000",
                fold_line(f"SUMMARY:{escape_ical_text(summary_text)}"),
                "END:VEVENT"
            ])
            
    lines.append("END:VCALENDAR")
    with open(ICS_FILE, "w", encoding="utf-8", newline='') as f:
        f.write("\r\n".join(lines))

    # 🌟 2. 找出已开播/被剔除的旧剧，发送 CANCEL 信号让 iOS 自动删除
    for key, data in old_notified.items():
        if key not in notified:
            detail = data.get("detail")
            if not detail or not detail.get("release_date"): continue
            date_str = detail["release_date"].replace("-", "")
            summary_text = f"《{detail['name']}》首播"
            
            lines.extend([
                "BEGIN:VEVENT", 
                f"UID:{key}@drama-watcher",
                f"DTSTAMP:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
                "SEQUENCE:1",        # 递增版本号
                "STATUS:CANCELLED",  # 告诉 iOS 这个事件取消了
                f"DTSTART;TZID=Asia/Shanghai:{date_str}T200000",
                f"DTEND;TZID=Asia/Shanghai:{date_str}T220000",
                fold_line(f"SUMMARY:{escape_ical_text(summary_text)}"),
                "END:VEVENT"
            ])
            
    lines.append("END:VCALENDAR")
    with open(ICS_FILE, "w", encoding="utf-8", newline='') as f:
        f.write("\r\n".join(lines))

def search_tmdb_by_name(name):
Use Control + Shift + m to toggle the tab key moving focus. Alternatively, use esc then tab to move to the next interactive element on the page.
