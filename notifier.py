import os
import requests
import sys

def _build_html_block(entries: list) -> str:
    blocks = []
    for e in entries:
        # 使用 table 强制实现左右布局（图片在左，文字在右）
        # 手机上如果太窄，表格会自动挤压文字区域，不会崩坏
        poster_td = ""
        if e.get("poster_url"):
            poster_td = f"""
            <td style="width: 120px; vertical-align: top; padding-right: 12px;">
                <img src="{e['poster_url']}" style="width: 100%; border-radius: 6px; object-fit: cover;" />
            </td>
            """
            
        text_td = f"""
            <td style="vertical-align: top; font-size: 14px; line-height: 1.6;">
                <h3 style="margin: 0 0 8px 0; font-size: 18px;">《{e['name']}》</h3>
                <p style="margin: 0 0 4px 0;">📍 <b>出品地区</b>：{e.get('country', '未知')}</p>
                <p style="margin: 0 0 4px 0;">📺 <b>播放平台</b>：{e.get('platform', '未知')}</p>
                <p style="margin: 0 0 8px 0; color: #E6A23C;">⏰ <b>首播日期</b>：{e['release_date']}</p>
                <p style="margin: 0 0 8px 0;">🎭 <b>演员阵容</b>：<br/>{', '.join(e.get('cast', []))}</p>
                <p style="margin: 0 0 8px 0;">📝 <b>剧情简介</b>：<br/>{e.get('summary', '')}</p>
                <p style="margin: 0;"><a href="{e.get('source_url', '')}" style="color: #409EFF; text-decoration: none;">🔗 查看详情</a></p>
            </td>
        """
        
        blocks.append(f"""
        <table style="width: 100%; border-collapse: collapse; margin-bottom: 20px; border-bottom: 1px dashed #eee; padding-bottom: 20px;">
            <tr>
                {poster_td}
                {text_td}
            </tr>
        </table>
        """)
        
    return "\n".join(blocks)


def _send_batch(entries: list, group_name: str):
    push_url = os.environ.get("SHOWDOC_PUSH_URL", "").strip()
    if not push_url:
        raise RuntimeError("SHOWDOC_PUSH_URL is not set")
    if not entries:
        return

    title = f"🎬 {group_name}定档清单（{len(entries)} 部）"
    content = _build_html_block(entries)
    
    payload = {
        "title": title,
        "content": content
    }
    
    try:
        resp = requests.post(push_url, json=payload, timeout=20)
        resp.raise_for_status()
        result = resp.json()
        if result.get("error_code") == 0:
            print(f"[notify] ShowDoc 成功推送 {group_name}（{len(entries)} 部）", file=sys.stderr)
        else:
            print(f"[notify error] ShowDoc 推送失败: {result}", file=sys.stderr)
    except Exception as e:
        print(f"[notify error] 请求异常: {e}", file=sys.stderr)


def send_notification(entries: list):
    # 🌟 将韩剧和国产剧分开
    kr_entries = [e for e in entries if e.get("kind") == "kr"]
    cn_entries = [e for e in entries if e.get("kind") == "cn"]
    
    if kr_entries:
        _send_batch(kr_entries, "韩剧")
    if cn_entries:
        _send_batch(cn_entries, "国产剧")
