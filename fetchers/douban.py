import requests
import sys

HEADERS = {
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148",
    "Referer": "https://m.douban.com/tv/"
}

def get_douban_pending():
    """获取豆瓣最新更新的待播剧列表"""
    titles = []
    # 🌟 修改 1：sort=time 按最新更新时间排序
    # 🌟 修改 2：page_limit 拉到 100，抓取更多冷门剧
    url = "https://movie.douban.com/j/search_subjects?type=tv&tag=待播&sort=time&page_limit=100&page_start=0"
    
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        
        for item in data.get("subjects", []):
            title = item.get("title")
            if title:
                titles.append(title)
        return titles
    except Exception as e:
        print(f"  [douban error] 获取豆瓣数据失败: {e}", file=sys.stderr)
        return []
