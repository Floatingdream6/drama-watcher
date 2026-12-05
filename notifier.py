import os
import requests
import sys

def _build_markdown(entries: list) -> str:
    blocks = []
    for e in entries:
        kind_label = "韩剧" if e.get("kind") == "kr" else "国产剧"
        
        # 企业微信支持 Markdown 语法，图片也是直接用
        lines = [f"### 《{e['name']}》", f"<font color=\"info\">{kind_label}</font>", ""]
        
        if e.get("poster_url"):
            lines.append(f"![{e['name']}]({e['poster_url']})")
            lines.append("")

        info_lines = []
        if e.get("country"):
            info_lines.append(f"> 出品地区：{e['country']}")
        if e.get("platform"):
            info_lines.append(f"> 播放平台：<font color=\"warning\">{e['platform']}</font>")
        info_lines.append(f"> 首播日期：<font color=\"warning\">{e['release_date']}</font>")
        
        lines.append("\n".join(info_lines))
        lines.append("")

        if e.get("cast"):
            lines.append(f"**演员阵容**：{', '.join(e['cast'])}")
        if e.get("summary"):
            lines.append(f"**剧情简介**：{e['summary']}")
        if e.get("source_url"):
            lines.append(f"[查看详情]({e['source_url']})")

        blocks.append("\n".join(lines))

    return "\n\n---\n\n".join(blocks)

def send_notification(entries: list):
    webhook = os.environ.get("WECOM_WEBHOOK", "").strip()
    if not webhook:
        raise RuntimeError("WECOM_WEBHOOK is not set")
    if not entries:
        return

    # 企业微信支持单条消息发送，但为了防止内容过长，我们分批发（每批4部）
    batch_size = 4
    for i in range(0, len(entries), batch_size):
        batch = entries[i:i+batch_size]
        if len(entries) == len(batch):
            title = f"🎬 待播新剧定档（{len(entries)} 部）"
        else:
            title = f"🎬 待播新剧定档（第 {i//batch_size + 1} 批）"

        # 企业微信的 Markdown 限制了不能超过 4096 字节
        content = f"## {title}\n\n" + _build_markdown(batch)
        
        payload = {
            "msgtype": "markdown",
            "markdown": {
                "content": content
            }
        }
        
        try:
            resp = requests.post(webhook, json=payload, timeout=15)
            resp.raise_for_status()
            print(f"[notify] 企业微信成功推送（{len(batch)} 部）", file=sys.stderr)
        except Exception as e:
            print(f"[notify error] 推送失败: {e}", file=sys.stderr)
