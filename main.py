import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import requests

import yaml

from fetchers.tmdb import discover, fetch_details, _get
from fetchers.douban import get_douban_pending, check_douban_finished
from notifier import send_notification, send_finish_notification

STATE_FILE = "state.json"
ICS_FILE = "dramas.ics"
POSTER_DIR = "posters"
LOGO_DIR = "logos" # 🌟 新增：存放平台 Logo 的文件夹

GITHUB_USER = "Floatingdream6"
GITHUB_REPO = "drama-watcher"

MAINSTREAM_KEYWORDS = ["爱奇艺", "腾讯", "优酷", "芒果", "搜狐", "哔哩", "B站", "央视频", "CCTV"]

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

def process_image_url(path, is_logo=False):
    if not path: return ""
    
    # 区分海报和Logo的存储目录
    folder = LOGO_DIR if is_logo else POSTER_DIR
    os.makedirs(folder, exist_ok=True)
    
    clean_path = path.lstrip('/')
    local_file = os.path.join(folder, clean_path)
    
    if not os.path.exists(local_file):
        try:
            # Logo 使用小尺寸 w154，海报使用 w500
            size = "w154" if is_logo else "w500" # 🌟 改为 w45
            tmdb_url = f"https://image.tmdb.org/t/p/{size}{path}"
            resp = requests.get(tmdb_url, timeout=10)
            if resp.status_code == 200:
                with open(local_file, "wb") as f:
                    f.write(resp.content)
        except Exception:
            pass
            
    ts = int(datetime.now().timestamp())
    return f"https://fastly.jsdelivr.net/gh/{GITHUB_USER}/{GITHUB_REPO}@main/{folder}/{clean_path}?t={ts}"

def generate_ics(notified: dict, old_notified: dict):
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Drama Watcher//CN",
        "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "X-WR-CALNAME:新剧定档追踪",
        "X-WR-TIMEZONE:Asia/Shanghai", "REFRESH-INTERVAL;VALUE=DURATION:PT1H", "X-PUBLISHED-TTL:PT1H"
    ]
    for key, data in notified.items():
        detail = data.get("detail")
        if not detail or not detail.get("release_date"): continue
        date_str = detail["release_date"].replace("-", "")
        source_url = detail.get("source_url", "")
        kind_label = "韩剧" if detail.get("kind") == "kr" else "国产剧"
        summary_text = f"[{kind_label}] {detail['name']} 首播"
        
        desc_parts = [
            f"📺 平台：{detail.get('platform', '未知')}",
            f"📚 集数：全 {detail.get('total_episodes', 0)} 集",
            f"🎭 演员：{', '.join(detail.get('cast', []))}",
            "",
            f"📝 简介：\n{detail.get('summary', '暂无')}"
        ]
        if source_url: desc_parts.append(f"\n🔗 详情链接：{source_url}")
        
        lines.extend([
            "BEGIN:VEVENT", f"UID:{key}-{date_str}@drama-watcher",
            f"DTSTAMP:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
            f"DTSTART;TZID=Asia/Shanghai:{date_str}T200000", f"DTEND;TZID=Asia/Shanghai:{date_str}T220000",
            fold_line(f"SUMMARY:{escape_ical_text(summary_text)}"),
            fold_line(f"DESCRIPTION:{escape_ical_text(chr(10).join(desc_parts))}"),
            "END:VEVENT"
        ])
        
    for key, data in old_notified.items():
        if key not in notified:
            detail = data.get("detail")
            if not detail or not detail.get("release_date"): continue
            kind_label = "韩剧" if detail.get("kind") == "kr" else "国产剧"
            drama_name = detail.get("name", "未知剧集")
            lines.extend([
                "BEGIN:VEVENT", f"UID:{key}-{detail['release_date'].replace('-','')}@drama-watcher",
                f"DTSTAMP:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
                "SEQUENCE:2", "STATUS:CANCELLED",
                f"DTSTART;TZID=Asia/Shanghai:19700101T200000", f"DTEND;TZID=Asia/Shanghai:19700101T220000",
                fold_line(f"SUMMARY:{escape_ical_text(f'[{kind_label}] {drama_name} (已开播)')}"),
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
    date_to_str = (today + timedelta(days=window_days)).isoformat()

    old_state = load_state()
    old_notified = old_state.get("notified", {})
    old_tracking = old_state.get("tracking", {})
    
    current_entries = {}
    current_tracking = {}
    finished_entries = []
    
    print("[tracking] 扫描在播剧完结状态...")
    for key, track_data in old_tracking.items():
        tv_id = track_data.get("tmdb_id")
        drama_name = track_data.get("name")
        if not tv_id: continue
        try:
            detail = fetch_details(tv_id)
            is_finished, final_air_date = False, ""
            
            if detail.get("status") == "Ended":
                is_finished, final_air_date = True, detail.get("last_air_date") or detail.get("last_ep_date")
            elif detail.get("total_episodes", 0) > 0 and detail.get("last_ep_num") == detail.get("total_episodes"):
                is_finished, final_air_date = True, detail.get("last_ep_date")
            
            if not is_finished and drama_name:
                db_result = check_douban_finished(drama_name)
                if db_result["is_finished"]:
                    is_finished, final_air_date = True, db_result["last_date"]
                    detail["platform"] = detail.get("platform") or "国内平台"

            if is_finished:
                detail["last_air_date"] = final_air_date
                if final_air_date == today_str:
                    if detail.get("poster_path"): detail["poster_url"] = process_image_url(detail["poster_path"], is_logo=False)
                    if detail.get("platform_logo_path"): detail["platform_logo_url"] = process_image_url(detail["platform_logo_path"], is_logo=True)
                    detail["kind"] = "kr" if detail.get("original_language") == "ko" else "cn"
                    finished_entries.append(detail)
            else:
                current_tracking[key] = {"tmdb_id": tv_id, "name": drama_name}
        except Exception:
            current_tracking[key] = track_data 

    for lang in ["ko", "zh"]:
        try:
            items = discover(lang, today_str, date_to_str, disc.get("origin_country"))
            print(f"[TMDB] lang={lang} 检索到 {len(items)} 部未来新剧")
            for item in items:
                tv_id = item.get("id")
                first_air = (item.get("first_air_date") or "")[:10]
                if not tv_id or not first_air: continue
                if item.get("status") == "Ended": continue
                
                detail = fetch_details(tv_id)
                origin_codes = detail.get("origin_country_codes", [])
                
                if lang == "ko" and "KR" not in origin_codes: 
                    continue
                
                platform = detail.get("platform", "")
                
                if lang == "zh":
                    is_chinese = (detail.get("original_language") == "zh") or any(c in origin_codes for c in ["CN", "TW", "HK"])
                    if not is_chinese: 
                        print(f"  [skip] 非中文剧({detail.get('original_language')}): {detail['name']}")
                        continue
                        
                    if platform and platform != "暂无数据":
                        platform_lower = platform.lower()
                        if not any(k.lower() in platform_lower for k in MAINSTREAM_KEYWORDS): 
                            print(f"  [skip] 非主流平台({platform}): {detail['name']}")
                            continue

                if not detail.get("release_date"):
                    detail["release_date"] = first_air

                if detail.get("poster_path"): detail["poster_url"] = process_image_url(detail["poster_path"], is_logo=False)
                if detail.get("platform_logo_path"): detail["platform_logo_url"] = process_image_url(detail["platform_logo_path"], is_logo=True)
                
                detail["kind"] = "kr" if lang == "ko" else "cn"
                key = f"tmdb:{tv_id}"
                detail["is_new"] = not old_notified.get(key) or old_notified.get(key, {}).get("first_air_date") != first_air
                
                current_entries[key] = {"first_air_date": detail["release_date"], "detail": detail}
                print(f"  + [TMDB 捕获] {detail['name']} ({detail['release_date']}) - 平台:{platform}")
                    
        except Exception as e:
            print(f"[TMDB] 请求出错: {e}")

    print("[douban] 启动豆瓣雷达扫描...")
    douban_titles = get_douban_pending()
    print(f"[douban] 豆瓣返回了 {len(douban_titles)} 部待播剧")
    
    for db_name in douban_titles:
        tmdb_id = search_tmdb_by_name(db_name)
        if not tmdb_id: continue
        key = f"tmdb:{tmdb_id}"
        if key in current_entries: continue
        try:
            detail = fetch_details(tmdb_id)
            if detail.get("status") == "Ended": continue
            origin_codes = detail.get("origin_country_codes", [])
            if detail.get("original_language") == "ja" or "JP" in origin_codes: continue
            if "CN" not in origin_codes and "TW" not in origin_codes and "HK" not in origin_codes: continue
            
            platform = detail.get("platform", "")
            if platform and platform != "暂无数据":
                platform_lower = platform.lower()
                if not any(k.lower() in platform_lower for k in MAINSTREAM_KEYWORDS): 
                    continue
            
            first_air = detail.get("release_date", "")
            if not first_air or first_air < today_str or first_air > date_to_str: continue
            
            if detail.get("poster_path"): detail["poster_url"] = process_image_url(detail["poster_path"], is_logo=False)
            if detail.get("platform_logo_path"): detail["platform_logo_url"] = process_image_url(detail["platform_logo_path"], is_logo=True)
                
            detail["kind"] = "cn"
            detail["is_new"] = True
            current_entries[key] = {"first_air_date": first_air, "detail": detail}
            print(f"  + [豆瓣捕获] {detail['name']} ({first_air})")
        except Exception: 
            continue

    final_entries = current_entries

    # 清理废图（海报和Logo分开清理）
    if os.path.exists(POSTER_DIR):
        valid_p = set(v["detail"].get("poster_path", "").lstrip('/') for v in final_entries.values() if v["detail"].get("poster_path"))
        valid_p.update(k.get("poster_path", "").lstrip('/') for k in finished_entries if k.get("poster_path"))
        for filename in os.listdir(POSTER_DIR):
            if filename not in valid_p:
                os.remove(os.path.join(POSTER_DIR, filename))
                
    # 注意：Logo 是长期共用的，不需要清理，省得每天都重新下载

    generate_ics(final_entries, old_notified)
    save_state({"_initialized": True, "notified": final_entries, "tracking": current_tracking})

    if final_entries: send_notification([v["detail"] for k, v in final_entries.items()])
    if finished_entries: send_finish_notification(finished_entries)

if __name__ == "__main__":
    main()
