import os
import requests
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

def get_platform_name(platform_name: str) -> str:
    if not platform_name or platform_name == "暂无数据": 
        return "平台待定" 
    return platform_name

def _build_html_content(entries: list, show_platform: bool = True) -> str:
    blocks = []
    for e in entries:
        new_tag = " 🔥 <span style='color: #e74c3c; font-size: 16px;'>[今日新定档]</span>" if e.get("is_new") else ""
        
        # 1. 剧名标题
        block = f"<div style='text-align: center; margin-bottom: 15px;'>"
        block += f"<h2 style='color: #111 !important; margin: 0; font-size: 24px;'>🎬 《{e['name']}》{new_tag}</h2>"
        block += f"</div>"

        # 2. 海报
        if e.get("poster_url"):
             block += f"<img src='{e['poster_url']}' width='220' style='display: block; margin: 0 auto 20px auto; border-radius: 8px; box-shadow: 0 4px 12px rgba(0,0,0,0.1);' referrerpolicy='no-referrer' />"

        # 3. 信息框（增大纵向间距）
        block += f"<div style='background-color: #f4f6f9; border-left: 4px solid #5c6bc0; padding: 16px 20px; border-radius: 4px; margin-bottom: 20px; font-size: 15px; color: #333 !important;'>"
        
        # 🌟 地区
        if e.get("country"): 
            block += f"<div style='margin-bottom: 12px;'>📍 <b>地区</b>：{e['country']}</div>"
        
        # 🌟 平台（核心修复）
        if show_platform:
            platform_html = ""
            if e.get("platform_logo_url"):
                # 用 flex 布局强行同行垂直居中；如果被吃掉，用 nowrap 兜底；高度限制在 18px，防止撑破行高
                platform_html = f"<div style='margin-bottom: 12px; display: flex; align-items: center; white-space: nowrap;'><span>📺 <b>平台</b>：</span><img src='{e['platform_logo_url']}' style='max-height: 18px !important; width: auto; max-width: 120px; vertical-align: middle; margin-left: 6px;' /></div>"
            elif e.get("platform"):
                platform_html = f"<div style='margin-bottom: 12px;'>📺 <b>平台</b>：{get_platform_name(e.get('platform'))}</div>"
            
            if platform_html:
                block += platform_html
        
        # 🌟 集数
        if e.get("total_episodes"): 
            block += f"<div style='margin-bottom: 12px;'>📚 <b>集数</b>：全 {e['total_episodes']} 集</div>"
            
        # 🌟 首播
        block += f"<div style='margin-bottom: 2px;'>⏰ <b>首播</b>：{e['release_date']}</div>"
        block += f"</div>"

        # 4. 演员与简介
        if e.get("cast"): 
            block += f"<p style='color: #333 !important; font-size: 15px; margin: 10px 0;'><b>🎭 主演</b>：{'、'.join(e['cast'][:8])}</p>"
        if e.get("summary"): 
            block += f"<p style='color: #444 !important; font-size: 15px; line-height: 1.6; margin: 15px 0;'><b>📝 简介</b>：<br/>{e['summary']}</p>"
        if e.get("source_url"): 
            block += f"<div style='margin-top: 15px;'><a href='{e['source_url']}' style='color: #409EFF; text-decoration: none; font-weight: bold;'>👉 查看详情</a></div>"

        blocks.append(block)

    separator = "<div style='text-align:center; color:#ccc; margin: 30px 0;'>──────── ✦ ────────</div>"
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
        
    header_md = f"<div style='text-align: center; margin-bottom: 30px;'><h2 style='color: #111 !important;'>📅 {date_str}</h2></div>"
    
    if is_grouped:
        platform_groups = {}
        for e in entries:
            p = e.get("platform", "暂无数据")
            if p not in platform_groups:
                platform_groups[p] = []
            platform_groups[p].append(e)
            
        p_keys = list(platform_groups.keys())
        p_keys.sort(key=lambda x: (x == "暂无数据", x)) 
        
        content_blocks = []
        
        for idx, p_name in enumerate(p_keys):
            p_entries = platform_groups[p_name]
            p_entries.sort(key=lambda x: (not x.get("is_new", False), x.get("release_date", "")))
            
            nav_name = get_platform_name(p_name)
            group_logo_url = p_entries[0].get("platform_logo_url", "") if p_name != "暂无数据" else ""
            
            if group_logo_url:
                block_title = f"<div style='text-align: left; margin: 20px 0 15px 0; border-bottom: 2px solid #eee; padding-bottom: 10px;'><img src='{group_logo_url}' width='140' style='max-height: 40px !important; object-fit: contain;' /></div>"
            else:
                block_title = f"<h2 style='text-align: left; margin: 20px 0 15px 0; color: #111 !important; border-bottom: 2px solid #eee; padding-bottom: 10px;'>{nav_name}</h2>"
                
            block_content = block_title + _build_html_content(p_entries, show_platform=False)
            content_blocks.append(block_content)
            
        big_separator = "<hr style='border: 0; height: 1px; background-image: linear-gradient(to right, rgba(0,0,0,0), rgba(0,0,0,0.15), rgba(0,0,0,0)); margin: 40px 0;'>"
        content = header_md + big_separator.join(content_blocks)
    else:
        content = header_md + _build_html_content(entries, show_platform=True)
    
    wrapped_content = f"<div style='background-color: #ffffff; padding: 24px; border-radius: 12px; box-shadow: 0 2px 10px rgba(0,0,0,0.05);'>\n\n{content}\n\n</div>"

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
    # 完结通知同样应用加宽间距
    push_url = os.environ.get("SHOWDOC_PUSH_URL", "").strip()
    if not push_url or not entries: return
    
    blocks = []
    for e in entries:
        kind_label = "韩剧" if e.get("kind") == "kr" else "国产剧"
        block = f"<div style='text-align: center; margin-bottom: 15px;'><h2 style='color: #111 !important; margin: 0;'>🏁 《{e['name']}》全剧终（{kind_label}）</h2></div>"
        
        if e.get("poster_url"):
            block += f"<img src='{e['poster_url']}' width='180' style='display: block; margin: 0 auto 20px auto; border-radius: 8px;' referrerpolicy='no-referrer' />"
            
        block += f"<div style='background-color: #f4f6f9; border-left: 4px solid #e74c3c; padding: 16px 20px; border-radius: 4px; margin-bottom: 20px; font-size: 15px; color: #333 !important;'>"
        block += f"<div style='margin-bottom: 12px;'>🏷️ <b>类型</b>：{kind_label}</div>"
        
        platform_html = ""
        if e.get("platform_logo_url"):
            platform_html = f"<div style='margin-bottom: 12px; display: flex; align-items: center; white-space: nowrap;'><span>📺 <b>平台</b>：</span><img src='{e['platform_logo_url']}' style='max-height: 18px !important; width: auto; max-width: 120px; vertical-align: middle; margin-left: 6px;' /></div>"
        elif e.get("platform"):
            platform_html = f"<div style='margin-bottom: 12px;'>📺 <b>平台</b>：{get_platform_name(e.get('platform'))}</div>"
            
        if platform_html: block += platform_html
        
        block += f"<div style='margin-bottom: 12px;'>📚 <b>总集数</b>：全 {e.get('total_episodes', '未知')} 集</div>"
        block += f"<div style='margin-bottom: 2px;'>⏰ <b>完结时间</b>：{e.get('last_air_date', '未知')}</div>"
        block += f"</div>"
        
        if e.get("source_url"): block += f"<div style='margin-top: 15px;'><a href='{e['source_url']}' style='color: #409EFF; text-decoration: none; font-weight: bold;'>👉 前往 TMDB 查看完整详情</a></div>"
        blocks.append(block)
        
    now_bj = datetime.now(ZoneInfo("Asia/Shanghai"))
    date_str = now_bj.strftime("%Y年%m月%d日")
    title = f"🏁 剧集完结提醒（{len(entries)} 部）"
    header_md = f"<div style='text-align: center; margin-bottom: 30px;'><h2 style='color: #111 !important;'>📅 {date_str}</h2></div>"
    
    separator = "<div style='text-align:center; color:#ccc; margin: 30px 0;'>──────── ✦ ────────</div>"
    content = header_md + separator.join(blocks)
    
    wrapped_content = f"<div style='background-color: #ffffff; padding: 24px; border-radius: 12px; box-shadow: 0 2px 10px rgba(0,0,0,0.05);'>\n\n{content}\n\n</div>"

    try:
        requests.post(push_url, json={"title": title, "content": wrapped_content}, timeout=20)
        print(f"[notify] ShowDoc 成功推送完结通知", file=sys.stderr)
    except Exception as e:
        print(f"[notify error] 完结推送失败: {e}", file=sys.stderr)
