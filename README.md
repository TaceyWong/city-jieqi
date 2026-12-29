<div align="center">

# 🌿 城市二十四节气 · City Jieqi

### 给我一个城市名，让这座城过一年。

从立春到大寒，二十四节气依次走过：春天看发芽开花，夏天看生长雨水，秋天看收获落叶，冬天看降雪收藏。每个节气一个镜头，配原创音乐，生成一条城市短片。

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](requirements.txt)
[![Agent Skill](https://img.shields.io/badge/Agent-Skill-purple.svg)](SKILL.md)
[![Output](https://img.shields.io/badge/Output-1920%C3%971080%20%C2%B7%2030fps-orange.svg)](#呈现方式)

<table>
  <tr>
    <td align="center"><img src="examples/kaifeng/00.png" width="220" alt="立春 · 盘鼓迎春"><br><sub>立春 · 盘鼓迎春</sub></td>
    <td align="center"><img src="examples/kaifeng/06.png" width="220" alt="立夏 · 豫东麦浪"><br><sub>立夏 · 豫东麦浪</sub></td>
    <td align="center"><img src="examples/kaifeng/12.png" width="220" alt="立秋 · 鲤鱼焙面"><br><sub>立秋 · 鲤鱼焙面</sub></td>
    <td align="center"><img src="examples/kaifeng/18.png" width="220" alt="立冬 · 桶子鸡香"><br><sub>立冬 · 桶子鸡香</sub></td>
  </tr>
</table>

<video src="https://github.com/TaceyWong/city-jieqi/raw/main/examples/kaifeng/%E5%BC%80%E5%B0%81%E4%BA%8C%E5%8D%81%E5%9B%9B%E8%8A%82%E6%B0%94.mp4" controls width="720"></video>

<sub>样片《开封二十四节气》成片 · 分镜为 AI 艺术化重构，非实拍 · 工程见 <a href="examples/kaifeng/">examples/kaifeng/</a></sub>

</div>

---

这是一个面向 AI Agent 的视频制作 Skill。输入城市名，Agent 会查证当地意象、按太阳黄经算出当年 24 个节气的准确日期、设计二十四个镜头，配合原创音乐生成成片。

> **灵感来源**：沐阳的样片（[X 帖子](https://x.com/yyyole/status/2137054328204775672)），约 21.5 秒，暗色电影感年轮表盘。本 Skill 的表盘、节奏与指针均按该样片 10fps 逐帧实测还原。结构仿照城市十二时辰 skill。样片本身是沐阳的作品，不包含在本仓库中。

## ✨ 呈现方式

| 要素 | 设计 |
|---|---|
| 🕰️ **年轮表盘** | 暗色电影感，每圈只排 12 个节气名、30 度一格，立春 / 立秋在正上方；针转两圈，前半圈春夏 12 节，后半圈秋冬 12 节，标签在 10.8 秒处（快扫版）切换 |
| ⏸️ **停顿 + 快扫** | 每个节气停留约 0.9 秒：前 0.7 秒针和画面静止，后 0.2 秒针快速扫 30 度到下一节（ease-out，起步快）。画面中央是自然微距 / 航拍场景 |
| 💡 **光束指针** | 指针是一道细亮光束，不是物件本身：芯线 3–4 像素近白高亮 + 两层模糊光晕 + 表心亮点，从表心出发直指当节标签、伸到表盘外，是全画面最亮的东西；颜色按节取自物件 / 场景光色，每节不同；亮度刚到达时最亮、停顿段内缓慢衰减；快扫时拖 3–4 道递减透明度的扇形残影。场景里的天然线性物体与光束同轴，光束沿着它走 |
| 🌑 **几何冻结 + 暗切** | 停顿段几何冻结：缩放、亮度、扭曲、标签大小、文案位置全部冻住，只有蒸汽 / 水面 / 粒子等环境特效可以继续动。快扫窗口里场景先暗到约 15% 亮度、再切到下一节画面——暗切，不交叉淡化、不整幅旋转 |
| 🥁 **原创配乐** | 本地代码合成（numpy Karplus-Strong 拨弦五声音阶 + 正弦低音 + 底鼓重音，不调用付费服务）。默认 120 BPM、4/4 拍，底鼓遵循背景音的重拍网格，只留 5 记：0、6、10、16、20 秒 |
| 🎬 **成片规格** | 默认快扫版约 21.6 秒（24 × 0.9 秒，648 帧），另有慢版 48 秒（24 × 2 秒，1440 帧）可选，由 city.json 的 pace 切换。成片 1920×1080、30fps、H.264 + AAC |

## 🚀 怎么用

将本仓库放入支持 `SKILL.md` 的 Agent 技能目录，保留 `scripts/`。也可以直接将本仓库交给支持执行脚本的 Agent，请它按 [SKILL.md](SKILL.md) 操作。

选中 **城市二十四节气** 后，输入一个城市名即可。

```text
郑州
```

也可以指定偏好。

```text
濮阳，突出黄河文化、杂技和街巷里的日常生活。
```

Agent 需要能够检索资料、生成图像和音乐、执行 Python 与 FFmpeg。相关服务的账号、权限和费用由使用者自行管理。源码不包含模型、密钥或在线服务额度。

默认交付一条带声 MP4 和一个可编辑的工程包。工程中保留分镜、素材、音乐、预览和渲染代码，可单独修改某个节气。

## 🏮 样片工程：开封

[`examples/kaifeng/`](examples/kaifeng/) 是一座完整做完的样片工程：24 幅分镜图、`city.json`（意象、轴线、光色）、`board.json`（渲染板）、`master.wav`（配乐）、成片 `开封二十四节气.mp4`、制作记录 `NOTES.md`。

<details>
<summary><b>24 个意象</b>（全部开封本地、当季真实可见）— 点击展开</summary>

| 春 | 夏 | 秋 | 冬 |
|---|---|---|---|
| 立春 · 盘鼓迎春 | 立夏 · 豫东麦浪 | 立秋 · 鲤鱼焙面 | 立冬 · 桶子鸡香 |
| 雨水 · 杏花春雨 | 小满 · 蒜薹挺立 | 处暑 · 御河游船 | 小雪 · 羊肉暖汤 |
| 惊蛰 · 汴河垂柳 | 芒种 · 潘杨荷花 | 白露 · 汴绣金针 | 大雪 · 龙亭飞雪 |
| 春分 · 州桥遗址 | 夏至 · 万岁铁花 | 秋分 · 铁塔秋色 | 冬至 · 饺子 |
| 清明 · 宋室风筝 | 小暑 · 汴梁西瓜 | 寒露 · 龙亭金菊 | 小寒 · 杏仁香茶 |
| 谷雨 · 灌汤小笼 | 大暑 · 鼓楼夜市 | 霜降 · 城墙落叶 | 大寒 · 木版年画 |

</details>

> 画面为 AI 艺术化重构，非实拍；冬至饺子是北方普遍习俗，非开封独有；大雪龙亭飞雪属艺术化呈现。

## 🔄 换一座城，哪些东西会跟着变？

- **选景**　从约 40 个候选中，按地方辨识度、季节合理性选 24 个，覆盖至少六类。优先核对文旅资料、博物馆和非遗名录。
- **节气日期**　按太阳黄经计算：立春 315 度起，每 15 度一个节气，当年立春约在 2 月 4 日、冬至约在 12 月 21 日或 22 日，不同年份差一两天，不要套固定日期。南半球季节相反。
- **指针**　每圈 12 节、30 度一格。每幅图用两个点描述实物的轴线（表心 + 轴上第二点），渲染器将它对准刻度；光束沿着这条轴走。人物和建筑优先按目标方向构图。axis 必须按生成好的实图逐张目视实测，不得沿用模板默认值。
- **声音**　默认 120 BPM、4/4 拍。底鼓必须落在音乐重拍（小节开头）上，见 SKILL.md 的鼓点规则；慢版每两秒切换一个节气。
- **检查**　分别输出无表盘的景物图和带表盘的成片预览，检查方向、穿模、文字与遮挡；成片必须加验停顿 + 快扫的节奏（停顿段帧差 < 2、快扫段 > 8）、24 节光束核对、至少 2 处过渡确认。

## ⚖️ 与十二时辰版的区别

| | 城市十二时辰 | 城市二十四节气 |
|---|---|---|
| 时间跨度 | 一座城的一天 | 一座城的一年 |
| 镜头数 | 12 个时辰 | 24 个节气 |
| 表盘 | 亮底时钟盘，一圈 12 名 | 暗色年轮盘，两圈各 12 名 |
| 每格角度 | 30 度 | 30 度（每圈 12 节） |
| 默认时长 | 24 秒（每时辰 2 秒） | 约 21.6 秒（每节气 0.9 秒），慢版 48 秒 |
| 指针 | 桥、竹竿、筷子等人工器物 | 细亮光束，颜色按节取自物件 / 场景 |
| 日期 | 一天内的 12 个时段 | 按太阳黄经算出的 24 个节气日期 |
| 选景 | 约 20 候选选 12 | 约 40 候选选 24，至少六类 |

## 🛠️ 本地开发与渲染

脚本负责计算、校验、预览和编码。查证、选景、图像和配乐由 Agent 配合生成工具完成。单独运行初始化命令只会生成分镜模板。

准备 Python 3.10+、带 libx264 和 AAC 的 FFmpeg、ffprobe 及 Noto Serif CJK Bold 中文字体。在仓库根目录运行以下命令。

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests
S="$PWD"
mkdir -p work/zhengzhou
cd work/zhengzhou
python "$S/scripts/plan.py" 郑州
```

核对当年 24 节气日期表：

```bash
python "$S/scripts/plan.py" --terms 2026
```

在 `city.json` 中填入城市经纬度、时区和年份，运行下列命令查看各节气光线。

```bash
python "$S/scripts/plan.py" --light
```

按 [制作规则](SKILL.md) 完成 24 项分镜，放入对应图片与 `master.wav`（可用 `python "$S/scripts/compose_music.py" --pace fast` 本地合成）。每次修改配置后都要更新 `board.json`。

```bash
python "$S/scripts/plan.py"
python "$S/scripts/beats.py"
python "$S/scripts/render.py" preview
python "$S/scripts/render.py" inspect 5
python "$S/scripts/render.py" movie
python "$S/scripts/render.py" pack
```

- `preview` 输出 `clean.jpg` 和 `check.jpg`。索引从 0 开始，`inspect 5` 检查惊蛰（第 6 个节气）的开头、中间和结尾。
- `beats.py` 打印建议的 `cuts`。试听后可将 25 个帧号写入配置顶层，首尾固定为 0 和总帧（快扫版 648，慢版 1440）。
- 字体路径不同可设置环境变量 `FONT`。集合字体用 `FONT_INDEX` 选择字形，默认 Noto Serif CJK TTC 的简体中文索引为 2。

## 📁 仓库结构

```text
city-jieqi/
├── SKILL.md                 # 制作规则（Agent 入口）
├── scripts/
│   ├── plan.py              # 节气日期、光线、分镜校验
│   ├── beats.py             # 鼓点 / 切点校验
│   ├── render.py            # 预览、检查、成片、打包
│   └── compose_music.py     # 本地合成配乐
├── tests/test_jieqi.py      # 单元测试
├── requirements.txt
└── examples/kaifeng/        # 开封样片工程（24 图 + 成片 + 记录）
```

## 📄 许可

[MIT](LICENSE) 适用于本项目的代码、技能指令和文档。生成新作品时请遵守所用工具与素材的许可。

<div align="center">
<sub>一座城，一年，二十四节气。🌱☀️🍂❄️</sub>
</div>
