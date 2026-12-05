import os
import requests
import sys

SERVERCHAN_API = "https://sctapi.ftqq.com/{sendkey}.send"

def _build_desp(entries: list) -> str:
    blocks = []
    for e in entries:
        kind_label = "韩剧" if e.get("kind") == "kr" else "国产剧"
        lines = [f"## 《{e['name']}》", f"**{kind_label}**", ""]

        if e.get("poster_url"):
            lines.append(f"![{e['name']}]({e['poster_url']})")
            lines.append("")

        info_lines = []
        if e.get("country"):
            info_lines.append(f"📍 **出品地区**：{e['country']}")
        if e.get("platform"):
            info_lines.append(f"📺 **播放平台**：{e['platform']}")
        info_lines.append(f"⏰ **首播日期**：{e['release_date']}")
        lines.append("  \n".join(info_lines))
        lines.append("")

        if e.get("cast"):
            lines.append(f"🎭 **演员阵容**：\n{', '.join(e['cast'])}")
            lines.append("")
        if e.get("summary"):
            lines.append(f"📝 **剧情简介**：\n{e['summary']}")
            lines.append("")
        if e.get("source_url"):
            lines.append(f"🔗 [查看详情]({e['source_url']})")

        blocks.append("\n".join(lines))

    return "\n\n---\n\n".join(blocks)


def send_notification(entries: list):
    sendkey = os.environ.get("SERVERCHAN_SENDKEY", "").strip()
    if not sendkey:
        raise RuntimeError("SERVERCHAN_SENDKEY is not set")
    if not entries:
        return

    # 如果剧集太多，为了防止被 Server酱 截断，截取前 10 部
    display_entries = entries[:10]
    
    if len(display_entries) == 1:
        title = f"🎬 待播新剧：{display_entries[0]['name']}"
    else:
        extra_msg = "等" if len(entries) > 10 else ""
        title = f"🎬 待播新剧清单（{len(display_entries)} 部{extra_msg}）"

    desp = _build_desp(display_entries)
    url = SERVERCHAN_API.format(sendkey=sendkey)

    # 🌟 关键：使用 json=payload 提交，避免 400 和编码错误
    payload = {"title": title, "desp": desp}
    
    try:
        resp = requests.post(url, json=payload, timeout=20)
        resp.raise_for_status()
        print(f"[notify] Server酱 成功推送 {len(display_entries)} 部剧", file=sys.stderr)
    except requests.exceptions.HTTPError as e:
        print(f"[notify error] 推送失败 HTTP {resp.status_code}: {resp.text}", file=sys.stderr)
        raise e
