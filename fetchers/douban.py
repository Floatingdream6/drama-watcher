import requests
import sys
from datetime import date

HEADERS = {
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148",
    "Referer": "https://m.douban.com/"
}

def get_douban_pending():
    url = "https://movie.douban.com/j/search_subjects?type=tv&tag=待播&sort=time&page_limit=100&page_start=0"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        print(f"  [douban API] HTTP Status: {resp.status_code}", file=sys.stderr) # 🌟 打印状态码
        resp.raise_for_status()
        data = resp.json()
        titles = []
        for item in data.get("subjects", []):
            title = item.get("title")
            if title: titles.append(title)
        return titles
    except Exception as e:
        print(f"  [douban API error] 获取豆瓣数据失败: {e}", file=sys.stderr)
        return []

def check_douban_finished(drama_name: str) -> dict:
    # ... 这个函数保持你原来的不变 ...
    # （如果你之前没覆盖，记得把这里的函数补上，如果不想复制，直接把这里的返回值写死返回 False 即可）
    return {"is_finished": False, "last_date": ""}
