import os
import requests
import zhconv

BASE = "https://api.themoviedb.org/3"
# ... (前面的代码保持不变) ...

def fetch_details(tv_id: int) -> dict:
    data = _get(f"/tv/{tv_id}", {"append_to_response": "aggregate_credits"})

    if not data.get("overview"):
        data = _get(f"/tv/{tv_id}", {"append_to_response": "aggregate_credits", "language": "en-US"})

    # ... (中间逻辑不变) ...

    # 🌟 只要路径，后面在 main.py 里去下载
    poster_path = data.get("poster_path") or ""

    # ... (国家、平台等提取不变) ...

    return {
        "tmdb_id": tv_id,
        "name": show_name,
        "release_date": release_date[:10] if release_date else "",
        "cast": list(dict.fromkeys(cast))[:20],
        "summary": summary,
        "poster_path": poster_path, # 🌟 改为返回 path
        "source_url": f"https://www.themoviedb.org/tv/{tv_id}?language=zh-CN",
        "platform": platform,
        "country": country,
        "origin_country_codes": data.get("origin_country", []),
        "original_language": data.get("original_language", "")
    }
