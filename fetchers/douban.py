import requests
import sys
from datetime import date

HEADERS = {
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148",
    "Referer": "https://m.douban.com/tv/"
}

def get_douban_pending():
    # 🌟 换用 Rexxar API
    url = "https://m.douban.com/rexxar/api/v2/tv/recommend?type=tv&tag=待播&sort=recommend&page_limit=100&page_start=0"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        print(f"  [douban API] HTTP Status: {resp.status_code}", file=sys.stderr)
        resp.raise_for_status()
        data = resp.json()
        titles = []
        # 🌟 这里的数据结构是 items，不是 subjects
        for item in data.get("items", []):
            title = item.get("title")
            if title: 
                titles.append(title)
        return titles
    except Exception as e:
        print(f"  [douban API error] 获取豆瓣数据失败: {e}", file=sys.stderr)
        return []

def check_douban_finished(drama_name: str) -> dict:
    # 检查完结逻辑保持不变
    try:
        search_url = f"https://m.douban.com/rexxar/api/v2/search?q={requests.utils.quote(drama_name)}"
        resp = requests.get(search_url, headers=HEADERS, timeout=10)
        items = resp.json().get("items", [])
        
        subject_id = None
        for item in items:
            target = item.get("target", {})
            if target.get("type") == "tv" and target.get("title") == drama_name:
                subject_id = target.get("id")
                break
                
        if not subject_id:
            return {"is_finished": False, "last_date": ""}
            
        ep_url = f"https://m.douban.com/rexxar/api/v2/tv/{subject_id}/episodes"
        ep_resp = requests.get(ep_url, headers=HEADERS, timeout=10)
        episodes = ep_resp.json().get("episodes", [])
        
        if not episodes:
            return {"is_finished": False, "last_date": ""}
            
        last_ep = episodes[-1]
        air_date = last_ep.get("air_date", "")
        
        if air_date and air_date <= date.today().isoformat():
            return {"is_finished": True, "last_date": air_date}
            
        return {"is_finished": False, "last_date": ""}
        
    except Exception as e:
        print(f"  [douban check error] {drama_name}: {e}", file=sys.stderr)
        return {"is_finished": False, "last_date": ""}
