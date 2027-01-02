#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
鸽的桌宠（Windows 版 v2.0）—— tkinter 透明置顶桌面宠物
功能：
  1) 右键首项「换个装扮」：居中弹出 560×566 单品切图面板
     顶部胶囊分类：衣服 / 裤子 / 鞋子 / 眼罩 / 手持物，点单品切图立刻换上；
     选中卡片紫边高亮 + 圆点，底部显示「当前：…」；按住面板任意位置可拖动
  2) 右键菜单「喝水提醒」：关闭 / 每30分钟 / 每1小时 / 每2小时（提示音 assets/audio/water.wav = 喝水鸟语花香）
  3) 单击桌宠：
     - 保安服 → 右手掏出麦克风动画（5 秒，assets/mic5）+ 音频（3 秒处起播 assets/audio/mic.wav）
     - 白衬衫 + 黑长裤 + 茄子眼罩 → 「抱抱」4 秒动画（assets/anim/hug 96 帧 @24fps），第 0.9 秒起播 assets/audio/hug.wav
     - 其他造型无反应
  4) 右键菜单「调整大小」：标准 / 大 / 小
  5) 桌面鼠标静止满 5 分钟 → 自动换成睡觉表情（assets/looks_sleep，只换脸不换装），鼠标一动即醒
  6) 出现气泡时拖动 IP 形象，气泡跟随 IP 一起移动

运行：
  python pet_win.py            正常运行
  python pet_win.py --selftest 自测模式（自动切换装扮 / 面板 / 彩蛋 / 睡觉后退出）
"""
import json
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import tkinter as tk
from tkinter import font as tkfont

try:
    from PIL import Image, ImageTk
except Exception:  # pragma: no cover
    Image = None
    ImageTk = None

APP_NAME = "鸽的桌宠"
IS_SELFTEST = "--selftest" in sys.argv
IS_WIN = sys.platform.startswith("win")
# 非 Windows 本地预览（macOS 上检查界面用）：不启用透明色键，改用浅色底
PREVIEW = bool(os.environ.get("GE_PET_PREVIEW")) and not IS_WIN

# ---------------------------------------------------------------- 路径
if getattr(sys, "frozen", False):
    RES_DIR = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
else:
    RES_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(RES_DIR, "assets")
PIECES = os.path.join(ASSETS, "pieces")
LOOKS_SLEEP = os.path.join(ASSETS, "looks_sleep")

APP_DATA = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
CFG_DIR = os.path.join(APP_DATA, APP_NAME)
CFG_PATH = os.path.join(CFG_DIR, "config.json")
LOG_PATH = os.path.join(CFG_DIR, "error.log")
# 自测不污染真实配置
if IS_SELFTEST:
    CFG_PATH = os.path.join(tempfile.gettempdir(), "petwin-selftest-config.json")

# 旧配置目录：优先「33桌宠·换装版」，其次上次上传 GitHub 的 v1.0.2（33桌宠）
LEGACY_CFG_PATHS = [
    os.path.join(APP_DATA, "33桌宠·换装版", "config.json"),
    os.path.join(APP_DATA, "33桌宠", "config.json"),
]

# ---------------------------------------------------------------- 装扮数据
OUTFITS = [("white", "白衬衫"), ("tec", "TEC队服"), ("four", "4AM队服"), ("guard", "保安服")]
PANTS = [("black_shorts", "绿短裤"), ("black_pants", "黑长裤")]
SHOES = [("bare", "不穿"), ("shoes", "黑皮鞋")]
MASKS = [("none", "无"), ("egg", "茄子眼罩"), ("dove", "白鸽眼罩")]
ITEMS = [("none", "无"), ("egg", "茄子"), ("dove", "白鸽")]
WATERS = [(0, "关闭"), (30, "每30分钟"), (60, "每1小时"), (120, "每2小时")]
ZOOMS = [(1.0, "标准"), (1.3, "大"), (0.75, "小")]

OUTFIT_NAME = {"white": "白衬衫", "tec": "TEC队服", "four": "4AM队服", "guard": "保安服"}
PANTS_NAME = {"black_shorts": "绿短裤", "black_pants": "黑长裤"}
SHOES_NAME = {"bare": "不穿", "shoes": "黑皮鞋"}
MASK_NAME = {"none": "无眼罩", "egg": "茄子眼罩", "dove": "白鸽眼罩"}
ITEM_NAME = {"none": "空手", "egg": "茄子", "dove": "白鸽"}

# 换装面板分类：[(key, 中文名, [(取值, 标签, 单品切图相对路径)])]；路径 None = 占位卡（不穿/不戴/空手）
PICKER_CATS = [
    ("outfit", "衣服", [
        ("white", "白衬衫", "tops/白衬衫.png"),
        ("tec", "TEC队服", "tops/TEC队服.png"),
        ("four", "4AM队服", "tops/4AM队服.png"),
        ("guard", "保安服", "sets/保安套装.png"),
    ]),
    ("pants", "裤子", [
        ("black_shorts", "绿短裤", "pants/绿短裤.png"),
        ("black_pants", "黑长裤", "pants/黑长裤.png"),
    ]),
    ("shoes", "鞋子", [
        ("bare", "不穿", None),
        ("shoes", "黑皮鞋", "shoes/黑皮鞋.png"),
    ]),
    ("mask", "眼罩", [
        ("none", "不戴", None),
        ("egg", "茄子眼罩", "masks/茄子眼罩.png"),
        ("dove", "白鸽眼罩", "masks/白鸽眼罩.png"),
    ]),
    ("item", "手持物", [
        ("none", "空手", None),
        ("egg", "茄子", "items/茄子.png"),
        ("dove", "白鸽", "items/白鸽.png"),
    ]),
]
PICKER_TABS = [(k, label) for k, label, _ in PICKER_CATS]
PICKER_CAT_MAP = dict((k, vals) for k, _, vals in PICKER_CATS)
PICKER_TAB_NAME = dict(PICKER_TABS)

DEFAULT_LOOK = {"outfit": "white", "pants": "black_shorts", "shoes": "bare",
                "mask": "egg", "item": "egg"}

DEFAULT_CFG = {
    "outfit": "white",
    "pants": "black_shorts",
    "shoes": "bare",
    "mask": "egg",
    "item": "egg",
    "water_interval_min": 0,
    "pet_height_px": 200,
    "zoom": 1.0,
    "pos": None,
}

# 抱抱彩蛋：白衬衫 + 黑长裤 + 茄子眼罩（鞋子、手持物不限）
HUG_FPS = 24.0
HUG_AUDIO_AT = 0.9
HUG_LOOK = {"outfit": "white", "pants": "black_pants", "mask": "egg"}

# 睡觉表情：鼠标静止满 SLEEP_AFTER 秒后换脸
SLEEP_AFTER = 300.0
SLEEP_EPS = 0.8

# 换装面板配色（取自 IP：眼罩紫 / 发色深墨 / 淡紫底）
FONT_UI = "Microsoft YaHei"
C_INK = "#2B2A3A"
C_INK_SOFT = "#666378"
C_INK_MUTE = "#9E9CB0"
C_PURPLE = "#9C7DDE"
C_PURPLE_DEEP = "#8563CC"
C_PURPLE_SOFT = "#CCBDED"
C_LAV = "#F1EDFB"
C_LINE = "#E7E3F2"
C_HEAD = "#F4F0FC"

TRANSP = "#F3F0FB" if PREVIEW else "#ff00fe"   # Windows 透明键色（magenta-ish）
TICK_MS = 40         # 25 fps
MIN_VISIBLE = 40     # 桌宠至少留这么多像素在屏幕内


def log(msg):
    """把异常写进 %APPDATA%\\鸽的桌宠\\error.log，方便定位用户端的卡死问题。"""
    try:
        os.makedirs(CFG_DIR, exist_ok=True)
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write("[%s] %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except Exception:
        pass


def enable_dpi_awareness():
    """声明 DPI 感知：高缩放屏上窗口位置/尺寸才准确。必须在创建 Tk 之前调用。"""
    if not IS_WIN:
        return
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def acquire_single_instance():
    """单实例：避免点两次快捷方式后两只桌宠叠在同一位置。返回句柄（需保持引用），拿不到返回 None。"""
    if not IS_WIN:
        return ""
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.CreateMutexW(None, False, "33pet_single_instance_mutex")
        ERROR_ALREADY_EXISTS = 183
        if not handle or kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
            return None
        return handle
    except Exception:
        return ""


def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        out = dict(default)
        out.update(data)
        return out
    except Exception:
        return dict(default)


def save_json(path, data):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def look_key(cfg):
    if cfg["outfit"] == "guard":
        return "guard"
    return "%s__%s__%s__%s__%s" % (cfg["outfit"], cfg["pants"], cfg["shoes"], cfg["mask"], cfg["item"])


def look_image_path(cfg):
    return os.path.join(ASSETS, "looks_v4", look_key(cfg) + ".png")


def sleep_image_path(cfg):
    return os.path.join(LOOKS_SLEEP, look_key(cfg) + ".png")


def is_hug_look(cfg):
    """只看 白衬衫 + 黑长裤 + 茄子眼罩 三项，鞋子/手持物不限。"""
    return all(cfg.get(k) == v for k, v in HUG_LOOK.items())


def look_label(cfg):
    if cfg["outfit"] == "guard":
        return "保安服"
    if cfg["item"] != "none":
        tag = ITEM_NAME[cfg["item"]]
    elif cfg["mask"] != "none":
        tag = MASK_NAME[cfg["mask"]]
    else:
        tag = "空手"
    return "%s·%s" % (OUTFIT_NAME[cfg["outfit"]], tag)


def footer_lines(cfg):
    """底部「当前」区文案：[(文字, 样式)]，样式 main=常规 / hint=紫色提示。"""
    if cfg.get("outfit") == "guard":
        return [("当前：保安服", "main"),
                ("保安服状态下不可选择其他装扮，点一下桌宠有彩蛋", "hint")]
    return [("当前：" + look_label(cfg), "main")]


def legacy_cfg_source(paths=None):
    """返回第一个存在的旧配置路径；没有则 None。"""
    for p in (LEGACY_CFG_PATHS if paths is None else paths):
        if p and os.path.exists(p):
            return p
    return None


def migrate_legacy_cfg():
    real_cfg = os.path.join(CFG_DIR, "config.json")
    if os.path.abspath(CFG_PATH) != os.path.abspath(real_cfg):
        return False
    if os.path.exists(CFG_PATH):
        return False
    src = legacy_cfg_source()
    if not src:
        return False
    try:
        os.makedirs(CFG_DIR, exist_ok=True)
        shutil.copy2(src, CFG_PATH)
        return True
    except Exception:
        return False


migrate_legacy_cfg()


def round_rect_points(x0, y0, x1, y1, r, steps=6):
    """圆角矩形的多边形顶点（供 Tk Canvas create_polygon 使用）。"""
    r = max(0.0, min(r, (x1 - x0) / 2.0, (y1 - y0) / 2.0))
    pts = []
    corners = [
        (x1 - r, y0 + r, -90, 0),    # 右上
        (x1 - r, y1 - r, 0, 90),     # 右下
        (x0 + r, y1 - r, 90, 180),   # 左下
        (x0 + r, y0 + r, 180, 270),  # 左上
    ]
    for cx, cy, a0, a1 in corners:
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / float(steps))
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


# ---------------------------------------------------------------- 换装面板（Tk Toplevel + Canvas 自绘）
class PickerPanel:
    W, H = 560, 566
    HEADER_H = 76
    TABS_H = 46
    FOOTER_H = 44
    GRID_X = 16
    GRID_Y = 122          # HEADER_H + TABS_H
    GRID_W = 528
    GRID_H = 400
    PAD = 12
    GAP = 10
    COLS = 3
    STAGE_H = 150
    LABEL_H = 30

    def __init__(self, app):
        self.app = app
        self.tab = "outfit"
        self._imgs = {}
        self._img_size = {}
        self._tab_rects = []
        self._card_rects = []
        self._close_rect = (self.W - 46, 24, 30, 30)
        self._press = None
        self._origin = None
        self._root_origin = None
        self._dragging = False
        self._pressed = None
        self._draw_count = 0

        sw = app.root.winfo_screenwidth()
        sh = app.root.winfo_screenheight()
        x = max(0, (sw - self.W) // 2)
        y = max(0, (sh - self.H) // 2)

        self.win = tk.Toplevel(app.root)
        self.win.overrideredirect(True)
        try:
            self.win.attributes("-topmost", True)
        except Exception:
            pass
        self.win.configure(bg="#FFFFFF")
        self.win.geometry("%dx%d+%d+%d" % (self.W, self.H, x, y))

        self.cv = tk.Canvas(self.win, width=self.W, height=self.H,
                            bg="#FFFFFF", highlightthickness=0, bd=0)
        self.cv.pack(fill="both", expand=True)
        # 负数 = 像素字号：面板按固定像素布局，高 DPI 下也不会被系统字号放大挤乱
        self._f_title = tkfont.Font(family=FONT_UI, size=-17, weight="bold")
        self._f_sub = tkfont.Font(family=FONT_UI, size=-11)
        self._f_tab = tkfont.Font(family=FONT_UI, size=-12)
        self._f_tab_b = tkfont.Font(family=FONT_UI, size=-12, weight="bold")
        self._f_card = tkfont.Font(family=FONT_UI, size=-11)
        self._f_card_b = tkfont.Font(family=FONT_UI, size=-11, weight="bold")
        self._f_foot = tkfont.Font(family=FONT_UI, size=-11)
        self._f_hint = tkfont.Font(family=FONT_UI, size=-10)

        self.cv.bind("<ButtonPress-1>", self.on_press)
        self.cv.bind("<B1-Motion>", self.on_drag)
        self.cv.bind("<ButtonRelease-1>", self.on_release)
        self.draw()

    # ---- 数据
    def items_for_tab(self, tab):
        out = []
        for val, label, rel in PICKER_CAT_MAP.get(tab, []):
            path = os.path.join(PIECES, rel) if rel else None
            out.append((label, val, path))
        return out

    def cell_size(self):
        cw = (self.GRID_W - 2 * self.PAD - (self.COLS - 1) * self.GAP) / float(self.COLS)
        return cw, self.STAGE_H + self.LABEL_H

    def cell_rect(self, i, n):
        cw, ch = self.cell_size()
        row, col_i = divmod(i, self.COLS)
        row_count = min(self.COLS, n - row * self.COLS)
        row_w = row_count * cw + (row_count - 1) * self.GAP
        x0 = self.GRID_X + (self.GRID_W - row_w) / 2.0 + col_i * (cw + self.GAP)
        y0 = self.GRID_Y + self.PAD + row * (ch + self.GAP)
        return x0, y0, cw, ch

    # ---- 图片
    def piece_photo(self, path, max_w, max_h):
        if Image is None or ImageTk is None:
            return None
        key = (path, int(max_w), int(max_h))
        if key in self._imgs:
            return self._imgs[key]
        try:
            im = Image.open(path).convert("RGBA")
        except Exception:
            return None
        self._img_size[path] = (im.width, im.height)
        scale = min(max_w / float(im.width), max_h / float(im.height))
        w = max(1, int(round(im.width * scale)))
        h = max(1, int(round(im.height * scale)))
        im = im.resize((w, h), Image.LANCZOS)
        bg = Image.new("RGB", im.size, "#FFFFFF")
        bg.paste(im.convert("RGB"), (0, 0), im.split()[3])
        try:
            ph = ImageTk.PhotoImage(bg)
        except Exception:
            return None
        self._imgs[key] = ph
        return ph

    # ---- 绘制
    def draw(self):
        cv = self.cv
        W, H = self.W, self.H
        cv.delete("all")
        self._draw_count += 1
        self._tab_rects = []
        self._card_rects = []

        # 卡片底
        cv.create_rectangle(0, 0, W - 1, H - 1, fill="#FFFFFF", outline=C_LINE)
        # 顶部色带
        cv.create_rectangle(1, 1, W - 2, self.HEADER_H - 1, fill=C_HEAD, outline="")
        cv.create_line(1, self.HEADER_H, W - 2, self.HEADER_H, fill="#EDE8F8")

        items = self.items_for_tab(self.tab)
        # 标题 + 副标题
        cv.create_text(22, 26, text="换个装扮", anchor="w", font=self._f_title, fill=C_INK)
        cv.create_text(22, 50, text="%s · %d 件单品" % (PICKER_TAB_NAME.get(self.tab, ""), len(items)),
                       anchor="w", font=self._f_sub, fill=C_INK_MUTE)
        # 关闭按钮
        cx0, cy0, cw0, ch0 = self._close_rect
        cv.create_oval(cx0, cy0, cx0 + cw0, cy0 + ch0, fill="#EFEAF8", outline="")
        cv.create_text(cx0 + cw0 / 2.0, cy0 + ch0 / 2.0, text="✕", font=self._f_sub, fill=C_INK_SOFT)

        # 分类胶囊
        pills = [(k, label, self._f_tab.measure(label) + 26) for k, label in PICKER_TABS]
        gap = 8
        total = sum(p[2] for p in pills) + gap * (len(pills) - 1)
        x = max(18.0, (W - total) / 2.0)
        y = float(self.HEADER_H + self.TABS_H - 38)      # 84 → 胶囊 26 高
        for key, label, pw in pills:
            r = (x, y, x + pw, y + 26)
            self._tab_rects.append((key, r))
            active = (key == self.tab)
            cv.create_polygon(round_rect_points(x, y, x + pw, y + 26, 13),
                              fill=(C_PURPLE if active else C_LAV),
                              outline=(C_PURPLE if active else C_LINE),
                              width=1)
            cv.create_text(x + pw / 2.0, y + 13, text=label,
                           font=(self._f_tab_b if active else self._f_tab),
                           fill=("#FFFFFF" if active else C_PURPLE_DEEP))
            x += pw + gap

        # 单品网格
        cw, ch = self.cell_size()
        max_w = cw - 26
        max_h = self.STAGE_H - 26
        for i, (label, val, path) in enumerate(items):
            x0, y0, cw, ch = self.cell_rect(i, len(items))
            sel = self.app.is_value_selected(self.tab, val)
            self._card_rects.append((i, (x0, y0, x0 + cw, y0 + ch)))
            cv.create_polygon(round_rect_points(x0, y0, x0 + cw, y0 + ch, 12),
                              fill="#FFFFFF",
                              outline=(C_PURPLE if sel else C_LINE),
                              width=(2 if sel else 1))
            stage_cy = y0 + 6 + self.STAGE_H / 2.0
            if path:
                ph = self.piece_photo(path, max_w, max_h)
                if ph is not None:
                    cv.create_image(x0 + cw / 2.0, stage_cy, image=ph, anchor="center")
            else:
                # 「不穿 / 不戴 / 空手」占位：虚线圆 + 短横线
                cx, cy, d = x0 + cw / 2.0, stage_cy, 58.0
                cv.create_oval(cx - d / 2, cy - d / 2, cx + d / 2, cy + d / 2,
                               fill="#F5F2FE", outline=C_PURPLE_SOFT, width=2, dash=(5, 4))
                cv.create_line(cx - 10, cy, cx + 10, cy, fill=C_INK_MUTE, width=2)
            lab = label
            f_lab = self._f_card_b if sel else self._f_card
            while len(lab) > 3 and f_lab.measure(lab) > cw - 12:
                lab = lab[:-1]
            if lab != label:
                lab = lab[:-1] + "…"
            cv.create_text(x0 + cw / 2.0, y0 + self.STAGE_H + 16, text=lab,
                           font=f_lab, fill=(C_PURPLE_DEEP if sel else C_INK_SOFT))
            if sel:
                # 右上角圆点
                dx0, dy0 = x0 + cw - 22, y0 + 6
                cv.create_oval(dx0, dy0, dx0 + 16, dy0 + 16, fill="#FFFFFF", outline=C_PURPLE_SOFT)
                cv.create_oval(dx0 + 3, dy0 + 3, dx0 + 13, dy0 + 13, fill=C_PURPLE, outline="")

        # 底部分隔线 + 当前装扮
        cv.create_line(16, H - self.FOOTER_H, W - 16, H - self.FOOTER_H, fill="#EBE8F5")
        lines = footer_lines(self.app.cfg)
        if len(lines) == 1:
            cv.create_text(22, H - self.FOOTER_H / 2.0, text=lines[0][0], anchor="w",
                           font=self._f_foot, fill=C_INK_SOFT)
        else:
            cv.create_text(22, H - 29, text=lines[0][0], anchor="w", font=self._f_foot, fill=C_INK_SOFT)
            cv.create_text(22, H - 12, text=lines[1][0], anchor="w", font=self._f_hint, fill=C_PURPLE_DEEP)

    # ---- 命中测试
    def _hit(self, x, y):
        cx0, cy0, cw0, ch0 = self._close_rect
        if cx0 - 4 <= x <= cx0 + cw0 + 4 and cy0 - 4 <= y <= cy0 + ch0 + 4:
            return ("close", None)
        for key, (x0, y0, x1, y1) in self._tab_rects:
            if x0 <= x <= x1 and y0 <= y <= y1:
                return ("tab", key)
        for idx, (x0, y0, x1, y1) in self._card_rects:
            if x0 <= x <= x1 and y0 <= y <= y1:
                return ("card", idx)
        return (None, None)

    # ---- 交互：按住任意位置可拖动窗口；位移 <= 4px 才算点击
    def on_press(self, ev):
        self._press = (ev.x, ev.y)
        self._origin = (self.win.winfo_x(), self.win.winfo_y())
        self._root_origin = (ev.x_root, ev.y_root)
        self._dragging = False
        self._pressed = self._hit(ev.x, ev.y)

    def on_drag(self, ev):
        if self._root_origin is None or self._origin is None:
            return
        dx = ev.x_root - self._root_origin[0]
        dy = ev.y_root - self._root_origin[1]
        if not self._dragging and (abs(dx) + abs(dy)) > 4:
            self._dragging = True
        if self._dragging:
            self.win.geometry("+%d+%d" % (self._origin[0] + dx, self._origin[1] + dy))

    def on_release(self, ev):
        was_drag = self._dragging
        self._dragging = False
        self._press = None
        if was_drag:
            self._pressed = None
            return
        kind, val = self._hit(ev.x, ev.y)
        pk, pv = self._pressed if self._pressed else (None, None)
        self._pressed = None
        if kind != pk or val != pv:
            return
        if kind == "close":
            self.app.close_picker()
        elif kind == "tab":
            if val != self.tab:
                self.tab = val
                self.draw()
        elif kind == "card":
            items = self.items_for_tab(self.tab)
            if 0 <= val < len(items):
                _label, v, _path = items[val]
                self.app.apply_pick_value(self.tab, v)


# ---------------------------------------------------------------- 桌宠主程序
class PetWin:
    def __init__(self):
        enable_dpi_awareness()
        self.cfg = load_json(CFG_PATH, DEFAULT_CFG)
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title(APP_NAME)
        self.root.overrideredirect(True)
        try:
            self.root.attributes("-topmost", True)
        except Exception:
            pass
        try:
            self.root.configure(bg=TRANSP)
        except Exception:
            pass
        if IS_WIN and not PREVIEW:
            try:
                self.root.wm_attributes("-transparentcolor", TRANSP)
            except Exception:
                pass

        self.photo_cache = {}
        self.mic_cache = {}
        self.hug_cache = {}
        self.sleep_cache = {}
        self.mic_paths = []
        self.hug_paths = []
        self.look_photo = None
        self.look_key = None
        self.mic_frames = []
        self.mic_mode = False
        self.mic_acc = 0.0
        self.mic_sound_started = False
        self.hug_frames = []
        self.hug_mode = False
        self.hug_start = 0.0
        self.hug_audio_started = False
        self.anim_frames = None
        self.anim_t = 0.0
        self.anim_dx = 0.0
        self.anim_dy = 0.0
        self.breath_t = random.uniform(0, 3)
        self.dragging = False
        self.drag_moved = False
        self.press_mouse = None
        self.press_origin = None
        self.next_water_at = None
        self.idle_at = time.time() + random.uniform(18, 35)
        self.bubble = None
        self.bubble_rel = None
        self.bubble_after = None
        self.canvas = None
        self.item = None
        self._zoom_job = None
        self._menu_keepalive = []
        self._placeholder = None
        self.panel = None
        # 静置睡觉
        self.sleeping = False
        self.last_activity = time.time()
        self._mouse_pos = None
        self._cursor_hook = None      # 自测可替换：返回 (x, y)
        self.last_played = None       # 自测记录最近播放的音频路径

        self.water_audio = os.path.join(ASSETS, "audio", "water.wav")
        self.mic_audio = os.path.join(ASSETS, "audio", "mic.wav")
        self.hug_audio = os.path.join(ASSETS, "audio", "hug.wav")

        self.apply_zoom(init=True)
        self.load_mic()
        self.load_hug()
        self.root.report_callback_exception = self._on_tk_error
        self.root.deiconify()
        self.last_tick = time.time()
        self.root.after(TICK_MS, self.tick)
        self.root.after(1000, self.slow_tick)

    # ------------------------------------------------------------ geometry
    def win_size(self):
        h = float(self.cfg.get("pet_height_px", 200)) * float(self.cfg.get("zoom", 1.0))
        w = h * 512.0 / 768.0
        return int(round(w)), int(round(h))

    def clamp_pos(self, x, y, w, h):
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = max(MIN_VISIBLE - w, min(int(x), sw - MIN_VISIBLE))
        y = max(0, min(int(y), sh - MIN_VISIBLE))
        return x, y

    def apply_zoom(self, init=False):
        """调整大小：不销毁 canvas，只改尺寸；事件统一绑在顶层窗口上（v1.0.2 修复保持）。"""
        self.photo_cache.clear()
        self.mic_cache.clear()
        self.hug_cache.clear()
        self.sleep_cache.clear()
        w, h = self.win_size()
        self.win_w, self.win_h = w, h

        if init or self.canvas is None:
            self.canvas = tk.Canvas(self.root, width=w, height=h,
                                    bg=TRANSP, highlightthickness=0, bd=0)
            self.canvas.pack()
            self.item = self.canvas.create_image(w // 2, h // 2, anchor="center")
            self._placeholder = None
        else:
            try:
                self.canvas.config(width=w, height=h)
                self.canvas.coords(self.item, w // 2, h // 2)
                if self._placeholder is not None:
                    self.canvas.coords(self._placeholder, w // 2, h // 2)
            except Exception:
                try:
                    self.canvas.destroy()
                except Exception:
                    pass
                self.canvas = tk.Canvas(self.root, width=w, height=h,
                                        bg=TRANSP, highlightthickness=0, bd=0)
                self.canvas.pack()
                self.item = self.canvas.create_image(w // 2, h // 2, anchor="center")
                self._placeholder = None
        self.bind_events()

        pos = self.cfg.get("pos")
        if init:
            if isinstance(pos, (list, tuple)) and len(pos) == 2:
                x, y = int(pos[0]), int(pos[1])
            else:
                sw = self.root.winfo_screenwidth()
                sh = self.root.winfo_screenheight()
                x, y = sw - w - 60, sh - h - 120
            x, y = self.clamp_pos(x, y, w, h)
            self.root.geometry("%dx%d+%d+%d" % (w, h, x, y))
            self.cfg["pos"] = [x, y]
        else:
            x = self.root.winfo_x()
            y = self.root.winfo_y()
            x, y = self.clamp_pos(x, y, w, h)
            self.root.geometry("%dx%d+%d+%d" % (w, h, x, y))
            self.cfg["pos"] = [x, y]
            self.sync_bubble()

        self.reload_look()

    # ------------------------------------------------------------ assets
    def look_path(self):
        if self.cfg["outfit"] == "guard":
            return "guard", os.path.join(ASSETS, "looks_v4", "guard.png")
        return look_key(self.cfg), look_image_path(self.cfg)

    def make_photo(self, path, h):
        """load RGBA png -> composite on TRANSP bg (binary alpha) -> PhotoImage."""
        if Image is None or ImageTk is None:
            return None
        try:
            im = Image.open(path).convert("RGBA")
        except Exception:
            return None
        w = max(1, int(round(im.width * h / im.height)))
        im = im.resize((w, h), Image.LANCZOS)
        alpha = im.split()[3].point(lambda v: 255 if v > 96 else 0)
        bg = Image.new("RGB", im.size, TRANSP)
        bg.paste(im.convert("RGB"), (0, 0), alpha)
        try:
            return ImageTk.PhotoImage(bg)
        except Exception:
            return None

    def reload_look(self):
        key, path = self.look_path()
        ck = (key, self.win_h)
        if ck not in self.photo_cache:
            self.photo_cache[ck] = self.make_photo(path, self.win_h)
        self.look_key = key
        self.look_photo = self.photo_cache[ck]
        if self.look_photo is None:
            log("look image missing: %s" % path)
            self.show_placeholder()
            return
        self.clear_placeholder()
        if not self.mic_mode and not self.hug_mode and not self.sleeping:
            try:
                self.canvas.itemconfigure(self.item, image=self.look_photo)
            except Exception:
                pass

    def show_placeholder(self):
        if self._placeholder is not None or self.canvas is None:
            return
        try:
            self._placeholder = self.canvas.create_text(
                self.win_w // 2, self.win_h // 2,
                text="鸽的桌宠\n素材缺失\n请重新安装",
                fill="#333333", justify="center", font=(FONT_UI, -13))
        except Exception:
            self._placeholder = None

    def clear_placeholder(self):
        if self._placeholder is None:
            return
        try:
            self.canvas.delete(self._placeholder)
        except Exception:
            pass
        self._placeholder = None

    def load_mic(self):
        d = os.path.join(ASSETS, "mic5")
        try:
            files = sorted(f for f in os.listdir(d) if f.startswith("frame_") and f.endswith(".png"))
            self.mic_paths = [os.path.join(d, f) for f in files]
        except Exception:
            self.mic_paths = []

    def mic_frame_list(self):
        """按当前高度缓存麦克风帧，避免每次单击都重新解码 80 张 PNG。"""
        h = self.win_h
        if h not in self.mic_cache:
            self.mic_cache[h] = [self.make_photo(p, h) for p in self.mic_paths]
        return [f for f in self.mic_cache[h] if f is not None]

    def load_hug(self):
        d = os.path.join(ASSETS, "anim", "hug")
        try:
            files = sorted(f for f in os.listdir(d) if f.startswith("frame_") and f.endswith(".png"))
            self.hug_paths = [os.path.join(d, f) for f in files]
        except Exception:
            self.hug_paths = []

    def hug_frame_list(self):
        h = self.win_h
        if h not in self.hug_cache:
            self.hug_cache[h] = [self.make_photo(p, h) for p in self.hug_paths]
        return [f for f in self.hug_cache[h] if f is not None]

    def sleep_photo(self):
        """当前造型对应的睡觉表情；缺图返回 None（退回普通立绘）。"""
        path = sleep_image_path(self.cfg)
        if not os.path.exists(path):
            return None
        ck = (path, self.win_h)
        if ck not in self.sleep_cache:
            self.sleep_cache[ck] = self.make_photo(path, self.win_h)
        return self.sleep_cache[ck]

    # ------------------------------------------------------------ sound
    def play(self, path):
        if IS_SELFTEST:
            self.last_played = path
            return
        try:
            if not os.path.exists(path):
                return
            if IS_WIN:
                import winsound
                winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
            elif sys.platform == "darwin":
                subprocess.Popen(["afplay", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

    def stop_sound(self):
        """中止正在播放的提示音（切装扮 / 喝水提醒打断抱抱时）。"""
        if IS_SELFTEST:
            return
        if IS_WIN:
            try:
                import winsound
                winsound.PlaySound(None, 0)
            except Exception:
                pass

    # ------------------------------------------------------------ events
    def bind_events(self):
        """事件绑到顶层窗口而不是画布（画布重建/缩放都不会丢绑定）。"""
        self._bound = True
        r = self.root
        r.bind("<ButtonPress-1>", self.on_press)
        r.bind("<B1-Motion>", self.on_motion)
        r.bind("<ButtonRelease-1>", self.on_release)
        r.bind("<Button-3>", self.on_right_click)

    def on_press(self, ev):
        self.dragging = True
        self.drag_moved = False
        self.press_mouse = (ev.x_root, ev.y_root)
        self.press_origin = (self.root.winfo_x(), self.root.winfo_y())
        # 两只窗口都是置顶：点桌宠时把换装面板重新抬到上面，避免被桌宠挡住
        if self.panel is not None:
            try:
                self.panel.win.lift()
            except Exception:
                pass

    def on_motion(self, ev):
        if not self.dragging or self.press_mouse is None or self.press_origin is None:
            return
        dx = ev.x_root - self.press_mouse[0]
        dy = ev.y_root - self.press_mouse[1]
        if math.hypot(dx, dy) > 4:
            self.drag_moved = True
        if self.drag_moved:
            nx = self.press_origin[0] + dx
            ny = self.press_origin[1] + dy
            self.root.geometry("+%d+%d" % (nx, ny))
            self.sync_bubble(nx, ny)

    def on_release(self, ev):
        if not self.dragging:
            return
        self.dragging = False
        self.press_mouse = None
        if self.drag_moved:
            x, y = self.clamp_pos(self.root.winfo_x(), self.root.winfo_y(),
                                  self.win_w, self.win_h)
            self.root.geometry("+%d+%d" % (x, y))
            self.cfg["pos"] = [x, y]
            save_json(CFG_PATH, self.cfg)
        else:
            # 单击不弹面板：保安服 → 麦克风彩蛋；白衬衫 + 黑长裤 + 茄子眼罩 → 抱抱
            self.click_action()

    def click_action(self):
        """单击桌宠：保安服优先（麦克风），其次抱抱造型；其余无反应。"""
        if self.cfg["outfit"] == "guard":
            self.stop_hug()
            if self.mic_paths:
                frames = self.mic_frame_list()
                if frames:
                    self.mic_mode = True
                    self.mic_acc = 0.0
                    self.mic_sound_started = False
                    self.anim_frames = None
                    self.mic_frames = frames
                    return
            self.play(self.mic_audio)
            return
        if is_hug_look(self.cfg):
            self.hug_action()

    # ------------------------------------------------------------ hug / sleep
    def hug_action(self):
        """点击桌宠触发「抱抱」：从头播 4 秒动画，第 HUG_AUDIO_AT 秒再起音频。"""
        if self.mic_mode:
            return False
        frames = self.hug_frame_list()
        if not frames:
            return False
        self.anim_frames = None
        self.anim_dx = self.anim_dy = 0.0
        self.hug_frames = frames
        self.hug_mode = True
        self.hug_start = time.time()
        self.hug_audio_started = False
        return True

    def stop_hug(self):
        if self.hug_mode:
            was_started = self.hug_audio_started
            self.hug_mode = False
            self.hug_audio_started = False
            self.hug_frames = []
            if was_started:
                self.stop_sound()

    def _hug_step(self, now):
        """推进抱抱动画；返回当前帧 PhotoImage（未在抱抱 / 已结束返回 None）。"""
        if not self.hug_mode or not self.hug_frames:
            return None
        el = now - self.hug_start
        if (not self.hug_audio_started) and el >= HUG_AUDIO_AT:
            self.hug_audio_started = True
            self.play(self.hug_audio)
        idx = int(el * HUG_FPS)
        if idx < 0:
            idx = 0
        if idx >= len(self.hug_frames):
            self.hug_mode = False
            self.hug_audio_started = False
            return None
        return self.hug_frames[idx]

    def _cursor_pos(self):
        if self._cursor_hook is not None:
            return self._cursor_hook()
        try:
            return self.root.winfo_pointerxy()
        except Exception:
            return None

    def _track_mouse(self, now):
        """采样全局鼠标位置：位移超过 SLEEP_EPS 就刷新 last_activity。"""
        p = self._cursor_pos()
        if not p:
            return
        try:
            x, y = float(p[0]), float(p[1])
        except Exception:
            return
        if self._mouse_pos is None:
            self._mouse_pos = (x, y)
            return
        if abs(x - self._mouse_pos[0]) > SLEEP_EPS or abs(y - self._mouse_pos[1]) > SLEEP_EPS:
            self._mouse_pos = (x, y)
            self.last_activity = now

    def sleep_blocked(self):
        """播放动画 / 按住拖动 / 打开换装面板时不算「静置睡觉」。"""
        return bool(self.mic_mode or self.hug_mode or self.dragging or
                    self.anim_frames is not None or self.panel is not None)

    def update_sleep_state(self, now=None, track=True):
        """鼠标静置满 5 分钟后进入睡觉表情；鼠标一动立即醒。返回当前是否睡觉。"""
        now = time.time() if now is None else float(now)
        if track:
            self._track_mouse(now)
        due = (now - self.last_activity) >= SLEEP_AFTER and not self.sleep_blocked()
        if due != self.sleeping:
            self.sleeping = due
            self.anim_frames = None
            if due:
                self.idle_at = now + random.uniform(20, 40)
        return self.sleeping

    # ------------------------------------------------------------ picker panel
    def is_value_selected(self, tab, val):
        if tab == "outfit":
            return self.cfg.get("outfit") == val
        # 保安服是一体装，其余分类不标选中
        if self.cfg.get("outfit") == "guard":
            return False
        return self.cfg.get(tab) == val

    def pick_base_cfg(self):
        """从保安服换到其他单品时先退回默认白衬衫造型，避免沿用一体装槽位。"""
        base = dict(self.cfg)
        if base.get("outfit") == "guard":
            base.update(DEFAULT_LOOK)
        return base

    def apply_pick_value(self, tab, val):
        cfg = self.pick_base_cfg()
        cfg[tab] = val
        if tab == "outfit" and val == "guard":
            cfg.update({"pants": "black_pants", "shoes": "shoes",
                        "mask": "none", "item": "none"})
        self.apply_pick(cfg)

    def apply_pick(self, cfg):
        for k in ("outfit", "pants", "shoes", "mask", "item"):
            self.cfg[k] = cfg[k]
        save_json(CFG_PATH, self.cfg)
        self.stop_hug()
        self.reload_look()
        if self.panel is not None:
            try:
                self.panel.draw()
            except Exception:
                log("panel redraw failed: %s" % traceback.format_exc())

    def open_picker(self):
        if self.panel is not None:
            self.close_picker()
            return
        try:
            self.panel = PickerPanel(self)
            self.panel.win.lift()
        except Exception:
            self.panel = None
            log("open_picker failed: %s" % traceback.format_exc())

    def close_picker(self):
        if self.panel is not None:
            try:
                self.panel.win.destroy()
            except Exception:
                pass
            self.panel = None

    # ------------------------------------------------------------ menu
    def on_right_click(self, ev):
        self.dragging = False
        self.drag_moved = False
        self.press_mouse = None

        m = tk.Menu(self.root, tearoff=0)
        self._menu_keepalive = []
        m.add_command(label="换个装扮", command=lambda: self.defer(m, self.open_picker))
        m.add_separator()

        water = tk.Menu(m, tearoff=0)
        wvar = tk.IntVar(value=int(self.cfg.get("water_interval_min", 0) or 0))
        self._menu_keepalive.append(wvar)
        for mins, label in WATERS:
            water.add_radiobutton(label=label, value=mins, variable=wvar,
                                  command=(lambda v=mins: self.defer(m, self.choose_water, v)))
        m.add_cascade(label="喝水提醒", menu=water)

        size = tk.Menu(m, tearoff=0)
        zvar = tk.DoubleVar(value=float(self.cfg.get("zoom", 1.0)))
        self._menu_keepalive.append(zvar)
        for z, label in ZOOMS:
            size.add_radiobutton(label=label, value=z, variable=zvar,
                                 command=(lambda v=z: self.defer(m, self.set_cfg, "zoom", v)))
        m.add_cascade(label="调整大小", menu=size)

        m.add_separator()
        m.add_command(label="退出 " + APP_NAME, command=lambda: self.defer(m, self.quit))
        try:
            m.tk_popup(ev.x_root, ev.y_root)
        finally:
            try:
                m.grab_release()
            except Exception:
                pass
            try:
                m.destroy()
            except Exception:
                pass

    def defer(self, menu, fn, *args):
        """菜单回调等菜单真正消失之后再执行，避免和 Tk 菜单的 grab 状态打架。"""
        def run(attempt=0):
            still_open = False
            try:
                still_open = bool(menu is not None and menu.winfo_exists() and menu.winfo_ismapped())
            except Exception:
                still_open = False
            if still_open and attempt < 150:
                self.root.after(20, lambda: run(attempt + 1))
                return
            try:
                fn(*args)
            except Exception:
                log("menu action failed: %s" % traceback.format_exc())

        self.root.after(20, run)

    def set_cfg(self, key, val):
        old = self.cfg.get(key)
        self.cfg[key] = val
        save_json(CFG_PATH, self.cfg)
        if key == "zoom":
            try:
                self.apply_zoom(init=False)
            except Exception:
                log("apply_zoom failed: %s" % traceback.format_exc())
                self.cfg[key] = old
                save_json(CFG_PATH, self.cfg)
                try:
                    self.apply_zoom(init=False)
                except Exception:
                    pass
        else:
            if key in ("outfit", "pants", "shoes", "mask", "item"):
                self.stop_hug()
            self.reload_look()

    def choose_water(self, mins):
        self.cfg["water_interval_min"] = int(mins)
        save_json(CFG_PATH, self.cfg)
        if mins > 0:
            self.next_water_at = time.time() + mins * 60
            self.say("好的！每 %d 分钟提醒你喝水～" % mins, 2600)
        else:
            self.next_water_at = None
            self.say("已关闭喝水提醒", 1800)

    def quit(self):
        save_json(CFG_PATH, self.cfg)
        self.close_picker()
        try:
            self.root.destroy()
        except Exception:
            pass

    # ------------------------------------------------------------ bubble
    def say(self, text, duration=3000):
        try:
            self.hide_bubble()
            top = tk.Toplevel(self.root)
            top.overrideredirect(True)
            try:
                top.attributes("-topmost", True)
            except Exception:
                pass
            top.configure(bg="white")
            lbl = tk.Label(top, text=text, bg="white", fg="#333333",
                           font=(FONT_UI, 12), padx=12, pady=8,
                           highlightthickness=1, highlightbackground="#c9c9c9")
            lbl.pack()
            top.update_idletasks()
            bw = max(60, top.winfo_reqwidth())
            bh = max(30, top.winfo_reqheight())
            px, py = self.root.winfo_x(), self.root.winfo_y()
            sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
            bx = px + self.win_w // 2 - bw // 2
            by = py - bh - 4
            if by < 10:
                by = py + self.win_h + 4
            bx = max(10, min(bx, sw - bw - 10))
            top.geometry("%dx%d+%d+%d" % (bw, bh, bx, by))
            self.bubble = top
            self.bubble_rel = (bx - px, by - py)
            self.bubble_after = self.root.after(duration, self.hide_bubble)
        except Exception:
            log("say failed: %s" % traceback.format_exc())

    def hide_bubble(self):
        if self.bubble_after is not None:
            try:
                self.root.after_cancel(self.bubble_after)
            except Exception:
                pass
            self.bubble_after = None
        try:
            if self.bubble is not None:
                self.bubble.destroy()
        except Exception:
            pass
        self.bubble = None
        self.bubble_rel = None

    def sync_bubble(self, px=None, py=None):
        if self.bubble is None or self.bubble_rel is None:
            return
        try:
            if px is None or py is None:
                px, py = self.root.winfo_x(), self.root.winfo_y()
            self.bubble.geometry("+%d+%d" % (px + self.bubble_rel[0], py + self.bubble_rel[1]))
        except Exception:
            pass

    # ------------------------------------------------------------ loop
    def tick(self):
        now = time.time()
        dt = now - self.last_tick
        self.last_tick = now
        self.breath_t += dt

        if self.mic_mode:
            self.mic_acc += dt * 16.0
            if (not self.mic_sound_started) and self.mic_acc >= 48.0:
                self.mic_sound_started = True
                self.play(self.mic_audio)
            if self.mic_acc >= 80.0 * 2 and self.mic_sound_started:
                self.mic_mode = False
                self.mic_frames = []

        # 静置睡觉状态（鼠标一动立刻醒）
        self.update_sleep_state(now)

        # 抱抱动画
        hug_img = self._hug_step(now)

        dy = 2.5 * math.sin(self.breath_t * 2 * math.pi / 3.6)
        dx = 0.0
        if self.anim_frames is not None:
            self.anim_t += dt
            while self.anim_frames and self.anim_t >= self.anim_frames[0][0]:
                d, fx, fy = self.anim_frames.pop(0)
                self.anim_t -= d
                self.anim_dx, self.anim_dy = fx, fy
            if not self.anim_frames:
                self.anim_frames = None
                self.anim_dx = self.anim_dy = 0.0
        dx += getattr(self, "anim_dx", 0.0)
        dy += getattr(self, "anim_dy", 0.0)

        img = None
        if self.mic_mode and self.mic_frames:
            idx = min(len(self.mic_frames) - 1, int(self.mic_acc))
            img = self.mic_frames[idx]
        elif hug_img is not None:
            img = hug_img
        elif self.sleeping:
            img = self.sleep_photo()
        if img is None:
            img = self.look_photo
        try:
            if img is not None and self.item is not None:
                self.canvas.itemconfigure(self.item, image=img)
            if self.item is not None:
                self.canvas.coords(self.item, self.win_w // 2 + dx, self.win_h // 2 + dy)
        except Exception:
            pass   # 画布正在切换尺寸时忽略这一帧
        self.root.after(TICK_MS, self.tick)

    def slow_tick(self):
        now = time.time()
        interval = int(self.cfg.get("water_interval_min", 0) or 0)
        if interval > 0:
            if self.next_water_at is None:
                self.next_water_at = now + interval * 60
            elif now >= self.next_water_at:
                self.next_water_at = now + interval * 60
                self.water_remind()
        else:
            self.next_water_at = None
        if not self.mic_mode and not self.hug_mode and not self.sleeping and now >= self.idle_at:
            self.idle_at = now + random.uniform(20, 40)
            r = random.random()
            if r < 0.4:
                self.anim_frames = [(0.06, 0, -8), (0.06, 0, 0), (0.06, 0, -5), (0.06, 0, 0)]
            elif r < 0.7:
                self.anim_frames = [(0.05, -5, 0), (0.05, 5, 0), (0.05, -4, 0), (0.05, 0, 0)]
            self.anim_t = 0.0
        self.root.after(1000, self.slow_tick)

    def water_remind(self):
        self.stop_hug()
        self.anim_frames = [(0.05, 0, -10), (0.05, 0, -20), (0.05, 0, -28), (0.05, 0, -20),
                            (0.05, 0, -10), (0.05, 0, 0)]
        self.anim_t = 0.0
        self.say("到点啦～该喝水了！", 6000)
        self.play(self.water_audio)

    # ------------------------------------------------------------ errors
    def _on_tk_error(self, exc, val, tb):
        log("Tk callback error: %s" % "".join(traceback.format_exception(exc, val, tb)))

    # ------------------------------------------------------------ selftest
    def run_selftest(self):
        steps = []

        def ok(name, cond):
            steps.append((name, bool(cond)))

        def step_main():
            # 旧配置回退：优先「33桌宠·换装版」，没有则沿用 v1.0.2 的「33桌宠」
            try:
                tmp = tempfile.mkdtemp(prefix="petwin-cfg-")
                g = globals()
                old = (g["CFG_DIR"], g["CFG_PATH"], g["LEGACY_CFG_PATHS"], g["APP_DATA"])
                g["APP_DATA"] = tmp
                g["CFG_DIR"] = os.path.join(tmp, APP_NAME)
                g["CFG_PATH"] = os.path.join(tmp, APP_NAME, "config.json")
                p102 = os.path.join(tmp, "33桌宠", "config.json")
                os.makedirs(os.path.dirname(p102), exist_ok=True)
                with open(p102, "w", encoding="utf-8") as f:
                    f.write('{"outfit": "tec"}')
                g["LEGACY_CFG_PATHS"] = [os.path.join(tmp, "33桌宠·换装版", "config.json"), p102]
                migrated = migrate_legacy_cfg()
                loaded = load_json(g["CFG_PATH"], {}) if migrated else {}
                g["CFG_DIR"], g["CFG_PATH"], g["LEGACY_CFG_PATHS"], g["APP_DATA"] = old
                shutil.rmtree(tmp, ignore_errors=True)
                ok("legacy_cfg_fallback", migrated and loaded.get("outfit") == "tec")
            except Exception:
                ok("legacy_cfg_fallback", False)

            # 立绘 109 套
            good = True
            for o, _ in OUTFITS:
                for p, _ in PANTS:
                    for sh, _ in SHOES:
                        for m, _ in MASKS:
                            for i, _ in ITEMS:
                                self.cfg.update(outfit=o, pants=p, shoes=sh, mask=m, item=i)
                                self.reload_look()
                                if self.look_photo is None:
                                    good = False
            ok("looks(109)", good)

            # 睡觉表情 109 套
            sleep_paths = set()
            good = True
            for o, _ in OUTFITS:
                for p, _ in PANTS:
                    for sh, _ in SHOES:
                        for m, _ in MASKS:
                            for i, _ in ITEMS:
                                self.cfg.update(outfit=o, pants=p, shoes=sh, mask=m, item=i)
                                path = sleep_image_path(self.cfg)
                                if os.path.exists(path):
                                    sleep_paths.add(path)
                                else:
                                    good = False
            ok("sleep_looks(109)", good and len(sleep_paths) == 109)

            # 单品切图 11 张
            pieces = 0
            good = True
            for key, _, vals in PICKER_CATS:
                for val, label, rel in vals:
                    if rel is None:
                        continue
                    pieces += 1
                    p = os.path.join(PIECES, rel)
                    if not os.path.exists(p):
                        good = False
            ok("pieces(11)", good and pieces == 11)

            ok("mic_frames(80)", len(self.mic_paths) == 80)
            ok("hug_frames(96)", len(self.hug_paths) == 96)
            ok("water_audio_wav", os.path.exists(self.water_audio) and self.water_audio.endswith(".wav"))
            ok("hug_audio_wav", os.path.exists(self.hug_audio) and self.hug_audio.endswith(".wav"))
            ok("sleep_timeout_300s", SLEEP_AFTER == 300.0)
            ok("hug_audio_at_0.9s", abs(HUG_AUDIO_AT - 0.9) < 1e-6)

            # 默认造型：单击不弹面板
            self.cfg.update(DEFAULT_LOOK)
            self.reload_look()
            self.mic_mode = False
            self.hug_mode = False
            self.click_action()
            self.root.update()
            ok("click_no_picker", self.panel is None and not self.mic_mode and not self.hug_mode)

            # 打开面板
            self.open_picker()
            self.root.update()
            pn = self.panel
            ok("picker_open", pn is not None)
            ok("picker_size_560x566", pn is not None and pn.W == 560 and pn.H == 566 and
               pn.win.winfo_width() == 560 and pn.win.winfo_height() == 566)
            ok("picker_tabs_no_all", [k for k, _ in PICKER_TABS] == ["outfit", "pants", "shoes", "mask", "item"])
            items0 = pn.items_for_tab("outfit") if pn else []
            ok("tab_items_are_pieces", len(items0) == 4 and
               all((p is None) or p.startswith(PIECES) for _l, _v, p in items0))
            ok("draw", pn is not None and pn._draw_count >= 1 and len(pn._card_rects) == 4)

            # 点击卡片选中（先切到裤子分类，点「黑长裤」= 第 2 张卡）
            class Ev:
                def __init__(self, x, y):
                    self.x, self.y = int(x), int(y)
                    self.x_root, self.y_root = int(pn.win.winfo_x() + x), int(pn.win.winfo_y() + y)

            def click_canvas(x, y):
                pn.on_press(Ev(x, y))
                pn.on_release(Ev(x, y))

            pn.tab = "pants"
            pn.draw()
            r = pn._card_rects[1][1]
            click_canvas((r[0] + r[2]) / 2.0, (r[1] + r[3]) / 2.0)
            ok("picker_click_selects", self.cfg["pants"] == "black_pants" and self.cfg["outfit"] == "white")
            ok("select_state", self.is_value_selected("pants", "black_pants") and
               not self.is_value_selected("pants", "black_shorts"))
            ok("footer_normal", footer_lines(self.cfg)[0][0].startswith("当前：白衬衫"))

            # 腰带：保安服 → 底部两行提示；再选裤子回到白衬衫默认造型
            pn.tab = "outfit"
            pn.draw()
            r = pn._card_rects[3][1]       # 保安服
            click_canvas((r[0] + r[2]) / 2.0, (r[1] + r[3]) / 2.0)
            ok("guard_pick", self.cfg["outfit"] == "guard")
            fl = footer_lines(self.cfg)
            ok("guard_footer_hint", len(fl) == 2 and fl[1][1] == "hint" and "彩蛋" in fl[1][0])
            ok("guard_other_unselected", not self.is_value_selected("pants", "black_pants"))
            pn.tab = "pants"
            pn.draw()
            r = pn._card_rects[0][1]       # 绿短裤
            click_canvas((r[0] + r[2]) / 2.0, (r[1] + r[3]) / 2.0)
            ok("leave_guard", self.cfg["outfit"] == "white" and self.cfg["pants"] == "black_shorts")

            # 面板拖动：<=4px 不算拖；拖动 40px 窗口跟着走
            x0, y0 = pn.win.winfo_x(), pn.win.winfo_y()
            pn.on_press(Ev(280, 30))
            ev = Ev(280, 30)
            ev.x_root = pn._root_origin[0] + 2
            pn.on_drag(ev)
            moved_small = (pn.win.winfo_x(), pn.win.winfo_y()) != (x0, y0)
            ev2 = Ev(280, 30)
            ev2.x_root = pn._root_origin[0] + 40
            pn.on_drag(ev2)
            self.root.update()
            dx_moved = pn.win.winfo_x() - x0
            pn.on_release(ev2)
            self.root.update()
            ok("picker_drag_threshold", not moved_small)
            ok("picker_draggable", dx_moved == 40)

            # 面板打开时不算静置
            self._cursor_hook = lambda: (200, 200)
            self._mouse_pos = (200, 200)
            self.last_activity = time.time() - 400
            self.anim_frames = None
            self.update_sleep_state(track=True)
            ok("sleep_blocked_by_panel", not self.sleeping)

            # 关闭面板（点右上角关闭）
            pn.draw()
            cx, cy, cw, ch = pn._close_rect
            click_canvas(cx + cw / 2.0, cy + ch / 2.0)
            self.root.update()
            ok("picker_close", self.panel is None)

            # 保安服单击 → 麦克风动画
            self.cfg.update(outfit="guard", pants="black_pants", shoes="shoes", mask="none", item="none")
            self.reload_look()
            self.mic_mode = False
            self.click_action()
            ok("guard_click_mic", self.mic_mode)
            self.mic_mode = False
            self.mic_frames = []

            # 抱抱：白衬衫 + 黑长裤 + 茄子眼罩（手持物不限）
            self.cfg.update(outfit="white", pants="black_pants", shoes="bare", mask="egg", item="dove")
            self.reload_look()
            ok("hug_condition", is_hug_look(self.cfg))
            self.cfg["item"] = "egg"
            self.hug_mode = False
            self.last_played = None
            self.click_action()
            ok("hug_click_start", self.hug_mode)
            now = time.time()
            self.hug_start = now - 0.4
            self._hug_step(now)
            ok("hug_audio_waits_0.9s", self.last_played != self.hug_audio)
            self.hug_start = now - 0.95
            self._hug_step(now)
            ok("hug_audio_starts_0.9s", self.last_played == self.hug_audio)
            self.hug_start = now - 4.5
            fr = self._hug_step(now)
            ok("hug_finish", fr is None and not self.hug_mode)
            # 切装扮会中止抱抱
            self.hug_action()
            self.apply_pick_value("pants", "black_shorts")
            ok("hug_stop_on_change", not self.hug_mode)

            # 绿短裤造型下单击无反应
            self.cfg.update(outfit="white", pants="black_shorts", shoes="bare", mask="egg", item="egg")
            self.reload_look()
            self.mic_mode = False
            self.click_action()
            ok("green_shorts_no_click", not self.mic_mode and not self.hug_mode)

            # 静置 5 分钟 → 睡觉；鼠标一动即醒
            self._cursor_hook = lambda: (300, 300)
            self._mouse_pos = (300, 300)
            self.anim_frames = None
            self.sleeping = False
            self.last_activity = now - 301
            self.update_sleep_state(now)
            ok("sleep_after_5min", self.sleeping and self.sleep_photo() is not None)
            now2 = now + 0.04
            self._cursor_hook = lambda: (340, 300)
            self.update_sleep_state(now2)
            ok("sleep_wakes_on_mouse_move", not self.sleeping)
            self._cursor_hook = None

            # 喝水提醒：播放新版 water.wav，并中止抱抱
            self.last_played = None
            self.hug_mode = True
            self.hug_start = time.time()
            self.water_remind()
            ok("water_sound_remind", self.last_played == self.water_audio and not self.hug_mode)

            # 气泡跟随
            self.say("测试气泡", 500)
            self.root.update()
            ok("bubble", self.bubble is not None)
            try:
                if self.bubble is not None and self.bubble_rel is not None:
                    nx, ny = self.root.winfo_x() - 30, self.root.winfo_y() - 20
                    self.root.geometry("+%d+%d" % (nx, ny))
                    self.root.update()
                    self.sync_bubble(nx, ny)
                    self.root.update()
                    ok("bubble_follow",
                       (self.bubble.winfo_x() - self.root.winfo_x() == self.bubble_rel[0] and
                        self.bubble.winfo_y() - self.root.winfo_y() == self.bubble_rel[1]))
                else:
                    ok("bubble_follow", False)
            except Exception:
                ok("bubble_follow", False)

            # 回归（v1.0.2 修复）：调整大小之后事件绑定仍有效
            hits = []
            orig_press = self.on_press

            def probe(ev):
                hits.append(1)
                orig_press(ev)

            self.on_press = probe
            binds_ok = True
            for z, _ in ZOOMS:
                self.set_cfg("zoom", z)
                self.root.update()
                for seq in ("<ButtonPress-1>", "<B1-Motion>", "<ButtonRelease-1>", "<Button-3>"):
                    if not self.root.bind(seq):
                        binds_ok = False
                self.canvas.event_generate("<ButtonPress-1>", x=5, y=5)
                self.root.update()
            self.on_press = orig_press
            self.dragging = False
            self.bind_events()
            ok("resize_keeps_events", binds_ok and len(hits) == len(ZOOMS))

            # 恢复默认造型，退出
            self.set_cfg("zoom", 1.0)
            self.cfg.update(DEFAULT_LOOK)
            self.reload_look()
            all_ok = all(ok for _, ok in steps)
            for n, okv in steps:
                print(("PASS " if okv else "FAIL ") + n, flush=True)
            print("SELFTEST " + ("PASS" if all_ok else "FAIL"), flush=True)
            self.quit()

        self.root.after(400, step_main)

    def run(self):
        if IS_SELFTEST:
            self.run_selftest()
        self.root.mainloop()


def main():
    guard = acquire_single_instance()
    if guard is None:
        log("another instance is running, exit")
        return
    app = PetWin()
    app._instance_guard = guard
    app.run()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log("fatal: %s" % traceback.format_exc())
        raise
