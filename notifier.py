import os
import requests

SERVERCHAN_API = "https://sctapi.ftqq.com/{sendkey}.send"


def _build_desp(entries: list) -> str:
    blocks = []
    for e in entries:
        kind_label = "韩剧" if e.get("kind") == "kr" else "国产剧"
        
        # 1. 标题加大，名称加上《》，类型单独一行加粗
        lines = [f"## 《{e['name']}》", f"**{kind_label}**", ""]

        # 2. 海报：图片上下留空
        if e.get("poster_url"):
            lines.append(f"![{e['name']}]({e['poster_url']})")
            lines.append("")

        # 3. 基础信息区：分行展示
        info_lines = []
        if e.get("country"):
            info_lines.append(f"📍 **出品地区**：{e['country']}")
        if e.get("platform"):
            info_lines.append(f"📺 **播放平台**：{e['platform']}")
        info_lines.append(f"⏰ **首播日期**：{e['release_date']}")
        
        # 拼接并用双空格换行，最后加一个空行隔开
        lines.append("  \n".join(info_lines))
        lines.append("")

        # 4. 演员区
        if e.get("cast"):
            cast_str = ", ".join(e["cast"])
            lines.append(f"🎭 **演员阵容**：\n{cast_str}")
            lines.append("")

        # 5. 简介区
        if e.get("summary"):
            lines.append(f"📝 **剧情简介**：\n{e['summary']}")
            lines.append("")

        # 6. 链接区
        if e.get("source_url"):
            lines.append(f"🔗 [查看详情]({e['source_url']})")

        blocks.append("\n".join(lines))

    # 多部剧之间用分割线隔开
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
