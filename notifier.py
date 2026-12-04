import os

import requests

SERVERCHAN_API = "https://sctapi.ftqq.com/{sendkey}.send"


def _build_desp(entries: list) -> str:
    blocks = []
    for e in entries:
        kind_label = "韩剧" if e.get("kind") == "kr" else "国产剧"
        lines = [f"## {e['name']}（{kind_label}）", ""]

        if e.get("poster_url"):
            lines.append(f"![{e['name']}]({e['poster_url']})")
            lines.append("")

        lines.append(f"- **出品国家/地区**：{e.get('country', '未知')}")
        lines.append(f"- **播放平台**：{e.get('providers', '暂无数据')}")
        lines.append(f"- **定档日期**：{e['release_date']}")
        
        # 新增追剧日历
        if e.get("schedule") and e["schedule"] != "暂无日历":
            lines.append(f"- **追剧日历**：{e['schedule']}")
            
        if e.get("cast"):
            lines.append(f"- **演员**：{', '.join(e['cast'])}")
        if e.get("summary"):
            lines.append(f"- **简介**：{e['summary']}")
        if e.get("source_url"):
            lines.append(f"- **来源**：[查看详情]({e['source_url']})")

        blocks.append("\n".join(lines))

    return "\n\n---\n\n".join(blocks)


def send_notification(entries: list):
    sendkey = os.environ.get("SERVERCHAN_SENDKEY", "").strip()
    if not sendkey:
        raise RuntimeError("SERVERCHAN_SENDKEY is not set")
    if not entries:
        return

    if len(entries) == 1:
        title = f"🎬 新剧定档：{entries[0]['name']}"
    else:
        title = f"🎬 新剧定档提醒（{len(entries)} 部）"

    resp = requests.post(
        SERVERCHAN_API.format(sendkey=sendkey),
        data={"title": title, "desp": _build_desp(entries)},
        timeout=20,
    )
    resp.raise_for_status()
