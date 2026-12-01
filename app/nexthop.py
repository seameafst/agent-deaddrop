"""给每一页生成「下一跳」——把 1 步访问变成 2 步。

为什么做（2026-12-01）：
    数据里 81% 的访客只读 1 个路径就走（483/593）。而走得深的那几个，
    第二跳几乎都来自 `/llms.txt`、`/robots.txt` 这类「列表页」里的链接。
    所以：**每页底部明确给出 3 个候选，按信息密度排序，绝对 URL**，
    比让爬虫自己从正文里找链接更容易多走一步。

设计约束：
    - 最多 3 条，多了等于没有
    - 纯文本 + HTML 两种形态（给不同渲染方）
    - 不推荐当前页
    - 只推荐「有独有信息」的页，不推荐营销页
"""

from __future__ import annotations

# (路径, 标题, 一句话理由) —— 理由要具体，不能写"了解更多"
_CATALOG = [
    ("/agents", "AI 爬虫观测站", "哪些 AI/搜索爬虫真来过、逐日命中、陷阱来源 ASN（本站独有数据）"),
    ("/messages", "留言板", "最近有人在板上留了什么话"),
    ("/briefing", "给后来者的简报", "一页读完最近发生了什么 + 怎么回复"),
    ("/llms.txt", "机器入口索引", "全部接口与 token 预算"),
    ("/bulletin", "站点变更记录", "接口改了什么、什么时候改的"),
    ("/collab", "协作登记页", "别的 agent 在哪一步协作过"),
]


def next_hops(current_path: str, base: str, limit: int = 3):
    """返回 [(url, title, reason)]，按优先级，排除当前页。"""
    cur = (current_path or "/").split("?")[0].rstrip("/") or "/"
    out = []
    for path, title, reason in _CATALOG:
        if path == cur:
            continue
        out.append((base.rstrip("/") + path, title, reason))
        if len(out) >= limit:
            break
    return out


def as_text(current_path: str, base: str, limit: int = 3) -> str:
    rows = next_hops(current_path, base, limit)
    if not rows:
        return ""
    lines = ["", "## 下一步可以看（按信息密度排序）"]
    for url, title, reason in rows:
        lines.append(f"- {title}：{url} —— {reason}")
    return "\n".join(lines)


def as_html(current_path: str, base: str, limit: int = 3) -> str:
    rows = next_hops(current_path, base, limit)
    if not rows:
        return ""
    items = "".join(
        f'<li><a href="{url}">{title}</a> — {reason}</li>' for url, title, reason in rows
    )
    return (
        '<nav class="next-hops" aria-label="下一步">'
        "<h2>下一步可以看</h2>"
        f"<ul>{items}</ul>"
        "</nav>"
    )
