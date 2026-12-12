import os
import requests
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

PLATFORM_BADGES = {
    "爱奇艺": "🟢 ", "腾讯视频": "🐧 ", "腾讯视频(海外版)": "🐧 ",
    "优酷": "🟠 ", "芒果TV": "🥭 ", "搜狐视频": "🦊 ", "哔哩哔哩": "📺 ",
    "央视频": "🇨🇳 ", "Netflix": "🅽 ", "Disney+": "🏰 ", "Apple TV+": "🍎 ",
    "Amazon": "🛒 ", "HBO": "👑 ", "SBS": "🇰🇷 ", "tvN": "🇰🇷 ",
    "JTBC": "🇰🇷 ", "KBS": "🇰🇷 ", "MBC": "🇰🇷 ", "Viki": "🌐 ",
}

def get_platform_badge(platform_name: str) -> str:
    if not platform_name or platform_name == "暂无数据":
        return "❓ 暂无数据"
    return PLATFORM_BADGES.get(platform_name, "🎬 ") + platform_name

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
            info_lines.append(f"🔗 **平台**：{get_platform_badge(e['platform'])}")
        if e.get("total_episodes"):
            info_lines.append(f"📚 **集数**：全 {e['total_episodes']} 集")
            
        info_lines.append(f"⏰ **首播**：{e['release_date']}")
        block += "> " + "  \n> ".join(info_lines) + "\n\n"

        if e.get("cast"):
            block += f"🎭 **主演**：{'、'.join(e['cast'][:8])}\n\n"
        if e.get("summary"):
            block += f"📝 **简介**：\n{e['summary']}\n\n"
        if e.get("source_url"):
            block += f"[👉 查看详情]({e['source_url']})\n\n"

        blocks.append(block)

    separator = "\n\n<div style=\"text-align:center; color:#ccc;\">──────── ✦ ────────</div>\n\n"
    return separator.join(blocks)

def _send_batch(entries: list, group_name: str):
    push_url = os.environ.get("SHOWDOC_PUSH_URL", "").strip()
    if not push_url: return
    if not entries: return

    total_count = len(entries)
    new_count = sum(1 for e in entries if e.get("is_new"))
    
    now_bj = datetime.now(ZoneInfo("Asia/Shanghai"))
    date_str = now_bj.strftime("%Y年%m月%d日")
    
    # 🌟 核心修改：微信通知栏标题，改成“待播X部，新定档Y部”
    if new_count > 0:
        title = f"🎬 {group_name}（待播{total_count}部，新定档{new_count}部）"
    else:
        title = f"🎬 {group_name}（待播{total_count}部）"
        
    # 🌟 核心修改：正文里的标题同步修改
    header_md = f"## 📅 {date_str}\n\n"
    if new_count > 0:
        header_md += f"### 🎬 {group_name}（待播{total_count}部，今日新定档{new_count}部）\n\n"
    else:
        header_md += f"### 🎬 {group_name}（待播{total_count}部）\n\n"
        
    content = header_md + _build_markdown(entries)
    
    try:
        resp = requests.post(push_url, json={"title": title, "content": content}, timeout=20)
        resp.raise_for_status()
        print(f"[notify] ShowDoc 成功推送 {title}", file=sys.stderr)
    except Exception as e:
        print(f"[notify error] 推送失败: {e}", file=sys.stderr)

def send_notification(entries: list):
    # 排序：新定档的排前面，其余的按首播日期
    entries.sort(key=lambda x: (not x.get("is_new", False), x.get("release_date", "")))
    
    kr_entries = [e for e in entries if e.get("kind") == "kr"]
    cn_entries = [e for e in entries if e.get("kind") == "cn"]
    
    if cn_entries: _send_batch(cn_entries, "国产剧定档")
    if kr_entries: _send_batch(kr_entries, "韩剧定档")

def send_finish_notification(entries: list):
    push_url = os.environ.get("SHOWDOC_PUSH_URL", "").strip()
    if not push_url or not entries: 
        return
    
    blocks = []
    for e in entries:
        kind_label = "韩剧" if e.get("kind") == "kr" else "国产剧"
        block = f"### 🏁 《{e['name']}》全剧终（{kind_label}）\n\n"
        
        if e.get("poster_url"):
            block += f"<p align=\"center\"><img src=\"{e['poster_url']}\" width=\"180\" style=\"border-radius: 6px;\" /></p>\n\n"
            
        info_lines = [
            f"🏷️ **类型**：{kind_label}",
            f"🔗 **平台**：{get_platform_badge(e.get('platform', ''))}",
            f"📚 **总集数**：全 {e.get('total_episodes', '未知')} 集",
            f"⏰ **完结时间**：{e.get('last_air_date', '未知')}"
        ]
        block += "> " + "  \n> ".join(info_lines) + "\n\n"
        
        if e.get("source_url"):
            block += f"**[👉 前往 TMDB 查看完整详情]({e.get('source_url')})**\n\n"
            
        blocks.append(block)
        
    header_md = f"## 🎉 今日追剧完结播报\n\n"
    separator = "\n\n<div style=\"text-align:center; color:#ccc;\">──────── ✦ ────────</div>\n\n"
    content = header_md + separator.join(blocks)
    title = f"🏁 剧集完结提醒（{len(entries)} 部）"
    
    try:
        resp = requests.post(push_url, json={"title": title, "content": content}, timeout=20)
        resp.raise_for_status()
        print(f"[notify] ShowDoc 成功推送完结通知", file=sys.stderr)
    except Exception as e:
        print(f"[notify error] 完结推送失败: {e}", file=sys.stderr)
