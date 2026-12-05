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
    """转义 iCalendar 中的特殊字符，防止 iOS 解析报错"""
    if not text:
        return ""
    text = text.replace("\\", "\\\\")
    text = text.replace(";", "\\;")
    text = text.replace(",", "\\,")
    text = text.replace("\n", "\\n")
    return text


def fold_line(line: str) -> str:
    """iCalendar 规范要求每行不超过 75 字节，超出需要折行"""
    encoded = line.encode("utf-8")
    if len(encoded) <= 75:
        return line
    
    result = []
    current_line = ""
    current_bytes = 0
    
    for char in line:
        char_bytes = len(char.encode("utf-8"))
        if current_bytes + char_bytes > 74: # 留点余量给折行空格
            result.append(current_line)
            current_line = " " + char # 折行后行首需要加一个空格
            current_bytes = 1 + char_bytes
        else:
            current_line += char
            current_bytes += char_bytes
            
    if current_line:
        result.append(current_line)
    return "\r\n".join(result)


def generate_ics(notified: dict):
    """生成严格符合 iOS 规范的 iCalendar 文件"""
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
            
        dt_str = detail["release_date"].replace("-", "")
        
        # 构造描述信息，并强制转义
        desc = f"播放平台：{detail.get('platform', '未知')}\\n"
        desc += f"演员：{', '.join(detail.get('cast', []))}\\n"
        desc += f"简介：{detail.get('summary', '')}"
        
        safe_summary = escape_ical_text(f"{detail['name']} 首播")
        safe_desc = escape_ical_text(desc)
        
        event_lines = [
            "BEGIN:VEVENT",
            f"UID:{key}@drama-watcher",
            f"DTSTAMP:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
            f"DTSTART;VALUE=DATE:{dt_str}",
            fold_line(f"SUMMARY:{safe_summary}"),
            fold_line(f"DESCRIPTION:{safe_desc}"),
            "END:VEVENT"
        ]
        lines.extend(event_lines)
        
    lines.append("END:VCALENDAR")
    
    # 必须使用 \r\n 换行
    with open(ICS_FILE, "w", encoding="utf-8", newline='') as f:
        f.write("\r\n".join(lines))


def main():
    with open("config.yaml", "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    disc = config.get("discovery", {})
    window_days = int(disc.get("window_days", 30))
    languages = disc.get("languages", ["ko", "zh"])
    origin_country = disc.get("origin_country")
    notify_date_change = bool(config.get("notify_date_change", True))

    today = date.today()
    today_str = today.isoformat()
    date_from_str = today_str
    date_to_str = (today + timedelta(days=window_days)).isoformat()

    state = load_state()
    initialized = state.get("_initialized", False)
    notified = state.get("notified", {})
    
    keys_to_delete = []
    for key, info in notified.items():
        f_date = info.get("first_air_date", "")
        if f_date and f_date <= today_str:
            keys_to_delete.append(key)
    
    for k in keys_to_delete:
        del notified[k]
        print(f"  [cleanup] 已开播，从 state 移除: {k}", file=sys.stderr)

    new_entries = []
    discover_ok = False

    for lang in languages:
        print(f"[discover] lang={lang} window={date_from_str}~{date_to_str}",
              file=sys.stderr)
        try:
            items = discover(lang, date_from_str, date_to_str, origin_country)
            discover_ok = True
        except Exception as e:
            print(f"  discover error: {e}", file=sys.stderr)
            continue

        for item in items:
            tv_id = item.get("id")
            first_air = (item.get("first_air_date") or "")[:10]
            if not tv_id or not first_air:
                continue

            key = f"tmdb:{tv_id}"
            prev = notified.get(key)

            if not initialized:
                try:
                    detail = fetch_details(tv_id)
                    detail["kind"] = "kr" if lang == "ko" else "cn"
                    notified[key] = {
                        "first_air_date": first_air,
                        "detail": detail,
                        "notified_at": datetime.now(timezone.utc).isoformat(),
                    }
                except Exception:
                    pass
                continue

            should_notify = prev is None or (
                notify_date_change and prev.get("first_air_date") != first_air
            )
            if not should_notify:
                continue

            try:
                detail = fetch_details(tv_id)
            except Exception as e:
                print(f"  detail error {tv_id}: {e}", file=sys.stderr)
                continue

            detail["kind"] = "kr" if lang == "ko" else "cn"
            new_entries.append(detail)
            notified[key] = {
                "first_air_date": first_air,
                "detail": detail,
                "notified_at": datetime.now(timezone.utc).isoformat(),
            }
            print(f"  + {detail['name']} ({first_air})", file=sys.stderr)

    generate_ics(notified)

    if not initialized:
        if not discover_ok:
            print("[warn] all discovery failed, skip baseline", file=sys.stderr)
            return
        state["_initialized"] = True
        print("[init] baseline established, no notification", file=sys.stderr)
    elif new_entries:
        send_notification(new_entries)
        print(f"[notify] pushed {len(new_entries)}", file=sys.stderr)
    else:
        print("[done] no new entries", file=sys.stderr)

    state["notified"] = notified
    save_state(state)

if __name__ == "__main__":
    main()
