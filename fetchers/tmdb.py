import os
import re
import requests
from opencc import OpenCC

BASE = "https://api.themoviedb.org/3"
IMG_BASE = "https://image.tmdb.org/t/p/w500"
TIMEOUT = 30

# 繁转简工具
cc = OpenCC('t2s')

# 国家代码转中文
COUNTRY_MAP = {
    "KR": "韩国", "CN": "中国大陆", "TW": "中国台湾", "HK": "中国香港",
    "US": "美国", "JP": "日本", "GB": "英国"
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


def _get_cn_name(name: str, alt_titles: dict) -> str:
    """尝试获取中文名并转为简体"""
    # 如果当前名字已经是中文，直接繁转简返回
    if re.search(r'[\u4e00-\u9fa5]', name):
        return cc.convert(name)
    
    # 如果没中文，去别名库里找（优先大陆、台湾、香港）
    titles = alt_titles.get("titles", [])
    for t in titles:
        title = t.get("title", "")
        country = t.get("iso_3166_1")
        if re.search(r'[\u4e00-\u9fa5]', title):
            return cc.convert(title)
            
    # 实在找不到中文名，返回原名
    return name


def fetch_details(tv_id: int) -> dict:
    # 增加 append_to_response 拉取别名库
    data = _get(f"/tv/{tv_id}", {"append_to_response": "aggregate_credits,alternative_titles"})

    cast = []
    agg = data.get("aggregate_credits") or {}
    for member in agg.get("cast", []):
        name = member.get("name")
        if name:
            cast.append(name)

    poster_path = data.get("poster_path")
    poster_url = ""
    if poster_path:
        raw_url = f"{IMG_BASE}{poster_path}"
        clean_url = raw_url.split("://")[-1]
        poster_url = f"https://images.weserv.nl/?url={clean_url}"

    # 处理中文剧名
    raw_name = data.get("name") or data.get("original_name") or ""
    alt_titles = data.get("alternative_titles") or {}
    final_name = _get_cn_name(raw_name, alt_titles)

    # 处理国家
    origin_countries = data.get("origin_country") or []
    country_str = " / ".join([COUNTRY_MAP.get(c, c) for c in origin_countries])
    if not country_str:
        country_str = "未知"

    return {
        "tmdb_id": tv_id,
        "name": final_name,
        "release_date": (data.get("first_air_date") or "")[:10],
        "cast": list(dict.fromkeys(cast))[:12],
        "summary": (data.get("overview") or "")[:400],
        "poster_url": poster_url,
        "source_url": f"https://www.themoviedb.org/tv/{tv_id}",
        "country": country_str
    }
