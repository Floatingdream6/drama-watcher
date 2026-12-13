import os
import requests
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

# 平台 Logo 映射
PLATFORM_BADGES = {
    "爱奇艺": "🟢 ", "腾讯视频": "🐧 ", "腾讯视频(海外版)": "🐧 ",
    "优酷": "🟠 ", "芒果TV": "🥭 ", "搜狐视频": "🦊 ", "哔哩哔哩": "📺 ",
    "央视频": "🇨🇳 ", "Netflix": "🅽 ", "Disney+": "🏰 ", "Apple TV+": "🍎 ",
    "Amazon": "🛒 ", "HBO": "👑 ", "SBS": "🇰🇷 ", "tvN": "🇰🇷 ",
    "JTBC": "🇰🇷 ", "KBS": "🇰🇷 ", "MBC": "🇰🇷 ", "Viki": "🌐 ",
}

def get_platform_badge(platform_name: str) -> str:
    if not platform_name or platform_name == "暂无数据": 
        return "暂无数据" # 🌟 修改 1：去掉了前面的 ❓
    return PLATFORM_BADGES.get(platform_name, "🎬 ") + platform_name

def _build_markdown(entries: list) -> str:
    blocks = []
    for e in entries:
        new_tag = " 🔥 [今日新定档]" if e.get("is_new") else ""
        block = f"<div align=\"center\"><h2 style=\"font-size: 24px; margin-bottom: 10px;\">🎬 《{e['name']}》{new_tag}</h2></div>\n\n"
        
        if e.get("poster_url"):
             block += f"<p align=\"center\"><img src=\"{e['poster_url']}\" width=\"220\" style=\"border-radius: 6px;\" referrerpolicy=\"no-referrer\" /></p>\n\n"

        info_lines = []
        if e.get("country"): info_lines.append(f"📍 **地区**：{e['country']}")
        if e.get("platform"): info_lines.append(f"🔗 **平台**：{get_platform_badge(e['platform'])}")
        if e.get("total_episodes"): info_lines.append(f"📚 **集数**：全 {e['total_episodes']} 集")
        info_lines.append(f"⏰ **首播**：{e['release_date']}")
        block += "> " + "  \n> ".join(info_lines) + "\n\n"

        if e.get("cast"): block += f"🎭 **主演**：{'、'.join(e['cast'][:8])}\n\n"
        if e.get("summary"): block += f"📝 **简介**：\n{e['summary']}\n\n"
        if e.get("source_url"): block += f"[👉 查看详情]({e['source_url']})\n\n"
        blocks.append(block)

    separator = "\n\n<div style=\"text-align:center; color:#ccc;\">──────── ✦ ────────</div>\n\n"
    return separator.join(blocks)

def _send_batch(entries: list, group_name: str, is_grouped: bool = False):
    push_url = os.environ.get("SHOWDOC_PUSH_URL", "").strip()
    if not push_url or not entries: return

    total_count = len(entries)
    new_count = sum(1 for e in entries if e.get("is_new"))
    now_bj = datetime.now(ZoneInfo("Asia/Shanghai"))
    date_str = now_bj.strftime("%Y年%m月%d日")
    
    if new_count > 0:
        title = f"🎬 {group_name}（待播{total_count}部，新定档{new_count}部）"
    else:
        title = f"🎬 {group_name}（待播{total_count}部）"
        
    header_md = f"<div align=\"center\"><h2>📅 {date_str}</h2></div>\n\n"
    
    # 🌟 修改 2：如果是国产剧（is_grouped=True），则按平台分区；否则（韩剧）常规输出
    if is_grouped:
        # 按平台分组
        platform_groups = {}
        for e in entries:
            p = e.get("platform", "暂无数据")
            if p not in platform_groups:
                platform_groups[p] = []
            platform_groups[p].append(e)
            
        content_blocks = []
        for p_name, p_entries in platform_groups.items():
            # 组内按日期排序
            p_entries.sort(key=lambda x: (not x.get("is_new", False), x.get("release_date", "")))
            
            # 构造区块标题
            badge = get_platform_badge(p_name)
            block_title = f"# 📺 {badge} 专区\n\n"
            
            # 拼接该平台下的所有剧
            block_content = block_title + _build_markdown(p_entries)
            content_blocks.append(block_content)
            
        # 用双分割线将不同平台隔开
        big_separator = "\n\n<br/>\n\n# ════════════════\n\n<br/>\n\n"
        content = header_md + big_separator.join(content_blocks)
    else:
        # 韩剧常规输出
        content = header_md + _build_markdown(entries)
    
    try:
        requests.post(push_url, json={"title": title, "content": content}, timeout=20)
        print(f"[notify] ShowDoc 成功推送 {title}", file=sys.stderr)
    except Exception as e:
        print(f"[notify error] 推送失败: {e}", file=sys.stderr)

def send_notification(entries: list):
    kr_entries = [e for e in entries if e.get("kind") == "kr"]
    cn_entries = [e for e in entries if e.get("kind") == "cn"]
    
    # 国产剧传入 is_grouped=True 开启平台分块
    if cn_entries: _send_batch(cn_entries, "国产剧定档", is_grouped=True)
    # 韩剧保持不分组
    if kr_entries: _send_batch(kr_entries, "韩剧定档", is_grouped=False)

def send_finish_notification(entries: list):
    push_url = os.environ.get("SHOWDOC_PUSH_URL", "").strip()
    if not push_url or not entries: return
    
    blocks = []
    for e in entries:
        kind_label = "韩剧" if e.get("kind") == "kr" else "国产剧"
        block = f"<div align=\"center\"><h2 style=\"font-size: 24px; margin-bottom: 10px;\">🏁 《{e['name']}》全剧终（{kind_label}）</h2></div>\n\n"
        
        if e.get("poster_url"):
            block += f"<p align=\"center\"><img src=\"{e['poster_url']}\" width=\"180\" style=\"border-radius: 6px;\" referrerpolicy=\"no-referrer\" /></p>\n\n"
            
        block += "> " + f"🏷️ **类型**：{kind_label}  \n> 🔗 **平台**：{get_platform_badge(e.get('platform', ''))}  \n> 📚 **总集数**：全 {e.get('total_episodes', '未知')} 集  \n> ⏰ **完结时间**：{e.get('last_air_date', '未知')}\n\n"
        if e.get("source_url"): block += f"**[👉 前往 TMDB 查看完整详情]({e.get('source_url')})**\n\n"
        blocks.append(block)
        
    now_bj = datetime.now(ZoneInfo("Asia/Shanghai"))
    date_str = now_bj.strftime("%Y年%m月%d日")
    title = f"🏁 剧集完结提醒（{len(entries)} 部）"
    header_md = f"<div align=\"center\"><h2>📅 {date_str}</h2></div>\n\n"
    
    separator = "\n\n<div style=\"text-align:center; color:#ccc;\">──────── ✦ ────────</div>\n\n"
    content = header_md + separator.join(blocks)
    
    try:
        requests.post(push_url, json={"title": title, "content": content}, timeout=20)
        print(f"[notify] ShowDoc 成功推送完结通知", file=sys.stderr)
    except Exception as e:
        print(f"[notify error] 完结推送失败: {e}", file=sys.stderr)
