import os

import requests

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
    """按语言和首播日期区间查询剧集，返回原始 results 列表。"""
    results = []
    page = 1
    while page <= 5:  # 安全上限，避免异常分页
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
    """拉取单部剧的演员、简介、海报。"""
    data = _get(f"/tv/{tv_id}", {"append_to_response": "aggregate_credits"})

    cast = []
    agg = data.get("aggregate_credits") or {}
    for member in agg.get("cast", []):
        name = member.get("name")
        if name:
            cast.append(name)

    poster_path = data.get("poster_path")
    return {
        "tmdb_id": tv_id,
        "name": data.get("name") or data.get("original_name") or "",
        "release_date": (data.get("first_air_date") or "")[:10],
        "cast": list(dict.fromkeys(cast))[:12],
        "summary": (data.get("overview") or "")[:400],
        "poster_url": f"{IMG_BASE}{poster_path}" if poster_path else "",
        "source_url": f"https://www.themoviedb.org/tv/{tv_id}",
    }
