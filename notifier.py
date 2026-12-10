import os
import requests
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

# 🌟 1. 建立真实 Logo 映射字典
# 这里使用了 SimpleIcons 的 CDN 服务，支持直接指定品牌色
PLATFORM_LOGOS = {
    # 国内平台
    "爱奇艺": "https://cdn.simpleicons.org/iqiyi/00CC33",       # 爱奇艺绿
    "腾讯视频": "https://cdn.simpleicons.org/tencentqq/FF7B00", # 腾讯企鹅橙
    "腾讯视频(海外版)": "https://cdn.simpleicons.org/tencentqq/FF7B00",
    "优酷": "https://cdn.simpleicons.org/youku/00A1D6",         # 优酷蓝
    "哔哩哔哩": "https://cdn.simpleicons.org/bilibili/00A1D6",  # B站蓝
    "芒果TV": "https://cdn.simpleicons.org/mgtv/FF6600",        # 芒果橙 (如果没有则用默认)
    
    # 海外平台
    "Netflix": "https://cdn.simpleicons.org/netflix/E50914",    # Netflix 红
    "Disney+": "https://cdn.simpleicons.org/disneyplus/113CCF", # Disney 蓝
    "Apple TV+": "https://cdn.simpleicons.org/appletv/000000",  # Apple 黑
    "Amazon": "https://cdn.simpleicons.org/amazon/FF9900",      # Amazon 橙
    "HBO": "https://cdn.simpleicons.org/hbo/000000",            # HBO 黑
    "Viki": "https://cdn.simpleicons.org/viki/1D9CD8",          # Viki 蓝
    
    # 韩国电视台 (没有官方图标的用通用频道图标代替)
    "SBS": "https://cdn.simpleicons.org/sbs/000000",
    "tvN": "https://cdn.simpleicons.org/tvn/000000",
    "JTBC": "https://cdn.simpleicons.org/jtbc/000000",
}

def get_platform_badge(platform_name: str) -> str:
    if not platform_name:
        return "未知平台"
    
    # 获取对应的 Logo 链接
    logo_url = PLATFORM_LOGOS.get(platform_name)
    
    if logo_url:
        # 🌟 使用 HTML 的 img 标签，高度设为 16px，垂直居中对齐，并在右侧留一点空隙
        img_tag = f"<img src='{logo_url}' height='16' style='vertical-align:middle; margin-right:6px; margin-bottom:2px;' />"
        return f"{img_tag} {platform_name}"
    else:
        # 如果字典里没有，就退回使用原来的电视图标
        return f"📺 {platform_name}"


def _build_markdown(entries: list) -> str:
    blocks = []
    for e in entries:
        new_tag = " 🔥 **[今日新定档]**" if e.get("is_new") else ""
        
        block = f"### 🎬 《{e['name']}》{new_tag}\n\n"
        
        # 如果你还想保留海报，这里可以取消注释（注意：ShowDoc 里有时会裂图）
        if e.get("poster_url"):
             block += f"<p align=\"center\"><img src=\"{e['poster_url']}\" width=\"220\" style=\"border-radius: 6px;\" /></p>\n\n"

        info_lines = []
        if e.get("country"):
            info_lines.append(f"📍 **地区**：{e['country']}")
        if e.get("platform"):
            # 🌟 调用带 Logo 的格式化函数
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
    
    now_bj = datetime.now(ZoneInfo("Asia/Shanghai"))
    date_str = now_bj.strftime("%Y年%m月%d日")
    
    if new_count > 0:
        title = f"🎬 {group_name}（共{total_count}部，新增{new_count}部）"
    else:
        title = f"🎬 {group_name}待播清单（共{total_count}部）"
        
    header_md = f"## 📅 {date_str}\n\n"
    if new_count > 0:
        header_md += f"### 🎬 {group_name}（共{total_count}部，今日新增{new_count}部）\n\n"
    else:
        header_md += f"### 🎬 {group_name}待播清单（共{total_count}部）\n\n"
        
    content = header_md + _build_markdown(entries)
    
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
