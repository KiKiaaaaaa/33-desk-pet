# 鸽的桌宠

> 一只住在你桌面上的小家伙 —— macOS / Windows 桌面宠物。
> 开源、免费，**仅限非商业用途（禁止任何盈利使用）**。

![介绍图](docs/intro.png)

## 它是什么

「鸽的桌宠」（33桌宠）是一只透明置顶的 Mac / Windows 桌面宠物：会呼吸、会眨眼、会跟着你拖动的小家伙，
支持 **109 种装扮搭配**、**喝水提醒**、**保安服彩蛋**，还有 **气泡跟随拖动** 等小细节。

## 功能

| 功能 | 说明 |
| --- | --- |
| 109 种装扮 | 3 种上衣（白衬衫 / TEC 队服 / 4AM 队服）× 2 种裤子 × 2 种鞋子 × 3 种眼罩（无 / 茄子 / 白鸽）× 3 种手持（无 / 茄子 / 白鸽）+ 保安服一体装，右键菜单随点随换 |
| 3 种大小尺寸 | 右键「调整大小」可选 小 / 标准 / 大，桌面随便摆 |
| 喝水提醒 | 右键选「每 30 分钟 / 每 1 小时 / 每 2 小时」，到点跳一下 + 气泡 + 提示音 |
| 保安服彩蛋 | 换上保安服后单击一下：右手掏出麦克风来一段 5 秒表演（动画 + 专属音频） |
| 气泡跟着走 | 出现气泡时拖动 IP 形象，气泡会跟着一起移动 |
| 会呼吸 | 呼吸起伏、偶尔摇一摇、跳一下，不是一张静止的贴纸 |

## 下载安装

前往 **[Releases](https://github.com/KiKiaaaaaa/33-desk-pet/releases)** 下载最新版本：

| 平台 | 文件 | 说明 |
| --- | --- | --- |
| macOS | `33pet-macos.zip` | 解压得到 `33桌宠.app`，拖进「应用程序」即可 |
| Windows | `33pet-setup.exe` | 安装包，可创建桌面快捷方式 |
| Windows | `33pet.exe` | 绿色单文件版，双击即用 |

- macOS 首次打开若提示「无法验证开发者」：右键 `33桌宠.app` → 打开；或到「系统设置 → 隐私与安全性 → 仍要打开」。
- Windows 首次运行如被 SmartScreen 拦截：点「更多信息 → 仍要运行」。
- 构建产物由 GitHub Actions 在 Windows / macOS runner 上自动打包（见 `.github/workflows/build.yml`）。

## 使用方法

- **拖动**：按住形象拖到桌面任意位置（位置会被记住）。
- **右键菜单**：
  - 装扮 → 衣服 / 裤子 / 鞋子 / 眼罩 / 手持物
  - 喝水提醒 → 关闭 / 每30分钟 / 每1小时 / 每2小时
  - 调整大小 → 小 / 标准 / 大
  - 退出 鸽的桌宠
- **单击**：只有穿「保安服」时生效（掏出麦克风表演 5 秒）；其他装扮单击无反应。
- **气泡**：出现气泡时拖动形象，气泡会跟着走。

## 从源码运行

```bash
# macOS
python3 -m pip install pillow pyobjc-framework-Cocoa pyobjc-framework-Quartz
python3 pet_mac.py

# Windows
python -m pip install pillow
python pet_win.py
```

自测模式（自动切换全部 109 套装扮后退出）：

```bash
python3 pet_mac.py --selftest
python  pet_win.py  --selftest
```

## 构建安装包

```bash
# macOS
bash build/build_mac.sh            # 产出 dist/33桌宠.app

# Windows（需在 Windows 上执行）
build\build_win.bat                # 产出 dist\33pet\（目录版，安装包用）+ dist\portable\33pet.exe（绿色单文件版）
# 安装包（Inno Setup 6）：
ISCC.exe build\installer.iss       # 产出 dist\installer\33pet-setup.exe
```

> Windows 安装包打包的是 **目录版（`--onedir`）**：素材直接躺在安装目录里，双击秒开。
> 早先的版本用 `--onefile`，每次启动都要把约 150MB 素材解压到临时目录，首次启动会卡住十几秒甚至一两分钟，看起来像「卡在桌面」。

也可以直接推送代码：GitHub Actions（`.github/workflows/build.yml`）会在 Windows 与 macOS runner 上自动打包，
产物在对应运行的 Artifacts 中下载。

## 目录结构

```
.
├── pet_mac.py               # macOS 版（原生 Cocoa / PyObjC）
├── pet_win.py               # Windows 版（tkinter 透明置顶窗）
├── assets/
│   ├── looks_v4/            # 109 张装扮图（108 组合 + 保安服）
│   ├── audio/               # water / mic 提示音（m4a + wav）
│   ├── mic5/                # 保安服麦克风动画帧（80 帧）
│   ├── pet33.icns / .ico    # 应用图标
│   └── appicon.png
├── build/                   # 构建脚本 + Inno Setup 脚本
├── docs/                    # 介绍图、搭配总览
└── .github/workflows/       # 自动构建（Windows / macOS）
```

## 许可 / License

本项目采用 **非商业许可（33桌宠 Non-Commercial License 1.0）**，完整条款见 [LICENSE](LICENSE)。要点：

- ✅ 允许：个人使用、学习研究、修改、二次创作、非营利分享与分发（须保留署名与相同许可）
- ❌ 禁止：任何商业或盈利用途 —— 包括出售、付费分发、打包进付费产品/会员、广告或打赏变现、
  商业周边、商业推广、训练商业模型等

**简而言之：开源可玩、可学、可分享，但不可用于任何盈利目的。**

## 致谢

- 角色形象与素材：由作者创作（AI 辅助生成）并整理
- 感谢所有喜欢 33 的人
