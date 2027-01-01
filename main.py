import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import requests

import yaml

from fetchers.tmdb import discover, fetch_details, _get
from fetchers.douban import get_douban_pending, check_douban_finished
from notifier import (
    send_notification,
    send_finish_notification,
    send_today_airing_notification,
)

STATE_FILE = "state.json"
ICS_FILE = "dramas.ics"
POSTER_DIR = "posters"
LOGO_DIR = "logos"

MAINSTREAM_KEYWORDS = ["爱奇艺", "腾讯", "优酷", "芒果", "搜狐", "哔哩", "B站", "央视频"]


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
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def fold_line(line: str) -> str:
    encoded = line.encode("utf-8")
    if len(encoded) <= 75:
        return line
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
    if current_line:
        result.append(current_line)
    return "\r\n".join(result)


def is_variety_detail(detail: dict) -> bool:
    if not detail:
        return False
    if detail.get("is_variety"):
        return True
    text = f"{detail.get('name', '')} {detail.get('summary', '')} {detail.get('show_type', '')}"
    return any(k.lower() in text.lower() for k in ["综艺", "真人秀", "脱口秀", "reality", "talk show"])


def ensure_local_image(path, is_logo=False):
    if not path:
        return
    folder = LOGO_DIR if is_logo else POSTER_DIR
    os.makedirs(folder, exist_ok=True)
    clean_path = path.lstrip("/")
    local_file = os.path.join(folder, clean_path)

    if not os.path.exists(local_file):
        try:
            size = "w185" if is_logo else "w500"
            tmdb_url = f"https://image.tmdb.org/t/p/{size}{path}"
            resp = requests.get(tmdb_url, timeout=12)
            if resp.status_code == 200:
                with open(local_file, "wb") as f:
                    f.write(resp.content)
        except Exception as e:
            print(f"  [img] 下载失败 {path}: {e}", file=sys.stderr)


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


def make_uid(key: str, date_str: str) -> str:
    return f"{key}-{date_str}@drama-watcher"


def build_calendar_meta(calendar_entries: dict) -> dict:
    meta = {}
    for key, data in calendar_entries.items():
        detail = data.get("detail") or {}
        date_str = (detail.get("release_date") or "").replace("-", "")
        if not date_str:
            continue
        meta[key] = {
            "date_str": date_str,
            "name": detail.get("name", "未知剧集"),
            "kind": detail.get("kind", "cn"),
        }
    return meta


def build_cancelled_state(old_calendar: dict, calendar_meta: dict, old_cancelled: dict) -> dict:
    now_ts = int(datetime.now(timezone.utc).timestamp())
    keep_seconds = 14 * 86400

    cancelled = {}
    for uid, info in (old_cancelled or {}).items():
        if now_ts - int(info.get("ts", 0)) <= keep_seconds:
            cancelled[uid] = info

    current_uids = {
        make_uid(key, info["date_str"])
        for key, info in calendar_meta.items()
        if info.get("date_str")
    }

    for key, old_info in (old_calendar or {}).items():
        old_date = old_info.get("date_str", "")
        if not old_date:
            continue
        old_uid = make_uid(key, old_date)
        new_info = calendar_meta.get(key)

        if new_info is None or new_info.get("date_str") != old_date:
            if old_uid not in current_uids:
                cancelled[old_uid] = {
                    "date_str": old_date,
                    "name": old_info.get("name", "未知剧集"),
                    "kind": old_info.get("kind", "cn"),
                    "ts": now_ts,
                }

    for uid in list(cancelled.keys()):
        if uid in current_uids:
            cancelled.pop(uid, None)

    return cancelled


def generate_ics(calendar_entries: dict, cancelled: dict):
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Drama Watcher//CN",
        "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "X-WR-CALNAME:新剧定档追踪",
        "X-WR-TIMEZONE:Asia/Shanghai", "REFRESH-INTERVAL;VALUE=DURATION:PT1H", "X-PUBLISHED-TTL:PT1H"
    ]

    for key, data in calendar_entries.items():
        detail = data.get("detail")
        if not detail or not detail.get("release_date"):
            continue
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
        if source_url:
            desc_parts.append(f"\n🔗 详情链接：{source_url}")

        lines.extend([
            "BEGIN:VEVENT",
            f"UID:{make_uid(key, date_str)}",
            f"DTSTAMP:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
            f"DTSTART;TZID=Asia/Shanghai:{date_str}T200000",
            f"DTEND;TZID=Asia/Shanghai:{date_str}T220000",
            fold_line(f"SUMMARY:{escape_ical_text(summary_text)}"),
            fold_line(f"DESCRIPTION:{escape_ical_text(chr(10).join(desc_parts))}"),
            "END:VEVENT"
        ])

    for uid, info in (cancelled or {}).items():
        kind_label = "韩剧" if info.get("kind") == "kr" else "国产剧"
        name = info.get("name", "未知剧集")
        lines.extend([
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTAMP:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
            "SEQUENCE:3",
            "STATUS:CANCELLED",
            "DTSTART;TZID=Asia/Shanghai:19700101T200000",
            "DTEND;TZID=Asia/Shanghai:19700101T220000",
            fold_line(f"SUMMARY:{escape_ical_text(f'[{kind_label}] {name} (已开播)')}"),
            "END:VEVENT"
        ])

    lines.append("END:VCALENDAR")
    with open(ICS_FILE, "w", encoding="utf-8", newline="") as f:
        f.write("\r\n".join(lines))


def main():
    with open("config.yaml", "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    disc = config.get("discovery", {})
    window_days = int(disc.get("window_days", 30))

    now_bj = datetime.now(ZoneInfo("Asia/Shanghai"))
    today = now_bj.date()
    today_str = today.isoformat()
    date_to_str = (today + timedelta(days=window_days)).isoformat()
    finish_cutoff_str = (today - timedelta(days=7)).isoformat()

    old_state = load_state()
    old_notified = old_state.get("notified", {})
    old_tracking = old_state.get("tracking", {})
    old_calendar = old_state.get("calendar", {})
    old_cancelled = old_state.get("cancelled", {})

    # 保留最近 30 天的已完结通知记录，防止重复
    finished_notified = old_state.get("finished_notified", {})
    cleanup_cutoff = (today - timedelta(days=30)).isoformat()
    finished_notified = {
        k: v for k, v in finished_notified.items()
        if v >= cleanup_cutoff
    }

    premiere_check_date = old_state.get("premiere_check_date", "")
    should_check_premiere = (premiere_check_date != today_str)

    current_entries = {}
    current_tracking = {}
    finished_entries = []
    today_premiere_entries = []

    # ================= 1. 追踪池完结监测 =================
    print(f"[tracking] 扫描在播剧完结状态... (今天: {today_str})")
    for key, track_data in old_tracking.items():
        tv_id = track_data.get("tmdb_id")
        drama_name = track_data.get("name")
        if not tv_id:
            continue
        try:
            detail = fetch_details(tv_id)

            if is_variety_detail(detail):
                print(f"  [skip] 移除追踪池综艺: {detail.get('name')}")
                continue

            is_finished = False
            final_air_date = ""

            status = detail.get("status", "")
            total_eps = int(detail.get("total_episodes") or 0)
            last_ep_num = int(detail.get("last_ep_num") or 0)
            last_ep_date = detail.get("last_ep_date") or ""
            last_air_date = detail.get("last_air_date") or ""

            if status == "Ended":
                is_finished = True
                final_air_date = last_air_date or last_ep_date
            elif total_eps > 1 and last_ep_num >= total_eps:
                is_finished = True
                final_air_date = last_ep_date or last_air_date

            # 豆瓣兜底（大概率 403，但保留短超时尝试）
            if not is_finished and drama_name:
                db_result = check_douban_finished(drama_name)
                if db_result["is_finished"]:
                    is_finished = True
                    final_air_date = db_result["last_date"]
                    if not detail.get("platform") or detail.get("platform") == "暂无数据":
                        detail["platform"] = "国内平台"

            detail_kind = "kr" if (
                detail.get("original_language") == "ko" or "KR" in detail.get("origin_country_codes", [])
            ) else "cn"

            if is_finished:
                detail["last_air_date"] = final_air_date

                # 🌟 7 天窗口补发，避免 TMDB 更新晚一天就永久漏掉
                if final_air_date and finish_cutoff_str <= final_air_date <= today_str:
                    if key not in finished_notified:
                        ensure_local_image(detail.get("poster_path"), is_logo=False)
                        ensure_local_image(detail.get("platform_logo_path"), is_logo=True)
                        detail["kind"] = detail_kind
                        finished_entries.append(detail)
                        finished_notified[key] = final_air_date
                        print(f"  + [完结] 《{detail.get('name')}》 ({final_air_date})")
                else:
                    print(f"  [skip] 完结日期不在窗口: {detail.get('name')} ({final_air_date})")
            else:
                current_tracking[key] = {"tmdb_id": tv_id, "name": drama_name}
        except Exception as e:
            print(f"  [tracking error] {key}: {e}", file=sys.stderr)
            current_tracking[key] = track_data

    # ================= 2. 今日开播（仅当天第一次运行核查） =================
    if should_check_premiere:
        print("[premiere] 今日首次运行，核查待播池中今天开播的剧...")
        for key, item in old_notified.items():
            if item.get("first_air_date") != today_str:
                continue
            detail = dict(item.get("detail") or {})
            if not detail:
                continue

            detail.pop("poster_url", None)
            detail.pop("platform_logo_url", None)

            if is_variety_detail(detail):
                continue

            if detail.get("release_date", "") < today_str:
                continue

            if not detail.get("kind"):
                detail["kind"] = "kr" if detail.get("original_language") == "ko" else "cn"

            ensure_local_image(detail.get("poster_path"), is_logo=False)
            today_premiere_entries.append(detail)
            print(f"  + [今日开播] 《{detail.get('name')}》")

            # 🌟 关键修复：首播当天把剧写入追踪池，后续才能监测完结
            tid = detail.get("tmdb_id")
            if tid:
                current_tracking[f"tmdb:{tid}"] = {
                    "tmdb_id": tid,
                    "name": detail.get("name"),
                }
    else:
        print("[premiere] 今日已完成开播核查，跳过")

    # ================= 3. TMDB 未来新剧扫描 =================
    for lang in ["ko", "zh"]:
        try:
            items = discover(lang, today_str, date_to_str, disc.get("origin_country"))
            print(f"[TMDB] lang={lang} 检索到 {len(items)} 部未来新剧")
            for item in items:
                tv_id = item.get("id")
                first_air = (item.get("first_air_date") or "")[:10]
                if not tv_id or not first_air:
                    continue
                if first_air < today_str:
                    continue
                if item.get("status") == "Ended":
                    continue

                detail = fetch_details(tv_id)

                if is_variety_detail(detail):
                    print(f"  [skip] 综艺类型: {detail.get('name')}")
                    continue

                origin_codes = detail.get("origin_country_codes", [])

                if lang == "ko" and "KR" not in origin_codes:
                    continue

                platform = detail.get("platform", "")

                if lang == "zh":
                    is_chinese = (detail.get("original_language") == "zh") or any(
                        c in origin_codes for c in ["CN", "TW", "HK"]
                    )
                    if not is_chinese:
                        continue
                    if "中国台湾" in detail.get("country", "") or "中国香港" in detail.get("country", ""):
                        continue
                    if platform and platform != "暂无数据":
                        platform_lower = platform.lower()
                        if not any(k.lower() in platform_lower for k in MAINSTREAM_KEYWORDS):
                            continue

                if not detail.get("release_date"):
                    detail["release_date"] = first_air

                if detail["release_date"] < today_str:
                    print(f"  [skip] 已开播旧剧({detail['release_date']}): {detail['name']}")
                    continue

                detail["kind"] = "kr" if lang == "ko" else "cn"
                key = f"tmdb:{tv_id}"
                detail["is_new"] = (
                    not old_notified.get(key)
                    or old_notified.get(key, {}).get("first_air_date") != first_air
                )

                ensure_local_image(detail.get("poster_path"), is_logo=False)
                ensure_local_image(detail.get("platform_logo_path"), is_logo=True)

                current_entries[key] = {"first_air_date": detail["release_date"], "detail": detail}

                # 🌟 今天首播但不在旧待播池里的，也写入追踪池
                if detail["release_date"] == today_str:
                    tid = detail.get("tmdb_id") or tv_id
                    current_tracking[f"tmdb:{tid}"] = {
                        "tmdb_id": tid,
                        "name": detail.get("name"),
                    }
        except Exception as e:
            print(f"[TMDB] 请求出错: {e}", file=sys.stderr)

    # ================= 4. 豆瓣雷达补漏 =================
    print("[douban] 启动豆瓣雷达扫描...")
    douban_titles = get_douban_pending()
    print(f"[douban] 豆瓣返回了 {len(douban_titles)} 部待播剧")

    for db_name in douban_titles:
        tmdb_id = search_tmdb_by_name(db_name)
        if not tmdb_id:
            continue
        key = f"tmdb:{tmdb_id}"
        if key in current_entries:
            continue
        try:
            detail = fetch_details(tmdb_id)
            if detail.get("status") == "Ended" or is_variety_detail(detail):
                continue
            origin_codes = detail.get("origin_country_codes", [])
            if detail.get("original_language") == "ja" or "JP" in origin_codes:
                continue
            if "CN" not in origin_codes and "TW" not in origin_codes and "HK" not in origin_codes:
                continue
            if "中国台湾" in detail.get("country", "") or "中国香港" in detail.get("country", ""):
                continue

            platform = detail.get("platform", "")
            if platform and platform != "暂无数据":
                platform_lower = platform.lower()
                if not any(k.lower() in platform_lower for k in MAINSTREAM_KEYWORDS):
                    continue

            first_air = detail.get("release_date", "")
            if not first_air or first_air < today_str or first_air > date_to_str:
                continue

            detail["kind"] = "cn"
            detail["is_new"] = True
            ensure_local_image(detail.get("poster_path"), is_logo=False)
            ensure_local_image(detail.get("platform_logo_path"), is_logo=True)
            current_entries[key] = {"first_air_date": first_air, "detail": detail}
        except Exception:
            continue

    # ================= 5. 日历保留今天及以后；定档通知只保留明天及以后 =================
    calendar_entries = {
        k: v for k, v in current_entries.items()
        if v["first_air_date"] >= today_str
    }
    final_entries = {
        k: v for k, v in current_entries.items()
        if v["first_air_date"] > today_str
    }

    # ================= 6. 日历元数据与取消队列 =================
    calendar_meta = build_calendar_meta(calendar_entries)

    if not old_calendar:
        old_calendar = {}
        for key, item in old_notified.items():
            detail = item.get("detail") or {}
            date_str = (detail.get("release_date") or "").replace("-", "")
            if date_str:
                old_calendar[key] = {
                    "date_str": date_str,
                    "name": detail.get("name", "未知剧集"),
                    "kind": detail.get("kind", "cn"),
                }

    cancelled = build_cancelled_state(old_calendar, calendar_meta, old_cancelled)

    # ================= 7. 清理不再需要的海报 =================
    if os.path.exists(POSTER_DIR):
        valid_p = set()
        for v in calendar_entries.values():
            p = v["detail"].get("poster_path", "")
            if p:
                valid_p.add(p.lstrip("/"))
        for k in finished_entries:
            p = k.get("poster_path", "")
            if p:
                valid_p.add(p.lstrip("/"))
        for k in today_premiere_entries:
            p = k.get("poster_path", "")
            if p:
                valid_p.add(p.lstrip("/"))

        for filename in os.listdir(POSTER_DIR):
            if filename not in valid_p:
                try:
                    os.remove(os.path.join(POSTER_DIR, filename))
                except Exception:
                    pass

    # ================= 8. 生成日历并保存状态 =================
    generate_ics(calendar_entries, cancelled)
    save_state({
        "_initialized": True,
        "notified": final_entries,
        "tracking": current_tracking,
        "premiere_check_date": today_str if should_check_premiere else premiere_check_date,
        "calendar": calendar_meta,
        "cancelled": cancelled,
        "finished_notified": finished_notified,
    })

    # ================= 9. 推送顺序 =================
    if should_check_premiere and today_premiere_entries:
        send_today_airing_notification(today_premiere_entries)
        print(f"[notify] 触发今日开播合并推送（{len(today_premiere_entries)} 部）")
    elif should_check_premiere:
        print("[today] 今日首次核查：无待播剧今日开播")

    if final_entries:
        send_notification([v["detail"] for v in final_entries.values()])

    if finished_entries:
        send_finish_notification(finished_entries)
        print(f"[notify] 触发完结提醒（{len(finished_entries)} 部）")


if __name__ == "__main__":
    main()
