import os
import requests
import sys # 🌟 修复了 NameError: 补充引入 sys

def send_notification(entries: list):
    bark_url = os.environ.get("BARK_URL", "").strip()
    if not bark_url:
        raise RuntimeError("BARK_URL is not set")
    if not entries:
        return
    
    if not bark_url.endswith("/"):
        bark_url += "/"

    # 循环遍历，有多少部剧就发多少条独立的精美推送！
    for e in entries:
        kind_label = "韩剧" if e.get("kind") == "kr" else "国产剧"
        title = f"《{e['name']}》定档：{e['release_date']}"
        
        # 构造精美的 Markdown 正文（Bark 在长按通知或点进 App 时能渲染）
        body = (
            f"**{kind_label}** | **{e.get('platform', '未知平台')}**\n\n"
            f"🎭 **演员**：{', '.join(e.get('cast', []))}\n\n"
            f"📝 **简介**：{e.get('summary', '暂无简介')}"
        )
        
        payload = {
            "title": title,
            "body": body,
            "url": e.get("source_url", ""), # 点击通知直接跳转详情页
            "group": "新剧定档追踪" # 统一分组，在 iOS 通知中心会折叠在一起
        }
        
        # 🌟 核心：Bark 的 icon 显示在左侧，image 长按可看大图
        if e.get("poster_url"):
            payload["icon"] = e["poster_url"]
            payload["image"] = e["poster_url"]

        try:
            resp = requests.post(bark_url, json=payload, timeout=15)
            resp.raise_for_status()
            print(f"[notify] Bark 成功推送《{e['name']}》", file=sys.stderr)
        except Exception as err:
            print(f"[notify error] 推送《{e['name']}》失败: {err}", file=sys.stderr)
