import requests
from datetime import date

HEADERS = {
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148",
    "Referer": "https://m.douban.com/tv/"
}

def get_douban_pending():
    """彻底废弃这个接口，因为必定 404，留着只会徒增烦恼"""
    return []

def check_douban_finished(drama_name: str) -> dict:
    """
    检查单部剧是否完结。
    极限防卡死：3秒超时，绝对不重试，报错直接静默跳过。
    """
    try:
        search_url = f"https://m.douban.com/rexxar/api/v2/search?q={requests.utils.quote(drama_name)}"
        # 超时 3 秒，失败直接抛异常
        resp = requests.get(search_url, headers=HEADERS, timeout=3)
        if resp.status_code != 200:
            return {"is_finished": False, "last_date": ""}
            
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
        ep_resp = requests.get(ep_url, headers=HEADERS, timeout=3)
        if ep_resp.status_code != 200:
            return {"is_finished": False, "last_date": ""}
            
        episodes = ep_resp.json().get("episodes", [])
        if not episodes: 
            return {"is_finished": False, "last_date": ""}
        
        last_ep = episodes[-1]
        air_date = last_ep.get("air_date", "")
        
        # 如果豆瓣上最后一集的日期已经出了，判定完结
        if air_date and air_date <= date.today().isoformat():
            return {"is_finished": True, "last_date": air_date}
            
        return {"is_finished": False, "last_date": ""}
    except Exception:
        # 遇到超时、403 等任何网络问题，直接返回未完结，不在日志里刷屏报错
        return {"is_finished": False, "last_date": ""}
