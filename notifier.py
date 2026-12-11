import os
import requests
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

# 备用 Emoji 映射
PLATFORM_BADGES = {
    "爱奇艺": "🟢 ", "腾讯视频": "🐧 ", "腾讯视频(海外版)": "🐧 ",
    "优酷": "🟠 ", "芒果TV": "🥭 ", "哔哩哔哩": "📺 ",
    "Netflix": "🅽 ", "Disney+": "🏰 ", "Apple TV+": "🍎 ",
    "Amazon": "🛒 ", "HBO": "👑 ", "SBS": "🇰🇷 ",
    "tvN": "🇰🇷 ", "JTBC": "🇰🇷 ", "KBS": "🇰🇷 ", "MBC": "🇰🇷 ", "Viki": "🌐 ",
}

def get_platform_badge(platform_name: str) -> str:
    if not platform_name:
        return "未知平台"
    
    # 获取对应的 Logo 链接
    logo_url = PLATFORM_LOGOS.get(platform_name)
    
    if logo_url:
        # 🌟 终极限制大法：同时限制 HTML 属性和 CSS 样式
        img_tag = (
            f"<img src='{logo_url}' width='32' height='16' "
            f"style='max-width:32px; max-height:16px; vertical-align:middle; margin-right:6px; margin-bottom:2px;' />"
        )
        return f"{img_tag} {platform_name}"
    else:
        return f"📺 {platform_name}"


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
        if e.get("platform"):
            # 🌟 传入 logo_url
            badge_platform = get_platform_badge(e['platform'], e.get('platform_logo_url', ''))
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

# ... (_send_batch 和 send_notification 保持原样) ...
