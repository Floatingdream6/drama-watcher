import os
import io
import base64
import requests
import sys
from datetime import datetime
from zoneinfo import ZoneInfo
from PIL import Image

POSTER_DIR = "posters"
LOGO_DIR = "logos"

USE_WEBP = True
MAX_HTML_CHARS = 75000

_B64_CACHE = {}

INNER_SEP = "<div style='text-align:center;color:#ccc;margin:18px 0;'>──────── ✦ ────────</div>"
BIG_SEP = (
    "<hr style='border:0;height:1px;margin:24px 0;"
    "background-image:linear-gradient(to right,rgba(0,0,0,0),rgba(0,0,0,0.15),rgba(0,0,0,0));'>"
)
AIRING_BIG_DIVIDER = (
    "<div style='margin:24px 0;height:5px;border-radius:3px;"
    "background:linear-gradient(90deg,#5c6bc0,#e74c3c,#5c6bc0);'></div>"
)

def get_platform_name(platform_name: str) -> str:
    if not platform_name or platform_name == "暂无数据":
        return "平台待定"
    return platform_name

def _save_image(img, quality, keep_alpha=False):
    if USE_WEBP:
        try:
            buf = io.BytesIO()
            img.save(buf, format="WEBP", quality=quality, method=6)
            return buf.getvalue(), "image/webp"
        except Exception:
            pass
    buf = io.BytesIO()
    if keep_alpha:
        img.save(buf, format="PNG", optimize=True)
        return buf.getvalue(), "image/png"
    if img.mode in ("RGBA", "P"):
        img = img.convert("RGB")
    img.save(buf, format="JPEG", quality=quality, optimize=True)
    return buf.getvalue(), "image/jpeg"

def _image_to_base64(path, is_logo=False) -> str:
    if not path:
        return ""
    key = f"{'logo' if is_logo else 'poster'}:{path}"
    if key in _B64_CACHE:
        return _B64_CACHE[key]

    folder = LOGO_DIR if is_logo else POSTER_DIR
    local_file = os.path.join(folder, path.lstrip("/"))
    if not os.path.exists(local_file):
        return ""

    try:
        img = Image.open(local_file)
        resample = getattr(Image, "Resampling", Image).LANCZOS

        if is_logo:
            if img.mode not in ("RGBA", "RGB"):
                img = img.convert("RGBA")
            max_w, max_h = 120, 44
            ratio = min(max_w / img.width, max_h / img.height, 1.0)
            if ratio < 1.0:
                img = img.resize(
                    (max(1, int(img.width * ratio)), max(1, int(img.height * ratio))),
                    resample
                )
            raw, mime = _save_image(img, 78, keep_alpha=True)
        else:
            # 260px 宽 + 显示 140px：Retina 下反而更锐利，体积也更小
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
            max_w = 260
            if img.width > max_w:
                ratio = max_w / img.width
                img = img.resize(
                    (max_w, max(1, int(img.height * ratio))),
                    resample
                )
            raw, mime = _save_image(img, 68)
            if len(raw) > 10 * 1024:
                raw, mime = _save_image(img, 58)

        b64 = base64.b64encode(raw).decode("utf-8")
        uri = f"data:{mime};base64,{b64}"
        _B64_CACHE[key] = uri
        return uri
    except Exception as e:
        print(f"[img b64 error] {local_file}: {e}", file=sys.stderr)
        return ""

def _short_summary(text: str, limit: int = 80) -> str:
    if not text:
        return ""
    text = text.replace("\n", " ").strip()
    if len(text) <= limit:
        return text
    return text[:limit] + "…"

def _single_entry_html(e: dict, show_platform: bool = True) -> str:
    new_tag = " 🔥 <span style='color:#e74c3c;font-size:14px;'>[今日新定档]</span>" if e.get("is_new") else ""

    block = (
        "<div style='text-align:center;margin-bottom:8px;'>"
        f"<h2 style='color:#111 !important;margin:0;font-size:20px;'>🎬 《{e['name']}》{new_tag}</h2>"
        "</div>"
    )

    poster_b64 = _image_to_base64(e.get("poster_path", ""), is_logo=False)
    if poster_b64:
        block += (
            f"<img src='{poster_b64}' width='140' "
            "style='display:block;margin:0 auto 12px auto;border-radius:6px;"
            "box-shadow:0 3px 10px rgba(0,0,0,0.08);' />"
        )

    block += (
        "<div style='background-color:#f4f6f9;border-left:4px solid #5c6bc0;"
        "padding:10px 14px;border-radius:4px;margin-bottom:12px;"
        "font-size:14px;color:#333 !important;line-height:1.7;'>"
    )

    if e.get("country"):
        block += f"<div>📍 <b>地区</b>：{e['country']}</div>"

    if show_platform:
        logo_b64 = _image_to_base64(e.get("platform_logo_path", ""), is_logo=True)
        if logo_b64:
            block += (
                "<div style='display:flex;align-items:center;white-space:nowrap;'>"
                "<span>📺 <b>平台</b>：</span>"
                f"<img src='{logo_b64}' style='max-height:16px !important;width:auto;max-width:90px;"
                "vertical-align:middle;margin-left:4px;' /></div>"
            )
        else:
            block += f"<div>📺 <b>平台</b>：{get_platform_name(e.get('platform'))}</div>"

    if e.get("total_episodes"):
        block += f"<div>📚 <b>集数</b>：全 {e['total_episodes']} 集</div>"

    block += f"<div>⏰ <b>首播</b>：{e['release_date']}</div>"
    block += "</div>"

    if e.get("cast"):
        cast = "、".join(e["cast"][:5])
        block += f"<p style='color:#333 !important;font-size:14px;margin:6px 0;'><b>🎭 主演</b>：{cast}</p>"

    summary = _short_summary(e.get("summary", ""), 80)
    if summary:
        block += f"<p style='color:#444 !important;font-size:14px;line-height:1.5;margin:8px 0;'><b>📝 简介</b>：{summary}</p>"

    if e.get("source_url"):
        block += (
            f"<div style='margin-top:8px;'><a href='{e['source_url']}' "
            "style='color:#409EFF;text-decoration:none;font-weight:bold;'>👉 查看详情</a></div>"
        )

    return block

def _build_platform_header(p_name: str, p_entries: list, is_continuation: bool = False) -> str:
    nav_name = get_platform_name(p_name)
    logo_path = ""
    if p_name != "暂无数据":
        for pe in p_entries:
            if pe.get("platform_logo_path"):
                logo_path = pe["platform_logo_path"]
                break

    logo_b64 = _image_to_base64(logo_path, is_logo=True) if logo_path else ""

    if logo_b64:
        header = (
            "<div style='text-align:left;margin:14px 0 8px 0;"
            "border-bottom:2px solid #eee;padding-bottom:8px;'>"
            f"<img src='{logo_b64}' width='100' "
            "style='max-height:32px !important;object-fit:contain;' /></div>"
        )
    else:
        header = (
            "<h3 style='text-align:left;margin:14px 0 8px 0;color:#111 !important;"
            f"border-bottom:2px solid #eee;padding-bottom:8px;'>{nav_name}</h3>"
        )

    if is_continuation:
        header += "<div style='font-size:12px;color:#888;margin:0 0 8px 0;'>（续）</div>"

    return header

def _post_showdoc(push_url: str, title: str, inner_content: str):
    wrapped = (
        "<div style='background-color:#ffffff;padding:18px;border-radius:10px;"
        "box-shadow:0 2px 8px rgba(0,0,0,0.05);'>\n\n"
        f"{inner_content}\n\n</div>"
    )
    print(f"[notify] {title} 长度：{len(wrapped)}", file=sys.stderr)

    try:
        resp = requests.post(push_url, json={"title": title, "content": wrapped}, timeout=30)
        resp.raise_for_status()
        print(f"[notify] ShowDoc 成功推送 {title}", file=sys.stderr)
    except Exception as e:
        print(f"[notify error] 推送失败: {e}", file=sys.stderr)

def _send_cn_group(entries: list, group_name: str):
    push_url = os.environ.get("SHOWDOC_PUSH_URL", "").strip()
    if not push_url or not entries:
        return

    total_count = len(entries)
    new_count = sum(1 for e in entries if e.get("is_new"))
    now_bj = datetime.now(ZoneInfo("Asia/Shanghai"))
    date_str = now_bj.strftime("%Y年%m月%d日")
    date_header = f"<div style='text-align:center;margin-bottom:16px;'><h2 style='color:#111 !important;margin:0;'>📅 {date_str}</h2></div>"

    platform_groups = {}
    for e in entries:
        platform_groups.setdefault(e.get("platform", "暂无数据"), []).append(e)

    p_keys = list(platform_groups.keys())
    p_keys.sort(key=lambda x: (x == "暂无数据", x))

    pages = []
    page_parts = []
    page_len = 0
    page_platforms = set()
    platform_appeared = set()
    header_base_len = len(date_str) + 600

    for p_name in p_keys:
        p_entries = platform_groups[p_name]
        p_entries.sort(key=lambda x: (not x.get("is_new", False), x.get("release_date", "")))

        for e in p_entries:
            entry_html = _single_entry_html(e, show_platform=False)
            need_header = p_name not in page_platforms
            is_cont = p_name in platform_appeared
            header_html = _build_platform_header(p_name, p_entries, is_continuation=is_cont) if need_header else ""

            sep = ""
            if page_parts:
                sep = BIG_SEP if need_header else INNER_SEP

            add_len = len(sep) + len(header_html) + len(entry_html)

            if page_parts and page_len + add_len + header_base_len > MAX_HTML_CHARS:
                pages.append(page_parts)
                page_parts = []
                page_len = 0
                page_platforms = set()

                need_header = True
                is_cont = p_name in platform_appeared
                header_html = _build_platform_header(p_name, p_entries, is_continuation=is_cont)
                sep = ""
                add_len = len(header_html) + len(entry_html)

            if page_parts:
                page_parts.append(BIG_SEP if need_header else INNER_SEP)

            if need_header:
                page_parts.append(header_html)
                page_platforms.add(p_name)
                platform_appeared.add(p_name)

            page_parts.append(entry_html)
            page_len += add_len

    if page_parts:
        pages.append(page_parts)

    total_batches = len(pages)
    for idx, parts in enumerate(pages, 1):
        suffix = f" {idx}/{total_batches}" if total_batches > 1 else ""
        if new_count > 0 and idx == 1:
            title = f"🎬 {group_name}（待播{total_count}部，新定档{new_count}部）{suffix}"
        else:
            title = f"🎬 {group_name}（待播{total_count}部）{suffix}"

        inner = date_header + "".join(parts)
        _post_showdoc(push_url, title, inner)

def _send_kr_group(entries: list, group_name: str):
    push_url = os.environ.get("SHOWDOC_PUSH_URL", "").strip()
    if not push_url or not entries:
        return

    total_count = len(entries)
    new_count = sum(1 for e in entries if e.get("is_new"))
    now_bj = datetime.now(ZoneInfo("Asia/Shanghai"))
    date_str = now_bj.strftime("%Y年%m月%d日")
    date_header = f"<div style='text-align:center;margin-bottom:16px;'><h2 style='color:#111 !important;margin:0;'>📅 {date_str}</h2></div>"

    entries.sort(key=lambda x: (not x.get("is_new", False), x.get("release_date", "")))

    pages = []
    cur = []
    cur_len = 0
    header_base_len = len(date_str) + 600

    for e in entries:
        entry_html = _single_entry_html(e, show_platform=True)
        add_len = len(entry_html) + (len(INNER_SEP) if cur else 0)

        if cur and cur_len + add_len + header_base_len > MAX_HTML_CHARS:
            pages.append(cur)
            cur = []
            cur_len = 0
            add_len = len(entry_html)

        cur.append(entry_html)
        cur_len += add_len

    if cur:
        pages.append(cur)

    total_batches = len(pages)
    for idx, page_entries in enumerate(pages, 1):
        suffix = f" {idx}/{total_batches}" if total_batches > 1 else ""
        if new_count > 0 and idx == 1:
            title = f"🎬 {group_name}（待播{total_count}部，新定档{new_count}部）{suffix}"
        else:
            title = f"🎬 {group_name}（待播{total_count}部）{suffix}"

        inner = date_header + INNER_SEP.join(page_entries)
        _post_showdoc(push_url, title, inner)

def _single_airing_entry(e: dict, accent_color: str) -> str:
    cast_txt = "、".join(e.get("cast", [])[:5]) or "暂无"
    source_url = e.get("source_url", "")

    block = (
        "<div style='text-align:center;margin-bottom:8px;'>"
        f"<h2 style='color:#111 !important;margin:0;font-size:20px;'>🎬 《{e['name']}》</h2></div>"
    )

    poster_b64 = _image_to_base64(e.get("poster_path", ""), is_logo=False)
    if poster_b64:
        block += (
            f"<img src='{poster_b64}' width='140' "
            "style='display:block;margin:0 auto 12px auto;border-radius:6px;' />"
        )

    block += (
        f"<div style='background-color:#f4f6f9;border-left:4px solid {accent_color};"
        "padding:10px 14px;border-radius:4px;margin-bottom:12px;"
        "font-size:14px;color:#333 !important;line-height:1.8;'>"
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
    date_header = f"<div style='text-align:center;margin-bottom:16px;'><h2 style='color:#111 !important;margin:0;'>📅 {date_str} 今日首播</h2></div>"

    ordered = [e for e in entries if e.get("kind") != "kr"] + [e for e in entries if e.get("kind") == "kr"]

    pages = []
    cur = []
    cur_len = 0
    page_overhead = len(date_str) + 1200

    for e in ordered:
        accent = "#5c6bc0" if e.get("kind") != "kr" else "#e74c3c"
        entry_html = _single_airing_entry(e, accent)
        add_len = len(entry_html) + (len(INNER_SEP) if cur else 0)

        if cur and cur_len + add_len + page_overhead > MAX_HTML_CHARS:
            pages.append(cur)
            cur = []
            cur_len = 0
            add_len = len(entry_html)

        cur.append(e)
        cur_len += add_len

    if cur:
        pages.append(cur)

    total_batches = len(pages)
    for idx, page_entries in enumerate(pages, 1):
        cn_entries = [e for e in page_entries if e.get("kind") != "kr"]
        kr_entries = [e for e in page_entries if e.get("kind") == "kr"]

        sections = []
        if cn_entries:
            header = (
                f"<h3 style='color:#111 !important;margin:8px 0 12px 0;padding-bottom:6px;"
                f"border-bottom:2px solid #5c6bc0;'>🇨🇳 国产剧（{len(cn_entries)} 部）</h3>"
            )
            sections.append(header + INNER_SEP.join(_single_airing_entry(e, "#5c6bc0") for e in cn_entries))

        if kr_entries:
            header = (
                f"<h3 style='color:#111 !important;margin:8px 0 12px 0;padding-bottom:6px;"
                f"border-bottom:2px solid #e74c3c;'>🇰🇷 韩剧（{len(kr_entries)} 部）</h3>"
            )
            sections.append(header + INNER_SEP.join(_single_airing_entry(e, "#e74c3c") for e in kr_entries))

        content_body = AIRING_BIG_DIVIDER.join(sections)
        inner = date_header + content_body

        suffix = f" {idx}/{total_batches}" if total_batches > 1 else ""
        title = f"📺 今日首播（共 {len(entries)} 部）{suffix}"
        _post_showdoc(push_url, title, inner)

def _single_finish_entry(e: dict) -> str:
    kind_label = "韩剧" if e.get("kind") == "kr" else "国产剧"

    block = (
        "<div style='text-align:center;margin-bottom:8px;'>"
        f"<h2 style='color:#111 !important;margin:0;font-size:20px;'>🏁 《{e['name']}》全剧终（{kind_label}）</h2></div>"
    )

    poster_b64 = _image_to_base64(e.get("poster_path", ""), is_logo=False)
    if poster_b64:
        block += (
            f"<img src='{poster_b64}' width='130' "
            "style='display:block;margin:0 auto 12px auto;border-radius:6px;' />"
        )

    block += (
        "<div style='background-color:#f4f6f9;border-left:4px solid #e74c3c;"
        "padding:10px 14px;border-radius:4px;margin-bottom:12px;"
        "font-size:14px;color:#333 !important;line-height:1.7;'>"
    )
    block += f"<div>🏷️ <b>类型</b>：{kind_label}</div>"

    logo_b64 = _image_to_base64(e.get("platform_logo_path", ""), is_logo=True)
    if logo_b64:
        block += (
            "<div style='display:flex;align-items:center;white-space:nowrap;'>"
            "<span>📺 <b>平台</b>：</span>"
            f"<img src='{logo_b64}' style='max-height:16px !important;width:auto;max-width:90px;"
            "vertical-align:middle;margin-left:4px;' /></div>"
        )
    elif e.get("platform"):
        block += f"<div>📺 <b>平台</b>：{get_platform_name(e.get('platform'))}</div>"

    block += f"<div>📚 <b>总集数</b>：全 {e.get('total_episodes', '未知')} 集</div>"
    block += f"<div>⏰ <b>完结时间</b>：{e.get('last_air_date', '未知')}</div>"
    block += "</div>"

    if e.get("source_url"):
        block += (
            f"<div style='margin-top:8px;'><a href='{e['source_url']}' "
            "style='color:#409EFF;text-decoration:none;font-weight:bold;'>👉 前往 TMDB 查看完整详情</a></div>"
        )

    return block

def send_finish_notification(entries: list):
    push_url = os.environ.get("SHOWDOC_PUSH_URL", "").strip()
    if not push_url or not entries:
        return

    now_bj = datetime.now(ZoneInfo("Asia/Shanghai"))
    date_str = now_bj.strftime("%Y年%m月%d日")
    date_header = f"<div style='text-align:center;margin-bottom:16px;'><h2 style='color:#111 !important;margin:0;'>📅 {date_str}</h2></div>"

    blocks = [_single_finish_entry(e) for e in entries]

    pages = []
    cur = []
    cur_len = 0
    header_base_len = len(date_str) + 600

    for b in blocks:
        add_len = len(b) + (len(INNER_SEP) if cur else 0)
        if cur and cur_len + add_len + header_base_len > MAX_HTML_CHARS:
            pages.append(cur)
            cur = []
            cur_len = 0
            add_len = len(b)

        cur.append(b)
        cur_len += add_len

    if cur:
        pages.append(cur)

    total_batches = len(pages)
    for idx, page_blocks in enumerate(pages, 1):
        suffix = f" {idx}/{total_batches}" if total_batches > 1 else ""
        title = f"🏁 剧集完结提醒（{len(entries)} 部）{suffix}"
        inner = date_header + INNER_SEP.join(page_blocks)
        _post_showdoc(push_url, title, inner)

def send_notification(entries: list):
    kr_entries = [e for e in entries if e.get("kind") == "kr"]
    cn_entries = [e for e in entries if e.get("kind") != "kr"]

    if cn_entries:
        _send_cn_group(cn_entries, "国产剧定档")
    if kr_entries:
        _send_kr_group(kr_entries, "韩剧定档")
