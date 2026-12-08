import os
import requests
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

# 建立平台 Logo 映射字典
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
    return PLATFORM_BADGES.get(platform_name, "📺 ") + platform_name

def _build_markdown(entries: list) -> str:
    blocks = []
    for e in entries:
        new_tag = " 🔥 **[今日新定档]**" if e.get("is_new") else ""
        
        block = f"### 🎬 《{e['name']}》{new_tag}\n\n"
        
        # 🌟 核心修复：改用标准的 Markdown 图片语法，并用更稳的代理
        if e.get("poster_url"):
            raw_url = e['poster_url'].replace("https://", "").replace("http://", "")
            # 使用 wsrv.nl 的优化格式
            proxy_url = f"https://wsrv.nl/?url={raw_url}&w=300"
            block += f"<p align=\"center\"><img src=\"{proxy_url}\" width=\"220\" style=\"border-radius: 6px;\" /></p>\n\n"

        info_lines = []
        if e.get("country"):
            info_lines.append(f"📍 **地区**：{e['country']}")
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
    
    now_bj = datetime.now(ZoneInfo("Asia/Shanghai"))
    date_str = now_bj.strftime("%Y年%m月%d日")
    
    if new_count > 0:
        title = f"🎬 {group_name}（共{total_count}部，新增{new_count}部）"
    else:
        title = f"🎬 {group_name}待播清单（共{total_count}部）"
        
    # 🌟 修复 2：把日期和类型标题稍微缩小，避免占屏幅太夸张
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
