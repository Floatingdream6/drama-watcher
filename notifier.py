import os
import requests
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

def get_platform_name(platform_name: str) -> str:
    if not platform_name or platform_name == "暂无数据": 
        return "平台待定" 
    return platform_name

def _build_markdown(entries: list, show_platform: bool = True) -> str:
    blocks = []
    for e in entries:
        new_tag = " 🔥 [今日新定档]" if e.get("is_new") else ""
        
        # 🌟 标题：颜色调深，适配浅色背景
        block = f"<div align=\"center\"><h2 style=\"font-size: 24px; margin-bottom: 10px; color: #333;\">🎬 《{e['name']}》{new_tag}</h2></div>\n\n"
        
        if e.get("poster_url"):
             block += f"<p align=\"center\"><img src=\"{e['poster_url']}\" width=\"220\" style=\"border-radius: 6px;\" referrerpolicy=\"no-referrer\" /></p>\n\n"

        info_lines = []
        if e.get("country"): info_lines.append(f"📍 **地区**：{e['country']}")
        
        if show_platform:
            platform_html = ""
            if e.get("platform_logo_url"):
                # 🌟 强制锁死宽高，保证极高清晰度和绝不变形
                platform_html = f"<img src='{e['platform_logo_url']}' style='display: inline-block; width: 80px !important; height: 24px !important; object-fit: contain; vertical-align: middle; margin-bottom: 3px;' />"
            elif e.get("platform"):
                platform_html = get_platform_name(e.get('platform'))
                
            if platform_html:
                info_lines.append(f"📺 **平台**：{platform_html}")
            
        if e.get("total_episodes"): info_lines.append(f"📚 **集数**：全 {e['total_episodes']} 集")
        info_lines.append(f"⏰ **首播**：{e['release_date']}")
        block += "> " + "  \n> ".join(info_lines) + "\n\n"

        if e.get("cast"): block += f"🎭 **主演**：{'、'.join(e['cast'][:8])}\n\n"
        if e.get("summary"): block += f"📝 **简介**：\n{e['summary']}\n\n"
        if e.get("source_url"): block += f"[👉 查看详情]({e['source_url']})\n\n"
        blocks.append(block)

    separator = "\n\n<div style=\"text-align:center; color:#999;\">──────── ✦ ────────</div>\n\n"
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
        
    # 🌟 日期标题颜色变深
    header_md = f"<div align=\"center\"><h2 style=\"color: #333;\">📅 {date_str}</h2></div>\n\n"
    
    if is_grouped:
        platform_groups = {}
        for e in entries:
            p = e.get("platform", "暂无数据")
            if p not in platform_groups:
                platform_groups[p] = []
            platform_groups[p].append(e)
            
        p_keys = list(platform_groups.keys())
        p_keys.sort(key=lambda x: (x == "暂无数据", x)) 
        
        nav_names = []
        content_blocks = []
        
        for idx, p_name in enumerate(p_keys):
            p_entries = platform_groups[p_name]
            p_entries.sort(key=lambda x: (not x.get("is_new", False), x.get("release_date", "")))
            
            nav_name = get_platform_name(p_name)
            nav_names.append(nav_name)
            
            group_logo_url = p_entries[0].get("platform_logo_url", "") if p_name != "暂无数据" else ""
            
            # 🌟 国产剧专区：靠左，高清放大到 140x40，强制锁定
            if group_logo_url:
                block_title = f"<div style=\"text-align: left; margin: 20px 0 15px 0;\"><img src='{group_logo_url}' style='width: 140px !important; height: 40px !important; object-fit: contain;' /></div>\n\n"
            else:
                block_title = f"<h2 style=\"text-align: left; margin: 20px 0 15px 0; color: #333;\">{nav_name}</h2>\n\n"
                
            block_content = block_title + _build_markdown(p_entries, show_platform=False)
            content_blocks.append(block_content)
            
        nav_text = " &nbsp;|&nbsp; ".join(nav_names)
        nav_bar = f"> 🧭 **本期内容**：\n> {nav_text}\n\n---\n\n"
        
        # 🌟 浅色背景下的渐变线
        big_separator = "\n\n<hr style=\"border: 0; height: 1px; background-image: linear-gradient(to right, rgba(0,0,0,0), rgba(0,0,0,0.2), rgba(0,0,0,0)); margin: 40px 0;\">\n\n"
        
        content = header_md + nav_bar + big_separator.join(content_blocks)
    else:
        content = header_md + _build_markdown(entries, show_platform=True)
    
    # 🌟 核心换肤：套一个浅灰偏白的卡片背景，加圆角和内边距
    wrapped_content = f"<div style=\"background-color: #f7f9fc; color: #333; padding: 20px; border-radius: 12px; font-size: 15px; line-height: 1.6;\">\n\n{content}\n\n</div>"

    try:
        requests.post(push_url, json={"title": title, "content": wrapped_content}, timeout=20)
        print(f"[notify] ShowDoc 成功推送 {title}", file=sys.stderr)
    except Exception as e:
        print(f"[notify error] 推送失败: {e}", file=sys.stderr)

def send_notification(entries: list):
    kr_entries = [e for e in entries if e.get("kind") == "kr"]
    cn_entries = [e for e in entries if e.get("kind") == "cn"]
    
    if cn_entries: _send_batch(cn_entries, "国产剧定档", is_grouped=True)
    if kr_entries: _send_batch(kr_entries, "韩剧定档", is_grouped=False)

def send_finish_notification(entries: list):
    push_url = os.environ.get("SHOWDOC_PUSH_URL", "").strip()
    if not push_url or not entries: return
    
    blocks = []
    for e in entries:
        kind_label = "韩剧" if e.get("kind") == "kr" else "国产剧"
        block = f"<div align=\"center\"><h2 style=\"font-size: 24px; margin-bottom: 10px; color: #333;\">🏁 《{e['name']}》全剧终（{kind_label}）</h2></div>\n\n"
        
        if e.get("poster_url"):
            block += f"<p align=\"center\"><img src=\"{e['poster_url']}\" width=\"180\" style=\"border-radius: 6px;\" referrerpolicy=\"no-referrer\" /></p>\n\n"
            
        platform_html = ""
        if e.get("platform_logo_url"):
            platform_html = f"<img src='{e['platform_logo_url']}' style='display: inline-block; width: 80px !important; height: 24px !important; object-fit: contain; vertical-align: middle; margin-bottom: 3px;' />"
        elif e.get("platform"):
            platform_html = get_platform_name(e.get("platform"))
            
        block += "> " + f"🏷️ **类型**：{kind_label}  \n> 📺 **平台**：{platform_html}  \n> 📚 **总集数**：全 {e.get('total_episodes', '未知')} 集  \n> ⏰ **完结时间**：{e.get('last_air_date', '未知')}\n\n"
        if e.get("source_url"): block += f"**[👉 前往 TMDB 查看完整详情]({e.get('source_url')})**\n\n"
        blocks.append(block)
        
    now_bj = datetime.now(ZoneInfo("Asia/Shanghai"))
    date_str = now_bj.strftime("%Y年%m月%d日")
    title = f"🏁 剧集完结提醒（{len(entries)} 部）"
    header_md = f"<div align=\"center\"><h2 style=\"color: #333;\">📅 {date_str}</h2></div>\n\n"
    
    separator = "\n\n<div style=\"text-align:center; color:#999;\">──────── ✦ ────────</div>\n\n"
    content = header_md + separator.join(blocks)
    
    # 🌟 同样套用浅色背景
    wrapped_content = f"<div style=\"background-color: #f7f9fc; color: #333; padding: 20px; border-radius: 12px; font-size: 15px; line-height: 1.6;\">\n\n{content}\n\n</div>"

    try:
        requests.post(push_url, json={"title": title, "content": wrapped_content}, timeout=20)
        print(f"[notify] ShowDoc 成功推送完结通知", file=sys.stderr)
    except Exception as e:
        print(f"[notify error] 完结推送失败: {e}", file=sys.stderr)
