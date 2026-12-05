import os
import requests
import json

def send_notification(entries: list):
    bark_url = os.environ.get("BARK_URL", "").strip()
    if not bark_url:
        raise RuntimeError("BARK_URL is not set")
    if not entries:
        return
    
    # 确保 URL 结尾有斜杠
    if not bark_url.endswith("/"):
        bark_url += "/"

    # 如果只有一部剧，直接推，带上海报图标
    if len(entries) == 1:
        e = entries[0]
        kind_label = "韩剧" if e.get("kind") == "kr" else "国产剧"
        title = f"《{e['name']}》定档：{e['release_date']}"
        body = (
            f"【{kind_label}】{e.get('platform', '未知平台')}\n"
            f"演员：{', '.join(e.get('cast', []))[:30]}...\n"
            f"简介：{e.get('summary', '')[:50]}..."
        )
        
        # 构造 Bark 参数
        payload = {
            "title": title,
            "body": body,
            "url": e.get("source_url", ""), # 点击通知跳转到 TMDB
            "group": "新剧定档"
        }
        # 如果有海报，作为通知的图标
        if e.get("poster_url"):
            payload["icon"] = e["poster_url"]

        resp = requests.post(bark_url, json=payload, timeout=15)
        resp.raise_for_status()
        print(f"[notify] Bark 成功推送 1 部剧", file=sys.stderr)
        
    # 如果有多部剧，合并成一条发送（纯文本展示）
    else:
        title = f"🎬 新剧定档提醒（{len(entries)} 部）"
        body_lines = []
        for e in entries:
            kind_label = "韩" if e.get("kind") == "kr" else "中"
            body_lines.append(f"[{kind_label}] 《{e['name']}》 {e['release_date']}")
            body_lines.append(f"平台：{e.get('platform', '未知')}")
            body_lines.append(f"演员：{', '.join(e.get('cast', []))[:3]}...\n")
            
        payload = {
            "title": title,
            "body": "\n".join(body_lines),
            "group": "新剧定档"
        }
        
        resp = requests.post(bark_url, json=payload, timeout=15)
        resp.raise_for_status()
        print(f"[notify] Bark 成功推送 {len(entries)} 部剧汇总", file=sys.stderr)
