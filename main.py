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
POSTER_DIR = "posters" # 🌟 新增：存放海报的文件夹

# 🌟 替换为你自己的 GitHub 信息，用于生成国内极速图片链接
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
    """下载 TMDB 海报到本地仓库"""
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

# ... (generate_ics 保持不变) ...

def main():
    # ... (前面的 config 读取保持不变) ...

    # ================= 1. TMDB 常规扫描 =================
    for lang in ["ko", "zh"]:
        try:
            items = discover(lang, today_str, date_to_str, disc.get("origin_country"))
            for item in items:
                # ... (过滤逻辑不变) ...
                
                detail = fetch_details(tv_id)
                # ... (国家/语言校验不变) ...
                
                # 🌟 下载海报并生成 CDN 链接
                if detail.get("poster_path"):
                    download_poster(detail["poster_path"])
                    detail["poster_url"] = f"https://fastly.jsdelivr.net/gh/{GITHUB_USER}/{GITHUB_REPO}@main/posters{detail['poster_path']}"
                else:
                    detail["poster_url"] = ""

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
        # ... (豆瓣逻辑不变) ...
        for db_name in douban_titles:
            # ...
            try:
                detail = fetch_details(tmdb_id)
                # ... (过滤逻辑不变) ...
                
                # 🌟 下载海报并生成 CDN 链接
                if detail.get("poster_path"):
                    download_poster(detail["poster_path"])
                    detail["poster_url"] = f"https://fastly.jsdelivr.net/gh/{GITHUB_USER}/{GITHUB_REPO}@main/posters{detail['poster_path']}"
                else:
                    detail["poster_url"] = ""
                    
                detail["kind"] = "cn"
                # ...
                current_entries[key] = {"first_air_date": first_air, "detail": detail}
            except Exception:
                continue

    # ================= 3. 清理废弃的海报 =================
    # 找出即将被剔除的旧剧，把它们的海报文件删了，节省仓库空间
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
