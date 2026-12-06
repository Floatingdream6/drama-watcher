import os
import requests
import sys

def _build_markdown(entries: list) -> str:
    blocks = []
    for e in entries:
        kind_label = "韩剧" if e.get("kind") == "kr" else "国产剧"
        new_tag = " 🔥 **[今日新定档]**" if e.get("is_new") else ""
        
        # 1. 标题 + 居中且变小的海报
        block = f"### 🎬 《{e['name']}》{new_tag}\n\n"
        
        if e.get("poster_url"):
            # 缩小到 220，并加上轻微圆角
            block += f"<p align=\"center\"><img src=\"{e['poster_url']}\" width=\"220\" style=\"border-radius: 6px;\" /></p>\n\n"

        # 2. 基础信息（使用引用块 > 制造卡片感）
        info_lines = []
        if e.get("country"):
            info_lines.append(f"📍 **地区**：{e['country']}")
        if e.get("platform"):
            info_lines.append(f"📺 **平台**：{e['platform']}")
        info_lines.append(f"⏰ **首播**：{e['release_date']}")
        
        # 每一行前面加 > 形成引用块
        block += "> " + "  \n> ".join(info_lines) + "\n\n"

        # 3. 演员（只取前 8 个，用顿号连接）
        if e.get("cast"):
            cast_str = "、".join(e['cast'][:8])
            block += f"🎭 **主演**：{cast_str}\n\n"
            
        # 4. 简介
        if e.get("summary"):
            block += f"📝 **简介**：\n{e['summary']}\n\n"
            
        # 5. 链接
        if e.get("source_url"):
            block += f"[👉 查看详情]({e['source_url']})\n\n"

        blocks.append(block)

    # 6. 优雅的细分割线（居中）
    separator = "\n\n<div style=\"text-align:center; color:#ccc;\">──────── ✦ ────────</div>\n\n"
    return separator.join(blocks)


def _send_batch(entries: list, group_name: str):
    push_url = os.environ.get("SHOWDOC_PUSH_URL", "").strip()
    if not push_url:
        raise RuntimeError("SHOWDOC_PUSH_URL is not set")
    if not entries:
        return

    total_count = len(entries)
    new_count = sum(1 for e in entries if e.get("is_new"))
    
    if new_count > 0:
        title = f"🎬 {group_name}（共{total_count}部，今日新增{new_count}部）"
    else:
        title = f"🎬 {group_name}待播清单（共{total_count}部）"
        
    content = _build_markdown(entries)
    
    payload = {
        "title": title,
        "content": content
    }
    
    try:
        resp = requests.post(push_url, json=payload, timeout=20)
        resp.raise_for_status()
        result = resp.json()
        if result.get("error_code") == 0:
            print(f"[notify] ShowDoc 成功推送 {title}", file=sys.stderr)
        else:
            print(f"[notify error] ShowDoc 推送失败: {result}", file=sys.stderr)
    except Exception as e:
        print(f"[notify error] 请求异常: {e}", file=sys.stderr)


def send_notification(entries: list):
    kr_entries = [e for e in entries if e.get("kind") == "kr"]
    cn_entries = [e for e in entries if e.get("kind") == "cn"]
    
    if kr_entries:
        _send_batch(kr_entries, "韩剧定档")
    if cn_entries:
        _send_batch(cn_entries, "国产剧定档")
