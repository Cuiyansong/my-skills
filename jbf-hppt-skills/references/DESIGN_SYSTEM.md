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

背景光晕用 `--glow-1` / `--glow-2` 两个径向渐变，位于 `.bg`，随主题变淡。

## 2. 字体与字号

- 字体栈：`-apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif`
- 行高：正文 `1.7`，标题 `1.16 ~ 1.3`
- 字号全部使用 `clamp()`，随视口连续缩放：

| 元素 | 字号 |
|---|---|
| `h1`（封面） | `clamp(28px, 4.6vw, 54px)` |
| `h2`（页标题） | `clamp(22px, 2.6vw, 34px)` |
| `h3` | `clamp(16px, 1.5vw, 19px)` |
| `.lead` 导语 | `clamp(15px, 1.3vw, 18px)` |
| `p` 正文 | `clamp(14px, 1.15vw, 16px)` |
| `.kicker` / `.badge` | `12px` |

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

## 7. 可访问性

- 所有图标按钮带 `aria-label`
- 键盘可达：`←→` `空格` `Home` `End` `T` `O` `F` `Esc`
- `prefers-reduced-motion: reduce` 时关闭过渡动画
- 主题切换值写入 `localStorage`，并在 `<head>` 内联脚本中抢先恢复，避免闪烁
