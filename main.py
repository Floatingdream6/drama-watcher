import json
import os
import sys
from datetime import date, datetime, timedelta, timezone

import yaml

from fetchers.tmdb import discover, fetch_details
from notifier import send_notification

STATE_FILE = "state.json"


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
    
    # 🌟 新增：清理已经开播的剧集（首播日期 <= 今天）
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
                notified[key] = {
                    "name": item.get("name"),
                    "first_air_date": first_air,
                    "notified_at": datetime.now(timezone.utc).isoformat(),
                }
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
                "name": detail["name"],
                "first_air_date": first_air,
                "notified_at": datetime.now(timezone.utc).isoformat(),
            }
            print(f"  + {detail['name']} ({first_air})", file=sys.stderr)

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
