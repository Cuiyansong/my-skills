"""把 extract.py 产出的结构化内容渲染为 HTML 幻灯片片段。

设计要点
--------
- 绝不使用 PPT 的原始几何坐标；一切交给 CSS 布局系统（grid / flex），
  因此天然适配手机、平板与桌面。
- 组件类名与样例（examples/测试智能体平台售前介绍-移动版.html）保持一致，
  生成结果与样例共享同一套视觉语言。
- 可交互元素使用语义化标签（button / figure / table），点击行为由
  assets/runtime.js 统一委托处理。
"""
from __future__ import annotations

import html
import re

# 每页最多直接展示的条目数，超出部分折叠（点击「展开更多」）
FOLD_AFTER = 6

GRID_BY_COUNT = {1: "g1", 2: "g2", 3: "g3", 4: "g2", 5: "g3", 6: "g3"}


def esc(s: str) -> str:
    """转义并保留可读性（引号也用实体，避免属性注入）。"""
    return html.escape(s or "", quote=True)


# ---------------------------------------------------------------------------
# 段落级渲染
# ---------------------------------------------------------------------------

def render_lead(text: str) -> str:
    return f'<p class="lead">{esc(text)}</p>' if text else ""


def render_items(items: list[dict]) -> str:
    """条目卡片。超过 FOLD_AFTER 条时折叠多余的。"""
    if not items:
        return ""
    n = len(items)
    cols = GRID_BY_COUNT.get(n if n <= 6 else 6, "g3")
    cls = "grid " + cols if n <= 4 else "foldable"
    if n <= 4:
        cls = "grid " + cols
    else:
        cls = "foldable grid " + cols

    cards = []
    for i, it in enumerate(items, 1):
        extra = " extra" if i > FOLD_AFTER else ""
        title = it.get("title") or ""
        text = it.get("text") or ""
        if title and text:
            body = f"<b>{esc(title)}</b><p>{esc(text)}</p>"
        elif title:
            body = f"<b>{esc(title)}</b>"
        else:
            body = f"<p>{esc(text)}</p>"
        cards.append(f'<div class="item{extra}" tabindex="0">{body}</div>')

    out = f'<div class="{cls}">{"".join(cards)}</div>'
    if n > FOLD_AFTER:
        out += (f'<button class="fold-more" data-label="展开全部 {n} 条 ▼">'
                f'展开全部 {n} 条 ▼</button>')
    return out


def render_steps(items: list[dict]) -> str:
    rows = []
    for i, it in enumerate(items, 1):
        title = it.get("title") or f"步骤 {i}"
        text = it.get("text") or ""
        body = f"<b>{esc(title)}</b>"
        if text:
            body += f"<p>{esc(text)}</p>"
        rows.append(f'<div class="step">{body}</div>')
    return f'<div class="steps">{"".join(rows)}</div>'


def render_table(rows: list[list[str]]) -> str:
    """首行作表头；无表头特征时（数据行不足）也照常渲染。"""
    if not rows:
        return ""
    head, body = rows[0], rows[1:]
    th = "".join(f"<th>{esc(c)}</th>" for c in head)
    trs = []
    for row in body:
        tds = "".join(f"<td>{esc(c)}</td>" for c in row)
        trs.append(f"<tr>{tds}</tr>")
    return (f'<div class="table-wrap"><table><thead><tr>{th}</tr></thead>'
            f'<tbody>{"".join(trs)}</tbody></table></div>')


def render_tags(tags: list[str]) -> str:
    if not tags:
        return ""
    return "<div class=\"tags\">" + "".join(
        f"<span>{esc(t)}</span>" for t in tags) + "</div>"


def render_paragraph(text: str) -> str:
    return f'<section class="note"><p>{esc(text)}</p></section>'


def render_image(src: str) -> str:
    return (f'<figure><img src="{src}" alt="幻灯片配图" loading="lazy">'
            f"</figure>")


def render_toc(entries: list[dict], targets: dict[str, int]) -> str:
    """可点击目录：点击条目跳转到对应页。"""
    if not entries:
        return ""
    rows = []
    for e in entries:
        num = e.get("num") or ""
        title = e.get("title") or ""
        goto = targets.get(title)
        attr = f' data-goto="{goto}"' if goto is not None else ""
        rows.append(
            f'<button class="toc-entry"{attr}>'
            f'<b>{esc(num)}</b><span>{esc(title)}</span></button>')
    return f'<div class="toc-list">{"".join(rows)}</div>'


# ---------------------------------------------------------------------------
# 页级渲染
# ---------------------------------------------------------------------------

def _blocks_html(blocks: list[dict], targets: dict[str, int]) -> str:
    parts = []
    for blk in blocks:
        kind = blk.get("kind")
        if kind == "items":
            parts.append(render_items(blk.get("items", [])))
        elif kind == "steps":
            parts.append(render_steps(blk.get("items", [])))
        elif kind == "table":
            parts.append(render_table(blk.get("rows", [])))
        elif kind == "tags":
            parts.append(render_tags(blk.get("tags", [])))
        elif kind == "paragraph":
            parts.append(render_paragraph(blk.get("text", "")))
        elif kind == "image":
            parts.append(render_image(blk.get("src", "")))
        elif kind == "toc":
            parts.append(render_toc(blk.get("entries", []), targets))
    return "".join(p for p in parts if p)


def render_slide(slide: dict, index: int, targets: dict[str, int]) -> str:
    """渲染单页。index 从 0 开始。"""
    stype = slide.get("type", "content")
    title = slide.get("title", "")
    parts: list[str] = []

    if stype == "cover":
        badge = slide.get("meta", [None])[0] or "PRESENTATION"
        parts.append(
            f'<div><span class="badge">{esc(badge)}</span>'
            f'<h1><span>{esc(title)}</span></h1>'
            f'{render_lead(slide.get("lead", ""))}</div>')
        rest = slide.get("meta", [])[1:]
        if rest:
            parts.append(render_tags(rest))

    elif stype == "section":
        parts.append(
            f'<div><div class="section-num">{esc(slide.get("num", ""))}</div>'
            f'<div class="section-title">{esc(title)}</div></div>')
        if slide.get("tags"):
            parts.append(render_tags(slide["tags"]))

    elif stype == "toc":
        parts.append(f'<div><h2>{esc(title or "目录")}</h2></div>')
        parts.append(_blocks_html(slide.get("blocks", []), targets))

    elif stype == "thanks":
        parts.append(
            f'<div class="center">'
            f'<h1><span>{esc(title or "THANKS")}</span></h1>'
            f'<p class="lead thanks-sub">感谢观看</p></div>')

    else:
        head = ""
        if slide.get("num"):
            head += f'<div class="kicker">{esc(slide["num"])}</div>'
        head += f"<h2>{esc(title)}</h2>"
        head += render_lead(slide.get("lead", ""))
        parts.append(f"<div>{head}</div>")
        parts.append(_blocks_html(slide.get("blocks", []), targets))

    inner = "".join(p for p in parts if p)
    return (f'<section class="slide" data-type="{esc(stype)}" '
            f'data-title="{esc(title)}" data-index="{index}">{inner}</section>')


def build_targets(slides: list[dict]) -> dict[str, int]:
    """建立「标题 → 页序号」映射，供目录跳转使用。"""
    targets: dict[str, int] = {}
    for i, s in enumerate(slides):
        t = (s.get("title") or "").strip()
        if t and t not in targets:
            targets[t] = i
    # 同时接受带编号的写法（"01 认识 Pi"）
    for i, s in enumerate(slides):
        t = (s.get("title") or "").strip()
        num = (s.get("num") or "").strip()
        if t and num:
            targets.setdefault(f"{num} {t}", i)
    return targets


def render_deck(data: dict) -> str:
    """渲染所有页，返回按顺序拼接的 <section> 字符串。"""
    slides = data.get("slides", [])
    targets = build_targets(slides)
    return "\n".join(render_slide(s, i, targets) for i, s in enumerate(slides))


# ---------------------------------------------------------------------------
# 自动播放步骤描述（与 assets/runtime.js 的 collectSteps 规则一一对应）
# ---------------------------------------------------------------------------

def _short(text: str, n: int = 16) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[:n] + "…"


def describe_steps(data: dict) -> list[dict]:
    """返回每页的自动播放步骤清单，供 --dump-steps 与配置编写使用。

    步骤粒度与前端 collectSteps 完全一致：
      页头 1 步；items / steps / toc 容器按子项展开；
      table / tags / note / figure 各算 1 步。
    """
    out: list[dict] = []
    for i, slide in enumerate(data.get("slides", []), start=1):
        stype = slide.get("type", "content")
        steps: list[str] = []

        if stype == "cover":
            steps.append(_short(slide.get("title", "")) or "封面")
            rest = slide.get("meta", [])[1:]
            if rest:
                steps.append("标签组（" + _short("、".join(rest), 20) + "）")

        elif stype == "section":
            steps.append(f'{slide.get("num","")} {slide.get("title","")}'.strip())
            if slide.get("tags"):
                steps.append("标签组（" + _short("、".join(slide["tags"]), 20) + "）")

        elif stype == "toc":
            steps.append("目录标题")
            entries = []
            for b in slide.get("blocks", []):
                if b.get("kind") == "toc":
                    entries = b.get("entries", [])
            for e in entries:
                steps.append(f'{e.get("num","")} {e.get("title","")}'.strip())

        elif stype == "thanks":
            steps.append(slide.get("title", "THANKS"))

        else:
            head = " ".join(x for x in (slide.get("num", ""), slide.get("title", "")) if x)
            steps.append(head or "页头")
            for b in slide.get("blocks", []):
                kind = b.get("kind")
                if kind in ("items", "steps"):
                    for it in b.get("items", []):
                        steps.append(_short(it.get("title") or it.get("text") or ""))
                elif kind == "table":
                    steps.append(f'表格（{len(b.get("rows", []))} 行）')
                elif kind == "tags":
                    steps.append("标签组")
                elif kind == "paragraph":
                    steps.append(_short(b.get("text", "")))
                elif kind == "image":
                    steps.append("图片")

        out.append({"page": i, "type": stype,
                    "title": slide.get("title", ""), "steps": steps})
    return out
