import json
import os
import sys
from datetime import date, datetime, timedelta, timezone

import yaml

from fetchers.tmdb import discover, fetch_details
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
    if not text:
        return ""
    text = text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
    return text

def fold_line(line: str) -> str:
    encoded = line.encode("utf-8")
    if len(encoded) <= 75:
        return line
    result = []
    current_line = ""
    current_bytes = 0
    for char in line:
        char_bytes = len(char.encode("utf-8"))
        if current_bytes + char_bytes > 74:
            result.append(current_line)
            current_line = " " + char
            current_bytes = 1 + char_bytes
        else:
            current_line += char
            current_bytes += char_bytes
    if current_line:
        result.append(current_line)
    return "\r\n".join(result)


def generate_ics(notified: dict):
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Drama Watcher//CN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:新剧定档追踪",
        "X-WR-TIMEZONE:Asia/Shanghai"
    ]
    
    for key, data in notified.items():
        detail = data.get("detail")
        if not detail or not detail.get("release_date"):
            continue
            
        date_str = detail["release_date"].replace("-", "")
        
        # 🌟 修改：默认设定为北京时间 20:00 首播，时长 2 小时
        # 如果你知道某部剧是中午 12 点播，可以在数据里单独判断修改
        start_time = f"{date_str}T200000"
        end_time = f"{date_str}T220000"
        
        # 🌟 美化：使用分块排版，增加空行，让 iOS 日历详情页更清晰
        summary_text = f"《{detail['name']}》首播"
        
        # 使用 \n 分段，escape_ical_text 会自动将其转为 iOS 认识的换行符
        desc_parts = []
        desc_parts.append(f"📺 平台：{detail.get('platform', '未知')}")
        desc_parts.append(f"🎭 演员：{', '.join(detail.get('cast', []))}")
        desc_parts.append("") # 空行
        desc_parts.append(f"📝 简介：\n{detail.get('summary', '暂无')}")
        
        desc = "\n".join(desc_parts)
        
        lines.extend([
            "BEGIN:VEVENT",
            f"UID:{key}@drama-watcher",
            f"DTSTAMP:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
            # 🌟 关键修改：改为带有具体时间的格式（指定上海时区）
            f"DTSTART;TZID=Asia/Shanghai:{start_time}",
            f"DTEND;TZID=Asia/Shanghai:{end_time}",
            fold_line(f"SUMMARY:{escape_ical_text(summary_text)}"),
            fold_line(f"DESCRIPTION:{escape_ical_text(desc)}"),
            "END:VEVENT"
        ])
        
    lines.append("END:VCALENDAR")
    
    # 写入文件，必须使用 \r\n 换行
    with open(ICS_FILE, "w", encoding="utf-8", newline='') as f:
        f.write("\r\n".join(lines))


def main():
    # ... 下面的 main 逻辑保持完全不变 ...
    with open("config.yaml", "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    disc = config.get("discovery", {})
    window_days = int(disc.get("window_days", 30))
    languages = disc.get("languages", ["ko", "zh"])
    origin_country = disc.get("origin_country")

    today = date.today()
    today_str = today.isoformat()
    date_to_str = (today + timedelta(days=window_days)).isoformat()

    old_state = load_state()
    old_notified = old_state.get("notified", {})
    
    current_entries = {}
    
    for lang in languages:
        print(f"[discover] lang={lang} window={today_str}~{date_to_str}", file=sys.stderr)
        try:
            items = discover(lang, today_str, date_to_str, origin_country)
        except Exception as e:
            print(f"  discover error: {e}", file=sys.stderr)
            continue

        for item in items:
            tv_id = item.get("id")
            first_air = (item.get("first_air_date") or "")[:10]
            if not tv_id or not first_air or first_air < today_str:
                continue

            try:
                detail = fetch_details(tv_id)
                
                country_str = detail.get("country", "")
                if "台湾" in country_str or "香港" in country_str:
                    continue

                detail["kind"] = "kr" if lang == "ko" else "cn"
                key = f"tmdb:{tv_id}"
                
                old_detail = old_notified.get(key)
                is_new = False
                if not old_detail or old_detail.get("first_air_date") != first_air:
                    is_new = True
                detail["is_new"] = is_new
                
                current_entries[key] = {
                    "first_air_date": first_air,
                    "detail": detail,
                }
                print(f"  + {detail['name']} ({first_air}) {'[新增]' if is_new else ''}", file=sys.stderr)
            except Exception as e:
                print(f"  detail error {tv_id}: {e}", file=sys.stderr)

    generate_ics(current_entries)
    save_state({"_initialized": True, "notified": current_entries})

    if current_entries:
        entries_list = [v["detail"] for k, v in current_entries.items()]
        entries_list.sort(key=lambda x: x["release_date"])
        send_notification(entries_list)
        print(f"[notify] 触发推送", file=sys.stderr)
    else:
        print("[done] 窗口期内没有待播剧", file=sys.stderr)

if __name__ == "__main__":
    main()
