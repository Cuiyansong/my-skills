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

SHORT_KEYS = """←/→ 翻页 · P 播放 · T 主题 · O 目录 · F 全屏"""

# 自动播放默认值（秒）
DEFAULT_INTERVAL = 2.0
DEFAULT_SLIDE_DELAY = 1.5


def _read_asset(name: str) -> str:
    with open(os.path.join(ASSETS_DIR, name), encoding="utf-8") as f:
        return f.read()


def _strip_images(data: dict) -> dict:
    """移除所有 image 块（--no-images）。"""
    for s in data.get("slides", []):
        s["blocks"] = [b for b in s.get("blocks", []) if b.get("kind") != "image"]
    return data


def build_document(data: dict, theme: str = "dark", autoplay: dict | None = None) -> str:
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

    ap_cfg = autoplay or {"enabled": False}
    # 防止 JSON 里的 </script> 提前结束脚本块
    ap_json = json.dumps(ap_cfg, ensure_ascii=False).replace("</", "<\\/")

    play_btn = ('' if not ap_cfg.get("enabled") else
                '<button data-nav="play" aria-label="自动播放">▶</button>')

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
<div class="progress"></div>

<button class="theme-btn" aria-label="切换主题">☀</button>
<button class="outline-btn" aria-label="打开目录">☰ 目录</button>

<div class="deck">
{slides_html}
</div>

<div class="nav">
  <button data-nav="prev" aria-label="上一页">‹</button>
  {play_btn}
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

<script>window.__AUTOPLAY__ = {ap_json};</script>
<script>
{js}
</script>
</body>
</html>
"""


def convert(pptx_path: str, html_path: str | None = None,
            title: str | None = None, theme: str = "dark",
            images: bool = True, autoplay: dict | None = None) -> dict:
    """pptx → HTML，返回统计信息。"""
    if not os.path.exists(pptx_path):
        raise FileNotFoundError(f"找不到文件：{pptx_path}")

    data = extract(pptx_path)
    if not images:
        data = _strip_images(data)
    if title:
        data["title"] = title

    out = html_path or os.path.splitext(pptx_path)[0] + ".html"
    if autoplay is None:      # 与 CLI 默认保持一致：启用，每步 2s
        autoplay = {
            "enabled": True,
            "autoStart": True,
            "defaultDuration": DEFAULT_INTERVAL,
            "slideDelay": DEFAULT_SLIDE_DELAY,
            "slides": {},
        }
    doc = build_document(data, theme=theme, autoplay=autoplay)
    with open(out, "w", encoding="utf-8") as f:
        f.write(doc)

    return {
        "html": out,
        "data": data,
        "slides": len(data.get("slides", [])),
        "size_kb": round(os.path.getsize(out) / 1024, 1),
    }


def load_autoplay(args) -> dict:
    """按 CLI 参数与配置文件构造自动播放配置。"""
    cfg: dict = {
        "enabled": not args.no_autoplay,
        "autoStart": not getattr(args, "no_auto_start", False),
        "defaultDuration": float(args.interval),
        "slideDelay": float(args.slide_delay),
        "slides": {},
    }
    if args.autoplay_config:
        with open(args.autoplay_config, encoding="utf-8") as f:
            user = json.load(f)
        if "defaultDuration" in user:
            cfg["defaultDuration"] = float(user["defaultDuration"])
        if "slideDelay" in user:
            cfg["slideDelay"] = float(user["slideDelay"])
        if "autoStart" in user:
            cfg["autoStart"] = bool(user["autoStart"])
        if "autoStartDelay" in user:
            cfg["autoStartDelay"] = float(user["autoStartDelay"])
        cfg["slides"] = user.get("slides", {})

    # --focus-pages：把这些页的 focus 置为 true（自动选中本页卡片）
    if getattr(args, "focus_pages", None):
        for tok in args.focus_pages.split(","):
            tok = tok.strip()
            if not tok:
                continue
            slot = cfg["slides"].get(tok)
            if slot is None:
                cfg["slides"][tok] = {"focus": True}
            elif isinstance(slot, list):
                cfg["slides"][tok] = {"durations": slot, "focus": True}
            else:
                slot["focus"] = True
    return cfg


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
    ap = parser.add_argument_group("自动播放")
    ap.add_argument("--interval", type=float, default=DEFAULT_INTERVAL,
                    help="每个元素停留时长（秒，默认 2）")
    ap.add_argument("--slide-delay", type=float, default=DEFAULT_SLIDE_DELAY,
                    help="一页播完到下一页的等待（秒，默认 1.5）")
    ap.add_argument("--autoplay-config", default=None,
                    help="自动播放配置文件（JSON，可按页指定 order / durations）")
    ap.add_argument("--no-autoplay", action="store_true",
                    help="不启用自动播放（默认启用）")
    ap.add_argument("--no-auto-start", action="store_true",
                    help="打开页面时不自动开始，需点 ▶ 或按 P 启动（默认自动开始）")
    ap.add_argument("--dump-steps", action="store_true",
                    help="打印每页的播放步骤编号清单，便于编写配置")
    ap.add_argument("--focus-pages", default=None,
                    help="这些页的卡片改为轮流聚焦（而非逐个出现），逗号分隔页码，如 4,6")
    args = parser.parse_args(argv)

    try:
        cfg = load_autoplay(args)
    except (OSError, ValueError) as e:
        print(f"自动播放配置读取失败：{e}", file=sys.stderr)
        return 2

    try:
        info = convert(args.input, args.output, args.title,
                       args.theme, images=not args.no_images, autoplay=cfg)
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

    if cfg["enabled"]:
        n_custom = len(cfg.get("slides") or {})
        print(f"  自动播放：每步 {cfg['defaultDuration']}s，"
              f"翻页间隔 {cfg['slideDelay']}s，"
              f"{'打开即自动开始' if cfg.get('autoStart') else '需手动开始'}"
              + (f"，自定义 {n_custom} 页" if n_custom else ""))
    else:
        print("  自动播放：未启用（--no-autoplay）")

    if args.dump_steps:
        from render import describe_steps
        print("\n播放步骤清单（编号可直接写进配置文件的 order）")
        for r in describe_steps(info["data"]):
            print(f"\n第 {r['page']} 页「{r['title']}」")
            for i, label in enumerate(r["steps"]):
                print(f"  {i}  {label}")
        print("\n配置示例：")
        print('  {"defaultDuration": 2, "slides": {')
        print('    "4": {"order": [0, 2, 1, 3], "durations": [2, 2, 1.5, 2]},')
        print('    "6": [1, 2]}}')

    return 0


if __name__ == "__main__":
    sys.exit(main())
