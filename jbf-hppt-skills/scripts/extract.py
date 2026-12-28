"""从 .pptx 提取结构化内容，供 render.py 重排为 HTML 幻灯片。

与 jbf-ppt-skills 的 to_html.py（像素级绝对定位还原）不同，本模块做的是
**内容抽取 + 语义重建**：忽略模板几何，只保留文字、表格、图片，识别标题、
列表、步骤、标签等语义结构，从而能按移动端设计系统重新排版。

提取策略
--------
1. 遍历每页所有 shape（含组合内的子 shape），收集文本框 / 表格 / 图片。
2. 过滤「版面装饰」：页眉页脚、页码、股票代码、logo、整页背景、细分隔条。
3. 用字号启发式识别标题：最大字号块即标题，其余按位置与形态归类。
4. 段落形态判定：项目符号 → items，编号 → steps，短文本集群 → tags，
   其余 → lead / paragraph。
5. 首块为封面，含大号编号 + 短标签的页判为章节页，其余为内容页。
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

EMU_PER_IN = 914400.0

# 提示词/占位符残留（与 jbf-ppt-skills 保持一致）
PLACEHOLDER_RE = re.compile(r"此处补充|XXXX+|\bTODO\b|\blorem\b|\bipsum\b|待补充", re.I)

BULLET_RE = re.compile(r"^[•·▪◦‣∙]\s*")
ORDERED_RE = re.compile(r"^\s*(\d+)\s*[.、)）]\s*")
SECTION_NUM_RE = re.compile(r"^0?\d{1,2}$")
TITLE_NUM_RE = re.compile(r"^\s*(\d+(?:\.\d+)*)\s+(.+)$")


@dataclass
class TextBlock:
    """一个文本框（可能含多段落）。"""
    paragraphs: list[str]
    size: float          # 块内最大字号（pt）
    bold: bool
    left: float
    top: float
    width: float
    height: float

    @property
    def text(self) -> str:
        return "\n".join(self.paragraphs)

    @property
    def is_short(self) -> bool:
        return max((len(p) for p in self.paragraphs), default=0) <= 14


@dataclass
class SlideContent:
    type: str = "content"          # cover / section / content
    num: str = ""
    title: str = ""
    lead: str = ""
    tags: list[str] = field(default_factory=list)
    meta: list[str] = field(default_factory=list)
    blocks: list[dict] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "type": self.type, "num": self.num, "title": self.title,
            "lead": self.lead, "tags": self.tags, "meta": self.meta,
            "blocks": self.blocks,
        }


def _in(emu) -> float:
    return (emu or 0) / EMU_PER_IN


# ---------------------------------------------------------------------------
# shape 收集
# ---------------------------------------------------------------------------

def _iter_shapes(shapes):
    """展开组合形状，逐个产出叶子 shape。"""
    for sh in shapes:
        if sh.shape_type == MSO_SHAPE_TYPE.GROUP and hasattr(sh, "shapes"):
            yield from _iter_shapes(sh.shapes)
        else:
            yield sh


def _block_font_size(tf) -> float:
    sizes: list[float] = []
    for p in tf.paragraphs:
        if p.font is not None and p.font.size is not None:
            sizes.append(p.font.size.pt)
        for r in p.runs:
            if r.font.size is not None:
                sizes.append(r.font.size.pt)
    return max(sizes) if sizes else 0.0


def _block_bold(tf) -> bool:
    for p in tf.paragraphs:
        if p.font is not None and p.font.bold:
            return True
        for r in p.runs:
            if r.font.bold:
                return True
    return False


def _looks_like_chrome(text: str, top: float, size: float,
                       slide_h: float) -> bool:
    """判断文本是否为版面装饰（页眉/页脚/页码/股票代码）。"""
    t = text.strip()
    if not t:
        return True
    # 页码：只有位于页面底部附近的纯数字才算（避免误删章节编号 01）
    if re.fullmatch(r"\d{1,3}", t) and top > slide_h - 0.9:
        return True
    if re.search(r"股票代码|证券代码|股票简称|STOCK CODE", t, re.I):
        return True
    if top > slide_h - 0.75 and size <= 12:              # 页脚小字
        return True
    if top < 0.62 and size <= 12:                        # 页眉小字
        return True
    if PLACEHOLDER_RE.search(t):                         # 占位符文本
        return True
    return False


def _is_decorative_picture(w: float, h: float, slide_w: float,
                           slide_h: float, left: float = 0.0,
                           top: float = 0.0) -> bool:
    """logo / 整页背景 / 细长条 / 贴边版面装饰 一律跳过，只保留有信息量的图片。"""
    if w <= 0 or h <= 0:
        return True
    area_ratio = (w * h) / (slide_w * slide_h)
    if area_ratio > 0.55:                       # 整页背景
        return True
    if min(w, h) < 0.8:                         # 小 logo / 小图标
        return True
    ratio = max(w, h) / min(w, h)
    if ratio > 6:                               # 细分隔条、竖条
        return True
    # 贴边的中大面积图多半是版面装饰（如目录页左侧地球底图）
    flush = (left <= 0.4 or top <= 0.4
             or left + w >= slide_w - 0.4 or top + h >= slide_h - 0.4)
    if flush and area_ratio < 0.5 and (w < 5 or h < 5):
        return True
    return False


def _picture_data_uri(shape) -> str | None:
    try:
        img = shape.image
        b64 = hashlib_b64(img.blob)
        return f"data:{img.content_type};base64,{b64}"
    except Exception:
        return None


def hashlib_b64(blob: bytes) -> str:
    import base64
    return base64.b64encode(blob).decode("ascii")


# ---------------------------------------------------------------------------
# 段落归类
# ---------------------------------------------------------------------------

def _classify_paragraphs(paras: list[str]) -> dict | None:
    """把一个文本框的段落归类为 items / steps / paragraph。"""
    paras = [p.strip() for p in paras if p and p.strip()]
    if not paras:
        return None

    if all(BULLET_RE.match(p) for p in paras) and len(paras) >= 1:
        items = []
        for p in paras:
            body = BULLET_RE.sub("", p).strip()
            title, text = _split_title_text(body)
            items.append({"title": title, "text": text})
        return {"kind": "items", "items": items}

    if all(ORDERED_RE.match(p) for p in paras) and len(paras) >= 2:
        items = []
        for p in paras:
            body = ORDERED_RE.sub("", p).strip()
            title, text = _split_title_text(body)
            items.append({"title": title, "text": text})
        return {"kind": "steps", "items": items}

    return {"kind": "paragraph", "text": " ".join(paras)}


def _split_title_text(body: str) -> tuple[str, str]:
    """把「标题：说明」拆成两段；无冒号则整条作为标题。"""
    for sep in ("：", ": "):
        if sep in body:
            head, _, tail = body.partition(sep)
            head, tail = head.strip(), tail.strip()
            if 0 < len(head) <= 18 and tail:
                return head, tail
    return body, ""


def _table_to_block(shape) -> dict:
    rows: list[list[str]] = []
    for row in shape.table.rows:
        cells = []
        for cell in row.cells:
            txt = " ".join(p.text.strip() for p in cell.text_frame.paragraphs
                           if p.text.strip())
            cells.append(txt)
        rows.append(cells)
    return {"kind": "table", "rows": rows}


# ---------------------------------------------------------------------------
# 单页解析
# ---------------------------------------------------------------------------

def _parse_slide(slide, index: int, slide_w: float, slide_h: float) -> SlideContent:
    texts: list[TextBlock] = []
    tables: list[dict] = []
    images: list[dict] = []

    for shape in _iter_shapes(slide.shapes):
        left, top = _in(shape.left), _in(shape.top)
        width, height = _in(shape.width), _in(shape.height)

        if getattr(shape, "has_table", False) and shape.has_table:
            tables.append(_table_to_block(shape))
            continue

        if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
            if _is_decorative_picture(width, height, slide_w, slide_h, left, top):
                continue
            src = _picture_data_uri(shape)
            if src:
                images.append({"kind": "image", "src": src})
            continue

        if not shape.has_text_frame:
            continue
        tf = shape.text_frame
        paras = [p.text for p in tf.paragraphs]
        raw = "\n".join(p for p in paras if p and p.strip()).strip()
        if not raw:
            continue

        size = _block_font_size(tf)
        if _looks_like_chrome(raw, top, size, slide_h):
            continue

        texts.append(TextBlock(
            paragraphs=[p for p in paras if p and p.strip()],
            size=size, bold=_block_bold(tf),
            left=left, top=top, width=width, height=height,
        ))

    out = SlideContent()

    # 按字号降序、同字号按位置从前到后
    texts.sort(key=lambda b: (-b.size, b.top, b.left))
    title_block = texts[0] if texts else None
    rest = texts[1:] if texts else []

    # ---- 封面 -------------------------------------------------------
    if index == 0:
        out.type = "cover"
        if title_block:
            out.title = _clean_title(title_block.text)
        out.lead = ""
        meta: list[str] = []
        for b in rest:
            line = b.text.strip().replace("\n", " ")
            if not line:
                continue
            if not out.lead and len(line) > 12:
                out.lead = line
            else:
                meta.append(line)
        out.meta = [m for m in meta if m]
        return out

    # ---- 结束页 -----------------------------------------------------
    if title_block and re.fullmatch(r"THANKS|谢谢|感谢|致谢",
                                  title_block.text.strip(), re.I):
        out.type = "thanks"
        out.title = title_block.text.strip()
        return out

    # ---- 目录页：标题为「目录/CONTENTS」--------------------------------
    if title_block and re.search(r"目录|目\s*录|CONTENTS|OUTLINE",
                                 title_block.text, re.I):
        out.type = "toc"
        out.title = "目录"
        raw_lines: list[str] = []
        for b in rest:
            for line in b.paragraphs:
                line = BULLET_RE.sub("", line).strip()
                if not line or re.fullmatch(r"CONTENTS", line, re.I):
                    continue
                raw_lines.append(line)

        # 编号与标题在 PowerPoint 里常是两个独立文本框，需要重新配对
        entries: list[dict] = []
        i = 0
        while i < len(raw_lines):
            cur = raw_lines[i]
            if SECTION_NUM_RE.match(cur) and i + 1 < len(raw_lines):
                entries.append({"num": cur, "title": raw_lines[i + 1]})
                i += 2
            else:
                num, name = _split_num(cur)
                entries.append({"num": num, "title": name})
                i += 1
        out.blocks = [{"kind": "toc", "entries": entries}]
        return out

    # ---- 章节页：标题是编号，其余为章节名 + 标签 --------------------
    if (title_block and SECTION_NUM_RE.match(title_block.text.strip())
            and rest and all(b.is_short for b in rest)):
        out.type = "section"
        out.num = title_block.text.strip()
        out.title = rest[0].text.strip().replace("\n", " ")
        out.tags = [b.text.strip().replace("\n", " ")
                    for b in rest[1:] if b.text.strip()]
        return out

    # ---- 内容页 -----------------------------------------------------
    out.type = "content"
    if title_block:
        num, title = _split_num(title_block.text.strip())
        out.num, out.title = num, title

    blocks: list[dict] = []
    for i, b in enumerate(rest):
        # 连续短文本聚合成标签组
        if b.is_short and len(rest) >= 2 and all(x.is_short for x in rest[i:]):
            blocks.append({"kind": "tags",
                           "tags": [x.text.strip().replace("\n", " ")
                                    for x in rest[i:] if x.text.strip()]})
            break

        classified = _classify_paragraphs(b.paragraphs)
        if not classified:
            continue

        if classified["kind"] == "paragraph":
            text = classified["text"]
            # 第一个普通段落作为 lead（导语），不放进卡片
            if not out.lead and len(text) > 16:
                out.lead = text
                continue
        blocks.append(classified)

    # 连续 items 块合并为一组，视觉上更整齐
    merged: list[dict] = []
    for blk in blocks:
        if (merged and blk["kind"] == "items" and merged[-1]["kind"] == "items"):
            merged[-1]["items"].extend(blk["items"])
        else:
            merged.append(blk)

    out.blocks = tables + images + merged
    return out


def _clean_title(text: str) -> str:
    return " ".join(x.strip() for x in text.split("\n") if x.strip())


def _split_num(title: str) -> tuple[str, str]:
    m = TITLE_NUM_RE.match(title)
    if m:
        return m.group(1), m.group(2).strip()
    m = re.match(r"^(0?\d{1,2})\s+(.+)$", title)
    if m:
        return m.group(1), m.group(2).strip()
    return "", title


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------

def extract(pptx_path: str) -> dict:
    """读取 pptx，返回 {title, slides:[...]} 结构。"""
    prs = Presentation(pptx_path)
    slide_w = prs.slide_width / EMU_PER_IN
    slide_h = prs.slide_height / EMU_PER_IN

    slides = [_parse_slide(s, i, slide_w, slide_h).as_dict()
              for i, s in enumerate(prs.slides)]

    title = slides[0]["title"] if slides and slides[0]["title"] else "演示文稿"
    return {"title": title, "slides": slides}


if __name__ == "__main__":  # 手动调试：python extract.py deck.pptx
    import json
    import sys

    data = extract(sys.argv[1])
    print(json.dumps(data, ensure_ascii=False, indent=2)[:4000])
