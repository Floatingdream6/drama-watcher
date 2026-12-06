import os
import requests
import sys

def _build_markdown(entries: list) -> str:
    blocks = []
    for e in entries:
        kind_label = "韩剧" if e.get("kind") == "kr" else "国产剧"
        
        # 🆕 如果是今天新定档的，加个高亮 Tag
        new_tag = " 🔥 **[今日新定档]**" if e.get("is_new") else ""
        
        # 1. 标题 & 居中海报（尝试利用 HTML 居中，如果不支持也没关系，留空 alt 以免下方出现小字）
        block = f"## 《{e['name']}》{new_tag}\n\n"
        
        if e.get("poster_url"):
            # 使用 p 标签尝试居中，并去掉图片下方的默认文字
            block += f"<p align=\"center\"><img src=\"{e['poster_url']}\" width=\"300\"></p>\n\n"

        # 2. 基础信息区（使用双空格强制换行，保持紧凑但不拥挤）
        info_lines = []
        if e.get("country"):
            info_lines.append(f"📍 **出品地区**：{e['country']}")
        if e.get("platform"):
            info_lines.append(f"📺 **播放平台**：{e['platform']}")
        info_lines.append(f"⏰ **首播日期**：{e['release_date']}")
        
        block += "  \n".join(info_lines) + "\n\n"

        # 3. 演员与简介（增加空行，让简介分割更明显）
        if e.get("cast"):
            block += f"🎭 **演员阵容**：\n{', '.join(e['cast'])}\n\n"
            
        if e.get("summary"):
            # 简介前加一个显眼的 Emoji 和空行
            block += f"📝 **剧情简介**：\n\n{e['summary']}\n\n"
            
        if e.get("source_url"):
            block += f"🔗 [👉 点击查看详情]({e['source_url']})\n\n"

        blocks.append(block)

    # 4. 剧与剧之间使用极其明显的粗分割线 + 大量空行
    separator = "\n\n<br/>\n\n⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻\n\n<br/>\n\n"
    return separator.join(blocks)


def _send_batch(entries: list, group_name: str):
    push_url = os.environ.get("SHOWDOC_PUSH_URL", "").strip()
    if not push_url:
        raise RuntimeError("SHOWDOC_PUSH_URL is not set")
    if not entries:
        return

    total_count = len(entries)
    # 计算今日新增数量
    new_count = sum(1 for e in entries if e.get("is_new"))
    
    # 5. 精确统计标题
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
    # 将韩剧和国产剧分开
    kr_entries = [e for e in entries if e.get("kind") == "kr"]
    cn_entries = [e for e in entries if e.get("kind") == "cn"]
    
    # 分开发送两条推送
    if kr_entries:
        _send_batch(kr_entries, "韩剧定档")
    if cn_entries:
        _send_batch(cn_entries, "国产剧定档")
