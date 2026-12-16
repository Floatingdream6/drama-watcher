import os
import requests
import zhconv

BASE = "https://api.themoviedb.org/3"
IMG_BASE = "https://image.tmdb.org/t/p/w500"
TIMEOUT = 30

PLATFORM_MAP = {
    "iQiyi": "爱奇艺", "iQIYI": "爱奇艺",
    "Tencent Video": "腾讯视频", "WeTV": "腾讯视频(海外版)",
    "Youku": "优酷", "Bilibili": "哔哩哔哩",
    "Mango TV": "芒果TV", "Sohu Video": "搜狐视频",
    "Netflix": "Netflix", "Disney+": "Disney+", "Apple TV+": "Apple TV+",
    "Amazon": "Amazon Prime Video", "HBO": "HBO", "Viki": "Viki",
    "tvN": "tvN", "JTBC": "JTBC", "SBS": "SBS", "KBS": "KBS", "MBC": "MBC"
}

VARIETY_GENRE_IDS = {10764, 10767, 10763}  # Reality / Talk Show / News
VARIETY_KEYWORDS = ["真人秀", "综艺", "脱口秀", "访谈", "Reality", "Talk Show"]


def _api_key() -> str:
    key = os.environ.get("TMDB_API_KEY", "").strip()
    if not key:
        raise RuntimeError("TMDB_API_KEY is not set")
    return key


def _get(path: str, params: dict | None = None) -> dict:
    p = {"api_key": _api_key(), "language": "zh-CN"}
    if params:
        p.update(params)
    resp = requests.get(f"{BASE}{path}", params=p, timeout=TIMEOUT)
    resp.raise_for_status()
    return resp.json()


def discover(language: str, date_from: str, date_to: str, origin_country: list[str] | None = None) -> list[dict]:
    results = []
    page = 1
    while page <= 10:
        params = {
            "with_original_language": language,
            "first_air_date.gte": date_from,
            "first_air_date.lte": date_to,
            "with_status": "0|1|2|3",
            "sort_by": "first_air_date.asc",
            "page": page,
        }
        if origin_country:
            params["with_origin_country"] = "|".join(origin_country)
        data = _get("/discover/tv", params)
        results.extend(data.get("results", []))
        if page >= data.get("total_pages", 1):
            break
        page += 1
    return results


def fetch_details(tv_id: int) -> dict:
    data = _get(f"/tv/{tv_id}", {"append_to_response": "aggregate_credits"})
    if not data.get("overview"):
        data = _get(f"/tv/{tv_id}", {"append_to_response": "aggregate_credits", "language": "en-US"})

    cast = []
    agg = data.get("aggregate_credits") or {}
    for member in agg.get("cast", []):
        name = member.get("name")
        if name:
            cast.append(zhconv.convert(name, "zh-cn"))

    poster_path = data.get("poster_path") or ""

    networks = data.get("networks", [])
    raw_platform = "暂无数据"
    platform_logo_path = ""

    preferred_networks = ["爱奇艺", "腾讯", "优酷", "芒果", "哔哩", "iqiyi", "tencent", "youku", "we tv", "mango"]
    for net in networks:
        net_name = net.get("name", "")
        net_name_zh = zhconv.convert(net_name, "zh-cn")
        if any(k.lower() in net_name.lower() or k.lower() in net_name_zh.lower() for k in preferred_networks):
            raw_platform = net_name
            platform_logo_path = net.get("logo_path", "")
            break

    if raw_platform == "暂无数据" and networks:
        raw_platform = networks[0].get("name", "暂无数据")
        platform_logo_path = networks[0].get("logo_path", "")

    platform = PLATFORM_MAP.get(raw_platform, zhconv.convert(raw_platform, "zh-cn"))

    origin_countries = data.get("origin_country", [])
    country_map = {"CN": "中国大陆", "TW": "中国台湾", "HK": "中国香港", "KR": "韩国", "JP": "日本"}
    countries_zh = [country_map.get(c, c) for c in origin_countries]
    country = ", ".join(countries_zh) if countries_zh else "未知"

    show_name = data.get("name") or data.get("original_name") or ""
    show_name = zhconv.convert(show_name, "zh-cn")
    summary = zhconv.convert(data.get("overview") or "", "zh-cn")[:400]

    release_date = data.get("first_air_date") or ""
    if not release_date:
        seasons = data.get("seasons", [])
        for s in seasons:
            if s.get("season_number") == 1 and s.get("air_date"):
                release_date = s.get("air_date")
                break
        if not release_date and seasons:
            valid_dates = [s.get("air_date") for s in seasons if s.get("air_date")]
            if valid_dates:
                release_date = sorted(valid_dates)[0]

    # 🌟 判断是否综艺/真人秀/脱口秀
    genre_ids = set(data.get("genre_ids") or [])
    genres = data.get("genres") or []
    for g in genres:
        if g.get("id"):
            genre_ids.add(g["id"])
        name = g.get("name", "")
        if any(k.lower() in name.lower() for k in VARIETY_KEYWORDS):
            genre_ids.add(999999)

    tv_type = str(data.get("type") or "")
    is_variety = bool(
        genre_ids & VARIETY_GENRE_IDS
        or any(k.lower() in tv_type.lower() for k in ["Reality", "Talk Show", "News"])
        or any(k in show_name for k in ["综艺", "真人秀", "脱口秀"])
        or any(k in summary for k in ["真人秀", "综艺节目", "脱口秀"])
    )

    last_ep = data.get("last_episode_to_air") or {}
    next_ep = data.get("next_episode_to_air") or {}

    return {
        "tmdb_id": tv_id,
        "name": show_name,
        "release_date": release_date[:10] if release_date else "",
        "cast": list(dict.fromkeys(cast))[:20],
        "summary": summary,
        "poster_path": poster_path,
        "platform_logo_path": platform_logo_path,
        "source_url": f"https://www.themoviedb.org/tv/{tv_id}?language=zh-CN",
        "platform": platform,
        "country": country,
        "origin_country_codes": origin_countries,
        "original_language": data.get("original_language", ""),
        "total_episodes": data.get("number_of_episodes", 0),
        "status": data.get("status", ""),
        "last_air_date": data.get("last_air_date", ""),
        "last_ep_num": last_ep.get("episode_number", 0),
        "last_ep_date": last_ep.get("air_date", ""),
        "next_ep_date": next_ep.get("air_date", ""),
        "is_variety": is_variety,
    }
