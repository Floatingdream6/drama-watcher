import requests
import sys
import time
from datetime import date

HEADERS = {
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148",
    "Referer": "https://m.douban.com/tv/"
}


def _fetch_json(url, max_retries=2, timeout=3):
    for attempt in range(max_retries):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=timeout)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            if attempt == max_retries - 1:
                return None
            time.sleep(1)


def get_douban_pending():
    # GitHub Actions 下豆瓣接口已基本不可用，直接返回空，避免 403 卡顿
    return []


def check_douban_finished(drama_name: str) -> dict:
    try:
        search_url = f"https://m.douban.com/rexxar/api/v2/search?q={requests.utils.quote(drama_name)}"
        data = _fetch_json(search_url, max_retries=1, timeout=3)
        if not data:
            return {"is_finished": False, "last_date": ""}

        items = data.get("items", [])
        subject_id = None
        for item in items:
            target = item.get("target", {})
            if target.get("type") == "tv" and target.get("title") == drama_name:
                subject_id = target.get("id")
                break

        if not subject_id:
            return {"is_finished": False, "last_date": ""}

        ep_url = f"https://m.douban.com/rexxar/api/v2/tv/{subject_id}/episodes"
        ep_data = _fetch_json(ep_url, max_retries=1, timeout=3)
        if not ep_data:
            return {"is_finished": False, "last_date": ""}

        episodes = ep_data.get("episodes", [])
        if not episodes:
            return {"is_finished": False, "last_date": ""}

        last_ep = episodes[-1]
        air_date = last_ep.get("air_date", "")
        if air_date and air_date <= date.today().isoformat():
            return {"is_finished": True, "last_date": air_date}
        return {"is_finished": False, "last_date": ""}
    except Exception:
        return {"is_finished": False, "last_date": ""}
