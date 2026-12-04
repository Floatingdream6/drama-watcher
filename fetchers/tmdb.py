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
    # 拉取剧集详情、演职员、别名、平台
    data = _get(
        f"/tv/{tv_id}", 
        {"append_to_response": "aggregate_credits,alternative_titles,watch/providers", "watch_region": "CN"}
    )

    # ...（这里保留你原有的 演员、海报、中文名、国家、平台 的提取逻辑）...
    # 假设你前面已经定义好了 cast, poster_url, final_name, country_str, providers
    # 为了代码完整，这里我把前面的也一并写全：

    cast = []
    agg = data.get("aggregate_credits") or {}
    for member in agg.get("cast", []):
        if member.get("name"):
            cast.append(member["name"])

    poster_path = data.get("poster_path")
    
    poster_url = ""
    if poster_path:
        # 1. 使用 TMDB 原图
        raw_url = f"https://image.tmdb.org/t/p/w500{poster_path}"
        # 2. 使用 wsrv.nl 代理，必须保留完整的 https://
        poster_url = f"https://wsrv.nl/?url={raw_url}"

    raw_name = data.get("name") or data.get("original_name") or ""
    final_name = _get_cn_name(raw_name, data.get("alternative_titles") or {})

    providers = []
    watch_data = data.get("watch/providers", {}).get("results", {}).get("CN", {})
    for category in ["flatrate", "free", "ads"]:
        for p in watch_data.get(category, []):
            if p.get("provider_name") and p["provider_name"] not in providers:
                providers.append(p["provider_name"])
                
    # ================= 新增：生成追剧日历 =================
    schedule_lines = []
    # 找到下一集所在的季，如果没有，就取第一季
    target_season = None
    if data.get("next_episode_to_air"):
        target_season = data["next_episode_to_air"].get("season_number")
    elif data.get("seasons"):
        target_season = data["seasons"][0].get("season_number")

    if target_season is not None:
        try:
            # 请求该季的所有分集信息
            season_data = _get(f"/tv/{tv_id}/season/{target_season}")
            episodes = season_data.get("episodes", [])
            
            # 按日期分组（例如：把同一天播的 第1集、第2集 合并）
            date_map = {}
            for ep in episodes:
                air_date = ep.get("air_date")
                if air_date:
                    date_map.setdefault(air_date, []).append(ep.get("episode_number"))
            
            # 排序并生成文字
            for d in sorted(date_map.keys()):
                eps = date_map[d]
                if len(eps) > 1:
                    schedule_lines.append(f"{d} 更新第{eps[0]}-{eps[-1]}集")
                else:
                    schedule_lines.append(f"{d} 更新第{eps[0]}集")
                
                if len(schedule_lines) >= 5:  # 只展示前5次更新，防止太长
                    schedule_lines.append("...")
                    break
        except Exception:
            pass
    schedule_text = " | ".join(schedule_lines) if schedule_lines else "暂无日历"
    # ======================================================


        # --- 提取播放平台 ---
    networks = data.get("networks", [])
    # 如果有平台，取第一个平台的名字；如果没有，则显示“暂无数据”
    platform = networks[0].get("name", "暂无数据") if networks else "暂无数据"

    # --- 提取出品国家/地区 ---
    origin_country = data.get("origin_country", [])
    # 将 ['CN'] 映射为 '中国大陆'，如果是其他的就保留原名
    country = "中国大陆" if "CN" in origin_country else ("中国台湾" if "TW" in origin_country else ("中国香港" if "HK" in origin_country else ("韩国" if "KR" in origin_country else ", ".join(origin_country))))
    
    return {
        "tmdb_id": tv_id,
        "name": final_name,
        "release_date": (data.get("first_air_date") or "")[:10],
        "cast": list(dict.fromkeys(cast))[:12],
        "summary": (data.get("overview") or "")[:400],
        "poster_url": poster_url,
        "source_url": f"https://www.themoviedb.org/tv/{tv_id}",
        "platform": platform,
        "country": country,
        "providers": " / ".join(providers) if providers else "暂无数据",
        "schedule": schedule_text  # 把这个传出去
    }
