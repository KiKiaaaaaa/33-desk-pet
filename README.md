# 鸽的桌宠 · v2.0 换装面板版

![鸽的桌宠 v2.0 版本更新（上）](docs/update_v2_p1.png)

![鸽的桌宠 v2.0 版本更新（下）](docs/update_v2_p2.png)

> 一只住在桌面上的小家伙 —— macOS + Windows 桌面宠物。
> 开源、免费，**仅限非商业用途（禁止任何盈利使用）**。

上一版（v1.0.2，2026-12-30 上传）的换装还是右键五级文字菜单；**v2.0（2027-01-02）**把换装整个换成了一块居中的**单品切图面板**，并新增「抱抱」彩蛋、静置睡觉表情、一套新素材和一批手感修复。**macOS 与 Windows 同步更新到 v2.0**：`pet_mac.py` 原生 Cocoa 版，`pet_win.py` 在 v1.0.2 修复版（单实例、缩放后事件不丢、高 DPI、菜单回调等）基础上用 tkinter 移植了全部新功能。

## 对比 v1.0.2：这次改了什么

| | v1.0.2（上次上传 · 12.30） | v2.0（本次 · 01.02） |
| --- | --- | --- |
| 换装入场 | 右键 → 装扮 → 衣服 / 裤子 / 鞋子 / 眼罩 / 手持物，五级文字子菜单 | 右键首项 **「换个装扮」** → 弹出居中面板，顶部胶囊切换 5 个分类 |
| 装扮呈现 | 文字列表，看不到单品样子，选完才看到效果 | **单品切图网格**，点一下立刻换上；选中卡片紫边高亮 + 右上圆点，底部显示「当前：…」 |
| 上衣 · 短裤 | 黑短裤；TEC 队服立绘袖长有长有短 | **绿短裤**（绿色网眼 + 黄色 GH 刺绣）；白衬衫 / TEC / 4AM / 保安服换官方切图；TEC 统一长袖 |
| 单击桌宠 | 只有保安服有反应：掏出麦克风表演 5 秒 | 保安服＝麦克风彩蛋；白衬衫 + 黑长裤 + 茄子眼罩＝**4 秒抱抱动画 + 专属音频** |
| 静置时 | 一直睁着眼 | 鼠标 **5 分钟**没动 → 自动换成睡觉表情，只换脸不换装，鼠标一动就醒 |
| 声音 · 手感 | 旧喝水提示音 | 喝水提醒换成「**鸟语花香**」；面板整面可拖、不抖，分类文字居中 |
| 名字 · 配置 | 33桌宠，配置存在「33桌宠」目录 | 改名「**鸽的桌宠**」，首次启动**自动沿用旧配置**（装扮 / 位置 / 大小 / 提醒） |

### 可视化换装面板

- 只从右键菜单首项 **「换个装扮」** 进入（单击桌宠不再弹窗，保安服单击仍是麦克风彩蛋）。
- 面板打开时位于**屏幕正中**，固定 **560×566**，切换分类不改变大小和位置；按住标题栏、空白处或任意卡片都能把它**拖到任意位置**，轻点卡片才算选中。
- 面板里只展示每个分类自己的**单品切图**（11 件，透明底 PNG），不拿角色上身做预览；「不穿 / 不戴 / 空手」用虚线圆占位卡片表示。
- 分类胶囊：**衣服 / 裤子 / 鞋子 / 眼罩 / 手持物**（没有「全部」）。当前选中项紫边高亮 + 右上角圆点 + 底部「当前：白衬衫·茄子」。
- **保安服**是一体装：选中后其余分类不标选中，底部「当前」区多一行紫色提示 `保安服状态下不可选择其他装扮，点一下桌宠有彩蛋`；再从其他分类点选单品，会自动回到白衬衫默认造型。
- 配色取自 IP 本身：眼罩紫 `#9B7EDE` 为主色、发色深墨 `#2B2A3A` 为文字色、淡紫 `#F1EDFB` 为次级底色。

### 抱抱彩蛋

当造型是 **白衬衫 + 黑长裤 + 茄子眼罩**（鞋子、手持物不限）时，**单击桌宠**播放 4 秒「抱抱」动画（张开双臂，96 帧 @24fps，`assets/anim/hug/`），动画播到 **第 0.9 秒**（`HUG_AUDIO_AT`）时开始播放专属音频（macOS `assets/audio/hug.m4a` / Windows `assets/audio/hug.wav`，即 `3宝音频.m4a`，约 2.2s）。动画结束后淡回静态立绘（macOS 0.24s 淡入，Windows 直接回到立绘）；按住拖动不会触发，切装扮 / 喝水提醒会中止，再点一次从头重播。

### 静置睡觉表情

**桌面鼠标连续 5 分钟没有移动**（每帧采样全局鼠标，位移 > 0.8pt 才算有动作）后，桌宠自动换成**睡觉表情**：闭眼、腮红、小 o 嘴；**只换脸部内容**，当前造型的衣服 / 裤子 / 眼罩 / 手持物 / 发型保持原样。鼠标一动立刻恢复正常表情；抱抱 / 麦克风彩蛋 / 拖动 / 面板打开期间会顺延。

- 立绘：`assets/looks_sleep/<look_key>.png`，109 套（含保安服）每套一张，画布 1024×1536 与 `looks_v4` 对齐，按同一 `look_key` 取图。
- 生成脚本：`tools/make_sleep_looks.py`（参考图 `IMG_2134.JPG` 与基准立绘求差得脸部掩膜 → ECC 配准 → 邻域容差判断遮挡 → 肤色增益贴回；被手持物 / 镜框挡住的像素保留原样），`looks_v4/` 原图未动。

### 新素材与立绘同步

- 上衣与保安服：`assets/pieces/tops/` 的 **白衬衫 / TEC 队服 / 4AM 队服** 与 `sets/保安套装.png` 换成官方切图。
- 短裤：立绘与单品里的「黑短裤」全部改为 **绿短裤**（亮绿网眼、绿抽绳、黑织唛、黄 GH 刺绣）；面板标签改为「绿短裤」（内部键名仍为 `black_shorts`）。
- TEC 队服：36 张 TEC 立绘袖子统一为**长袖**（原 24 张短袖立绘补齐袖子）。
- 同步范围：`assets/looks_v4/` 54 张绿短裤立绘、36 张 TEC 长袖、`assets/thumbs/` 缩略图；详见 `assets/pieces/README.md`。
- 音频：macOS 用 `water.m4a` / `mic.m4a` / `hug.m4a`；Windows 用 `water.wav`（新版「鸟语花香」，2.99s）/ `mic.wav` / `hug.wav`（2.22s），均已在 `assets/audio/` 内。

### 体验与修复

- 拖动面板时内容不再抖动：窗口原点四舍五入到整点 + 0.75pt 滞回（`SmoothDrag`，macOS）；拖动期间冻结卡片悬停并移除工具提示；Windows 同样以 4px 阈值区分拖动与点击。
- 分类胶囊文字在胶囊内水平 + 垂直居中；右键菜单首项改为「换个装扮」。
- 应用改名「**鸽的桌宠**」（macOS `鸽的桌宠.app`、菜单「退出 鸽的桌宠」）；配置目录迁到 `~/Library/Application Support/鸽的桌宠/`（macOS）与 `%APPDATA%\鸽的桌宠\`（Windows），首次启动依次查找旧配置 `33桌宠·换装版`、`33桌宠`（v1.0.2），复制沿用。
- 喝水提醒音效换成 `鸟语花香`，与抱抱音频分开。
- 保留全部原有功能：喝水提醒、保安服麦克风彩蛋、呼吸 / 摇晃 / 跳跃小动作、拖动、气泡跟随、三档大小、右键退出。
- Windows 版保留 v1.0.2 的全部修复：单实例检测、调整大小不销毁画布（事件绑顶层窗口）、高 DPI 定位、拖出屏幕自动拉回、素材缺失提示、`error.log`、菜单回调 `defer` 等。

## 截图

| 换装面板 · 衣服 | 换装面板 · 裤子 | 换装面板 · 保安服提示 |
| --- | --- | --- |
| <img src="docs/shots/panel-outfit.png" width="300"> | <img src="docs/shots/panel-pants.png" width="300"> | <img src="docs/shots/panel-guard.png" width="300"> |

| 保安服（单击 → 麦克风彩蛋） | 抱抱彩蛋（白衬衫 + 黑长裤 + 茄子眼罩） | 静置 5 分钟 · 睡觉脸 | 睡觉表情对比（睁眼 / 闭眼） |
| --- | --- | --- | --- |
| <img src="docs/shots/pet.png" width="130"> | <img src="docs/shots/pet-hug.png" width="130"> | <img src="docs/shots/pet-sleep.png" width="130"> | <img src="docs/sleep_preview.png" width="420"> |

## 下载与更新

前往 [**Releases**](https://github.com/KiKiaaaaaa/33-desk-pet/releases) 下载最新 **v2.0**：

| 平台 | 文件 | 说明 |
| --- | --- | --- |
| macOS | `33pet-macos.zip` | 解压得到 `鸽的桌宠.app`，拖进「应用程序」 |
| Windows | `33pet-setup.exe` / `33pet.exe` | 安装包（可建桌面快捷方式）/ 绿色单文件版 |

- **从 v1.0.2 更新**：右键旧桌宠 → 退出 → macOS 用新 `鸽的桌宠.app` 替换旧应用；Windows 运行新版安装包（或替换 `33pet.exe`）→ 打开即用，原装扮 / 位置 / 大小 / 喝水提醒会自动沿用。
- macOS 首次打开若提示「无法验证开发者」：右键 App → 打开；或到「系统设置 → 隐私与安全性 → 仍要打开」。
- Windows 首次运行如被 SmartScreen 拦截：点「更多信息 → 仍要运行」。
- Windows 构建产物由 GitHub Actions 在 Windows / macOS runner 上自动打包（见 `.github/workflows/build.yml`），打包脚本整目录带入 `assets/`。

## 使用方法

- **拖动**：按住桌宠拖到桌面任意位置（位置会被记住）。
- **右键菜单**：
  - **换个装扮** → 打开换装面板（顶部胶囊切分类，点卡片即换，整面可拖，右上角 × 关闭）
  - 喝水提醒 → 关闭 / 每30分钟 / 每1小时 / 每2小时（到点跳一下 + 气泡 + 提示音）
  - 调整大小 → 小 / 标准 / 大
  - 退出 鸽的桌宠
- **单击桌宠**：保安服 → 麦克风彩蛋（5 秒）；白衬衫 + 黑长裤 + 茄子眼罩 → 抱抱动画；其他造型无反应。
- **静置**：鼠标 5 分钟不动 → 自动换成睡觉表情；鼠标一动立刻醒。
- **气泡**：出现气泡时拖动桌宠，气泡会跟着一起走。

## 更新日志

### v2.0 · 2027-01-02（macOS + Windows 换装面板版）

**新增**

- 可视化换装面板：右键首项「换个装扮」，居中弹出 560×566 固定面板；单品切图网格、5 个分类胶囊、紫边高亮 + 圆点 + 底部当前装扮；整面可拖、轻点选中；保安服状态底部多一行紫色提示。
- 新素材：白衬衫 / TEC 队服 / 4AM 队服 / 保安服换官方切图；黑短裤 → 绿短裤（网眼 + GH 刺绣）；TEC 36 张立绘统一长袖；109 套立绘与缩略图同步。
- 抱抱彩蛋：白衬衫 + 黑长裤 + 茄子眼罩单击播放 4 秒抱抱动画（96 帧 @24fps），第 0.9 秒起播专属音频。
- 静置睡觉表情：鼠标 5 分钟不动自动换睡觉脸（闭眼 + 腮红 + 小 o 嘴），只换脸不换装，109 套睡觉立绘；鼠标一动即醒。
- **Windows 版同步 v2.0**：`pet_win.py` 基于 v1.0.2 修复版移植以上全部内容——Tk Canvas 自绘换装面板（像素字号、高 DPI 不挤版）、抱抱动画与 `hug.wav`（0.9s 起播）、静置睡觉（`winfo_pointerxy` 采样）、新版 `water.wav`、配置目录迁移到 `%APPDATA%\鸽的桌宠` 并兼容旧版 `33桌宠`，保留单实例 / 事件绑定 / DPI 等修复。

**改进与修复**

- 面板拖动抖动修复（整点原点 + 0.75pt 滞回、拖动时冻结悬停与工具提示）；分类胶囊文字居中；面板不再受窗口背景拖动干扰。
- 喝水提醒换新铃声「鸟语花香」。
- 改名「鸽的桌宠」，配置目录迁移并首次启动自动沿用旧配置（含 v1.0.2 的 `33桌宠` 配置）。
- 新增 `--shot <前缀>` 离屏渲染截图（macOS）；自测：macOS 47 项、Windows 41 项。

### v1.0.2 · 2026-12-30（仅 Windows 修复，macOS 无需更新）

- 修复「调整大小」后桌宠点不动（缩放不再销毁画布，事件绑在顶层窗口）。
- 修复重复启动后新旧两只叠在同一坐标、都点不动（加入单实例检测）。
- 修复安装后启动卡住很久（安装包改为目录版，免安装单文件版仍提供）。
- 其他加固：高 DPI 定位与缩放、拖出屏幕自动拉回、素材缺失提示、错误日志、麦克风帧缓存、气泡定时器清理。

### v1.0.1 · 2026-12-27

- 修复发布流程：打 tag 时自动把构建产物上传到 Release。
- 首次提供 Windows 安装包 `33pet-setup.exe` 与绿色版 `33pet.exe`。

### v1.0.0 · 2026-12-27

- 首发：109 种装扮 / 3 种大小尺寸 / 喝水提醒 / 保安服麦克风彩蛋 / 气泡跟随拖动。

## 从源码运行

```bash
# macOS（本目录自带 venv，pyobjc 13.1）
./venv/bin/python pet_mac.py

# Windows
python -m pip install pillow
python pet_win.py
```

开发用参数：

```bash
./venv/bin/python pet_mac.py --selftest          # macOS 自测 47 项
./venv/bin/python pet_mac.py --shot /tmp/pick    # macOS 离屏渲染面板 / 桌宠 / 抱抱 / 睡觉 PNG

python pet_win.py --selftest                     # Windows 自测 41 项（无 Windows 环境时可用 GE_PET_PREVIEW=1 预览）
```

## 目录结构

```
pet33-custom/
├── 鸽的桌宠.app                    # macOS 可双击启动的 app 包（v2.0.0）
├── pet_mac.py                      # macOS 主程序（原生 Cocoa / PyObjC）
├── pet_win.py                      # Windows 主程序 v2.0（tkinter 透明置顶窗，基于 v1.0.2 修复版）
├── assets/
│   ├── looks_v4/                   # 109 套睁眼立绘（绿短裤、TEC 长袖已同步）
│   ├── looks_sleep/                # 109 套睡觉表情立绘（只换脸）
│   ├── thumbs/                     # 109 张缩略图（已不用于面板）
│   ├── pieces/                     # 11 件单品切图（透明底，面板专用）+ 预览图 + README
│   ├── anim/hug/                   # 抱抱动画 96 帧（512×768，与立绘脚底/中心对齐）
│   ├── mic5/                       # 麦克风动画 80 帧
│   └── audio/                      # water.m4a / mic.m4a / hug.m4a + water.wav（新版喝水铃声）/ mic.wav / hug.wav
├── tools/make_sleep_looks.py       # 由参考图生成 looks_sleep/ 的脚本
├── docs/
│   ├── update_v2_p1.png            # v2.0 版本更新介绍（上）3:4
│   ├── update_v2_p2.png            # v2.0 版本更新介绍（下）3:4
│   ├── sleep_preview.png           # 睡觉表情对比
│   └── shots/                      # 面板与桌宠离屏截图（panel-*.png / pet*.png）
├── venv/                           # macOS 内置虚拟环境（pyobjc 13.1）
├── LICENSE                         # 33桌宠 Non-Commercial License 1.0
└── README.md
```

> 仓库主分支里的 `build/`（Windows PyInstaller 脚本 + Inno Setup）与 `.github/workflows/build.yml` 本次未改动：它们以 `--add-data "assets"` 整目录打包，新素材（`pieces/`、`looks_sleep/`、`anim/hug/`、`hug.wav` 等）会自动带入。

配置位置：macOS `~/Library/Application Support/鸽的桌宠/config.json`；Windows `%APPDATA%\鸽的桌宠\config.json`。首次以新名字启动时，会依次尝试旧配置 `33桌宠·换装版`、`33桌宠`（v1.0.2），存在则复制沿用；之后互不干扰。

## 实现要点

- macOS 面板是无边框窗口（`NSFloatingWindowLevel + 3`），按桌宠所在屏幕的 `visibleFrame` 居中；Windows 面板是无边框 `Toplevel`（`-topmost`）+ 单个 `Canvas` 自绘：圆角卡片用多边形顶点绘制、分类胶囊按 `tkfont.measure` 居中、单品格按各自宽高比缩放并合成到白底 `PhotoImage`（缓存复用）。面板字号用负数（像素）以免高 DPI 下被系统放大挤乱版式。
- 拖动（macOS）走 `SmoothDrag`：`setFrameOrigin_` 会截断小数原点，因此目标原点四舍五入到整点并加 0.75pt 滞回；Windows 以 4px 阈值区分拖动与点击，拖动中不更新悬停。
- 抱抱：`HUG_FPS=24`、`HUG_AUDIO_AT=0.9`、`HUG_LOOK={white, black_pants, egg}`；`tick` 推进并在 0.9s 处播音频，`onMouseUp` / `on_release` 中保安服优先、抱抱次之；切装扮或喝水提醒调用 `stop_hug()`。
- 睡觉：`SLEEP_AFTER=300`、`SLEEP_EPS=0.8`；macOS 用 `NSEvent.mouseLocation()`，Windows 用 `root.winfo_pointerxy()` 采样全局鼠标维护 `last_activity`；`sleep_blocked()` 在抱抱 / 麦克风 / 拖动 / 面板 / 小动作时不算静置；`draw_pet()` / `tick()` 取 `looks_sleep/<look_key>.png`（带缓存，缺图回退普通立绘）。
- 单品切图与睡觉立绘的提取 / 生成方法见 `assets/pieces/README.md` 与 `tools/make_sleep_looks.py`。

## 下载量

<!-- DOWNLOADS:START -->

**累计下载：123 次** · 截至 2027-01-02 · 共 3 个 Release · 每日自动快照

![下载量趋势](docs/downloads.svg)

| Release | 发布时间 | 下载量 | 各安装包下载 |
| --- | --- | ---: | --- |
| **v2.0.0** | 2027-01-02 | **0** | `33pet-macos.zip` 0 · `33pet-setup.exe` 0 · `33pet.exe` 0 |
| **v1.0.1** | 2026-12-27 | **122** | `33pet-macos.zip` 34 · `33pet-setup.exe` 45 · `33pet.exe` 43 |
| **v1.0.0** | 2026-12-27 | **1** | `33pet-macos.zip` 1 |

> 数据来自 GitHub Releases API：`docs/downloads.json` 每天存一条快照（每个 Release / 每个安装包的下载量），`docs/downloads.svg` 与上表由 `tools/track_downloads.py` 生成，GitHub Actions 每天自动更新。

<!-- DOWNLOADS:END -->

## 许可 / License

本项目采用 **非商业许可（33桌宠 Non-Commercial License 1.0）**，完整条款见 [LICENSE](LICENSE)。要点：

- ✅ 允许：个人使用、学习研究、修改、二次创作、非营利分享与分发（须保留署名与相同许可）
- ❌ 禁止：任何商业或盈利用途 —— 出售、付费分发、打包进付费产品/会员、广告或打赏变现、商业周边、商业推广、训练商业模型等

**简而言之：开源可玩、可学、可分享，但不可用于任何盈利目的。**

## 致谢

- 原版：[KiKiaaaaaa/33-desk-pet](https://github.com/KiKiaaaaaa/33-desk-pet)（角色形象与素材由作者创作并整理，AI 辅助生成）
- 感谢所有喜欢 33 的人
