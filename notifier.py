import os
import requests
import sys

def _build_markdown(entries: list) -> str:
    blocks = []
    for e in entries:
        kind_label = "韩剧" if e.get("kind") == "kr" else "国产剧"
        
        # 标题和海报
        lines = [f"## 《{e['name']}》", f"**{kind_label}**", ""]
        if e.get("poster_url"):
            lines.append(f"![{e['name']}]({e['poster_url']})")
            lines.append("")

        # 基础信息区（利用双空格强制换行，防止 Markdown 挤在一起）
        info_lines = []
        if e.get("country"):
            info_lines.append(f"📍 **出品地区**：{e['country']}")
        if e.get("platform"):
            info_lines.append(f"📺 **播放平台**：{e['platform']}")
        info_lines.append(f"⏰ **首播日期**：{e['release_date']}")
        
        lines.append("  \n".join(info_lines))
        lines.append("")

        # 演员与简介
        if e.get("cast"):
            lines.append(f"🎭 **演员阵容**：\n{', '.join(e['cast'])}")
            lines.append("")
        if e.get("summary"):
            lines.append(f"📝 **剧情简介**：\n{e['summary']}")
            lines.append("")
        if e.get("source_url"):
            lines.append(f"🔗 [查看详情]({e['source_url']})")

        blocks.append("\n".join(lines))

    # 用分割线把所有剧集连接起来
    return "\n\n---\n\n".join(blocks)


def send_notification(entries: list):
    push_url = os.environ.get("SHOWDOC_PUSH_URL", "").strip()
    if not push_url:
        raise RuntimeError("SHOWDOC_PUSH_URL is not set")
    if not entries:
        return

    # 统一标题
    if len(entries) == 1:
        title = f"🎬 新剧定档：{entries[0]['name']}"
    else:
        title = f"🎬 待播新剧清单（{len(entries)} 部）"

    content = _build_markdown(entries)
    
    # ShowDoc 的 API 提交格式
    payload = {
        "title": title,
        "content": content
    }
    
    try:
        resp = requests.post(push_url, json=payload, timeout=20)
        resp.raise_for_status()
        result = resp.json()
        if result.get("error_code") == 0:
            print(f"[notify] ShowDoc 成功推送 {len(entries)} 部剧", file=sys.stderr)
        else:
            print(f"[notify error] ShowDoc 推送失败: {result}", file=sys.stderr)
    except Exception as e:
        print(f"[notify error] 请求异常: {e}", file=sys.stderr)
        raise e
