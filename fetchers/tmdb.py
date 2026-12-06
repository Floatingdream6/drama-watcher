import os
import requests
import zhconv

BASE = "https://api.themoviedb.org/3"
IMG_BASE = "https://image.tmdb.org/t/p/w500"
TIMEOUT = 30

# 🌟 新增：常用平台名称中英映射字典
PLATFORM_MAP = {
    "iQiyi": "爱奇艺",
    "iQIYI": "爱奇艺",
    "Tencent Video": "腾讯视频",
    "WeTV": "腾讯视频(海外版)",
    "Youku": "优酷",
    "Bilibili": "哔哩哔哩",
    "Mango TV": "芒果TV",
    "Sohu Video": "搜狐视频",
    "Netflix": "Netflix",
    "Disney+": "Disney+",
    "Apple TV+": "Apple TV+",
    "Amazon": "Amazon Prime Video",
    "HBO": "HBO",
    "Viki": "Viki",
    "tvN": "tvN",
    "JTBC": "JTBC",
    "SBS": "SBS",
    "KBS": "KBS",
    "MBC": "MBC"
}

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


def discover(language: str, date_from: str, date_to: str,
             origin_country: list[str] | None = None) -> list[dict]:
    results = []
    page = 1
    while page <= 10:
        params = {
            "with_original_language": language,
            "first_air_date.gte": date_from,
            "first_air_date.lte": date_to,
            "with_status": "0|1|2", 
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
            cast.append(zhconv.convert(name, 'zh-cn'))

    poster_url = ""
    poster_path = data.get("poster_path")
    if poster_path:
        raw_url = f"https://image.tmdb.org/t/p/w500{poster_path}"
        poster_url = f"https://wsrv.nl/?url={raw_url}&w=300"

    # 🌟 平台名称汉化处理
    networks = data.get("networks", [])
    raw_platform = networks[0].get("name", "暂无数据") if networks else "暂无数据"
    # 优先从字典查找，找不到则把繁体转简体
    platform = PLATFORM_MAP.get(raw_platform, zhconv.convert(raw_platform, 'zh-cn'))

    origin_countries = data.get("origin_country", [])
    country_map = {"CN": "中国大陆", "TW": "中国台湾", "HK": "中国香港", "KR": "韩国"}
    countries_zh = [country_map.get(c, c) for c in origin_countries]
    country = ", ".join(countries_zh) if countries_zh else "未知"

    show_name = data.get("name") or data.get("original_name") or ""
    show_name = zhconv.convert(show_name, 'zh-cn')
    
    summary = data.get("overview") or ""
    summary = zhconv.convert(summary, 'zh-cn')[:400]

    return {
        "tmdb_id": tv_id,
        "name": show_name,
        "release_date": (data.get("first_air_date") or "")[:10],
        "cast": list(dict.fromkeys(cast))[:20],
        "summary": summary,
        "poster_url": poster_url,
        "source_url": f"https://www.themoviedb.org/tv/{tv_id}?language=zh-CN",
        "platform": platform,
        "country": country,
    }
