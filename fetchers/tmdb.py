import os
import requests
import zhconv  # 🌟 引入繁简转换库

BASE = "https://api.themoviedb.org/3"
IMG_BASE = "https://image.tmdb.org/t/p/w500"
TIMEOUT = 30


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
    while page <= 5:
        params = {
            "with_original_language": language,
            "first_air_date.gte": date_from,
            "first_air_date.lte": date_to,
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
    # 1. 先用 zh-CN 请求中文数据
    data = _get(f"/tv/{tv_id}", {"append_to_response": "aggregate_credits"})

    # 2. 如果简介(overview)为空，说明 TMDB 没有中文简介，回退请求英文
    if not data.get("overview"):
        data = _get(f"/tv/{tv_id}", {"append_to_response": "aggregate_credits", "language": "en-US"})

    # 提取演员（全部强制繁转简）
    cast = []
    agg = data.get("aggregate_credits") or {}
    for member in agg.get("cast", []):
        name = member.get("name")
        if name:
            # 🌟 强制繁体转简体
            cast.append(zhconv.convert(name, 'zh-cn'))

    # 提取海报
    poster_url = ""
    poster_path = data.get("poster_path")
    if poster_path:
        raw_url = f"https://image.tmdb.org/t/p/w500{poster_path}"
        # 使用 wsrv.nl 代理并限制宽度，防止微信加载失败
        poster_url = f"https://wsrv.nl/?url={raw_url}"

    # 提取播放平台（强制繁转简）
    networks = data.get("networks", [])
    platform = networks[0].get("name", "暂无数据") if networks else "暂无数据"
    platform = zhconv.convert(platform, 'zh-cn')

    # 提取出品国家
    origin_countries = data.get("origin_country", [])
    country_map = {"CN": "中国大陆", "TW": "中国台湾", "HK": "中国香港", "KR": "韩国"}
    countries_zh = [country_map.get(c, c) for c in origin_countries]
    country = ", ".join(countries_zh) if countries_zh else "未知"

    # 处理剧名和简介
    show_name = data.get("name") or data.get("original_name") or ""
    show_name = zhconv.convert(show_name, 'zh-cn')
    
    summary = data.get("overview") or ""
    summary = zhconv.convert(summary, 'zh-cn')[:400]

    return {
        "tmdb_id": tv_id,
        "name": show_name,
        "release_date": (data.get("first_air_date") or "")[:10],
        "cast": list(dict.fromkeys(cast))[:12],
        "summary": summary,
        "poster_url": poster_url,
        "source_url": f"https://www.themoviedb.org/tv/{tv_id}?language=zh-CN",
        "platform": platform,
        "country": country,
    }
