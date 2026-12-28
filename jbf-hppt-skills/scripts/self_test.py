"""自测：构造一份 pptx，跑完整链路并断言关键行为。

用法：
    python scripts/self_test.py

不依赖外部 pptx 文件——测试用 pptx 由 python-pptx 现场生成，
因此可在任何环境独立运行。退出码 0 表示全部断言通过。
"""
from __future__ import annotations

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from extract import extract, SECTION_NUM_RE      # noqa: E402
from render import render_deck, build_targets    # noqa: E402
from build_html import convert, build_document, load_autoplay   # noqa: E402


# ---------------------------------------------------------------------------
# 构造测试用 pptx
# ---------------------------------------------------------------------------

def make_test_pptx(path: str) -> str:
    from pptx import Presentation
    from pptx.util import Inches, Pt

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    def add_text(slide, left, top, width, height, text, size, bold=False):
        box = slide.shapes.add_textbox(Inches(left), Inches(top),
                                       Inches(width), Inches(height))
        tf = box.text_frame
        tf.word_wrap = True
        for i, line in enumerate(text.split("\n")):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            r = p.add_run()
            r.text = line
            r.font.size = Pt(size)
            r.font.bold = bold
        return box

    def chrome(slide):
        """每页都有的页眉/页脚装饰——都应被提取器过滤。"""
        add_text(slide, 10.10, 0.58, 2.55, 0.23, "股票代码：002987", 8)
        add_text(slide, 0.62, 7.00, 8.0, 0.3, "京北方信息技术股份有限公司 · 测试", 8)
        add_text(slide, 12.5, 7.00, 0.5, 0.3, "1", 8)

    # P1 封面
    s = prs.slides.add_slide(blank)
    add_text(s, 0.9, 2.2, 11.0, 1.0, "测试智能体平台", 40, True)
    add_text(s, 0.9, 3.8, 10.9, 0.5, "技术分享 · 2026", 14)
    add_text(s, 0.9, 4.4, 7.9, 0.4, "让 AI 成为可治理的测试生产力", 11)
    add_text(s, 0.9, 6.1, 2.0, 0.4, "张三", 11)
    chrome(s)

    # P2 目录
    s = prs.slides.add_slide(blank)
    add_text(s, 0.75, 2.66, 3.2, 0.9, "目  录", 36, True)
    add_text(s, 0.75, 3.58, 3.2, 0.4, "CONTENTS", 14)
    for i, (num, name) in enumerate([("01", "平台定位"), ("02", "核心流程")]):
        add_text(s, 5.47, 1.42 + i * 1.17, 0.6, 0.43, num, 16, True)
        add_text(s, 6.15, 1.42 + i * 1.17, 5.5, 0.46, name, 16, True)
    chrome(s)

    # P3 章节页
    s = prs.slides.add_slide(blank)
    add_text(s, 5.60, 1.81, 1.7, 0.86, "01", 44, True)
    add_text(s, 5.60, 2.67, 7.0, 0.73, "平台定位", 32, True)
    for i, tag in enumerate(["分层治理", "人机协同"]):
        add_text(s, 5.62 + i * 2.19, 4.38, 1.96, 0.29, tag, 12)
    chrome(s)

    # P4 内容页（列表）
    s = prs.slides.add_slide(blank)
    add_text(s, 0.91, 0.97, 11.0, 0.5, "1.1 平台是什么", 24, True)
    add_text(s, 0.91, 1.52, 12.0, 0.4,
             "一个面向测试全生命周期的智能体平台，覆盖需求、设计、执行与资产沉淀。", 11)
    for i, line in enumerate([
        "• 需求理解：支持自然语言与文档输入，抽取功能点与风险",
        "• 测试设计：生成测试大纲、用例和测试数据",
        "• 自动化执行：基于 Playwright 真实执行 UI 用例",
    ]):
        add_text(s, 0.97, 2.1 + i * 0.3, 11.8, 0.3, line, 11)
    chrome(s)

    # P5 表格页
    s = prs.slides.add_slide(blank)
    add_text(s, 0.91, 0.97, 11.0, 0.5, "1.2 价值对比", 24, True)
    rows = [["维度", "传统方式", "平台方式"],
            ["脚本稳定性", "依赖人工猜测", "基于真实页面元素"],
            ["资产沉淀", "项目结束即流失", "沉淀为组织资产"]]
    shape = s.shapes.add_table(len(rows), 3, Inches(0.62), Inches(2.06),
                               Inches(12.09), Inches(2.4))
    for ri, row in enumerate(rows):
        for ci, val in enumerate(row):
            shape.table.cell(ri, ci).text = val
    chrome(s)

    # P6 结束页
    s = prs.slides.add_slide(blank)
    add_text(s, 0.9, 3.0, 11.0, 1.2, "THANKS", 54, True)
    chrome(s)

    prs.save(path)
    return path


# ---------------------------------------------------------------------------
# 断言
# ---------------------------------------------------------------------------

def main() -> int:
    results: list[tuple[str, bool, str]] = []

    def check(name: str, ok: bool, detail: str = ""):
        results.append((name, ok, detail))

    tmpdir = tempfile.mkdtemp(prefix="hppt_test_")
    pptx = os.path.join(tmpdir, "demo.pptx")
    make_test_pptx(pptx)

    # --- 提取 ---
    data = extract(pptx)
    slides = data["slides"]
    check("提取出 6 页", len(slides) == 6, f"实际 {len(slides)}")
    check("提取到封面标题", data["title"] == "测试智能体平台", repr(data["title"]))

    types = [s["type"] for s in slides]
    check("识别封面", types[0] == "cover", str(types))
    check("识别目录页", types[1] == "toc", str(types))
    check("识别章节页", types[2] == "section", str(types))
    check("识别内容页", types[3] == "content", str(types))
    check("识别结束页", types[5] == "thanks", str(types))

    # --- 版面装饰过滤 ---
    all_text = " ".join(
        b.get("text", "") for s in slides for b in s.get("blocks", []))
    all_text += " ".join(s["title"] + s["lead"] for s in slides)
    check("过滤页脚（公司名）", "京北方信息技术股份有限公司" not in all_text)
    check("过滤股票代码", "002987" not in all_text)

    # --- 语义结构 ---
    cover = slides[0]
    check("封面有导语", bool(cover["lead"]), repr(cover["lead"]))
    check("封面有元信息标签", len(cover["meta"]) >= 2, str(cover["meta"]))

    section = slides[2]
    check("章节页有编号与标题",
          section["num"] == "01" and section["title"] == "平台定位",
          f'{section["num"]} / {section["title"]}')
    check("章节页有标签", section["tags"] == ["分层治理", "人机协同"],
          str(section["tags"]))

    content = slides[3]
    check("内容页拆出编号", content["num"] == "1.1", repr(content["num"]))
    check("内容页拆出标题", content["title"] == "平台是什么", repr(content["title"]))
    kinds = [b["kind"] for b in content["blocks"]]
    check("内容页识别为条目列表", kinds == ["items"], str(kinds))
    items = content["blocks"][0]["items"] if kinds == ["items"] else []
    check("条目拆出标题与说明",
          bool(items) and items[0]["title"] == "需求理解"
          and "支持自然语言" in items[0]["text"],
          str(items[:1]))

    table_slide = slides[4]
    tkinds = [b["kind"] for b in table_slide["blocks"]]
    check("表格页识别为 table", "table" in tkinds, str(tkinds))
    rows = next((b["rows"] for b in table_slide["blocks"]
                 if b["kind"] == "table"), [])
    check("表格行列正确", len(rows) == 3 and len(rows[0]) == 3, str(rows[:1]))

    # --- 目录跳转目标 ---
    targets = build_targets(slides)
    check("目录能定位章节页", targets.get("平台定位") == 2,
          str(targets))

    # --- 渲染 ---
    deck_html = render_deck(data)
    check("渲染出 6 个 section", deck_html.count('<section class="slide"') == 6,
          str(deck_html.count('<section class="slide"')))
    check("渲染出可点击目录",
          deck_html.count("toc-entry") == 2 and 'data-goto="2"' in deck_html)
    check("渲染出表格", "<table>" in deck_html and "<th>" in deck_html)
    check("渲染出条目卡片", 'class="item"' in deck_html)

    # --- 完整文档 ---
    out = os.path.join(tmpdir, "demo.html")
    info = convert(pptx, out)
    doc = open(out, encoding="utf-8").read()

    check("输出 HTML 存在", os.path.exists(out),
          f"{info['size_kb']} KB")
    check("单文件自包含（无外部请求）",
          "http://" not in doc and "https://" not in doc,
          f'{doc.count("http")} 处')
    check("内含暗色主题变量", '--bg: #05080f' in doc)
    check("内含明亮主题变量", 'html[data-theme="light"]' in doc)
    check("含主题切换按钮", 'class="theme-btn"' in doc)
    check("含翻页运行时", "function show(" in doc and "function show" in doc)
    check("含点击聚焦逻辑", "spotlight" in doc and "classList.add('active')" in doc)
    check("含灯箱逻辑", "lightbox" in doc)
    check("含目录面板", 'class="outline"' in doc)
    check("含进度与页码", 'class="progress"' in doc and 'class="counter"' in doc)
    check("含键盘提示", "翻页" in doc and "主题" in doc)

    # --- 主题参数 ---
    light = build_document(data, theme="light")
    check("可用 --theme 指定初值", 'data-theme="light"' in light)

    # --- 无图片模式 ---
    info2 = convert(pptx, os.path.join(tmpdir, "noimg.html"), images=False)
    check("--no-images 可选", info2["size_kb"] > 0, f'{info2["size_kb"]} KB')

    # --- 自动播放 ---
    from render import describe_steps
    _base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _css = open(os.path.join(_base, "assets/theme.css"), encoding="utf-8").read()
    _rt = open(os.path.join(_base, "assets", "runtime.js"), encoding="utf-8").read()
    _ap_ok = 'window.__AUTOPLAY__' in doc and '"enabled": true' in doc
    check("默认启用自动播放", _ap_ok)
    check("含播放按钮", 'data-nav="play"' in doc)
    check("含阶段动画样式", "steps-mode" in doc and "data-step" in doc)
    check("默认打开即自动开始", '"autoStart": true' in doc)
    check("默认 2s 间隔", '"defaultDuration": 2.0' in doc,
          doc[doc.find("__AUTOPLAY__"):][:90])

    # 关闭自动播放
    _noap = build_document(data, autoplay={"enabled": False})
    check("--no-autoplay 不注入播放按钮",
          '<button data-nav="play"' not in _noap
          and '"enabled": false' in _noap)

    # 自定义间隔
    _i3 = build_document(data, autoplay={"enabled": True,
                                         "defaultDuration": 3.5,
                                         "slideDelay": 1.0, "slides": {}})
    check("--interval 生效", '"defaultDuration": 3.5' in _i3)

    # 按页自定义顺序与时长
    _custom = build_document(data, autoplay={
        "enabled": True, "defaultDuration": 2.0, "slideDelay": 1.5,
        "slides": {"4": {"order": [2, 1, 0], "durations": [1.0, 3.0, 2.0]}}})
    check("配置可指定每页 order/durations",
          '"order": [2, 1, 0]' in _custom and '"durations": [1.0, 3.0, 2.0]' in _custom)

    # 轮流聚焦（focus 模式）
    from argparse import Namespace as _NS
    _fp = load_autoplay(_NS(no_autoplay=False, interval=2.0, slide_delay=1.5,
                            autoplay_config=None, focus_pages="4,6"))
    check("--focus-pages 生效",
          _fp["slides"]["4"].get("focus") is True
          and _fp["slides"]["6"].get("focus") is True,
          str(_fp["slides"]))
    _fc = build_document(data, autoplay={
        "enabled": True, "defaultDuration": 2.0, "slideDelay": 1.5,
        "slides": {"4": {"focus": True}}})
    check("focus 配置注入页面", '"focus": true' in _fc)
    check("运行时支持轮流聚焦", "cfg.focus" in _rt and "runFocus" in _rt)
    check("运行时支持打开即自动播放",
          "AP.autoStart" in _rt and "startAutoplay()" in _rt)
    _nas = load_autoplay(_NS(no_autoplay=False, interval=2.0, slide_delay=1.5,
                             autoplay_config=None, no_auto_start=True))
    check("--no-auto-start 生效", _nas.get("autoStart") is False,
          str(_nas.get("autoStart")))

    # describe_steps 与实际渲染的步骤元素数一致（前后端规则不能漂移）
    _steps = describe_steps(data)
    check("describe_steps 覆盖每页", len(_steps) == len(slides),
          f"{len(_steps)} 页")
    check("每页至少 1 个步骤",
          all(len(r["steps"]) >= 1 for r in _steps),
          str([len(r["steps"]) for r in _steps]))

    # 前端 collectSteps 展开的容器类名，必须与 render.py 输出的容器对得上
    _containers = all(c in _rt for c in
                      (".grid", ".foldable", ".steps", ".toc-list"))
    check("前端 collectSteps 与渲染容器一致", _containers)
    check("播放逻辑含自动翻页与停止",
          "show(n + 1, 1)" in _rt and "stopAutoplay()" in _rt)
    check("支持按页配置 order/durations",
          "cfg.order" in _rt and "cfg.durations" in _rt)

    # --- 样式令牌与文档的一致性（防止漂移）---
    import re as _re
    _css = open(os.path.join(_base, "assets/theme.css"), encoding="utf-8").read()
    _doc = open(os.path.join(_base, "references/DESIGN_SYSTEM.md"),
                encoding="utf-8").read()

    _dark_blk, _light_blk = _css.split('html[data-theme="light"]', 1)
    _dark = dict(_re.findall(r"--([\w-]+):\s*([^;]+);", _dark_blk))
    _light = dict(_re.findall(r"--([\w-]+):\s*([^;]+);", _light_blk))

    # 颜色变量必须成对（字号令牌不随主题变，不参与对比）
    _dark_color = {k for k in _dark if not k.startswith("fs-")}
    check("双主题颜色变量成对", _dark_color == set(_light),
          f"dark {len(_dark_color)} / light {len(_light)}")

    # 主色值必须能在规范文档里找到（改了 CSS 忘了改文档就会报）
    _miss = [k for k in ("bg", "ink", "muted", "cyan", "violet",
                         "mint", "amber", "rose")
             if _dark[k].strip().lower() not in _doc.lower()]
    check("文档与 theme.css 色值一致", not _miss, f"不一致：{_miss}")

    # 字号必须全部走 token（只允许 token 定义行本身）
    _raw_fs = [l for l in _css.split("\n")
               if _re.search(r"font-size:\s*(clamp\(|[0-9]+px)", l)]
    check("字号全部 token 化", not _raw_fs, f"{len(_raw_fs)} 处裸字号")
    check("字号令牌在 :root 中定义",
          "--fs-h1:" in _css and "--fs-base:" in _css)

    # 代码里不允许泄漏内联样式或硬编码色值
    _leak = []
    for _f in ("render.py", "extract.py", "build_html.py"):
        _src = open(os.path.join(_base, "scripts", _f), encoding="utf-8").read()
        if 'style="' in _src or _re.search(r"#[0-9a-fA-F]{6}", _src):
            _leak.append(_f)
    check("代码无内联样式/硬编码色", not _leak, f"泄漏：{_leak}")

    passed = 0
    for name, ok, detail in results:
        print(("✓ " if ok else "✗ ") + name + (f"  [{detail}]" if detail else ""))
        if ok:
            passed += 1

    print(f"\n{passed}/{len(results)} 项通过")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
