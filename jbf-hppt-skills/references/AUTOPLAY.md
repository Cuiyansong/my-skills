# 自动播放（Animations + Auto-advance）

模拟 PowerPoint 的「动画序列 + 自动换片」：页内元素按顺序逐个出现，
一页播完自动翻到下一页，直到最后一页停止。

## 1. 默认行为

生成时默认启用，无需额外参数：

| 项 | 默认值 | CLI 覆盖 |
|---|---|---|
| 打开页面后 | **自动开始播放**，无需点击 | `--no-auto-start` |
| 每个元素停留 | **2 秒** | `--interval 3` |
| 一页播完到下一页 | 1.5 秒 | `--slide-delay 1` |
| 元素出场顺序 | **从左到右、从上到下**（即渲染顺序） | 配置文件 `order` |
| 启用开关 | 启用 | `--no-autoplay` |

> 「从左到右、从上到下」不需要特殊计算：HTML 的元素顺序就是视觉顺序
> （网格按行优先排布），因此默认按 DOM 顺序播放即符合直觉。

## 2. 触发方式

**打开页面 0.8 秒后自动开始播放**（`autoStart: true`，默认）。
如果想手动控制，用 `--no-auto-start` 生成，或打开后按 `P` 暂停。

| 操作 | 效果 |
|---|---|
| （打开页面） | 自动从当前页开始轮播 |
| 点底部导航 `▶` / 按 `P` | 手动开始或暂停 |
| `--no-auto-start` | 打开时不自动开始，需点 ▶ |
| 播放中翻页（`←→`、点击、滑动） | 新页自动从第 1 步继续播 |
| 播放中再点 `▶`（已变 `⏸`） | 暂停，页内元素全部显示 |
| 最后一页播完 | 自动停止，按钮回到 `▶` |
| `--focus-pages` 指定的页 | 卡片改为「轮流聚焦」而非逐个出现，见 §6 |

**静态查看不受影响**：不点播放时，所有元素照常显示，自动播放只是多了一个能力。

## 3. 元素粒度（什么算“一个元素”）

与前端 `collectSteps()` 完全一致：

| 页面元素 | 算作 |
|---|---|
| 页头（编号 + 标题 + 导语） | 1 步 |
| 每个条目卡片 `.item` | 各 1 步 |
| 每个时间线节点 `.step` | 各 1 步 |
| 每个目录条目 `.toc-entry` | 各 1 步 |
| 表格 `.table-wrap` | 1 步 |
| 标签组 `.tags` | 1 步（整体） |
| 提示块 `.note` | 1 步 |
| 图片 `figure` | 1 步 |
| 折叠起来的 `.extra` 条目 | 跳过（不参与播放） |

## 4. 先查步骤编号

配置文件里用**从 0 开始的步骤序号**引用元素，先打印清单：

```bash
python scripts/build_html.py 演示.pptx --dump-steps
```

输出：

```
第 4 页「什么是 Pi」
  0  1.1 什么是 Pi          ← 页头
  1  适用场景
  2  使用方式
  3  应用构建

第 6 页「差异化定位」
  0  1.3 差异化定位
  1  表格（6 行）
```

## 5. 配置文件

JSON，通过 `--autoplay-config` 传入：

```json
{
  "defaultDuration": 2,
  "slideDelay": 1.5,
  "slides": {
    "4": { "order": [0, 2, 1, 3], "durations": [2, 1.5, 3, 2] },
    "6": [1, 4],
    "9": { "order": [1, 0] }
  }
}
```

| 字段 | 说明 |
|---|---|
| `defaultDuration` | 全局默认每步时长（秒），省略则用 `--interval` |
| `slideDelay` | 一页播完到下一页的等待（秒） |
| `autoStart` | 打开页面是否自动开始（默认 `true`） |
| `autoStartDelay` | 自动开始前的等待（秒，默认 0.8） |
| `slides."N"` | 第 N 页（1 开始）的配置，三种写法都支持 |
| └ `order` | 出场顺序，值是 `--dump-steps` 里的序号；省略 = 默认顺序 |
| └ `durations` | 与 **播放顺序**对应的时长数组；可只写前几项 |
| └ 纯数组简写 | `"6": [1, 4]` 等价于 `{"durations": [1, 4]}` |

**要点**：`durations[i]` 对应的是「第 i 个出场的元素」，不是元素的 DOM 序号。
所以 `order: [3, 2, 1, 0]` + `durations: [1, 2, 3, 4]` 表示
「先出 3 号停 1 秒，再出 2 号停 2 秒…」。

## 6. 轮流聚焦（focus 模式）

默认自动播放是「元素逐个出现并累积显示」。某页的卡片（`.item` / `.metric`）
可以改成**轮流聚焦**：卡片一开始就全部在场，然后依次高亮当前项、其余淡化。

```bash
python scripts/build_html.py 演示.pptx --focus-pages 4        # 第 4 页
python scripts/build_html.py 演示.pptx --focus-pages 4,6,9    # 多页
```

等价于配置文件：

```json
{"slides": {"4": {"focus": true}}}
```

**时序**（以第 4 页三张卡片为例）：

1. 页头淡入，停留 `defaultDuration`
2. 三张卡片同时出现在场上
3. 依次高亮：适用场景 → 使用方式 → 应用构建，每项停留 `durations[k]`
4. 全部高亮完毕后自动翻页

`focus` 也可用数组精确指定参与轮流聚焦的步骤序号：

```json
{"slides": {"4": {"focus": [1, 2, 3], "durations": [2, 1.5, 3]}}}
```

| 写法 | 含义 |
|---|---|
| `"focus": true` | 自动选中本页所有 `.item` / `.metric` 卡片 |
| `"focus": [1, 2, 3]` | 只让这些步骤参与（`--dump-steps` 的序号） |
| 省略 `focus` | 默认行为：逐个出现、累积显示 |

> **注意**：启用 `focus` 后，`durations` 对应的是 **focus 顺序**；
> 本页其余步骤（如页头）使用 `defaultDuration`。

聚焦态用的是与手动点击相同的 `.active` / `.spotlight` 样式，
所以播放中手动点卡片、或暂停后点卡片，行为一致。

## 7. 动画与样式

播放时给当前页加 `.steps-mode`，元素靠 `[data-step]` 控制：

```css
.slide.steps-mode [data-step]          { opacity: 0; transform: translateY(14px);
                                         transition: opacity .5s, transform .5s; }
.slide.steps-mode [data-step].shown    { opacity: 1; transform: none; }
.slide.steps-mode [data-step].step-current { box-shadow: 0 0 0 1px var(--hl-line); }
```

- 淡入本身固定 0.5s；`--interval` / `durations` 控制的是**停留时长**
- 退出播放会移除 `.steps-mode`，所有元素立刻恢复显示
- 暂停不清除已出场的元素，只冻结节奏
- 想改淡入时长，改 `assets/theme.css` 里那两行 `transition`

## 8. 示例

```bash
# 默认（每步 2s）
python scripts/build_html.py 演示.pptx -o 演示.html

# 全局 3 秒一步，播完等 2 秒再翻页
python scripts/build_html.py 演示.pptx --interval 3 --slide-delay 2

# 第 4 页反序播放、每步 1 秒；第 6 页第一个元素停 4 秒
cat > ap.json <<'EOF'
{ "slides": { "4": {"order": [3,2,1,0], "durations": [1,1,1,1]},
              "6": [4] } }
EOF
python scripts/build_html.py 演示.pptx --autoplay-config ap.json

# 第 4 页的卡片改为轮流聚焦
python scripts/build_html.py 演示.pptx --focus-pages 4

# 不自动开始（打开后需点 ▶）
python scripts/build_html.py 演示.pptx --no-auto-start

# 关闭自动播放（不生成播放按钮）
python scripts/build_html.py 演示.pptx --no-autoplay
```

## 9. 已知局限

- 只支持「出现」这一种动画（淡入 + 上移）；不支持飞入、缩放、路径动画。
- 表格按整块出现，不支持逐行动画。
- 折叠的长列表（> 6 条）只播前 6 条，其余需手动点「展开全部」。
- 播放不依赖 `requestAnimationFrame`，页面切到后台时浏览器会降低定时器精度，
  切回后节奏可能略有累积偏差。
