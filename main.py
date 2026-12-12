import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import requests

import yaml

from fetchers.tmdb import discover, fetch_details, _get
from fetchers.douban import check_douban_finished
from notifier import send_notification, send_finish_notification

STATE_FILE = "state.json"
ICS_FILE = "dramas.ics"

MAINSTREAM_KEYWORDS = ["爱奇艺", "腾讯", "优酷", "芒果", "搜狐", "哔哩", "B站", "央视频", "CCTV", "卫视"]
IMG_CACHE = {}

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

def process_image_url(path, size="w500"):
    if not path: return ""
    if path in IMG_CACHE: return IMG_CACHE[path]
    tmdb_url = f"https://image.tmdb.org/t/p/{size}{path}"
    try:
        img_resp = requests.get(tmdb_url, timeout=10)
        if img_resp.status_code != 200: return tmdb_url
        files = {'smfile': img_resp.content}
        up_resp = requests.post('https://sm.ms/api/v2/upload', files=files, timeout=15)
        up_data = up_resp.json()
        if up_data.get("success"): url = up_data["data"]["url"]
        elif up_data.get("code") == "image_repeated": url = up_data["images"]
        else: url = tmdb_url
        IMG_CACHE[path] = url
        return url
    except Exception:
        return tmdb_url

# 🌟 核心修复：增加了 old_notified 参数，用于给旧剧发“死亡通知书”
def generate_ics(notified: dict, old_notified: dict):
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Drama Watcher//CN",
        "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "X-WR-CALNAME:新剧定档追踪",
        "X-WR-TIMEZONE:Asia/Shanghai",
        "REFRESH-INTERVAL;VALUE=DURATION:PT1H",
        "X-PUBLISHED-TTL:PT1H"
    ]
    
    # 1. 生成今天及未来的剧
    for key, data in notified.items():
        detail = data.get("detail")
        if not detail or not detail.get("release_date"): continue
        date_str = detail["release_date"].replace("-", "")
        source_url = detail.get("source_url", "")
        country = detail.get("country", "未知")
        kind_label = "韩剧" if detail.get("kind") == "kr" else "国产剧"
        summary_text = f"[{kind_label}] {detail['name']} 首播"
        
        desc_parts = [
            f"🏷️ 类型：{kind_label}（{country}）",
            f"📺 平台：{detail.get('platform', '未知')}",
            f"📚 集数：全 {detail.get('total_episodes', 0)} 集",
            f"🎭 演员：{', '.join(detail.get('cast', []))}",
            "",
            f"📝 简介：\n{detail.get('summary', '暂无')}"
        ]
        if source_url: desc_parts.append(f"\n🔗 详情链接：{source_url}")
        desc = "\n".join(desc_parts)
        unique_uid = f"{key}-{date_str}@drama-watcher"
        
        event_lines = [
            "BEGIN:VEVENT", f"UID:{unique_uid}",
            f"DTSTAMP:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
            f"DTSTART;TZID=Asia/Shanghai:{date_str}T200000",
            f"DTEND;TZID=Asia/Shanghai:{date_str}T220000",
            fold_line(f"SUMMARY:{escape_ical_text(summary_text)}"),
            fold_line(f"DESCRIPTION:{escape_ical_text(desc)}"),
            "END:VEVENT"
        ]
        lines.extend(event_lines)
        
    # 🌟 2. 核心清理：找出今天之前开播的剧，发给 iOS 强制删除
    for key, data in old_notified.items():
        if key not in notified:
            detail = data.get("detail")
            if not detail or not detail.get("release_date"): continue
            
            # 将过期剧的时间设置为 1970 年，并打上 CANCELLED 标签
            old_date_str = "19700101"
            kind_label = "韩剧" if detail.get("kind") == "kr" else "国产剧"
            summary_text = f"[{kind_label}] {detail['name']} (已开播)"
            
            lines.extend([
                "BEGIN:VEVENT", 
                f"UID:{key}-{detail['release_date'].replace('-','')}@drama-watcher",
                f"DTSTAMP:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
                "SEQUENCE:2",
                "STATUS:CANCELLED",
                f"DTSTART;TZID=Asia/Shanghai:{old_date_str}T200000",
                f"DTEND;TZID=Asia/Shanghai:{old_date_str}T220000",
                fold_line(f"SUMMARY:{escape_ical_text(summary_text)}"),
                "END:VEVENT"
            ])

    lines.append("END:VCALENDAR")
    with open(ICS_FILE, "w", encoding="utf-8", newline='') as f:
        f.write("\r\n".join(lines))

def main():
    with open("config.yaml", "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    disc = config.get("discovery", {})
    window_days = int(disc.get("window_days", 30))
    
    today = date.today()
    today_str = today.isoformat()
    yesterday_str = (today - timedelta(days=1)).isoformat()
    past_60_days = (today - timedelta(days=60)).isoformat()
    date_to_str = (today + timedelta(days=window_days)).isoformat()

    old_state = load_state()
    old_notified = old_state.get("notified", {})
    old_tracking = old_state.get("tracking", {})
    
    current_entries = {}
    current_tracking = {}
    finished_entries = []
    
    # ================= 1. 完结监测池扫描 =================
    print("[tracking] 扫描在播剧完结状态...", file=sys.stderr)
    check_db_finish = datetime.now(ZoneInfo("Asia/Shanghai")).hour >= 18

    for key, track_data in old_tracking.items():
        tv_id = track_data.get("tmdb_id")
        drama_name = track_data.get("name")
        if not tv_id: continue
        try:
            detail = fetch_details(tv_id)
            is_finished = False
            final_air_date = ""
            
            if detail.get("status") == "Ended":
                is_finished = True
                final_air_date = detail.get("last_air_date") or detail.get("last_ep_date")
            elif detail.get("total_episodes", 0) > 0 and detail.get("last_ep_num") == detail.get("total_episodes"):
                is_finished = True
                final_air_date = detail.get("last_ep_date")
            
            if not is_finished and drama_name and check_db_finish:
                db_result = check_douban_finished(drama_name)
                if db_result["is_finished"]:
                    is_finished = True
                    final_air_date = db_result["last_date"]
                    detail["platform"] = detail.get("platform") or "国内平台"

            if is_finished:
                detail["last_air_date"] = final_air_date
                if final_air_date in [today_str, yesterday_str]:
                    if detail.get("poster_path"):
                        detail["poster_url"] = process_image_url(detail["poster_path"], "w500")
                    detail["kind"] = "kr" if detail.get("original_language") == "ko" else "cn"
                    finished_entries.append(detail)
            else:
                if detail.get("release_date") and detail["release_date"] >= past_60_days:
                    current_tracking[key] = {"tmdb_id": tv_id, "name": drama_name}
        except Exception:
            current_tracking[key] = track_data 

    # ================= 2. TMDB 全量扫描 =================
    for lang in ["ko", "zh"]:
        try:
            items = discover(lang, past_60_days, date_to_str, disc.get("origin_country"))
            print(f"[TMDB] lang={lang} 检索到 {len(items)} 部", file=sys.stderr)
            for item in items:
                tv_id = item.get("id")
                first_air = (item.get("first_air_date") or "")[:10]
                if not tv_id or not first_air: continue
                if item.get("status") == "Ended": continue
                
                if first_air >= today_str:
                    detail = fetch_details(tv_id)
                    origin_codes = detail.get("origin_country_codes", [])
                    
                    if lang == "zh":
                        if detail.get("original_language") != "zh": continue
                        if "CN" not in origin_codes: continue
                    if lang == "ko":
                        if "KR" not in origin_codes: continue
                    
                    platform = detail.get("platform", "")
                    if lang == "zh" and platform != "暂无数据":
                        if not any(k in platform for k in MAINSTREAM_KEYWORDS):
                            continue
                    
                    if detail.get("poster_path"):
                        detail["poster_url"] = process_image_url(detail["poster_path"], "w500")
                    
                    detail["kind"] = "kr" if lang == "ko" else "cn"
                    key = f"tmdb:{tv_id}"
                    is_new = not old_notified.get(key) or old_notified.get(key, {}).get("first_air_date") != first_air
                    detail["is_new"] = is_new
                    current_entries[key] = {"first_air_date": first_air, "detail": detail}
                    print(f"  + [{lang.upper()} 捕获] {detail['name']} ({first_air})", file=sys.stderr)
                elif first_air < today_str:
                    if f"tmdb:{tv_id}" not in current_tracking:
                        current_tracking[f"tmdb:{tv_id}"] = {"tmdb_id": tv_id, "name": item.get("name")}
        except Exception as e:
            print(f"  TMDB fetch error: {e}", file=sys.stderr)

    # ================= 3. 保存与推送 =================
    final_entries = {}
    for k, v in current_entries.items():
        if v["first_air_date"] >= today_str:
            final_entries[k] = v

    # 🌟 将旧的推送数据传给生成器，用于彻底干掉昨天的幽灵剧
    generate_ics(final_entries, old_notified)
    
    save_state({"_initialized": True, "notified": final_entries, "tracking": current_tracking})

    if final_entries:
        entries_list = [v["detail"] for k, v in final_entries.items()]
        send_notification(entries_list)
        print(f"[notify] 触发定档推送", file=sys.stderr)

    if finished_entries:
        send_finish_notification(finished_entries)
        print(f"[notify] 触发完结推送（{len(finished_entries)}部）", file=sys.stderr)

if __name__ == "__main__":
    main()
