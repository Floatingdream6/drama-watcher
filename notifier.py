import os
import requests
import sys

def _build_html_block(entries: list) -> str:
    blocks = []
    for e in entries:
        kind_label = "韩剧" if e.get("kind") == "kr" else "国产剧"
        new_tag = " 🆕" if e.get("is_new") else ""
        
        # 使用 table 实现左右布局，兼容性最好
        poster_td = ""
        if e.get("poster_url"):
            poster_td = f'<td style="width:120px; vertical-align:top; padding-right:12px;"><img src="{e["poster_url"]}" style="width:100%; border-radius:6px; object-fit:cover;" /></td>'
        
        text_td = f'''
        <td style="vertical-align:top; font-size:14px; line-height:1.6;">
            <h3 style="margin:0 0 8px 0; font-size:18px;">《{e['name']}》{new_tag}</h3>
            <p style="margin:0 0 4px 0;">📍 <b>出品地区</b>：{e.get('country','未知')}</p>
            <p style="margin:0 0 4px 0;">📺 <b>播放平台</b>：{e.get('platform','未知')}</p>
            <p style="margin:0 0 8px 0; color:#E6A23C;">⏰ <b>首播日期</b>：{e['release_date']}</p>
            <p style="margin:0 0 8px 0;">🎭 <b>演员阵容</b>：<br/>{', '.join(e.get('cast',[]))}</p>
            <p style="margin:0 0 8px 0;">📝 <b>剧情简介</b>：<br/>{e.get('summary','')}</p>
            <p style="margin:0;"><a href="{e.get('source_url','')}" style="color:#409EFF;">🔗 查看详情</a></p>
        </td>
        '''
        blocks.append(f'<table style="width:100%; border-collapse:collapse; margin-bottom:20px; border-bottom:1px dashed #eee; padding-bottom:20px;"><tr>{poster_td}{text_td}</tr></table>')
    return "\n".join(blocks)

def _send_batch(entries: list, group_name: str, new_count: int):
    app_token = os.environ.get("WXPUSHER_APP_TOKEN", "").strip()
    uid = os.environ.get("WXPUSHER_UID", "").strip()
    if not app_token or not uid:
        raise RuntimeError("WXPUSHER_APP_TOKEN 或 WXPUSHER_UID 未设置")
    if not entries:
        return

    total_count = len(entries)
    title = f"🎬 {group_name}（共{total_count}部，今日新增{new_count}部）" if new_count > 0 else f"🎬 {group_name}待播清单（共{total_count}部）"
    content = _build_html_block(entries)
    
    payload = {
        "appToken": app_token,
        "content": content,
        "summary": title,
        "contentType": 2,        # 2 = HTML
        "uids": [uid]
    }
    
    try:
        resp = requests.post("https://wxpusher.zjiecode.com/api/send/message", json=payload, timeout=20)
        resp.raise_for_status()
        result = resp.json()
        if result.get("code") == 1000:
            print(f"[notify] WxPusher 成功推送 {group_name}（{total_count} 部）", file=sys.stderr)
        else:
            print(f"[notify error] WxPusher 推送失败: {result}", file=sys.stderr)
    except Exception as e:
        print(f"[notify error] WxPusher 请求异常: {e}", file=sys.stderr)

def send_notification(entries: list):
    kr_entries = [e for e in entries if e.get("kind") == "kr"]
    cn_entries = [e for e in entries if e.get("kind") == "cn"]
    kr_new = sum(1 for e in kr_entries if e.get("is_new"))
    cn_new = sum(1 for e in cn_entries if e.get("is_new"))
    if kr_entries:
        _send_batch(kr_entries, "韩剧定档", kr_new)
    if cn_entries:
        _send_batch(cn_entries, "国产剧定档", cn_new)
