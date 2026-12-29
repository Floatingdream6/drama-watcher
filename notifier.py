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

INNER_SEP = "<div style='text-align:center;color:#ccc;margin:24px 0;'>──────── ✦ ────────</div>"
BIG_SEP = (
    "<hr style='border:0;height:1px;margin:32px 0;"
    "background-image:linear-gradient(to right,rgba(0,0,0,0),rgba(0,0,0,0.15),rgba(0,0,0,0));'>"
)
AIRING_BIG_DIVIDER = (
    "<div style='margin:28px 0;height:5px;border-radius:3px;"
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
    block = "<div style='text-align:center;margin-bottom:10px;'>"
    block += f"<h2 style='color:#111!important;margin:0;font-size:22px;'>🎬 《{e['name']}》</h2>"
    block += "</div>"

    p_url = poster_url(e)
    if p_url:
        block += (
            f"<img src='{p_url}' width='220' "
            "style='display:block;margin:0 auto 16px auto;border-radius:8px;' referrerpolicy='no-referrer'/>"
        )

    block += (
        "<div style='background:#f4f6f9;border-left:4px solid #5c6bc0;"
        "padding:12px 16px;border-radius:4px;margin-bottom:16px;"
        "font-size:15px;color:#333!important;'>"
    )

    if e.get("country"):
        block += f"<div style='margin-bottom:8px;'>📍 <b>地区</b>：{e['country']}</div>"

    if show_platform:
        l_url = logo_url(e)
        if l_url:
            # 🌟 恢复强制同行 + 固定高度 18px，防止 Wavve 这类大 Logo 换行
            block += (
                "<div style='margin-bottom:8px;display:flex;align-items:center;white-space:nowrap;line-height:18px;'>"
                "<span>📺 <b>平台</b>：</span>"
                f"<img src='{l_url}' height='18' "
                "style='display:inline-block!important;height:18px!important;width:auto!important;"
                "max-width:110px!important;max-height:18px!important;object-fit:contain;"
                "vertical-align:middle;margin-left:4px;margin-bottom:2px;' referrerpolicy='no-referrer'/></div>"
            )
        else:
            block += f"<div style='margin-bottom:8px;'>📺 <b>平台</b>：{get_platform_name(e.get('platform'))}</div>"

    if e.get("total_episodes"):
        block += f"<div style='margin-bottom:8px;'>📚 <b>集数</b>：全 {e['total_episodes']} 集</div>"

    block += f"<div>⏰ <b>首播</b>：{e['release_date']}</div>"
    block += "</div>"

    if e.get("cast"):
        block += f"<p style='color:#333!important;font-size:15px;margin:8px 0;'><b>🎭 主演</b>：{'、'.join(e['cast'][:8])}</p>"
    if e.get("summary"):
        block += f"<p style='color:#444!important;font-size:15px;line-height:1.55;margin:10px 0;'><b>📝 简介</b>：<br/>{e['summary']}</p>"
    if e.get("source_url"):
        block += (
            f"<div style='margin-top:10px;'><a href='{e['source_url']}' "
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
            "<div style='text-align:left;margin:16px 0 10px 0;"
            "border-bottom:2px solid #eee;padding-bottom:8px;'>"
            f"<img src='{l_url}' width='140' "
            "style='max-height:40px!important;object-fit:contain;' referrerpolicy='no-referrer'/></div>"
        )
    return (
        "<h2 style='text-align:left;margin:16px 0 10px 0;color:#111!important;"
        f"border-bottom:2px solid #eee;padding-bottom:8px;'>{nav_name}</h2>"
    )


def _post_showdoc(push_url: str, title: str, inner_content: str):
    wrapped = (
        "<div style='background:#fff;padding:20px;border-radius:12px;'>"
        f"{inner_content}"
        "</div>"
    )
    try:
        resp = requests.post(push_url, json={"title": title, "content": wrapped}, timeout=30)
        resp.raise_for_status()
        print(f"[notify] ShowDoc 成功推送 {title}", file=sys.stderr)
    except Exception as e:
        print(f"[notify error] 推送失败: {e}", file=sys.stderr)


def _send_cn_entries(push_url: str, entries: list, group_title: str):
    if not entries:
        return

    now_bj = datetime.now(ZoneInfo("Asia/Shanghai"))
    date_str = now_bj.strftime("%Y年%m月%d日")
    title = f"{group_title}（{len(entries)}部）"

    platform_groups = {}
    for e in entries:
        platform_groups.setdefault(e.get("platform", "暂无数据"), []).append(e)

    p_keys = list(platform_groups.keys())
    p_keys.sort(key=lambda x: (x == "暂无数据", x))

    sections = []
    for p_name in p_keys:
        p_entries = platform_groups[p_name]
        p_entries.sort(key=lambda x: x.get("release_date", ""))
        header = _platform_header(p_name, p_entries)
        cards = INNER_SEP.join(_single_entry_html(e, show_platform=False) for e in p_entries)
        sections.append(header + cards)

    body = BIG_SEP.join(sections)
    content = (
        f"<div style='text-align:center;margin-bottom:20px;'>"
        f"<h2 style='color:#111!important;'>📅 {date_str}</h2></div>"
        + body
    )
    _post_showdoc(push_url, title, content)


def _send_kr_entries(push_url: str, entries: list, group_title: str):
    if not entries:
        return

    now_bj = datetime.now(ZoneInfo("Asia/Shanghai"))
    date_str = now_bj.strftime("%Y年%m月%d日")
    title = f"{group_title}（{len(entries)}部）"

    entries.sort(key=lambda x: x.get("release_date", ""))
    cards = INNER_SEP.join(_single_entry_html(e, show_platform=True) for e in entries)
    content = (
        f"<div style='text-align:center;margin-bottom:20px;'>"
        f"<h2 style='color:#111!important;'>📅 {date_str}</h2></div>"
        + cards
    )
    _post_showdoc(push_url, title, content)


def send_notification(entries: list):
    push_url = os.environ.get("SHOWDOC_PUSH_URL", "").strip()
    if not push_url or not entries:
        return

    kr_entries = [e for e in entries if e.get("kind") == "kr"]
    cn_entries = [e for e in entries if e.get("kind") != "kr"]

    cn_new = [e for e in cn_entries if e.get("is_new")]
    cn_waiting = [e for e in cn_entries if not e.get("is_new")]

    kr_new = [e for e in kr_entries if e.get("is_new")]
    kr_waiting = [e for e in kr_entries if not e.get("is_new")]

    _send_cn_entries(push_url, cn_new, "国产剧新定档")
    _send_cn_entries(push_url, cn_waiting, "国产剧待播")

    _send_kr_entries(push_url, kr_new, "韩剧新定档")
    _send_kr_entries(push_url, kr_waiting, "韩剧待播")


def _single_finish_entry(e: dict) -> str:
    kind_label = "韩剧" if e.get("kind") == "kr" else "国产剧"

    block = (
        "<div style='text-align:center;margin-bottom:10px;'>"
        f"<h2 style='color:#111!important;margin:0;'>🏁 《{e['name']}》全剧终（{kind_label}）</h2></div>"
    )

    p_url = poster_url(e)
    if p_url:
        block += (
            f"<img src='{p_url}' width='180' "
            "style='display:block;margin:0 auto 16px auto;border-radius:8px;' referrerpolicy='no-referrer'/>"
        )

    block += (
        "<div style='background:#f4f6f9;border-left:4px solid #e74c3c;"
        "padding:12px 16px;border-radius:4px;margin-bottom:16px;"
        "font-size:15px;color:#333!important;'>"
    )
    block += f"<div style='margin-bottom:8px;'>🏷️ <b>类型</b>：{kind_label}</div>"

    l_url = logo_url(e)
    if l_url:
        block += (
            "<div style='margin-bottom:8px;display:flex;align-items:center;white-space:nowrap;line-height:18px;'>"
            "<span>📺 <b>平台</b>：</span>"
            f"<img src='{l_url}' height='18' "
            "style='display:inline-block!important;height:18px!important;width:auto!important;"
            "max-width:110px!important;max-height:18px!important;object-fit:contain;"
            "vertical-align:middle;margin-left:4px;margin-bottom:2px;' referrerpolicy='no-referrer'/></div>"
        )
    elif e.get("platform"):
        block += f"<div style='margin-bottom:8px;'>📺 <b>平台</b>：{get_platform_name(e.get('platform'))}</div>"

    block += f"<div style='margin-bottom:8px;'>📚 <b>总集数</b>：全 {e.get('total_episodes', '未知')} 集</div>"
    block += f"<div>⏰ <b>完结时间</b>：{e.get('last_air_date', '未知')}</div>"
    block += "</div>"

    if e.get("source_url"):
        block += (
            f"<div style='margin-top:10px;'><a href='{e['source_url']}' "
            "style='color:#409EFF;text-decoration:none;font-weight:bold;'>👉 前往 TMDB 查看完整详情</a></div>"
        )

    return block


def send_finish_notification(entries: list):
    push_url = os.environ.get("SHOWDOC_PUSH_URL", "").strip()
    if not push_url or not entries:
        return

    now_bj = datetime.now(ZoneInfo("Asia/Shanghai"))
    date_str = now_bj.strftime("%Y年%m月%d日")
    title = f"剧集完结提醒（{len(entries)} 部）"

    blocks = [_single_finish_entry(e) for e in entries]
    content = (
        f"<div style='text-align:center;margin-bottom:20px;'>"
        f"<h2 style='color:#111!important;'>📅 {date_str}</h2></div>"
        + INNER_SEP.join(blocks)
    )
    _post_showdoc(push_url, title, content)


def _single_airing_entry(e: dict, accent_color: str) -> str:
    cast_txt = "、".join(e.get("cast", [])[:8]) or "暂无"
    source_url = e.get("source_url", "")

    block = (
        "<div style='text-align:center;margin-bottom:10px;'>"
        f"<h2 style='color:#111!important;margin:0;font-size:21px;'>🎬 《{e['name']}》</h2></div>"
    )

    p_url = poster_url(e)
    if p_url:
        block += (
            f"<img src='{p_url}' width='210' "
            "style='display:block;margin:0 auto 14px auto;border-radius:8px;' referrerpolicy='no-referrer'/>"
        )

    block += (
        f"<div style='background:#f4f6f9;border-left:4px solid {accent_color};"
        "padding:12px 16px;border-radius:4px;margin-bottom:14px;"
        "font-size:15px;color:#333!important;line-height:1.8;'>"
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
            "<h3 style='color:#111!important;margin:8px 0 12px 0;padding-bottom:6px;"
            f"border-bottom:2px solid #5c6bc0;'>🇨🇳 国产剧（{len(cn_entries)} 部）</h3>"
        )
        cards = INNER_SEP.join(_single_airing_entry(e, "#5c6bc0") for e in cn_entries)
        sections.append(header + cards)

    if kr_entries:
        header = (
            "<h3 style='color:#111!important;margin:8px 0 12px 0;padding-bottom:6px;"
            f"border-bottom:2px solid #e74c3c;'>🇰🇷 韩剧（{len(kr_entries)} 部）</h3>"
        )
        cards = INNER_SEP.join(_single_airing_entry(e, "#e74c3c") for e in kr_entries)
        sections.append(header + cards)

    content_body = AIRING_BIG_DIVIDER.join(sections)
    content = (
        "<div style='text-align:center;margin-bottom:18px;'>"
        f"<h2 style='color:#111!important;'>📅 {date_str} 今日开播</h2></div>"
        + content_body
    )
    title = f"今日开播（共 {len(entries)} 部）"
    _post_showdoc(push_url, title, content)
