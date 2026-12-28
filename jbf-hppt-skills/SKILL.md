---
name: jbf-hppt-skills
description: 把 PowerPoint（.pptx）转换成单文件、可翻页、可点击交互的 HTML 幻灯片，支持明暗双主题与移动端适配。当用户上传或指向 PPT 文件并希望得到网页版演示、可交互的在线幻灯片、手机可浏览的分享页，或提到"PPT 转 HTML""网页版 PPT""h5 演示"时使用。
compatibility: Requires Python 3.8+ and python-pptx. 离线可用，产物无外部依赖。
metadata:
  author: JBF
  version: "1.0"
  language: zh-CN
---

# JBF HPPT 设计专家

把一份 `.pptx` 转成**单文件 HTML 幻灯片**：可翻页、可点击交互、明暗双主题、
手机与桌面自适应。产物是把 CSS / JS / 图片全部内联的单个 `.html`，
双击即可放映，发给别人也不用带任何附件。

## 使用场景

- 把既有 PPT 变成网页版演示，脱离 Office 放映
- 手机、平板、微信里直接打开浏览
- 需要可点击交互（聚焦重点、跳转目录、放大图片）的汇报
- 对外分享一份"打开就能看"的链接式文件

## 快速开始

```bash
python scripts/build_html.py 演示.pptx                    # → 演示.html
python scripts/build_html.py 演示.pptx -o out.html
python scripts/build_html.py 演示.pptx --theme light      # 默认明亮主题
python scripts/build_html.py 演示.pptx --no-images        # 不嵌图片，体积更小
python scripts/build_html.py 演示.pptx --json             # 另存中间结构化数据

# 自动播放（默认启用，每步 2s）
python scripts/build_html.py 演示.pptx --interval 3 --slide-delay 2
python scripts/build_html.py 演示.pptx --dump-steps       # 打印每页步骤编号
python scripts/build_html.py 演示.pptx --autoplay-config ap.json  # 按页定制
python scripts/build_html.py 演示.pptx --focus-pages 4    # 该页卡片改为轮流聚焦
python scripts/build_html.py 演示.pptx --no-auto-start    # 打开时不自动开始
python scripts/build_html.py 演示.pptx --no-autoplay      # 关闭自动播放
```

无参数时输出与 pptx 同名的 `.html`。

## 工作流程（按序执行）

1. **读取**：确认 pptx 路径存在；损坏或非 pptx 时明确报错。
2. **提取**：`scripts/extract.py` 读每页 shape，过滤版面装饰，识别语义结构。
3. **渲染**：`scripts/render.py` 按页面类型选组件，产出 `<section class="slide">`。
4. **组装**：`scripts/build_html.py` 内联 `assets/theme.css` 与 `assets/runtime.js`。
5. **校验**：`scripts/self_test.py` 断言关键行为（改动后必跑）。
6. **反馈**：报告输出路径、页数、体积、页面类型分布。

## 产物特性

| 能力 | 说明 |
|---|---|
| 单文件自包含 | CSS / JS / 图片全内联，零外部请求，离线可播 |
| 翻页 | `←→` `空格` `PageUp/Down` `Home` `End`；点击左右空白区；触摸滑动；底部导航点 |
| 主题 | 暗色（品牌基调）/ 明亮双主题，`T` 键或右上角按钮切换，`localStorage` 记忆 |
| 点击交互 | 见下表 |
| 目录 | `O` 键或左下角按钮呼出全页目录，点击直达；TOC 页条目也可直接点击跳转 |
| 全屏 | `F` 键 |
| **自动播放** | **打开页面即自动轮播**，页内元素逐个出场，播完自动翻页；默认每步 2s、从左到右从上到下。`P` 暂停 |
| 响应式 | 手机单列、桌面多列网格；内容自动垂直居中且溢出可滚动 |
| 打印 | `@media print` 下逐页铺满 A4 横向，可直接打印或存 PDF |

### 点击交互清单

| 元素 | 点击效果 |
|---|---|
| 条目卡片 `.item` / 指标 `.metric` | 聚焦高亮，其余卡片淡化（再点取消） |
| 表格行 `tbody tr` | 该行高亮 |
| 目录条目 `.toc-entry` | 跳转到对应章节 |
| 图片 `figure img` | 灯箱放大，点击任意处关闭 |
| 「展开全部」按钮 | 条目超过 6 条时折叠，点击展开 |
| 左右空白区 | 上一页 / 下一页 |

## 自动播放

详见 [`references/AUTOPLAY.md`](references/AUTOPLAY.md)。要点：

- **默认开启且自动开始**：打开页面 0.8s 后自动轮播；每步 2s、从左到右从上到下
- 想手动控制：`--no-auto-start` 生成，或播放中按 `P` 暂停
- **播完自动翻页**，最后一页播完自动停止；暂停时元素全部恢复可见
- 静态查看不受影响，不点播放时元素照常显示
- 按页定制：`--dump-steps` 拿到步骤编号 → 写 JSON →
  `--autoplay-config ap.json`，可分别指定 `order` 与 `durations`
- **轮流聚焦**：`--focus-pages 4` 让该页卡片全部在场、依次高亮当前项

```json
{"slides": {"4": {"order": [0,2,1,3], "durations": [2,1.5,3,2]}}}
```

## 设计语言与样式定制

样式的**唯一数据源是 `assets/theme.css`**，规范说明是
[`references/DESIGN_SYSTEM.md`](references/DESIGN_SYSTEM.md)。
改风格只动 CSS，不用改 Python：

| 想改什么 | 改哪里 |
|---|---|
| 主色调 | `:root` 的 `--cyan` / `--violet` |
| 明亮主题配色 | `html[data-theme="light"]` 块 |
| 全部字号 | `:root` 的 `--fs-*` 令牌 |
| 组件样式 | 对应类名规则 |

约束由 `self_test.py` 强制：颜色只用 `var(--*)`、字号只用 `var(--fs-*)`、
两套主题变量必须成对、Python 里不允许内联 `style`。

视觉基调取自 `examples/测试智能体平台售前介绍-移动版.html`：

- 深色底 `#05080f` + 径向光晕；强调色青 `#22d3ee`、紫 `#a78bfa`
- 卡片化组件：`card` / `item` / `metric` / `step` / `tags` / `note`
- 字体：系统中文栈（PingFang SC / Microsoft YaHei），字号 `clamp()` 响应式
- 明亮主题通过 `html[data-theme="light"]` 覆盖 CSS 变量实现，整套组件自动适配

## 页面类型与提取规则

详细规则见 [`references/SLIDE_MAPPING.md`](references/SLIDE_MAPPING.md)，要点：

- **封面**：首块；主标题取最大字号，meta 取其余短文本。
- **目录页**：标题含「目录 / CONTENTS」；条目自动配对编号与标题。
- **章节页**：标题是编号（如 `01`）且其余为短标签。
- **内容页**：二级标题 + 导语 + 条目 / 步骤 / 表格 / 图片。
- **结束页**：标题为 `THANKS` / `谢谢` / `致谢`。
- **过滤**：页眉页脚、页码、股票代码、logo、整页背景、细长装饰条一律不进 HTML。

## 常见边界情况

- **pptx 损坏或非 pptx**：脚本打印 `解析失败：…` 并以退出码 2 结束。
- **装饰图被过滤**：logo、整页背景、贴边大图会被跳过（有意为之，避免 HTML 臃肿）。
  需要保留内容截图时不要传 `--no-images`。
- **条目过多**：超过 6 条自动折叠，可点击展开。
- **内容过长**：单页可纵向滚动，不会截断。
- **无 JavaScript 环境**：翻页与交互失效，但内容仍可阅读（`@media print` 亦然）。
- **主题闪烁**：`<head>` 内联极小脚本在样式前恢复 `localStorage` 主题。

## 自测

```bash
python scripts/self_test.py     # 60 项断言，不依赖外部 pptx
```

规范遵循 agentskills.io（`skills-ref validate`）。

## 文件结构

```
jbf-hppt-skills/
├── SKILL.md
├── assets/
│   ├── theme.css        # 双主题变量 + 组件样式 + 交互态
│   └── runtime.js       # 翻页 / 主题 / 聚焦 / 灯箱 / 目录
├── references/
│   ├── DESIGN_SYSTEM.md # 视觉规范
│   ├── SLIDE_MAPPING.md # 页面类型与提取规则
│   └── AUTOPLAY.md      # 自动播放与配置格式
├── scripts/
│   ├── extract.py       # pptx → 结构化数据
│   ├── render.py        # 结构化数据 → HTML 片段
│   ├── build_html.py    # CLI 主入口
│   └── self_test.py     # 自测
└── examples/
    ├── 测试智能体平台售前介绍-移动版.html   # 视觉参考样例（用户提供）
    └── 示例-交互式幻灯片.html              # 本技能生成的对照示例
```
