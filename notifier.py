import os
import requests
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

def get_platform_name(platform_name: str) -> str:
    if not platform_name or platform_name == "暂无数据": 
        return "平台待定" 
    return platform_name

# show_platform 默认为 True，在分专区显示时传 False 隐藏平台字段
def _build_markdown(entries: list, show_platform: bool = True) -> str:
    blocks = []
    for e in entries:
        new_tag = " 🔥 [今日新定档]" if e.get("is_new") else ""
        block = f"<div align=\"center\"><h2 style=\"font-size: 24px; margin-bottom: 10px;\">🎬 《{e['name']}》{new_tag}</h2></div>\n\n"
        
        if e.get("poster_url"):
             block += f"<p align=\"center\"><img src=\"{e['poster_url']}\" width=\"220\" style=\"border-radius: 6px;\" referrerpolicy=\"no-referrer\" /></p>\n\n"

        info_lines = []
        if e.get("country"): info_lines.append(f"📍 **地区**：{e['country']}")
        
        if show_platform and e.get("platform"):
            platform_html = get_platform_name(e.get("platform", ""))
            if e.get("platform_logo_url"):
                platform_html = f"<img src='{e['platform_logo_url']}' height='20' style='vertical-align: middle; margin-right: 4px; margin-bottom: 2px;' /> {platform_html}"
            info_lines.append(f"🔗 **平台**：{platform_html}")
            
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
    
    if is_grouped:
        platform_groups = {}
        for e in entries:
            p = e.get("platform", "暂无数据")
            if p not in platform_groups:
                platform_groups[p] = []
            platform_groups[p].append(e)
            
        # 将“暂无数据”排到最后，其余平台按首字母/拼音排序
        p_keys = list(platform_groups.keys())
        p_keys.sort(key=lambda x: (x == "暂无数据", x)) 
        
        nav_links = []
        content_blocks = []
        
        for idx, p_name in enumerate(p_keys):
            p_entries = platform_groups[p_name]
            p_entries.sort(key=lambda x: (not x.get("is_new", False), x.get("release_date", "")))
            
            # 生成锚点ID，避免中文导致链接失效
            anchor_id = f"group_{idx}"
            
            # 顶部导航链接
            nav_name = get_platform_name(p_name)
            nav_links.append(f"[{nav_name}](#{anchor_id})")
            
            # 专区标题（隐藏“暂无数据”的Logo）
            group_logo_url = p_entries[0].get("platform_logo_url", "") if p_name != "暂无数据" else ""
            logo_html = f"<img src='{group_logo_url}' height='24' style='vertical-align: middle; margin-right: 6px; margin-bottom: 4px;' />" if group_logo_url else ""
            
            # 加上 <a id="xxx"></a> 锚点，实现跳转
            block_title = f"<a id=\"{anchor_id}\"></a>\n# {logo_html}{nav_name}\n\n"
            
            block_content = block_title + _build_markdown(p_entries, show_platform=False)
            content_blocks.append(block_content)
            
        # 拼接快速导航
        nav_bar = " > 🧭 **快速导航**：\n> " + " &nbsp; | &nbsp; ".join(nav_links) + "\n\n---\n\n"
        
        big_separator = "\n\n<br/>\n\n# ════════════════\n\n<br/>\n\n"
        content = header_md + nav_bar + big_separator.join(content_blocks)
    else:
        content = header_md + _build_markdown(entries, show_platform=True)
    
    try:
        requests.post(push_url, json={"title": title, "content": content}, timeout=20)
        print(f"[notify] ShowDoc 成功推送 {title}", file=sys.stderr)
    except Exception as e:
        print(f"[notify error] 推送失败: {e}", file=sys.stderr)

def send_notification(entries: list):
    kr_entries = [e for e in entries if e.get("kind") == "kr"]
    cn_entries = [e for e in entries if e.get("kind") == "cn"]
    
    if cn_entries: _send_batch(cn_entries, "国产剧定档", is_grouped=True)
    if kr_entries: _send_batch(kr_entries, "韩剧定档", is_grouped=False)

def send_finish_notification(entries: list):
    # 完结通知保持不变
    push_url = os.environ.get("SHOWDOC_PUSH_URL", "").strip()
    if not push_url or not entries: return
    
    blocks = []
    for e in entries:
        kind_label = "韩剧" if e.get("kind") == "kr" else "国产剧"
        block = f"<div align=\"center\"><h2 style=\"font-size: 24px; margin-bottom: 10px;\">🏁 《{e['name']}》全剧终（{kind_label}）</h2></div>\n\n"
        
        if e.get("poster_url"):
            block += f"<p align=\"center\"><img src=\"{e['poster_url']}\" width=\"180\" style=\"border-radius: 6px;\" referrerpolicy=\"no-referrer\" /></p>\n\n"
            
        platform_html = get_platform_name(e.get("platform", ""))
        if e.get("platform_logo_url"):
            platform_html = f"<img src='{e['platform_logo_url']}' height='20' style='vertical-align: middle; margin-right: 4px; margin-bottom: 2px;' /> {platform_html}"
            
        block += "> " + f"🏷️ **类型**：{kind_label}  \n> 🔗 **平台**：{platform_html}  \n> 📚 **总集数**：全 {e.get('total_episodes', '未知')} 集  \n> ⏰ **完结时间**：{e.get('last_air_date', '未知')}\n\n"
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
