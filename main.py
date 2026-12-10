import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import requests

import yaml

from fetchers.tmdb import discover, fetch_details, _get
from fetchers.douban import get_douban_pending
from notifier import send_notification

STATE_FILE = "state.json"
ICS_FILE = "dramas.ics"
POSTER_DIR = "posters"

# 🌟 确保这里填的是你自己的 GitHub 用户名和仓库名
GITHUB_USER = "Floatingdream6"
GITHUB_REPO = "drama-watcher"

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

def download_poster(path: str):
    if not path: return
    os.makedirs(POSTER_DIR, exist_ok=True)
    local_file = os.path.join(POSTER_DIR, path.lstrip('/'))
    if not os.path.exists(local_file):
        try:
            url = f"https://image.tmdb.org/t/p/w500{path}"
            resp = requests.get(url, timeout=15)
            if resp.status_code == 200:
                with open(local_file, "wb") as f:
                    f.write(resp.content)
                print(f"  [img] 下载海报: {path}", file=sys.stderr)
        except Exception as e:
            print(f"  [img error] 下载失败: {e}", file=sys.stderr)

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

def generate_ics(notified: dict):
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Drama Watcher//CN",
        "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "X-WR-CALNAME:新剧定档追踪",
        "X-WR-TIMEZONE:Asia/Shanghai",
        "REFRESH-INTERVAL;VALUE=DURATION:PT1H",
        "X-PUBLISHED-TTL:PT1H"
    ]
    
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
            f"🎭 演员：{', '.join(detail.get('cast', []))}",
            "",
            f"📝 简介：\n{detail.get('summary', '暂无')}"
        ]
        if source_url:
            desc_parts.append(f"\n🔗 详情链接：{source_url}")
            
        desc = "\n".join(desc_parts)
        unique_uid = f"{key}-{date_str}@drama-watcher"
        
        event_lines = [
            "BEGIN:VEVENT", 
            f"UID:{unique_uid}",
            f"DTSTAMP:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
            f"DTSTART;TZID=Asia/Shanghai:{date_str}T200000",
            f"DTEND;TZID=Asia/Shanghai:{date_str}T220000",
            fold_line(f"SUMMARY:{escape_ical_text(summary_text)}"),
            fold_line(f"DESCRIPTION:{escape_ical_text(desc)}")
        ]
        
        # 🌟 删除了这两行，不再生成顶部的 URL 快捷方式
        # if source_url:
        #     event_lines.append(fold_line(f"URL:{source_url}"))
            
        event_lines.append("END:VEVENT")
        lines.extend(event_lines)
            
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
                
                origin_codes = detail.get("origin_country_codes", [])
                original_lang = detail.get("original_language", "")
                
                # 🌟 黑白名单严格拦截
                if original_lang == "ja" or "JP" in origin_codes: continue
                if "台湾" in detail.get("country", "") or "香港" in detail.get("country", ""): continue
                if lang == "zh" and "CN" not in origin_codes: continue
                if lang == "ko" and "KR" not in origin_codes: continue
                
                # 🌟 下载海报并生成极速 CDN 链接
                if detail.get("poster_path"):
                    download_poster(detail["poster_path"])
                    detail["poster_url"] = f"https://fastly.jsdelivr.net/gh/{GITHUB_USER}/{GITHUB_REPO}@main/posters{detail['poster_path']}"
                else:
                    detail["poster_url"] = ""

                detail["kind"] = "kr" if lang == "ko" else "cn"
                detail["source"] = "tmdb" # 🌟 打上 TMDB 标签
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
                
                origin_codes = detail.get("origin_country_codes", [])
                original_lang = detail.get("original_language", "")
                
                if original_lang == "ja" or "JP" in origin_codes: continue
                if "CN" not in origin_codes or "台湾" in detail.get("country", "") or "香港" in detail.get("country", ""): continue
                    
                first_air = detail.get("release_date", "")
                if not first_air or first_air < today_str or first_air > date_to_str: continue
                
                if detail.get("poster_path"):
                    download_poster(detail["poster_path"])
                    detail["poster_url"] = f"https://fastly.jsdelivr.net/gh/{GITHUB_USER}/{GITHUB_REPO}@main/posters{detail['poster_path']}"
                else:
                    detail["poster_url"] = ""
                    
                detail["kind"] = "cn"
                detail["source"] = "douban" # 🌟 打上豆瓣标签
                is_new = not old_notified.get(key) or old_notified.get(key, {}).get("first_air_date") != first_air
                detail["is_new"] = is_new
                current_entries[key] = {"first_air_date": first_air, "detail": detail}
                print(f"  + [豆瓣雷达捕获] {detail['name']} ({first_air})", file=sys.stderr)
            except Exception:
                continue
    else:
        print("[douban] 非晚间时段，跳过豆瓣雷达扫描", file=sys.stderr)

    # ================= 3. 清理废弃海报 =================
    for old_key, old_data in old_notified.items():
        if old_key not in current_entries:
            old_poster = old_data.get("detail", {}).get("poster_path")
            if old_poster:
                file_path = os.path.join(POSTER_DIR, old_poster.lstrip('/'))
                if os.path.exists(file_path):
                    os.remove(file_path)
                    print(f"  [img] 删除废弃海报: {old_poster}", file=sys.stderr)

    # ================= 4. 保存与推送 =================
    final_entries = {}
    for k, v in current_entries.items():
        if v["first_air_date"] >= today_str:
            final_entries[k] = v

    generate_ics(final_entries)
    save_state({"_initialized": True, "notified": final_entries})

    if final_entries:
        entries_list = [v["detail"] for k, v in final_entries.items()]
        entries_list.sort(key=lambda x: x["release_date"])
        send_notification(entries_list)
        print(f"[notify] 触发推送", file=sys.stderr)

if __name__ == "__main__":
    main()
