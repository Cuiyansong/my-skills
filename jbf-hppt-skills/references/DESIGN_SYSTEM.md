# 设计系统

> 视觉基调提取自 `examples/测试智能体平台售前介绍-移动版.html`。
> 所有样式集中在 `assets/theme.css`，生成时整体内联进 HTML。

## 1. 颜色变量

主题通过 `html[data-theme]` 切换，组件只引用变量，因此换主题无需改样式。

| 变量 | 暗色（默认） | 明亮 | 用途 |
|---|---|---|---|
| `--bg` | `#05080f` | `#f5f8fd` | 页面底色 |
| `--ink` | `#e6edf7` | `#0f172a` | 主文字 |
| `--muted` | `#9aa8bd` | `#526078` | 次级文字 |
| `--cyan` | `#22d3ee` | `#0e7490` | 主强调色 |
| `--violet` | `#a78bfa` | `#6d28d9` | 次强调色 |
| `--mint` | `#34d399` | `#047857` | 成功/正向 |
| `--amber` | `#fbbf24` | `#b45309` | 警示 |
| `--rose` | `#fb7185` | `#be123c` | 负向 |
| `--line` | `rgba(148,163,184,.16)` | `rgba(15,23,42,.12)` | 描边 |
| `--card` | `rgba(15,25,48,.72)` | `rgba(255,255,255,.88)` | 卡片底 |
| `--hl-bg` / `--hl-line` | 青色低透明 | 深青低透明 | 高亮底/边 |
| `--card-solid` | `#0f1930` | `#ffffff` | 不透明卡片底 |
| `--glow-1` / `--glow-2` | 蓝/紫低透明 | 淡青/淡紫 | 背景径向光晕 |
| `--shadow` | 黑色 45% | 深蓝 12% | 卡片阴影 |
| `--scrim` | 深黑 82% | 浅灰 90% | 遮罩层（目录/灯箱）|

> 颜色全量定义在 `assets/theme.css` 的 `:root` 与 `html[data-theme="light"]`
> 两个块里，两者变量名一一对应（共 17 个）。`self_test.py` 会断言这一点，
> 并校验本表里的色值是否与 CSS 一致——避免改了 CSS 忘了改文档。

背景光晕用 `--glow-1` / `--glow-2` 两个径向渐变，位于 `.bg`，随主题变淡。

## 2. 字体与字号

- 字体栈：`-apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif`
- 行高：正文 `1.7`，标题 `1.16 ~ 1.3`
- 字号全部 token 化（`--fs-*`），定义在 `theme.css` 的 `:root`，
  规则里只用 `var(--fs-*)`，不再写裸 `px` / `clamp()`。

| Token | 值 | 用于 |
|---|---|---|
| `--fs-2xs` | `11px` | `.kbd` |
| `--fs-xs` | `12px` | `.kicker` `.badge` `.counter` `figcaption` |
| `--fs-sm` | `clamp(12px, 1vw, 13px)` | `.tags span` `.nav button` `.fold-more` |
| `--fs-cap` | `clamp(12px, 1vw, 14px)` | `.metric p` |
| `--fs-base` | `clamp(13px, 1.05vw, 15px)` | `p` `.item p` `.step p` `table` |
| `--fs-toc` | `clamp(14px, 1.2vw, 16px)` | `.toc-entry` `.outline li` |
| `--fs-item` | `clamp(15px, 1.3vw, 17px)` | `.item b` `.step b` |
| `--fs-lead` | `clamp(15px, 1.3vw, 18px)` | `.lead` |
| `--fs-icon` | `16px` | `.theme-btn` 图标 |
| `--fs-h3` | `clamp(16px, 1.5vw, 19px)` | `h3` |
| `--fs-metric` | `clamp(20px, 2.2vw, 28px)` | `.metric b` |
| `--fs-h2` | `clamp(22px, 2.6vw, 34px)` | `h2` |
| `--fs-section-title` | `clamp(24px, 3.2vw, 40px)` | `.section-title` |
| `--fs-h1` | `clamp(28px, 4.6vw, 54px)` | `h1` |
| `--fs-section` | `clamp(52px, 9vw, 120px)` | `.section-num` |

> 字号令牌只定义在 `:root`（不随主题变），因此不需在 `light` 块重复。

## 3. 间距与圆角

- 幻灯片内边距：`clamp(22px, 4.4vh, 54px)` 上，`clamp(18px, 4.6vw, 68px)` 左右，
  底部 `clamp(64px, 8vh, 92px)`（给固定导航留位）
- 内容最大宽度 `1180px`，超出即居中
- 圆角：卡片 `16px`，条目 `14px`，胶囊 `999px`
- 网格间距 `14px`；间距随内容用 `gap`，不使用 margin 堆叠

## 4. 组件

| 类名 | 结构 | 用途 |
|---|---|---|
| `.card` | 容器 | 大块内容容器（毛玻璃 + 阴影） |
| `.item` | `<b>` + `<p>` | 条目卡片，可点击聚焦 |
| `.metric` | `<b>` + `<p>` | 数字/关键词指标 |
| `.steps` > `.step` | 多行 | 流程时间线（左侧竖线 + 圆点） |
| `.tags` > `span` | 多行 | 标签胶囊 |
| `.note` | `<p>` | 强调提示块（原段落块） |
| `.badge` / `.kicker` | 文本 | 徽标 / 页眉编号 |
| `.grid.g1 ~ .g4` | 网格 | 1~4 列（`<720px` 强制单列） |
| `.toc-list` > `.toc-entry` | 按钮 | 可点击目录条目 |
| `.table-wrap` > `table` | 表格 | 首行 `<th>`，行可点击高亮 |
| `figure` > `img` | 图片 | 点击进灯箱 |

### 交互态

- `.item.active` / `.metric.active`：青色描边 + 光晕 + 上浮 2px
- `.slide.spotlight`：非 active 的同级卡片降到 `opacity: .34`
- `tbody tr.active`：行高亮 + 左侧 3px 竖条
- `.extra`：被折叠的多余条目（`.foldable:not(.fold-open)` 时隐藏）

## 5. 布局规则

- 每页是一个 `.slide`（`position: absolute; inset: 0`），靠 `.on` 类切换
- 翻页过渡：`opacity` + `translateY(14px)`，`0.34s ease`
- **安全垂直居中**：`.slide > *:first-child { margin-top: auto }` 与
  `:last-child { margin-bottom: auto }`。内容少时居中，内容多时 `auto` 退化为 0，
  不会裁掉顶部——比 `justify-content: center` 安全
- 单页内容超出视口时 `.slide` 纵向滚动，`overscroll-behavior: contain`

## 6. 固定 UI

| 元素 | 位置 | 说明 |
|---|---|---|
| `.progress` | 顶部 | 线性进度条，宽度 = 当前页/总页数 |
| `.theme-btn` | 右上 | ☀/☾ 主题切换，hover 旋转 18° |
| `.outline-btn` | 左下 | 呼出目录面板 |
| `.nav` | 底部居中 | `‹` 圆点列 `›`；圆点已读为 `done`、当前为 `on` |
| `.counter` | 右下 | `3 / 25` 等宽字体 |
| `.hint` | 底部上方 | 操作提示，5 秒后淡出 |
| `.outline` | 全屏遮罩 | 目录面板，`⌘` 点击条目跳页 |
| `.lightbox` | 全屏遮罩 | 图片放大查看 |

`@media print` 会隐藏以上全部固定 UI，并按页输出。

## 7. 如何改风格（单一数据源）

改样式**只需动 `assets/theme.css`**，不用碰 Python：

| 想改什么 | 改哪里 | 影响范围 |
|---|---|---|
| 主色调 | `:root` 的 `--cyan` / `--violet` | 全部强调色、高亮、进度条 |
| 明亮主题配色 | `html[data-theme="light"]` 块 | 切到明亮主题时 |
| 文字层级 | `:root` 的 `--fs-*` | 全部字号（响应式自动跟随）|
| 卡片圆角/描边 | `.card` `.item` 的 `border-radius` / `border` | 对应组件 |
| 版心宽度与内边距 | `.slide` 的 `padding` 与 `max-width` | 全部页面 |

约束（由 `self_test.py` 强制）：

1. 颜色只能用 `var(--*)`，**不允许**在 Python 里写 `#RRGGBB`。
2. 字号只能用 `var(--fs-*)`，**不允许**在规则里写裸 `px` / `clamp()`。
3. 两套主题的颜色变量必须成对（同名）。
4. 布局样式必须留在 CSS，**不允许**在 `render.py` 写内联 `style="…"`。

## 8. 可访问性

- 所有图标按钮带 `aria-label`
- 键盘可达：`←→` `空格` `Home` `End` `T` `O` `F` `Esc`
- `prefers-reduced-motion: reduce` 时关闭过渡动画
- 主题切换值写入 `localStorage`，并在 `<head>` 内联脚本中抢先恢复，避免闪烁
