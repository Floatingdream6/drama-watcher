import os
import requests
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

GITHUB_USER = "Floatingdream6"
GITHUB_REPO = "drama-watcher"
CDN_BASE = f"https://jsd.onmicrosoft.cn/gh/{GITHUB_USER}/{GITHUB_REPO}@main"

POSTER_DIR = "posters"
LOGO_DIR = "logos"

INNER_SEP = "<div style='text-align:center;color:#ccc;margin:30px 0;'>──────── ✦ ────────</div>"
BIG_SEP = (
    "<hr style='border:0;height:1px;margin:40px 0;"
    "background-image:linear-gradient(to right,rgba(0,0,0,0),rgba(0,0,0,0.15),rgba(0,0,0,0));'>"
)
AIRING_BIG_DIVIDER = (
    "<div style='margin:36px 0;height:6px;border-radius:3px;"
    "background:linear-gradient(90deg,#5c6bc0,#e74c3c,#5c6bc0);'></div>"
)


def get_platform_name(platform_name: str) -> str:
    if not platform_name or platform_name == "暂无数据":
        return "平台待定"
    return platform_name


def poster_url(e: dict) -> str:
    path = e.get("poster_path") or ""
    if not path:
        return ""
    return f"{CDN_BASE}/{POSTER_DIR}/{path.lstrip('/')}"


def logo_url(e: dict) -> str:
    path = e.get("platform_logo_path") or ""
    if not path:
        return ""
    return f"{CDN_BASE}/{LOGO_DIR}/{path.lstrip('/')}"


def _single_entry_html(e: dict, show_platform: bool = True) -> str:
    # 不换行的小标签，避免把“今日新定档”拆成两行
    new_tag = (
        " <span style='color:#e74c3c;font-size:13px;white-space:nowrap;'>🔥[今日新定档]</span>"
        if e.get("is_new")
        else ""
    )

    block = "<div style='text-align:center;margin-bottom:15px;'>"
    block += f"<h2 style='color:#111 !important;margin:0;font-size:24px;'>🎬 《{e['name']}》{new_tag}</h2>"
    block += "</div>"

    p_url = poster_url(e)
    if p_url:
        block += (
            f"<img src='{p_url}' width='220' "
            "style='display:block;margin:0 auto 20px auto;border-radius:8px;"
            "box-shadow:0 4px 12px rgba(0,0,0,0.1);' referrerpolicy='no-referrer' />"
        )

    block += (
        "<div style='background-color:#f4f6f9;border-left:4px solid #5c6bc0;"
        "padding:16px 20px;border-radius:4px;margin-bottom:20px;"
        "font-size:15px;color:#333 !important;'>"
    )

    if e.get("country"):
        block += f"<div style='margin-bottom:12px;'>📍 <b>地区</b>：{e['country']}</div>"

    if show_platform:
        l_url = logo_url(e)
        if l_url:
            block += (
                "<div style='margin-bottom:12px;display:flex;align-items:center;white-space:nowrap;'>"
                "<span>📺 <b>平台</b>：</span>"
                f"<img src='{l_url}' style='max-height:18px !important;width:auto;max-width:120px;"
                "vertical-align:middle;margin-left:6px;' referrerpolicy='no-referrer' /></div>"
            )
        else:
            block += f"<div style='margin-bottom:12px;'>📺 <b>平台</b>：{get_platform_name(e.get('platform'))}</div>"

    if e.get("total_episodes"):
        block += f"<div style='margin-bottom:12px;'>📚 <b>集数</b>：全 {e['total_episodes']} 集</div>"

    block += f"<div style='margin-bottom:2px;'>⏰ <b>首播</b>：{e['release_date']}</div>"
    block += "</div>"

    if e.get("cast"):
        block += f"<p style='color:#333 !important;font-size:15px;margin:10px 0;'><b>🎭 主演</b>：{'、'.join(e['cast'][:8])}</p>"
    if e.get("summary"):
        block += f"<p style='color:#444 !important;font-size:15px;line-height:1.6;margin:15px 0;'><b>📝 简介</b>：<br/>{e['summary']}</p>"
    if e.get("source_url"):
        block += (
            f"<div style='margin-top:15px;'><a href='{e['source_url']}' "
            "style='color:#409EFF;text-decoration:none;font-weight:bold;'>👉 查看详情</a></div>"
        )

    return block


def _platform_header(p_name: str, p_entries: list) -> str:
    nav_name = get_platform_name(p_name)
    l_url = ""
    if p_name != "暂无数据":
        for pe in p_entries:
            if pe.get("platform_logo_path"):
                l_url = logo_url(pe)
                break

    if l_url:
        return (
            "<div style='text-align:left;margin:20px 0 15px 0;"
            "border-bottom:2px solid #eee;padding-bottom:10px;'>"
            f"<img src='{l_url}' width='140' "
            "style='max-height:40px !important;object-fit:contain;' referrerpolicy='no-referrer' /></div>"
        )
    return (
        "<h2 style='text-align:left;margin:20px 0 15px 0;color:#111 !important;"
        f"border-bottom:2px solid #eee;padding-bottom:10px;'>{nav_name}</h2>"
    )


def _post_showdoc(push_url: str, title: str, inner_content: str):
    wrapped = (
        "<div style='background-color:#ffffff;padding:24px;border-radius:12px;"
        "box-shadow:0 2px 10px rgba(0,0,0,0.05);'>\n\n"
        f"{inner_content}\n\n</div>"
    )
    try:
        resp = requests.post(push_url, json={"title": title, "content": wrapped}, timeout=30)
        resp.raise_for_status()
        print(f"[notify] ShowDoc 成功推送 {title}", file=sys.stderr)
    except Exception as e:
        print(f"[notify error] 推送失败: {e}", file=sys.stderr)


def send_notification(entries: list):
    push_url = os.environ.get("SHOWDOC_PUSH_URL", "").strip()
    if not push_url or not entries:
        return

    now_bj = datetime.now(ZoneInfo("Asia/Shanghai"))
    date_str = now_bj.strftime("%Y年%m月%d日")

    kr_entries = [e for e in entries if e.get("kind") == "kr"]
    cn_entries = [e for e in entries if e.get("kind") != "kr"]

    # ===== 国产剧：按平台分区，一条通知 =====
    if cn_entries:
        total_count = len(cn_entries)
        new_count = sum(1 for e in cn_entries if e.get("is_new"))
        title = (
            f"🎬 国产剧定档（待播{total_count}部，新定档{new_count}部）"
            if new_count > 0
            else f"🎬 国产剧定档（待播{total_count}部）"
        )

        platform_groups = {}
        for e in cn_entries:
            platform_groups.setdefault(e.get("platform", "暂无数据"), []).append(e)

        p_keys = list(platform_groups.keys())
        p_keys.sort(key=lambda x: (x == "暂无数据", x))

        sections = []
        for p_name in p_keys:
            p_entries = platform_groups[p_name]
            p_entries.sort(key=lambda x: (not x.get("is_new", False), x.get("release_date", "")))
            header = _platform_header(p_name, p_entries)
            cards = INNER_SEP.join(_single_entry_html(e, show_platform=False) for e in p_entries)
            sections.append(header + cards)

        body = BIG_SEP.join(sections)
        content = (
            f"<div style='text-align:center;margin-bottom:30px;'>"
            f"<h2 style='color:#111 !important;'>📅 {date_str}</h2></div>"
            + body
        )
        _post_showdoc(push_url, title, content)

    # ===== 韩剧：不分区，每部卡片自带平台 Logo，一条通知 =====
    if kr_entries:
        total_count = len(kr_entries)
        new_count = sum(1 for e in kr_entries if e.get("is_new"))
        title = (
            f"🎬 韩剧定档（待播{total_count}部，新定档{new_count}部）"
            if new_count > 0
            else f"🎬 韩剧定档（待播{total_count}部）"
        )

        kr_entries.sort(key=lambda x: (not x.get("is_new", False), x.get("release_date", "")))
        cards = INNER_SEP.join(_single_entry_html(e, show_platform=True) for e in kr_entries)
        content = (
            f"<div style='text-align:center;margin-bottom:30px;'>"
            f"<h2 style='color:#111 !important;'>📅 {date_str}</h2></div>"
            + cards
        )
        _post_showdoc(push_url, title, content)


def _single_finish_entry(e: dict) -> str:
    kind_label = "韩剧" if e.get("kind") == "kr" else "国产剧"

    block = (
        "<div style='text-align:center;margin-bottom:15px;'>"
        f"<h2 style='color:#111 !important;margin:0;'>🏁 《{e['name']}》全剧终（{kind_label}）</h2></div>"
    )

    p_url = poster_url(e)
    if p_url:
        block += (
            f"<img src='{p_url}' width='180' "
            "style='display:block;margin:0 auto 20px auto;border-radius:8px;' referrerpolicy='no-referrer' />"
        )

    block += (
        "<div style='background-color:#f4f6f9;border-left:4px solid #e74c3c;"
        "padding:16px 20px;border-radius:4px;margin-bottom:20px;"
        "font-size:15px;color:#333 !important;'>"
    )
    block += f"<div style='margin-bottom:12px;'>🏷️ <b>类型</b>：{kind_label}</div>"

    l_url = logo_url(e)
    if l_url:
        block += (
            "<div style='margin-bottom:12px;display:flex;align-items:center;white-space:nowrap;'>"
            "<span>📺 <b>平台</b>：</span>"
            f"<img src='{l_url}' style='max-height:18px !important;width:auto;max-width:120px;"
            "vertical-align:middle;margin-left:6px;' referrerpolicy='no-referrer' /></div>"
        )
    elif e.get("platform"):
        block += f"<div style='margin-bottom:12px;'>📺 <b>平台</b>：{get_platform_name(e.get('platform'))}</div>"

    block += f"<div style='margin-bottom:12px;'>📚 <b>总集数</b>：全 {e.get('total_episodes', '未知')} 集</div>"
    block += f"<div style='margin-bottom:2px;'>⏰ <b>完结时间</b>：{e.get('last_air_date', '未知')}</div>"
    block += "</div>"

    if e.get("source_url"):
        block += (
            f"<div style='margin-top:15px;'><a href='{e['source_url']}' "
            "style='color:#409EFF;text-decoration:none;font-weight:bold;'>👉 前往 TMDB 查看完整详情</a></div>"
        )

    return block


def send_finish_notification(entries: list):
    push_url = os.environ.get("SHOWDOC_PUSH_URL", "").strip()
    if not push_url or not entries:
        return

    now_bj = datetime.now(ZoneInfo("Asia/Shanghai"))
    date_str = now_bj.strftime("%Y年%m月%d日")
    title = f"🏁 剧集完结提醒（{len(entries)} 部）"

    blocks = [_single_finish_entry(e) for e in entries]
    content = (
        f"<div style='text-align:center;margin-bottom:30px;'>"
        f"<h2 style='color:#111 !important;'>📅 {date_str}</h2></div>"
        + INNER_SEP.join(blocks)
    )
    _post_showdoc(push_url, title, content)


def _single_airing_entry(e: dict, accent_color: str) -> str:
    cast_txt = "、".join(e.get("cast", [])[:8]) or "暂无"
    source_url = e.get("source_url", "")

    block = (
        "<div style='text-align:center;margin-bottom:12px;'>"
        f"<h2 style='color:#111 !important;margin:0;font-size:22px;'>🎬 《{e['name']}》</h2></div>"
    )

    p_url = poster_url(e)
    if p_url:
        block += (
            f"<img src='{p_url}' width='210' "
            "style='display:block;margin:0 auto 16px auto;border-radius:8px;"
            "box-shadow:0 4px 12px rgba(0,0,0,0.08);' referrerpolicy='no-referrer' />"
        )

    block += (
        f"<div style='background-color:#f4f6f9;border-left:4px solid {accent_color};"
        "padding:14px 18px;border-radius:4px;margin-bottom:16px;"
        "font-size:15px;color:#333 !important;line-height:1.9;'>"
    )
    block += f"<div>🎭 <b>演员</b>：{cast_txt}</div>"
    if source_url:
        block += (
            f"<div>🔗 <b>链接</b>：<a href='{source_url}' "
            "style='color:#409EFF;text-decoration:none;'>点击查看详情</a></div>"
        )
    block += "</div>"
    return block


def send_today_airing_notification(entries: list):
    push_url = os.environ.get("SHOWDOC_PUSH_URL", "").strip()
    if not push_url or not entries:
        return

    now_bj = datetime.now(ZoneInfo("Asia/Shanghai"))
    date_str = now_bj.strftime("%Y年%m月%d日")

    cn_entries = [e for e in entries if e.get("kind") != "kr"]
    kr_entries = [e for e in entries if e.get("kind") == "kr"]

    sections = []
    if cn_entries:
        header = (
            "<h3 style='color:#111 !important;margin:10px 0 16px 0;padding-bottom:8px;"
            f"border-bottom:2px solid #5c6bc0;'>🇨🇳 国产剧（{len(cn_entries)} 部）</h3>"
        )
        cards = INNER_SEP.join(_single_airing_entry(e, "#5c6bc0") for e in cn_entries)
        sections.append(header + cards)

    if kr_entries:
        header = (
            "<h3 style='color:#111 !important;margin:10px 0 16px 0;padding-bottom:8px;"
            f"border-bottom:2px solid #e74c3c;'>🇰🇷 韩剧（{len(kr_entries)} 部）</h3>"
        )
        cards = INNER_SEP.join(_single_airing_entry(e, "#e74c3c") for e in kr_entries)
        sections.append(header + cards)

    content_body = AIRING_BIG_DIVIDER.join(sections)
    content = (
        "<div style='text-align:center;margin-bottom:24px;'>"
        f"<h2 style='color:#111 !important;'>📅 {date_str} 今日首播</h2></div>"
        + content_body
    )
    title = f"📺 今日首播（共 {len(entries)} 部）"
    _post_showdoc(push_url, title, content)
