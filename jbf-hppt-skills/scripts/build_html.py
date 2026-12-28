"""CLI 主入口：pptx → 单文件可交互 HTML 幻灯片。

用法
----
    python scripts/build_html.py deck.pptx                 # 生成 deck.html
    python scripts/build_html.py deck.pptx -o out.html
    python scripts/build_html.py deck.pptx --theme light   # 默认明亮主题
    python scripts/build_html.py deck.pptx --no-images     # 不嵌入图片（更小）
    python scripts/build_html.py deck.pptx --json          # 另存中间结构化数据

产物为单文件：CSS、JS、图片全部内联，双击即可在浏览器打开，无外部请求。
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from extract import extract          # noqa: E402
from render import render_deck       # noqa: E402

ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "assets")

SHORT_KEYS = """←/→ 翻页 · T 主题 · O 目录 · F 全屏"""


def _read_asset(name: str) -> str:
    with open(os.path.join(ASSETS_DIR, name), encoding="utf-8") as f:
        return f.read()


def _strip_images(data: dict) -> dict:
    """移除所有 image 块（--no-images）。"""
    for s in data.get("slides", []):
        s["blocks"] = [b for b in s.get("blocks", []) if b.get("kind") != "image"]
    return data


def build_document(data: dict, theme: str = "dark") -> str:
    """组装完整的 HTML 文档。"""
    css = _read_asset("theme.css")
    js = _read_asset("runtime.js")

    slides_html = render_deck(data)
    total = len(data.get("slides", []))
    title = data.get("title") or "演示文稿"

    # 手写一个极小的首屏脚本，避免主题闪烁（必须在样式应用前执行）
    pre = (
        "<script>try{var t=localStorage.getItem('jbf-hppt-theme');"
        "if(t)document.documentElement.dataset.theme=t;}catch(e){}</script>"
    )

    return f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="{theme}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{title}</title>
{pre}
<style>
{css}
</style>
</head>
<body>
<div class="bg"></div>
<div class="progress" style="width:0"></div>

<button class="theme-btn" aria-label="切换主题">☀</button>
<button class="outline-btn" aria-label="打开目录">☰ 目录</button>

<div class="deck">
{slides_html}
</div>

<div class="nav">
  <button data-nav="prev" aria-label="上一页">‹</button>
  <div class="dots"></div>
  <button data-nav="next" aria-label="下一页">›</button>
</div>

<div class="counter">1 / {total}</div>

<div class="outline">
  <div class="outline-inner">
    <h3>目录</h3>
    <ol></ol>
  </div>
</div>

<div class="lightbox"><img alt=""></div>

<div class="hint">{SHORT_KEYS}</div>

<script>
{js}
</script>
</body>
</html>
"""


def convert(pptx_path: str, html_path: str | None = None,
            title: str | None = None, theme: str = "dark",
            images: bool = True) -> dict:
    """pptx → HTML，返回统计信息。"""
    if not os.path.exists(pptx_path):
        raise FileNotFoundError(f"找不到文件：{pptx_path}")

    data = extract(pptx_path)
    if not images:
        data = _strip_images(data)
    if title:
        data["title"] = title

    out = html_path or os.path.splitext(pptx_path)[0] + ".html"
    doc = build_document(data, theme=theme)
    with open(out, "w", encoding="utf-8") as f:
        f.write(doc)

    return {
        "html": out,
        "data": data,
        "slides": len(data.get("slides", [])),
        "size_kb": round(os.path.getsize(out) / 1024, 1),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="把 PPT 转成单文件可交互 HTML 幻灯片")
    parser.add_argument("input", help="pptx 文件")
    parser.add_argument("-o", "--output", default=None, help="输出 html 路径")
    parser.add_argument("--title", default=None, help="覆盖页面标题")
    parser.add_argument("--theme", choices=("dark", "light"), default="dark",
                        help="默认主题（仍可在页面内切换，默认 dark）")
    parser.add_argument("--no-images", action="store_true",
                        help="不嵌入图片，产物更小")
    parser.add_argument("--json", action="store_true",
                        help="同时输出中间结构化数据 .json")
    args = parser.parse_args(argv)

    try:
        info = convert(args.input, args.output, args.title,
                       args.theme, images=not args.no_images)
    except FileNotFoundError as e:
        print(f"错误：{e}", file=sys.stderr)
        return 1
    except Exception as e:  # 解析损坏文件时给出可读报错
        print(f"解析失败：{e}", file=sys.stderr)
        return 2

    print(f"✓ 已生成 {info['html']}"
          f"（{info['slides']} 页，{info['size_kb']} KB，单文件自包含）")

    if args.json:
        jpath = os.path.splitext(info["html"])[0] + ".json"
        with open(jpath, "w", encoding="utf-8") as f:
            json.dump(info["data"], f, ensure_ascii=False, indent=2)
        print(f"✓ 结构化数据 {jpath}")

    types: dict[str, int] = {}
    for s in info["data"].get("slides", []):
        types[s["type"]] = types.get(s["type"], 0) + 1
    print("  页面类型：" + " ".join(f"{k}×{v}" for k, v in sorted(types.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
