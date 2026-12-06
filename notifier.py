import os
import requests
import sys

def _build_markdown(entries: list) -> str:
    blocks = []
    for e in entries:
        kind_label = "韩剧" if e.get("kind") == "kr" else "国产剧"
        
        # 🌟 新增：如果是今天新定档的，加个高亮 Tag
        new_tag = " 🆕 **[今日新定档]**" if e.get("is_new") else ""
        
        lines = [f"## 《{e['name']}》{new_tag}", f"**{kind_label}**", ""]
        
        # 海报：使用纯 Markdown 语法（居中大图）
        if e.get("poster_url"):
            lines.append(f"![{e['name']}]({e['poster_url']})")
            lines.append("")

        info_lines = []
        if e.get("country"):
            info_lines.append(f"📍 **出品地区**：{e['country']}")
        if e.get("platform"):
            info_lines.append(f"📺 **播放平台**：{e['platform']}")
        info_lines.append(f"⏰ **首播日期**：{e['release_date']}")
        
        lines.append("  \n".join(info_lines))
        lines.append("")

        if e.get("cast"):
            lines.append(f"🎭 **演员阵容**：\n{', '.join(e['cast'])}")
            lines.append("")
        if e.get("summary"):
            lines.append(f"📝 **剧情简介**：\n{e['summary']}")
            lines.append("")
        if e.get("source_url"):
            lines.append(f"🔗 [查看详情]({e['source_url']})")

        blocks.append("\n".join(lines))

    return "\n\n---\n\n".join(blocks)


def _send_batch(entries: list, group_name: str, new_count: int):
    push_url = os.environ.get("SHOWDOC_PUSH_URL", "").strip()
    if not push_url:
        raise RuntimeError("SHOWDOC_PUSH_URL is not set")
    if not entries:
        return

    total_count = len(entries)
    
    # 🌟 标题带上统计数据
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
            print(f"[notify] ShowDoc 成功推送 {group_name}（{total_count} 部）", file=sys.stderr)
        else:
            print(f"[notify error] ShowDoc 推送失败: {result}", file=sys.stderr)
    except Exception as e:
        print(f"[notify error] 请求异常: {e}", file=sys.stderr)


def send_notification(entries: list):
    # 将韩剧和国产剧分开
    kr_entries = [e for e in entries if e.get("kind") == "kr"]
    cn_entries = [e for e in entries if e.get("kind") == "cn"]
    
    # 分别计算各组的“今日新增”数量
    kr_new = sum(1 for e in kr_entries if e.get("is_new"))
    cn_new = sum(1 for e in cn_entries if e.get("is_new"))
    
    # 分开发送
    if kr_entries:
        _send_batch(kr_entries, "韩剧定档", kr_new)
    if cn_entries:
        _send_batch(cn_entries, "国产剧定档", cn_new)
