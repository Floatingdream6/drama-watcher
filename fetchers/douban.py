import requests
import sys

HEADERS = {
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148",
    "Referer": "https://m.douban.com/tv/"
}

def get_douban_pending():
    """获取豆瓣待播剧列表（仅提取剧名）"""
    url = "https://movie.douban.com/j/search_subjects?type=tv&tag=待播&sort=recommend&page_limit=50&page_start=0"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        
        titles = []
        for item in data.get("subjects", []):
            title = item.get("title")
            if title:
                titles.append(title)
        return titles
    except Exception as e:
        print(f"  [douban error] 获取豆瓣数据失败: {e}", file=sys.stderr)
        return []
