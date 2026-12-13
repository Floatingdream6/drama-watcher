import requests
import sys
from datetime import date

HEADERS = {
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148",
    "Referer": "https://m.douban.com/tv/"
}

def get_douban_pending():
    """获取豆瓣待播列表，如果被墙，2秒内迅速放弃"""
    url = "https://m.douban.com/rexxar/api/v2/subject_collection/tv_waiting/items?start=0&count=100"
    try:
        # 🌟 核心优化：timeout=2
        resp = requests.get(url, headers=HEADERS, timeout=2)
        resp.raise_for_status()
        data = resp.json()
        titles = []
        for item in data.get("subject_collection_items", []):
            title = item.get("title")
            if title: titles.append(title)
        return titles
    except Exception as e:
        print(f"  [douban error] 豆瓣待播雷达获取失败(已跳过): {e}", file=sys.stderr)
        return []

def check_douban_finished(drama_name: str) -> dict:
    """检查单部剧是否完结，超时严格限制 2 秒"""
    try:
        search_url = f"https://m.douban.com/rexxar/api/v2/search?q={requests.utils.quote(drama_name)}"
        # 🌟 核心优化：timeout=2
        resp = requests.get(search_url, headers=HEADERS, timeout=2)
        items = resp.json().get("items", [])
        
        subject_id = None
        for item in items:
            target = item.get("target", {})
            if target.get("type") == "tv" and target.get("title") == drama_name:
                subject_id = target.get("id")
                break
        if not subject_id: return {"is_finished": False, "last_date": ""}
        
        ep_url = f"https://m.douban.com/rexxar/api/v2/tv/{subject_id}/episodes"
        # 🌟 核心优化：timeout=2
        ep_resp = requests.get(ep_url, headers=HEADERS, timeout=2)
        episodes = ep_resp.json().get("episodes", [])
        
        if not episodes: return {"is_finished": False, "last_date": ""}
        
        last_ep = episodes[-1]
        air_date = last_ep.get("air_date", "")
        if air_date and air_date <= date.today().isoformat():
            return {"is_finished": True, "last_date": air_date}
        return {"is_finished": False, "last_date": ""}
    except Exception:
        # 超时直接静默返回，不报错刷屏
        return {"is_finished": False, "last_date": ""}
