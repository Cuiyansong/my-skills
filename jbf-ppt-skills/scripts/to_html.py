"""把 .pptx 转换为单文件、可离线执行的 HTML 幻灯片。

设计目标
--------
- **单文件自包含**：图片以 data URI 内嵌，无外部依赖，双击即可打开。
- **放映式交互**：16:9 舞台自适应缩放，键盘/点击翻页，页码与进度条。
- **高保真还原**：按 python-pptx 的 shape 几何绝对定位，DOM 顺序即 z-order，
  尽量保留字体、字号、颜色、对齐、垂直锚点、行距、表格与图片。

用法
----
    python scripts/to_html.py deck.pptx              # 生成 deck.html
    python scripts/to_html.py deck.pptx -o out.html --title "标题"
"""
from __future__ import annotations

import base64
import hashlib
import html
import os
import sys

from pptx import Presentation
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN

# 1 CSS px = 9525 EMU（914400 EMU = 1 inch，96 px = 1 inch）
EMU_PER_PX = 9525.0
PT_TO_PX = 96.0 / 72.0

ALIGN_MAP = {
    PP_ALIGN.LEFT: "left",
    PP_ALIGN.CENTER: "center",
    PP_ALIGN.RIGHT: "right",
    PP_ALIGN.JUSTIFY: "justify",
    PP_ALIGN.DISTRIBUTE: "justify",
}
ANCHOR_MAP = {
    MSO_ANCHOR.TOP: "flex-start",
    MSO_ANCHOR.MIDDLE: "center",
    MSO_ANCHOR.BOTTOM: "flex-end",
}


def _px(emu) -> float:
    """EMU → CSS px。"""
    return (emu or 0) / EMU_PER_PX


class ImagePool:
    """收集图片并按内容去重，同一张图只内嵌一次。"""

    def __init__(self) -> None:
        self._data: dict[str, str] = {}   # key -> data URI
        self._order: list[str] = []

    def add(self, blob: bytes, mime: str) -> str:
        key = hashlib.md5(blob).hexdigest()[:12]
        if key not in self._data:
            b64 = base64.b64encode(blob).decode("ascii")
            self._data[key] = f"data:{mime};base64,{b64}"
            self._order.append(key)
        return key

    def css(self) -> str:
        return "\n".join(
            f'.img-{k}{{background-image:url("{self._data[k]}")}}'
            for k in self._order
        )


def _color_hex(color, default: str | None = None) -> str | None:
    """从 python-pptx 的 ColorFormat 取十六进制色值，失败返回 default。"""
    try:
        if color is not None and color.type is not None:
            return str(color.rgb)
    except Exception:
        pass
    return default


def _run_style(run, fallback_color: str | None) -> str:
    """把一个 run 的字体属性编译成内联 CSS。"""
    parts: list[str] = []
    f = run.font
    if f.size is not None:
        parts.append(f"font-size:{f.size.pt * PT_TO_PX:.1f}px")
    if f.bold:
        parts.append("font-weight:700")
    if f.italic:
        parts.append("font-style:italic")
    if f.underline:
        parts.append("text-decoration:underline")
    fname = f.name
    if fname:
        parts.append(f"font-family:'{html.escape(fname)}',"
                     f"'Microsoft YaHei','PingFang SC',sans-serif")
    color = _color_hex(f.color, fallback_color)
    if color:
        parts.append(f"color:#{color}")
    spc = _letter_spacing(run)
    if spc:
        parts.append(f"letter-spacing:{spc:.1f}px")
    return ";".join(parts)


def _letter_spacing(run) -> float | None:
    """读取字符间距（rPr/@spc，单位 1/100 pt），返回 px。"""
    try:
        rPr = run._r.find(
            "{http://schemas.openxmlformats.org/drawingml/2006/main}rPr")
        if rPr is None:
            return None
        spc = rPr.get("spc")
        if spc is None:
            return None
        return int(spc) / 100.0 * PT_TO_PX
    except Exception:
        return None


def _render_paragraph(p, fallback_color: str | None) -> str:
    """渲染一个段落，保留 run 级样式。"""
    runs = list(p.runs)
    if runs:
        inner = "".join(
            f'<span style="{_run_style(r, fallback_color)}">'
            f"{html.escape(r.text)}</span>"
            for r in runs
        )
    else:
        text = p.text
        inner = html.escape(text) if text else "&nbsp;"

    styles: list[str] = []
    align = ALIGN_MAP.get(p.alignment)
    if align:
        styles.append(f"text-align:{align}")
    ls = p.line_spacing
    if ls is not None:
        if isinstance(ls, (int, float)):
            styles.append(f"line-height:{float(ls):.2f}")
        else:
            styles.append(f"line-height:{_px(ls):.1f}px")
    style_attr = f' style="{";".join(styles)}"' if styles else ""
    return f"<p{style_attr}>{inner or '&nbsp;'}</p>"


def _render_textbox(shape, box: dict, pool: ImagePool) -> str:
    """渲染文本框。box 为定位信息。"""
    tf = shape.text_frame
    anchor = ANCHOR_MAP.get(tf.vertical_anchor, "flex-start")
    justify = {"flex-start": "flex-start", "center": "center",
               "flex-end": "flex-end"}[anchor]

    paras = "".join(_render_paragraph(p, None) for p in tf.paragraphs)

    # 文本框内边距（EMU → px）
    pads = []
    for attr, css in (("margin_left", "padding-left"), ("margin_right", "padding-right"),
                      ("margin_top", "padding-top"), ("margin_bottom", "padding-bottom")):
        v = getattr(tf, attr, None)
        if v:
            pads.append(f"{css}:{_px(v):.1f}px")

    style = (f"{box['style']};display:flex;flex-direction:column;"
             f"justify-content:{justify};"
             + (";".join(pads) + ";" if pads else ""))
    return f'<div class="tf" style="{style}">{paras}</div>'


def _render_picture(shape, box: dict, pool: ImagePool) -> str:
    """渲染图片（以 data URI 背景呈现，保持单文件自包含）。"""
    try:
        image = shape.image
        key = pool.add(image.blob, image.content_type)
    except Exception:
        return ""
    return f'<div class="pic img-{key}" style="{box["style"]}"></div>'


def _render_table(shape, pool: ImagePool) -> str:
    """渲染表格：保留列宽、行高、单元格填充与文字样式。"""
    table = shape.table
    box = f"left:{_px(shape.left):.1f}px;top:{_px(shape.top):.1f}px;" \
          f"width:{_px(shape.width):.1f}px;height:{_px(shape.height):.1f}px"

    widths = [f'<col style="width:{_px(c.width):.1f}px">' for c in table.columns]
    rows_html: list[str] = []
    for row in table.rows:
        cells: list[str] = []
        for cell in row.cells:
            tf = cell.text_frame
            inner = "".join(_render_paragraph(p, None) for p in tf.paragraphs)
            if not inner.strip():
                inner = "&nbsp;"
            styles: list[str] = []
            fill = cell.fill
            try:
                if fill.type is not None:
                    hexv = _color_hex(fill.fore_color)
                    if hexv:
                        styles.append(f"background:#{hexv}")
            except Exception:
                pass
            va = {"top": "top", "middle": "middle", "bottom": "bottom"}.get(
                str(tf.vertical_anchor).split(".")[-1].split(" ")[0].lower(), "middle")
            styles.append(f"vertical-align:{va}")
            cells.append(f'<td style="{";".join(styles)}">{inner}</td>')
        rows_html.append("<tr>" + "".join(cells) + "</tr>")

    return (f'<div class="tbl" style="{box}"><table>'
            f"<colgroup>{''.join(widths)}</colgroup>"
            + "".join(rows_html) + "</table></div>")


def _render_autoshape(shape, box: dict) -> str:
    """渲染矩形/色块：纯色填充 + 可选取边框。"""
    styles = [box["style"]]
    fill = shape.fill
    try:
        if fill.type is not None:
            hexv = _color_hex(fill.fore_color)
            if hexv:
                styles.append(f"background:#{hexv}")
    except Exception:
        pass
    try:
        line = shape.line
        if line.color is not None and line.color.type is not None:
            hexv = _color_hex(line.color)
            if hexv:
                w = line.width.pt * PT_TO_PX if line.width else 1.0
                styles.append(f"border:{w:.1f}px solid #{hexv}")
    except Exception:
        pass
    inner = ""
    if shape.has_text_frame and shape.text_frame.text.strip():
        inner = "".join(_render_paragraph(p, None)
                        for p in shape.text_frame.paragraphs)
    return f'<div class="shape" style="{";".join(styles)}">{inner}</div>'


def _render_shape(shape, pool: ImagePool) -> str:
    """按类型分派渲染单个 shape。"""
    if shape.shape_type == 6 and hasattr(shape, "shapes"):
        # GROUP：递归渲染子形状（保持其绝对坐标）
        return "".join(_render_shape(s, pool) for s in shape.shapes)

    left, top = _px(shape.left), _px(shape.top)
    width, height = _px(shape.width), _px(shape.height)
    rotate = f";transform:rotate({shape.rotation:.1f}deg)" if shape.rotation else ""
    box = {"style": f"left:{left:.1f}px;top:{top:.1f}px;"
                    f"width:{width:.1f}px;height:{height:.1f}px{rotate}"}

    if shape.shape_type == 13:  # PICTURE
        return _render_picture(shape, box, pool)

    if getattr(shape, "has_table", False) and shape.has_table:
        return _render_table(shape, pool)

    if shape.has_text_frame and shape.text_frame.text.strip():
        return _render_textbox(shape, box, pool)

    return _render_autoshape(shape, box)


# ---------------------------------------------------------------------------
# HTML 组装
# ---------------------------------------------------------------------------

CSS = """
*{box-sizing:border-box}
html,body{margin:0;height:100%;overflow:hidden;background:#1a1d24}
body{font-family:'Microsoft YaHei','PingFang SC','Hiragino Sans GB',sans-serif}
#wrap{position:fixed;inset:0;display:flex;align-items:center;justify-content:center}
#stage{position:relative;width:1280px;height:720px;transform-origin:center center;
  background:#fff;box-shadow:0 18px 60px rgba(0,0,0,.65);flex:none}
.slide{position:absolute;inset:0;display:none;overflow:hidden;background:#fff}
.slide.on{display:block}
.tf,.pic,.shape{position:absolute;overflow:visible}
.tf p{margin:0}
.pic{background-repeat:no-repeat;background-size:100% 100%}
.tbl{position:absolute;overflow:hidden}
.tbl table{border-collapse:collapse;width:100%;height:100%;table-layout:fixed}
.tbl td{border:1px solid #d0d7e5;padding:4px 8px;overflow:hidden}
.tbl td p{margin:0}
#hud{position:fixed;right:18px;bottom:14px;color:#8b93a7;font-size:13px;
  font-family:ui-monospace,Menlo,monospace;user-select:none;z-index:10}
#bar{position:fixed;left:0;bottom:0;height:3px;background:#3b82f6;
  transition:width .18s ease;z-index:10}
#hint{position:fixed;left:18px;bottom:14px;color:#5c6478;font-size:12px;
  user-select:none;z-index:10}
@media print{
  html,body{overflow:visible;height:auto;background:#fff}
  #wrap{position:static;display:block}
  #stage{transform:none!important;box-shadow:none;width:1280px;height:auto}
  .slide{position:relative;display:block;page-break-after:always;
    width:1280px;height:720px}
  #hud,#bar,#hint{display:none}
}
"""

JS = """
(function(){
  var stage=document.getElementById('stage');
  var slides=[].slice.call(document.querySelectorAll('.slide'));
  var hud=document.getElementById('hud');
  var bar=document.getElementById('bar');
  var i=Math.max(0,Math.min(slides.length-1,
        (parseInt(location.hash.replace('#',''),10)||1)-1));

  function show(n){
    i=Math.max(0,Math.min(slides.length-1,n));
    slides.forEach(function(s,k){ s.classList.toggle('on',k===i); });
    hud.textContent=(i+1)+' / '+slides.length;
    bar.style.width=((i+1)/slides.length*100)+'%';
    if(history.replaceState) history.replaceState(null,'','#'+(i+1));
  }
  function fit(){
    var s=Math.min(window.innerWidth/1280, window.innerHeight/720);
    stage.style.transform='scale('+s+')';
  }
  window.addEventListener('resize',fit);
  document.addEventListener('keydown',function(e){
    if(e.key==='ArrowRight'||e.key==='ArrowDown'||e.key===' '||
       e.key==='PageDown'){ show(i+1); e.preventDefault(); }
    else if(e.key==='ArrowLeft'||e.key==='ArrowUp'||e.key==='PageUp'){
      show(i-1); e.preventDefault(); }
    else if(e.key==='Home'){ show(0); }
    else if(e.key==='End'){ show(slides.length-1); }
    else if(e.key==='f'||e.key==='F'){
      if(document.fullscreenElement) document.exitFullscreen();
      else document.documentElement.requestFullscreen();
    }
  });
  document.addEventListener('click',function(e){
    if(e.clientX < window.innerWidth*0.28) show(i-1); else show(i+1);
  });
  fit(); show(i);
  window.addEventListener('hashchange',function(){
    var n=parseInt(location.hash.replace('#',''),10);
    if(n>=1 && n-1!==i) show(n-1);
  });
})();
"""


def build_html(prs, title: str = "PPT") -> str:
    """把 Presentation 渲染为完整 HTML 文档字符串。"""
    pool = ImagePool()
    slide_html: list[str] = []

    for idx, slide in enumerate(prs.slides, start=1):
        body = "".join(_render_shape(s, pool) for s in slide.shapes)
        slide_html.append(
            f'<section class="slide" data-n="{idx}">{body}</section>')

    images_css = pool.css()
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>
<style>{CSS}
{images_css}
</style>
</head>
<body>
<div id="wrap"><div id="stage">
{chr(10).join(slide_html)}
</div></div>
<div id="hint">← → 翻页 · F 全屏 · 点击左右翻页</div>
<div id="hud">1 / {len(slide_html)}</div>
<div id="bar" style="width:0"></div>
<script>{JS}</script>
</body>
</html>
"""


def convert(pptx_path: str, html_path: str | None = None,
            title: str | None = None) -> dict:
    """把 pptx 转换为 HTML 幻灯片，返回统计信息。"""
    if not os.path.exists(pptx_path):
        raise FileNotFoundError(f"找不到文件：{pptx_path}")

    prs = Presentation(pptx_path)
    out = html_path or os.path.splitext(pptx_path)[0] + ".html"

    if title is None:
        title = os.path.splitext(os.path.basename(pptx_path))[0]

    doc = build_html(prs, title)
    with open(out, "w", encoding="utf-8") as f:
        f.write(doc)

    return {
        "html": out,
        "slides": len(prs.slides),
        "size_kb": round(os.path.getsize(out) / 1024, 1),
    }


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="把 pptx 转为单文件 HTML 幻灯片")
    parser.add_argument("input", help="pptx 文件")
    parser.add_argument("-o", "--output", default=None, help="输出 html 路径")
    parser.add_argument("--title", default=None, help="HTML 页面标题")
    args = parser.parse_args(argv)

    try:
        info = convert(args.input, args.output, args.title)
    except FileNotFoundError as e:
        print(f"错误：{e}", file=sys.stderr)
        return 1

    print(f"✓ 已生成 {info['html']}（{info['slides']} 页，{info['size_kb']} KB）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
