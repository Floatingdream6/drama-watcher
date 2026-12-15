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

        block = f"<div style='text-align: center; margin-bottom: 15px;'>"
        block += f"<h2 style='color: #111 !important; margin: 0; font-size: 24px;'>🎬 《{e['name']}》{new_tag}</h2>"
        block += f"</div>"

        if e.get("poster_url"):
            block += f"<img src='{e['poster_url']}' width='220' style='display: block; margin: 0 auto 20px auto; border-radius: 8px; box-shadow: 0 4px 12px rgba(0,0,0,0.1);' referrerpolicy='no-referrer' />"

        block += f"<div style='background-color: #f4f6f9; border-left: 4px solid #5c6bc0; padding: 16px 20px; border-radius: 4px; margin-bottom: 20px; font-size: 15px; color: #333 !important;'>"
        if e.get("country"):
            block += f"<div style='margin-bottom: 12px;'>📍 <b>地区</b>：{e['country']}</div>"

        if show_platform:
            platform_html = ""
            if e.get("platform_logo_url"):
                platform_html = f"<div style='margin-bottom: 12px; display: flex; align-items: center; white-space: nowrap;'><span>📺 <b>平台</b>：</span><img src='{e['platform_logo_url']}' style='max-height: 18px !important; width: auto; max-width: 120px; vertical-align: middle; margin-left: 6px;' /></div>"
            elif e.get("platform"):
                platform_html = f"<div style='margin-bottom: 12px;'>📺 <b>平台</b>：{get_platform_name(e.get('platform'))}</div>"
            if platform_html:
                block += platform_html

        if e.get("total_episodes"):
            block += f"<div style='margin-bottom: 12px;'>📚 <b>集数</b>：全 {e['total_episodes']} 集</div>"
        block += f"<div style='margin-bottom: 2px;'>⏰ <b>首播</b>：{e['release_date']}</div>"
        block += f"</div>"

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
        if platform_html:
            block += platform_html

        block += f"<div style='margin-bottom: 12px;'>📚 <b>总集数</b>：全 {e.get('total_episodes', '未知')} 集</div>"
        block += f"<div style='margin-bottom: 2px;'>⏰ <b>完结时间</b>：{e.get('last_air_date', '未知')}</div>"
        block += f"</div>"

        if e.get("source_url"):
            block += f"<div style='margin-top: 15px;'><a href='{e['source_url']}' style='color: #409EFF; text-decoration: none; font-weight: bold;'>👉 前往 TMDB 查看完整详情</a></div>"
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

# 🌟 今日首播：国剧/韩剧合并一条，带海报，去掉平台，明显分割
def send_today_airing_notification(entries: list):
    push_url = os.environ.get("SHOWDOC_PUSH_URL", "").strip()
    if not push_url or not entries:
        return

    now_bj = datetime.now(ZoneInfo("Asia/Shanghai"))
    date_str = now_bj.strftime("%Y年%m月%d日")

    cn_entries = [e for e in entries if e.get("kind") != "kr"]
    kr_entries = [e for e in entries if e.get("kind") == "kr"]

    def _render_group(group_entries: list, group_title: str, accent_color: str) -> str:
        if not group_entries:
            return ""
        blocks = []
        for e in group_entries:
            cast_txt = "、".join(e.get("cast", [])[:8]) or "暂无"
            source_url = e.get("source_url", "")

            block = f"<div style='text-align:center; margin-bottom:12px;'><h2 style='color:#111 !important; margin:0; font-size:22px;'>🎬 《{e['name']}》</h2></div>"
            if e.get("poster_url"):
                block += f"<img src='{e['poster_url']}' width='210' style='display:block; margin:0 auto 16px auto; border-radius:8px; box-shadow:0 4px 12px rgba(0,0,0,0.08);' referrerpolicy='no-referrer' />"

            block += f"<div style='background-color:#f4f6f9; border-left:4px solid {accent_color}; padding:14px 18px; border-radius:4px; margin-bottom:16px; font-size:15px; color:#333 !important; line-height:1.9;'>"
            block += f"<div>🎭 <b>演员</b>：{cast_txt}</div>"
            if source_url:
                block += f"<div>🔗 <b>链接</b>：<a href='{source_url}' style='color:#409EFF; text-decoration:none;'>点击查看详情</a></div>"
            block += f"</div>"
            blocks.append(block)

        inner_sep = "<div style='text-align:center; color:#ccc; margin: 20px 0;'>──────── ✦ ────────</div>"
        header = f"<h3 style='color:#111 !important; margin: 10px 0 16px 0; padding-bottom: 8px; border-bottom: 2px solid {accent_color};'>{group_title}（{len(group_entries)} 部）</h3>"
        return header + inner_sep.join(blocks)

    sections = []
    if cn_entries:
        sections.append(_render_group(cn_entries, "🇨🇳 国产剧", "#5c6bc0"))
    if kr_entries:
        sections.append(_render_group(kr_entries, "🇰🇷 韩剧", "#e74c3c"))

    # 🌟 明显分割线
    big_divider = "<div style='margin: 36px 0; height: 6px; border-radius: 3px; background: linear-gradient(90deg, #5c6bc0, #e74c3c, #5c6bc0);'></div>"
    content_body = big_divider.join(sections)

    header = f"<div style='text-align:center; margin-bottom:24px;'><h2 style='color:#111 !important;'>📅 {date_str} 今日首播</h2></div>"
    content = header + content_body
    wrapped = f"<div style='background-color:#ffffff; padding:24px; border-radius:12px; box-shadow:0 2px 10px rgba(0,0,0,0.05);'>\n\n{content}\n\n</div>"
    title = f"📺 今日首播（共 {len(entries)} 部）"

    try:
        requests.post(push_url, json={"title": title, "content": wrapped}, timeout=20)
        print(f"[notify] ShowDoc 成功推送 {title}", file=sys.stderr)
    except Exception as e:
        print(f"[notify error] 今日首播推送失败: {e}", file=sys.stderr)
