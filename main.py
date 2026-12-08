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
    try:
        data = _get("/search/tv", {"query": name, "language": "zh-CN"})
        results = data.get("results", [])
        for first in results[:3]:
            tmdb_name = first.get("name", "")
            original_name = first.get("original_name", "")
            if name == tmdb_name or name == original_name or name in tmdb_name:
                return first.get("id")
    except Exception:
        pass
    return None

def main():
    with open("config.yaml", "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    disc = config.get("discovery", {})
    window_days = int(disc.get("window_days", 30))
    
    today = date.today()
    today_str = today.isoformat()
    date_to_str = (today + timedelta(days=window_days)).isoformat()

    old_state = load_state()
    old_notified = old_state.get("notified", {})
    current_entries = {}
    
    # ================= 1. TMDB 常规扫描 =================
    for lang in ["ko", "zh"]:
        try:
            items = discover(lang, today_str, date_to_str, disc.get("origin_country"))
            for item in items:
                tv_id = item.get("id")
                first_air = (item.get("first_air_date") or "")[:10]
                if not tv_id or not first_air or first_air < today_str: continue
                
                detail = fetch_details(tv_id)
                if "台湾" in detail.get("country", "") or "香港" in detail.get("country", ""): continue
                
                detail["kind"] = "kr" if lang == "ko" else "cn"
                key = f"tmdb:{tv_id}"
                is_new = not old_notified.get(key) or old_notified.get(key, {}).get("first_air_date") != first_air
                detail["is_new"] = is_new
                current_entries[key] = {"first_air_date": first_air, "detail": detail}
        except Exception as e:
            print(f"  TMDB fetch error: {e}", file=sys.stderr)

    # ================= 2. 豆瓣雷达补漏 =================
    now_bj = datetime.now(ZoneInfo("Asia/Shanghai"))
    if now_bj.hour >= 18:
        print("[douban] 晚间时段，启动豆瓣雷达...", file=sys.stderr)
        douban_titles = get_douban_pending()
        for db_name in douban_titles:
            tmdb_id = search_tmdb_by_name(db_name)
            if not tmdb_id: continue
                
            key = f"tmdb:{tmdb_id}"
            if key in current_entries: continue
                
            try:
                detail = fetch_details(tmdb_id)
                if "中国大陆" not in detail.get("country", ""): continue
                    
                first_air = detail.get("release_date", "")
                if not first_air or first_air < today_str or first_air > date_to_str: continue
                    
                detail["kind"] = "cn"
                is_new = not old_notified.get(key) or old_notified.get(key, {}).get("first_air_date") != first_air
                detail["is_new"] = is_new
                current_entries[key] = {"first_air_date": first_air, "detail": detail}
            except Exception:
                continue
    else:
        print("[douban] 非晚间时段，跳过豆瓣雷达扫描", file=sys.stderr)

    # ================= 3. 保存与推送 =================
    # 🌟 将 old_notified 传给生成器，用于清理旧事件
    generate_ics(current_entries, old_notified)
    
    save_state({"_initialized": True, "notified": current_entries})

    if current_entries:
        entries_list = [v["detail"] for k, v in current_entries.items()]
        entries_list.sort(key=lambda x: x["release_date"])
        send_notification(entries_list)
        print(f"[notify] 触发推送", file=sys.stderr)

if __name__ == "__main__":
    main()
