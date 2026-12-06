import os
import requests
import sys

# 🌟 1. 建立平台 Logo 映射字典（用 Emoji 代表 Logo）
PLATFORM_BADGES = {
    "爱奇艺": "🟢 ",
    "腾讯视频": "🐧 ",
    "腾讯视频(海外版)": "🐧 ",
    "优酷": "🟠 ",
    "芒果TV": "🥭 ",
    "哔哩哔哩": "📺 ",
    "Netflix": "🇳 ",
    "Disney+": "🏰 ",
    "Apple TV+": "🍎 ",
    "Amazon": "🛒 ",
    "HBO": "👑 ",
    "SBS": "🇰🇷 ",
    "tvN": "🇰🇷 ",
    "JTBC": "🇰🇷 ",
    "KBS": "🇰🇷 ",
    "MBC": "🇰🇷 ",
    "Viki": "🌐 ",
}

def get_platform_badge(platform_name: str) -> str:
    """获取带 Logo 标识的平台名称"""
    if not platform_name:
        return "未知平台"
    # 从字典中寻找，找不到就返回默认的电视图标 + 原名
    return PLATFORM_BADGES.get(platform_name, "📺 ") + platform_name


def _build_markdown(entries: list) -> str:
    blocks = []
    for e in entries:
        new_tag = " 🔥 **[今日新定档]**" if e.get("is_new") else ""
        
        block = f"### 🎬 《{e['name']}》{new_tag}\n\n"
        
        if e.get("poster_url"):
            block += f"<p align=\"center\"><img src=\"{e['poster_url']}\" width=\"220\" style=\"border-radius: 6px;\" /></p>\n\n"

        info_lines = []
        if e.get("country"):
            info_lines.append(f"📍 **地区**：{e['country']}")
            
        # 🌟 2. 在这里调用字典，带上 Logo 标识
        if e.get("platform"):
            badge_platform = get_platform_badge(e['platform'])
            info_lines.append(f"📺 **平台**：{badge_platform}")
            
        info_lines.append(f"⏰ **首播**：{e['release_date']}")
        block += "> " + "  \n> ".join(info_lines) + "\n\n"

        if e.get("cast"):
            cast_str = "、".join(e['cast'][:8])
            block += f"🎭 **主演**：{cast_str}\n\n"
            
        if e.get("summary"):
            block += f"📝 **简介**：\n{e['summary']}\n\n"
            
        if e.get("source_url"):
            block += f"[👉 查看详情]({e['source_url']})\n\n"

        blocks.append(block)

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
    
    if cn_entries:
        _send_batch(cn_entries, "国产剧定档")
        
    if kr_entries:
        _send_batch(kr_entries, "韩剧定档")
