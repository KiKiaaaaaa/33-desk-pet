#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
鸽的桌宠（Mac，原名 33桌宠 · 换装版）
按单品切图进行可视化换装：右键「换个装扮」打开居中面板，按 衣服/裤子/鞋子/眼罩/手持物 分类换装。

要点：
  1) 装饰面板以单品切图（不上身）展示每个分类下的全部单品，点击即刻换上
  2) 仅右键菜单「换个装扮」打开面板，单击桌宠不弹窗（保安服保留麦克风彩蛋；
     白衬衫+黑长裤+茄子眼罩 时单击触发「抱抱」动画，动画播到第 0.9 秒时开始播放音频；
     桌面鼠标静置满 5 分钟（SLEEP_AFTER）自动换成睡觉表情立绘，鼠标一动即醒）
  3) 面板打开时位于屏幕正中间，固定尺寸不随分类切换变化，可按住面板空白处拖动
  4) UI 取色自 IP 形象（白衬衫的暖白、眼罩的紫、镜框的蓝、发色的深墨）
  5) 其余行为（喝水提醒、拖动、大小、退出）保持原样
"""
import json
import math
import os
import random
import shutil
import subprocess
import sys
import time

import objc
import Foundation
from Foundation import NSObject, NSString, NSTimer, NSMutableDictionary
from AppKit import (
    NSApplication, NSApp, NSWindow, NSView, NSMenu, NSMenuItem, NSImage,
    NSColor, NSBezierPath, NSFont, NSParagraphStyle, NSMutableParagraphStyle,
    NSGraphicsContext, NSEvent, NSScreen, NSSound, NSScrollView, NSGradient,
    NSApplicationActivationPolicyAccessory,
    NSWindowStyleMaskBorderless, NSBackingStoreBuffered, NSFloatingWindowLevel,
    NSWindowCollectionBehaviorCanJoinAllSpaces, NSWindowCollectionBehaviorStationary,
    NSCompositingOperationSourceOver,
    NSFontAttributeName, NSForegroundColorAttributeName, NSParagraphStyleAttributeName,
    NSMakeRect, NSZeroRect, NSRectFill, NSMakePoint, NSMouseInRect, NSInsetRect,
    NSIntersectsRect,
    NSTrackingArea, NSTrackingMouseEnteredAndExited, NSTrackingMouseMoved,
    NSTrackingActiveAlways, NSTrackingInVisibleRect,
)
from Quartz import (
    CGContextSaveGState, CGContextRestoreGState, CGContextTranslateCTM,
    CGContextRotateCTM, CGContextScaleCTM,
)

APP_NAME = "鸽的桌宠"
IS_SELFTEST = "--selftest" in sys.argv
# 离屏渲染验收：--shot <输出前缀>，把面板/桌宠画成 PNG（无需录屏权限）
SHOT_PREFIX = None
if "--shot" in sys.argv:
    try:
        SHOT_PREFIX = sys.argv[sys.argv.index("--shot") + 1]
    except Exception:
        SHOT_PREFIX = "/tmp/pet33-shot"

# ---------------------------------------------------------------- 路径
if getattr(sys, "frozen", False):
    RES_DIR = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
else:
    RES_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(RES_DIR, "assets")
THUMBS = os.path.join(ASSETS, "thumbs")
PIECES = os.path.join(ASSETS, "pieces")
LOOKS_SLEEP = os.path.join(ASSETS, "looks_sleep")   # 睡觉表情立绘（只换脸，衣服等与 looks_v4 一致）

# 用户可写配置目录（与原版隔离，避免互相覆盖）
CFG_DIR = os.path.join(os.path.expanduser("~"), "Library", "Application Support", APP_NAME)
CFG_PATH = os.path.join(CFG_DIR, "config.json")
# 自测 / 截图模式不污染真实配置
if "--selftest" in sys.argv:
    CFG_PATH = "/tmp/pet33-selftest-config.json"
elif "--shot" in sys.argv:
    CFG_PATH = "/tmp/pet33-shot-config.json"

# 改名前的配置目录：首次以新名字启动时沿用旧配置（装扮、位置、大小、喝水提醒）
# 依次尝试：换装版（33桌宠·换装版）→ 上一次上传 GitHub 的正式版（v1.0.2，33桌宠）
LEGACY_CFG_PATHS = [
    os.path.join(os.path.expanduser("~"), "Library",
                 "Application Support", "33桌宠·换装版", "config.json"),
    os.path.join(os.path.expanduser("~"), "Library",
                 "Application Support", "33桌宠", "config.json"),
]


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

# 换装面板分类：[(key, 中文名, [(取值, 标签, 单品切图相对路径)])]
# 路径为 None 表示「不穿 / 不戴 / 空手」，面板里用占位符展示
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

TICK = 0.04  # 25 fps

# ---------------------------------------------------------------- 取色自 IP 形象
C_INK = (0.17, 0.16, 0.22, 1.0)         # 发色 深墨
C_INK_SOFT = (0.40, 0.39, 0.47, 1.0)    # 次级文字
C_INK_MUTE = (0.62, 0.61, 0.69, 1.0)    # 弱化文字
C_PURPLE = (0.61, 0.49, 0.87, 1.0)      # 眼罩紫
C_PURPLE_DEEP = (0.52, 0.39, 0.80, 1.0)
C_PURPLE_SOFT = (0.80, 0.74, 0.93, 1.0)
C_LAV = (0.945, 0.930, 0.985, 1.0)      # 淡紫底
C_LAV2 = (0.905, 0.885, 0.965, 1.0)
C_WHITE = (1.0, 1.0, 1.0, 1.0)
C_LINE = (0.905, 0.890, 0.950, 1.0)     # 描边
C_BLUE = (0.36, 0.49, 0.98, 1.0)        # 镜框蓝
C_SKIN = (0.98, 0.90, 0.84, 1.0)        # 肤色

LINES_IDLE = [
    "我在这儿陪着你～",
    "今天也要开开心心！",
    "需要喝水的时候喊我！",
    "点我试试看？",
    "鸽的桌宠随时待命！",
    "工作辛苦啦，休息一下～",
]


def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        out = dict(default)
        out.update(data)
        return out
    except Exception:
        return dict(default)


def audio_duration(path, fallback=2.65):
    try:
        out = subprocess.check_output(["afinfo", path], stderr=subprocess.STDOUT, text=True)
        for line in out.splitlines():
            if "duration:" in line.lower():
                return float(line.split(":")[-1].strip().split()[0])
    except Exception:
        pass
    return fallback


def save_json(path, data):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# ---------------------------------------------------------------- 装扮数据
def look_key(cfg):
    if cfg["outfit"] == "guard":
        return "guard"
    return "%s__%s__%s__%s__%s" % (cfg["outfit"], cfg["pants"], cfg["shoes"], cfg["mask"], cfg["item"])


def look_image_path(cfg):
    return os.path.join(ASSETS, "looks_v4", look_key(cfg) + ".png")


def look_thumb_path(cfg):
    p = os.path.join(THUMBS, look_key(cfg) + ".png")
    return p if os.path.exists(p) else look_image_path(cfg)


# 抱抱彩蛋：白衬衫 + 黑长裤 + 茄子眼罩 时点击桌宠触发（与 asset/anim/hug 的 96 帧 4s 动画对应）
HUG_FPS = 24.0
HUG_FADE = 0.24      # 动画播完后淡回静态立绘的过渡时长(s)
HUG_AUDIO_AT = 0.9   # 抱抱动画播到第 0.9 秒时再起音频（试听调参；张嘴帧是 29/24≈1.21s）
HUG_LOOK = {"outfit": "white", "pants": "black_pants", "mask": "egg"}


# 睡觉表情：桌面鼠标静止（无移动）超过 SLEEP_AFTER 秒后，立绘换成 assets/looks_sleep/ 里的睡觉表情版
SLEEP_AFTER = 300.0   # 5 分钟
SLEEP_EPS = 0.8       # 鼠标位移超过该点数(px)算「有动作」


def sleep_image_path(cfg):
    return os.path.join(LOOKS_SLEEP, look_key(cfg) + ".png")


def is_hug_look(cfg):
    """只看 白衬衫+黑长裤+茄子眼罩 三项，鞋子/手持物不限。"""
    return all(cfg.get(k) == v for k, v in HUG_LOOK.items())


def look_label(cfg):
    if cfg["outfit"] == "guard":
        return "保安服"
    # 标签优先体现区分度最高的属性：手持物 > 眼罩 > 空手
    if cfg["item"] != "none":
        tag = ITEM_NAME[cfg["item"]]
    elif cfg["mask"] != "none":
        tag = MASK_NAME[cfg["mask"]]
    else:
        tag = "空手"
    return "%s·%s" % (OUTFIT_NAME[cfg["outfit"]], tag)

def footer_lines(cfg):
    """底部「当前」区文案：[(文字, 样式)]，样式 main=常规 / hint=紫色提示"""
    if cfg.get("outfit") == "guard":
        return [("当前：保安服", "main"),
                ("保安服状态下不可选择其他装扮，点一下桌宠有彩蛋", "hint")]
    return [("当前：%s" % look_label(cfg), "main")]


def build_all_looks():
    """全部 109 套装扮：[(label, cfg, thumb_path)]"""
    out = []
    for o, _ in OUTFITS:
        if o == "guard":
            cfg = {"outfit": "guard", "pants": "black_pants", "shoes": "shoes",
                   "mask": "none", "item": "none"}
            out.append((look_label(cfg), cfg, look_thumb_path(cfg)))
            continue
        for p, _ in PANTS:
            for sh, _ in SHOES:
                for m, _ in MASKS:
                    for it, _ in ITEMS:
                        cfg = {"outfit": o, "pants": p, "shoes": sh, "mask": m, "item": it}
                        out.append((look_label(cfg), cfg, look_thumb_path(cfg)))
    return out


def col(c):
    return NSColor.colorWithCalibratedRed_green_blue_alpha_(c[0], c[1], c[2], c[3])


def text_attrs(size, color, bold=False, center=False, spacing=2.0):
    attrs = NSMutableDictionary.dictionary()
    f = NSFont.boldSystemFontOfSize_(size) if bold else NSFont.systemFontOfSize_(size)
    attrs.setObject_forKey_(f, NSFontAttributeName)
    attrs.setObject_forKey_(color, NSForegroundColorAttributeName)
    st = NSMutableParagraphStyle.alloc().init()
    st.setLineSpacing_(spacing)
    if center:
        st.setAlignment_(2)
    attrs.setObject_forKey_(st, NSParagraphStyleAttributeName)
    return attrs


def draw_text(text, rect, attrs):
    NSString.stringWithString_(text).drawInRect_withAttributes_(rect, attrs)


def measure_text(text, size, bold=False):
    f = NSFont.boldSystemFontOfSize_(size) if bold else NSFont.systemFontOfSize_(size)
    return float(NSString.stringWithString_(text).sizeWithAttributes_({NSFontAttributeName: f}).width)


def draw_text_centered(text, cx, y, size, color, bold=False, height=16):
    """按实际文字宽度手动居中（比段落样式可靠）。"""
    tw = measure_text(text, size, bold)
    draw_text(text, NSMakeRect(cx - tw / 2.0 - 2, y, tw + 4, height),
              text_attrs(size, color, bold))


def draw_text_centered_rect(text, rect, size, color, bold=False):
    """在矩形内水平 + 垂直居中绘制单行文字（按字体实际测量的宽高）。"""
    f = NSFont.boldSystemFontOfSize_(size) if bold else NSFont.systemFontOfSize_(size)
    st = NSString.stringWithString_(text)
    sz = st.sizeWithAttributes_({NSFontAttributeName: f})
    tw, th = float(sz.width), float(sz.height)
    x = rect.origin.x + (rect.size.width - tw) / 2.0
    y = rect.origin.y + (rect.size.height - th) / 2.0
    st.drawInRect_withAttributes_(NSMakeRect(x, y, tw + 2.0, th + 1.0),
                                  text_attrs(size, color, bold, spacing=0.0))


# ---------------------------------------------------------------- 气泡窗口
class BubbleView(NSView):
    def initWithText_(self, text):
        self = objc.super(BubbleView, self).init()
        if self is None:
            return None
        self._text = NSString.stringWithString_(text)
        self._pstyle = NSMutableParagraphStyle.alloc().init()
        self._pstyle.setLineSpacing_(3)
        self._sentinel = text
        return self

    def isOpaque(self):
        return False

    def drawRect_(self, rect):
        w, h = rect.size.width, rect.size.height
        path = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(NSMakeRect(2, 2, w - 4, h - 4), 10, 10)
        NSColor.colorWithCalibratedRed_green_blue_alpha_(1.0, 1.0, 1.0, 0.98).setFill()
        path.fill()
        NSColor.colorWithCalibratedRed_green_blue_alpha_(0.78, 0.78, 0.78, 1.0).setStroke()
        path.setLineWidth_(1.5)
        path.stroke()
        attrs = NSMutableDictionary.dictionary()
        attrs.setObject_forKey_(NSFont.systemFontOfSize_(13), NSFontAttributeName)
        attrs.setObject_forKey_(NSColor.colorWithCalibratedRed_green_blue_alpha_(0.2, 0.2, 0.2, 1), NSForegroundColorAttributeName)
        attrs.setObject_forKey_(self._pstyle, NSParagraphStyleAttributeName)
        self._text.drawInRect_withAttributes_(NSMakeRect(10, 8, w - 20, h - 16), attrs)


def text_size(text, max_w=230):
    st = NSMutableParagraphStyle.alloc().init()
    st.setLineSpacing_(3)
    attrs = {NSFontAttributeName: NSFont.systemFontOfSize_(13), NSParagraphStyleAttributeName: st}
    b = Foundation.NSString.stringWithString_(text).boundingRectWithSize_options_attributes_(
        (max_w, 999), 1, attrs)
    return min(max_w, math.ceil(b.size.width)) + 24, math.ceil(b.size.height) + 20


# ---------------------------------------------------------------- 桌宠视图
class SmoothDrag:
    """窗口拖动防抖。

    指针（尤其触控板）坐标是连续小数，而窗口原点只能落在整数点上（setFrameOrigin 会把
    小数截断成整点），直接用 origin + 小数位移会在边界处 1pt 来回跳、内容发抖。
    这里把目标位置四舍五入到整点，并加 HYST 滞回：指针偏离已提交位置不足 0.75pt 时不移动。
    """

    HYST = 0.75

    def __init__(self):
        self.clear()

    def clear(self):
        self.origin = None
        self.mouse = None
        self.cur = None

    def active(self):
        return self.origin is not None and self.mouse is not None

    def start(self, frame_origin, mouse):
        self.origin = (float(frame_origin[0]), float(frame_origin[1]))
        self.mouse = (float(mouse[0]), float(mouse[1]))
        self.cur = (self.origin[0], self.origin[1])

    def delta(self, mouse):
        return (float(mouse[0]) - self.mouse[0], float(mouse[1]) - self.mouse[1])

    def _axis(self, target, cur):
        if abs(target - cur) < self.HYST:
            return None
        return float(math.floor(target + 0.5))

    def next_origin(self, mouse, cur=None):
        """返回本次应提交的整数原点 (x, y)；位移不足滞回阈值时返回 None。"""
        if not self.active():
            return None
        if cur is not None:
            self.cur = (float(cur[0]), float(cur[1]))
        dx, dy = self.delta(mouse)
        nx = self._axis(self.origin[0] + dx, self.cur[0])
        ny = self._axis(self.origin[1] + dy, self.cur[1])
        if nx is None and ny is None:
            return None
        c = (nx if nx is not None else self.cur[0],
             ny if ny is not None else self.cur[1])
        self.cur = c
        return (int(round(c[0])), int(round(c[1])))


class PetView(NSView):
    def initWithApp_(self, app):
        self = objc.super(PetView, self).init()
        if self is None:
            return None
        self.app = app
        return self

    def isOpaque(self):
        return False

    def acceptsFirstMouse_(self, event):
        return True

    def drawRect_(self, rect):
        NSColor.clearColor().set()
        NSRectFill(rect)
        self.app.draw_pet()

    def mouseDown_(self, event):
        self.app.onMouseDown_(event)

    def mouseDragged_(self, event):
        self.app.onMouseDrag_(event)

    def mouseUp_(self, event):
        self.app.onMouseUp_(event)

    def rightMouseDown_(self, event):
        self.app.onRightClick_(event)


# ---------------------------------------------------------------- 换装面板：单品切图网格
class LookGridView(NSView):
    """可滚动的单品切图网格（flipped 坐标系，自上而下排列）。"""

    PAD = 12
    GAP = 10
    COLS = 3
    STAGE_H = 150   # 单品图展示区高度
    LABEL_H = 30    # 底部标签高度

    def initWithApp_items_(self, app, items):
        self = objc.super(LookGridView, self).init()
        if self is None:
            return None
        self.app = app
        self.items = items or []      # [(label, value, path)]，path 为 None 表示占位
        self.tab = "outfit"
        self.hover = -1
        self._images = {}
        self._img_size = {}
        self._press_idx = -1
        self._drag = SmoothDrag()
        self._dragging = False
        self.setFrame_(NSMakeRect(0, 0, 520, 100))
        self._layout()
        return self

    def isFlipped(self):
        return True

    def setItems_tab_(self, items, tab):
        self.items = items or []
        self.tab = tab
        self.hover = -1
        self._layout()
        self.setNeedsDisplay_(True)

    def cell_size(self):
        w = self.frame().size.width
        if w <= 0:
            w = 520
        cw = (w - 2 * self.PAD - (self.COLS - 1) * self.GAP) / float(self.COLS)
        ch = self.STAGE_H + self.LABEL_H
        return cw, ch

    def cell_rect(self, i):
        """第 i 个卡片的矩形；不足一行时该行整体水平居中。"""
        cw, ch = self.cell_size()
        w = self.frame().size.width or 520
        n = len(self.items)
        row, col_i = divmod(i, self.COLS)
        row_count = min(self.COLS, n - row * self.COLS)
        row_w = row_count * cw + (row_count - 1) * self.GAP
        x0 = self.PAD + (w - 2 * self.PAD - row_w) / 2.0 + col_i * (cw + self.GAP)
        y0 = self.PAD + row * (ch + self.GAP)
        return NSMakeRect(x0, y0, cw, ch)

    def _layout(self):
        cw, ch = self.cell_size()
        rows = int(math.ceil(len(self.items) / float(self.COLS))) if self.items else 0
        h = self.PAD * 2 + rows * ch + max(0, rows - 1) * self.GAP
        w = self.frame().size.width or 520
        # 文档视图至少铺满可视区域，空白处点击也能拖窗口
        try:
            sv = self.enclosingScrollView()
            if sv is not None:
                ch_view = float(sv.contentSize().height)
                if ch_view > 0:
                    h = max(h, ch_view)
        except Exception:
            pass
        self.setFrame_(NSMakeRect(0, 0, w, max(h, 10)))

    def updateTrackingAreas(self):
        for ta in list(self.trackingAreas() or []):
            self.removeTrackingArea_(ta)
        opts = (NSTrackingMouseEnteredAndExited | NSTrackingMouseMoved |
                NSTrackingActiveAlways | NSTrackingInVisibleRect)
        ta = NSTrackingArea.alloc().initWithRect_options_owner_userInfo_(
            self.bounds(), opts, self, None)
        self.addTrackingArea_(ta)
        # 悬停提示：显示该套的完整搭配
        self._set_tooltips(True)

    def _set_tooltips(self, on):
        """拖动/按住期间关掉悬停提示，避免窗口在指针下滑动时反复弹提示。"""
        try:
            self.removeAllToolTips()
            if on:
                self.addToolTipRect_owner_userData_(self.bounds(), self, None)
        except Exception:
            pass

    def view_stringForToolTip_point_userData_(self, view, tag, point, data):
        idx = self.index_at(point)
        if idx < 0:
            return None
        label, _, _ = self.items[idx]
        return "点击换上：%s" % label

    def image_for(self, path):
        img = self._images.get(path)
        if img is None:
            img = NSImage.alloc().initWithContentsOfFile_(path)
            self._images[path] = img
        return img

    def index_at(self, p):
        for i in range(len(self.items)):
            if NSMouseInRect(p, self.cell_rect(i), True):
                return i
        return -1

    def drawRect_(self, rect):
        max_w = self.cell_size()[0] - 22
        max_h = self.STAGE_H - 12
        for i, (label, val, path) in enumerate(self.items):
            card = self.cell_rect(i)
            if not NSIntersectsRect(card, rect):
                continue
            x0, y0 = card.origin.x, card.origin.y
            cw, ch = card.size.width, card.size.height
            sel = self.app.is_value_selected(self.tab, val)
            p = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(card, 12, 12)
            if sel:
                col(C_PURPLE_SOFT).setFill()
                p.fill()
                col(C_PURPLE).setStroke()
                p.setLineWidth_(2.0)
                p.stroke()
            elif i == self.hover:
                col(C_LAV).setFill()
                p.fill()
                col(C_PURPLE_SOFT).setStroke()
                p.setLineWidth_(1.2)
                p.stroke()
            else:
                col(C_WHITE).setFill()
                p.fill()
                col(C_LINE).setStroke()
                p.setLineWidth_(1.0)
                p.stroke()
            stage_y = y0 + 6
            if path:
                img = self.image_for(path)
                if img is not None:
                    sz = self._img_size.get(path)
                    if sz is None:
                        s0 = img.size()
                        sz = (float(s0.width), float(s0.height))
                        self._img_size[path] = sz
                    if sz[0] > 0 and sz[1] > 0:
                        scale = min(max_w / sz[0], max_h / sz[1])
                        iw, ih = sz[0] * scale, sz[1] * scale
                        ix = x0 + (cw - iw) / 2.0
                        iy = stage_y + (max_h - ih) / 2.0
                        # flipped 视图里直接画图会上下颠倒，这里翻转回来
                        ctx = NSGraphicsContext.currentContext()
                        ctx.saveGraphicsState()
                        cg = ctx.CGContext()
                        CGContextTranslateCTM(cg, 0, iy)
                        CGContextScaleCTM(cg, 1.0, -1.0)
                        img.drawInRect_fromRect_operation_fraction_(
                            NSMakeRect(ix, -ih, iw, ih), NSZeroRect,
                            NSCompositingOperationSourceOver, 1.0)
                        ctx.restoreGraphicsState()
            else:
                # 「不穿 / 不戴 / 空手」占位：虚线圆 + 短横线
                d = 58.0
                cx = x0 + cw / 2.0
                cy = stage_y + max_h / 2.0
                oval = NSBezierPath.bezierPathWithOvalInRect_(
                    NSMakeRect(cx - d / 2.0, cy - d / 2.0, d, d))
                col(C_LAV).setFill()
                oval.fill()
                col(C_PURPLE_SOFT).setStroke()
                oval.setLineWidth_(1.6)
                try:
                    oval.setLineDash_count_phase_([5.0, 4.0], 0.0)
                except Exception:
                    pass
                oval.stroke()
                line = NSBezierPath.bezierPath()
                line.moveToPoint_((cx - 10, cy))
                line.lineToPoint_((cx + 10, cy))
                col(C_INK_MUTE).setStroke()
                line.setLineWidth_(2.0)
                line.stroke()
            lab = label
            if measure_text(lab, 11, sel) > cw - 10:
                while len(lab) > 3 and measure_text(lab + "…", 11, sel) > cw - 10:
                    lab = lab[:-1]
                lab = lab + "…"
            draw_text_centered(lab, x0 + cw / 2.0, y0 + self.STAGE_H + 14, 11,
                               col(C_PURPLE_DEEP) if sel else col(C_INK_SOFT), bold=sel)
            if sel:
                b = NSMakeRect(x0 + cw - 22, y0 + 6, 16, 16)
                NSColor.whiteColor().setFill()
                NSBezierPath.bezierPathWithOvalInRect_(b).fill()
                col(C_PURPLE).setFill()
                NSBezierPath.bezierPathWithOvalInRect_(NSInsetRect(b, 3, 3)).fill()

    def acceptsFirstMouse_(self, event):
        return True

    # ---- 按下 / 拖动 / 松开：位移超过阈值算拖窗口，否则算点击选中
    def press_at(self, idx, screen_point):
        win = self.window()
        if win is None:
            return
        fr = win.frame()
        self._press_idx = idx
        self._drag.start((fr.origin.x, fr.origin.y), screen_point)
        self._dragging = False
        self._set_tooltips(False)

    def drag_to_screen(self, screen_point):
        if not self._drag.active():
            return
        dx, dy = self._drag.delta(screen_point)
        if not self._dragging and (abs(dx) + abs(dy)) > 4.0:
            self._dragging = True
            if self.hover != -1:
                self.hover = -1
                self.setNeedsDisplay_(True)
        if self._dragging:
            win = self.window()
            if win is not None:
                fo = win.frame().origin
                nxt = self._drag.next_origin(screen_point, (fo.x, fo.y))
                if nxt is not None:
                    win.setFrameOrigin_(nxt)

    def finish_press(self):
        if (not self._dragging) and 0 <= self._press_idx < len(self.items):
            label, val, _ = self.items[self._press_idx]
            self.app.apply_pick_value(self.tab, val)
            self.setNeedsDisplay_(True)
        was_pressed = self._press_idx >= 0 or self._dragging
        self._press_idx = -1
        self._dragging = False
        self._drag.clear()
        if was_pressed:
            self._set_tooltips(True)

    def mouseDown_(self, event):
        p = self.convertPoint_fromView_(event.locationInWindow(), None)
        idx = self.index_at(p)
        loc = self.window().convertPointToScreen_(event.locationInWindow())
        self.press_at(idx, (loc.x, loc.y))

    def mouseDragged_(self, event):
        loc = self.window().convertPointToScreen_(event.locationInWindow())
        self.drag_to_screen((loc.x, loc.y))

    def mouseUp_(self, event):
        self.finish_press()

    def mouseMoved_(self, event):
        # 按住/拖动窗口时不更新悬停高亮：窗口在指针下移动会让卡片来回闪
        if self._press_idx >= 0 or self._dragging:
            return
        p = self.convertPoint_fromView_(event.locationInWindow(), None)
        idx = self.index_at(p)
        if idx != self.hover:
            self.hover = idx
            self.setNeedsDisplay_(True)

    def mouseExited_(self, event):
        if self._press_idx >= 0 or self._dragging:
            return
        if self.hover != -1:
            self.hover = -1
            self.setNeedsDisplay_(True)


# ---------------------------------------------------------------- 换装面板：容器
class PickerView(NSView):
    HEADER_H = 76
    TABS_H = 46
    FOOTER_H = 44

    TABS = PICKER_TABS

    def initWithApp_(self, app):
        self = objc.super(PickerView, self).init()
        if self is None:
            return None
        self.app = app
        self.tab = "outfit"
        self._tab_rects = []
        self._close_rect = None
        self._drag = SmoothDrag()

        self.scroll = NSScrollView.alloc().initWithFrame_(NSMakeRect(16, 44, 528, 400))
        self.scroll.setDrawsBackground_(False)
        self.scroll.setHasVerticalScroller_(True)
        self.scroll.setAutohidesScrollers_(True)
        self.scroll.setBorderType_(0)
        self.grid = LookGridView.alloc().initWithApp_items_(app, [])
        self.scroll.setDocumentView_(self.grid)
        self.addSubview_(self.scroll)
        self.reload_grid()
        return self

    # ---- 数据：每个分类返回单品切图列表 [(label, value, piece_path_or_None)]
    def items_for_tab(self, tab):
        out = []
        for val, label, rel in PICKER_CAT_MAP.get(tab, []):
            path = os.path.join(PIECES, rel) if rel else None
            out.append((label, val, path))
        return out

    def reload_grid(self):
        items = self.items_for_tab(self.tab)
        self.grid.setItems_tab_(items, self.tab)
        self.grid.updateTrackingAreas()

    # ---- 布局
    def layoutNow(self):
        w = self.bounds().size.width
        h = self.bounds().size.height
        self.scroll.setFrame_(NSMakeRect(
            16, self.FOOTER_H, w - 32, h - self.HEADER_H - self.TABS_H - self.FOOTER_H))
        self.grid.setFrame_(NSMakeRect(0, 0, w - 32 - 14, 10))
        self.grid._layout()
        self.grid.setNeedsDisplay_(True)

    def drawRect_(self, rect):
        w = self.bounds().size.width
        h = self.bounds().size.height
        card = NSMakeRect(0.5, 0.5, w - 1, h - 1)
        p = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(card, 22, 22)
        col(C_WHITE).setFill()
        p.fill()
        col(C_LINE).setStroke()
        p.setLineWidth_(1.0)
        p.stroke()

        p.addClip()
        head = NSMakeRect(0, h - self.HEADER_H, w, self.HEADER_H)
        g = NSGradient.alloc().initWithStartingColor_endingColor_(
            col((0.925, 0.905, 0.985, 1.0)), col((0.990, 0.982, 1.0, 1.0)))
        g.drawInRect_angle_(head, -90)

        draw_text("换个装扮", NSMakeRect(22, h - 44, 220, 22),
                  text_attrs(16, col(C_INK), bold=True))
        draw_text("%s · %d 件单品" % (
                      PICKER_TAB_NAME.get(self.tab, ""), len(self.grid.items)),
                  NSMakeRect(22, h - 64, 360, 16), text_attrs(11, col(C_INK_MUTE)))

        cb = NSMakeRect(w - 44, h - 48, 26, 26)
        self._close_rect = cb
        col(C_LAV2).setFill()
        NSBezierPath.bezierPathWithOvalInRect_(cb).fill()
        draw_text_centered("✕", cb.origin.x + cb.size.width / 2.0, cb.origin.y + 5, 13,
                           col(C_INK_SOFT), bold=True)

        # 分类胶囊
        self._tab_rects = []
        pills = []
        total = 0.0
        for key, label in self.TABS:
            pw = measure_text(label, 12.5) + 26
            pills.append((key, label, pw))
            total += pw
        gap = 8
        total += gap * (len(pills) - 1)
        x = max(18.0, (w - total) / 2.0)
        y = h - self.HEADER_H - self.TABS_H + 12
        for key, label, pw in pills:
            r = NSMakeRect(x, y, pw, 26)
            self._tab_rects.append((key, r))
            pp = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(r, 13, 13)
            if key == self.tab:
                col(C_PURPLE).setFill(); pp.fill()
            else:
                col(C_LAV).setFill(); pp.fill()
                col(C_LINE).setStroke(); pp.setLineWidth_(1.0); pp.stroke()
            draw_text_centered_rect(label, r, 12.5,
                                    col(C_WHITE) if key == self.tab else col(C_PURPLE_DEEP))
            x += pw + gap

        # 底部分隔线 + 当前装扮
        col((0.92, 0.91, 0.96, 1.0)).setFill()
        NSRectFill(NSMakeRect(16, self.FOOTER_H - 1, w - 32, 1))
        lines = footer_lines(self.app.cfg)
        if len(lines) == 1:
            draw_text(lines[0][0], NSMakeRect(22, 14, w - 44, 18),
                      text_attrs(11.5, col(C_INK_SOFT)))
        else:
            draw_text(lines[0][0], NSMakeRect(22, 22, w - 44, 16),
                      text_attrs(11.5, col(C_INK_SOFT)))
            draw_text(lines[1][0], NSMakeRect(22, 6, w - 44, 15),
                      text_attrs(10.2, col(C_PURPLE_DEEP)))

    def recordDragStart_(self, screen_point):
        """记录拖动起点（屏幕坐标，原点左下角）。"""
        win = self.window()
        if win is None:
            return
        fr = win.frame()
        self._drag.start((fr.origin.x, fr.origin.y), screen_point)

    def dragToPoint_(self, screen_point):
        win = self.window()
        if win is None or not self._drag.active():
            return
        fo = win.frame().origin
        nxt = self._drag.next_origin(screen_point, (fo.x, fo.y))
        if nxt is not None:
            win.setFrameOrigin_(nxt)

    def mouseDown_(self, event):
        p = self.convertPoint_fromView_(event.locationInWindow(), None)
        if self._close_rect is not None and NSMouseInRect(p, self._close_rect, self.isFlipped()):
            self.app.close_picker()
            return
        for key, r in self._tab_rects:
            if NSMouseInRect(p, r, self.isFlipped()):
                if key != self.tab:
                    self.tab = key
                    self.reload_grid()
                    self.setNeedsDisplay_(True)
                    self.app.fit_picker_height()
                return
        # 点在标题栏/空白/底部等非控件区域：开始拖动窗口
        loc = NSEvent.mouseLocation()
        self.recordDragStart_((loc.x, loc.y))

    def mouseDragged_(self, event):
        if self._drag.active():
            loc = NSEvent.mouseLocation()
            self.dragToPoint_((loc.x, loc.y))

    def mouseUp_(self, event):
        self._drag.clear()

    def keyDown_(self, event):
        if event.keyCode() == 53:   # ESC 关闭
            self.app.close_picker()

    def acceptsFirstResponder(self):
        return True

    def acceptsFirstMouse_(self, event):
        return True


# ---------------------------------------------------------------- 主控制器
class PetApp(NSObject):
    def init(self):
        self = objc.super(PetApp, self).init()
        if self is None:
            return None
        self.cfg = load_json(CFG_PATH, DEFAULT_CFG)
        self.look_cache = {}
        self.mic_frames = []
        self.mic_mode = False
        self.mic_acc = 0.0
        self.mic_audio_pending = False
        self.mic_audio_done = False
        self.mic_audio_path = os.path.join(ASSETS, "audio", "mic.m4a")
        self.water_audio_path = os.path.join(ASSETS, "audio", "water.m4a")
        self.mic_audio_dur = audio_duration(self.mic_audio_path, 2.65)
        self.mic_audio_start = None
        self.mic_audio_triggered = False
        self.hug_frames = []
        self.hug_mode = False
        self.hug_start = 0.0
        self.hug_dur = 4.0
        self.hug_fade_start = None
        self.hug_audio_path = os.path.join(ASSETS, "audio", "hug.m4a")
        self.hug_audio_dur = audio_duration(self.hug_audio_path, 2.22)
        self.hug_audio_played = False
        self.sleep_cache = {}
        self.sleep_img = None
        self.sleeping = False
        self.last_activity = time.time()
        self._mouse_pos = None
        self.breath_t = random.uniform(0, 3)
        self.anim = None
        self.dragging = False
        self.drag_moved = False
        self.press_mouse = None
        self.press_origin = None
        self.next_water_at = None
        self.bubble_window = None
        self.bubble_timer = None
        self.bubble_rel = None
        self.idle_at = time.time() + random.uniform(18, 35)
        self.picker_window = None
        self.picker_view = None
        self.reload_look()
        self.load_mic()
        self.load_hug()
        self.last_tick = time.time()
        return self

    # ---------------- 资源
    def look_path(self):
        return look_key(self.cfg), look_image_path(self.cfg)

    def reload_look(self):
        self.stop_hug()
        key, path = self.look_path()
        if key not in self.look_cache:
            self.look_cache[key] = NSImage.alloc().initWithContentsOfFile_(path)
        self.look_img = self.look_cache[key]
        self.sleep_img = None

    def load_mic(self):
        d = os.path.join(ASSETS, "mic5")
        if not os.path.isdir(d):
            return
        files = sorted(f for f in os.listdir(d) if f.startswith("frame_") and f.endswith(".png"))
        self.mic_frames = [NSImage.alloc().initWithContentsOfFile_(os.path.join(d, f)) for f in files]
        self.mic_frames = [i for i in self.mic_frames if i is not None]

    def load_hug(self):
        """抱抱动画帧：assets/anim/hug/frame_000..095.png（已对齐立绘画布，直接铺满窗口）。"""
        d = os.path.join(ASSETS, "anim", "hug")
        if not os.path.isdir(d):
            return
        files = sorted(f for f in os.listdir(d) if f.startswith("frame_") and f.endswith(".png"))
        self.hug_frames = [NSImage.alloc().initWithContentsOfFile_(os.path.join(d, f)) for f in files]
        self.hug_frames = [i for i in self.hug_frames if i is not None]
        if self.hug_frames:
            self.hug_dur = len(self.hug_frames) / HUG_FPS

    def _track_mouse(self, now):
        """采样全局鼠标位置：位移超过 SLEEP_EPS 就刷新 last_activity。"""
        try:
            p = NSEvent.mouseLocation()
            x, y = float(p.x), float(p.y)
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
        return bool(self.mic_mode or self.hug_mode or self.hug_fade_start is not None or
                    self.dragging or self.anim is not None or self.picker_window is not None)

    def update_sleep_state(self, now=None, track=True):
        """鼠标静置满 5 分钟后进入睡觉表情；鼠标一动立即醒。返回当前是否睡觉。"""
        now = time.time() if now is None else float(now)
        if track:
            self._track_mouse(now)
        due = (now - self.last_activity) >= SLEEP_AFTER and not self.sleep_blocked()
        if due != self.sleeping:
            self.sleeping = due
            self.anim = None
            if due:
                self.sleep_img = None
                self.idle_at = now + random.uniform(20, 40)
        return self.sleeping

    def sleep_image_for_look(self):
        """当前造型对应的睡觉表情立绘；缺图时返回 None（退回普通立绘）。"""
        if self.sleep_img is not None:
            return self.sleep_img
        path = sleep_image_path(self.cfg)
        if not os.path.exists(path):
            return None
        img = self.sleep_cache.get(path)
        if img is None:
            img = NSImage.alloc().initWithContentsOfFile_(path)
            if img is not None:
                self.sleep_cache[path] = img
        self.sleep_img = img
        return img

    def stop_hug(self):
        was = self.hug_mode or self.hug_fade_start is not None
        self.hug_mode = False
        self.hug_fade_start = None
        self.hug_audio_played = False
        if was:
            self.stopSound_(self.hug_audio_path)

    def hug_action(self):
        """点击桌宠触发「抱抱」：从头播 4s 动画，播到第 HUG_AUDIO_AT 秒时再起音频。"""
        if not self.hug_frames or self.mic_mode:
            return False
        self.anim = None
        self.hug_mode = True
        self.hug_fade_start = None
        self.hug_start = time.time()
        self.hug_audio_played = False
        return True

    # ---------------- 窗口搭建
    def build_ui(self):
        self.win_h = float(self.cfg.get("pet_height_px", 200)) * float(self.cfg.get("zoom", 1.0))
        self.win_w = self.win_h * 512.0 / 768.0
        w, h = self.win_w, self.win_h
        pos = self.cfg.get("pos")
        if isinstance(pos, (list, tuple)) and len(pos) == 2:
            x, y = float(pos[0]), float(pos[1])
        else:
            # 多显示器下必须带屏幕原点计算，否则会落到屏幕之间的坐标空档
            vf = NSScreen.mainScreen().visibleFrame()
            x = vf.origin.x + vf.size.width - w - 60
            y = vf.origin.y + vf.size.height - h - 80
        self.window = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(x, y, w, h), NSWindowStyleMaskBorderless, NSBackingStoreBuffered, False)
        self.window.setOpaque_(False)
        self.window.setBackgroundColor_(NSColor.clearColor())
        self.window.setHasShadow_(False)
        self.window.setLevel_(NSFloatingWindowLevel)
        self.window.setCollectionBehavior_(
            NSWindowCollectionBehaviorCanJoinAllSpaces | NSWindowCollectionBehaviorStationary)
        self.window.setIgnoresMouseEvents_(False)
        self.view = PetView.alloc().initWithApp_(self)
        self.view.setFrame_(NSMakeRect(0, 0, w, h))
        self.window.setContentView_(self.view)
        self.window.makeKeyAndOrderFront_(None)
        self.window.orderFrontRegardless()
        self.anim_timer = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            TICK, self, b"tick:", None, True)
        self.slow_timer = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            1.0, self, b"slowTick:", None, True)

    def resize_window(self):
        new_h = float(self.cfg.get("pet_height_px", 200)) * float(self.cfg.get("zoom", 1.0))
        fr = self.window.frame()
        cx = fr.origin.x + fr.size.width / 2.0
        y = fr.origin.y
        w = new_h * 512.0 / 768.0
        self.window.setFrame_display_(NSMakeRect(cx - w / 2.0, y, w, new_h), True)
        self.win_w, self.win_h = w, new_h
        self.syncBubble()

    # ---------------- 换装面板
    def screen_for_rect(self, rect):
        """返回与 rect 相交面积最大的屏幕（多显示器下不能用 mainScreen）。"""
        best, best_area = None, -1.0
        for s in NSScreen.screens():
            f = s.frame()
            ix = min(rect.origin.x + rect.size.width, f.origin.x + f.size.width) - max(rect.origin.x, f.origin.x)
            iy = min(rect.origin.y + rect.size.height, f.origin.y + f.size.height) - max(rect.origin.y, f.origin.y)
            area = max(0.0, ix) * max(0.0, iy)
            if area > best_area:
                best, best_area = s, area
        return best or NSScreen.mainScreen()

    def open_picker(self):
        if self.picker_window is not None:
            self.close_picker()
            return
        W, H = 560, 566
        fr = self.window.frame()
        # 多显示器下按桌宠所在的那块屏幕取可视区域，面板放在该屏正中间
        scr = self.screen_for_rect(fr)
        vf = scr.visibleFrame()
        x = vf.origin.x + (vf.size.width - W) / 2.0
        y = vf.origin.y + (vf.size.height - H) / 2.0

        win = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(x, y, W, H), NSWindowStyleMaskBorderless, NSBackingStoreBuffered, False)
        win.setOpaque_(False)
        win.setBackgroundColor_(NSColor.clearColor())
        win.setHasShadow_(True)
        # 拖拽全部由 PickerView / LookGridView 自管（带防抖），关闭系统背景拖动避免双重移动
        win.setMovableByWindowBackground_(False)
        win.setLevel_(NSFloatingWindowLevel + 3)
        win.setCollectionBehavior_(
            NSWindowCollectionBehaviorCanJoinAllSpaces | NSWindowCollectionBehaviorStationary)
        pv = PickerView.alloc().initWithApp_(self)
        pv.setFrame_(NSMakeRect(0, 0, W, H))
        win.setContentView_(pv)
        pv.layoutNow()
        win.makeKeyAndOrderFront_(None)
        win.orderFrontRegardless()
        win.makeFirstResponder_(pv)
        self.picker_window = win
        self.picker_view = pv

    def close_picker(self):
        if self.picker_window is not None:
            self.picker_window.orderOut_(None)
            self.picker_window = None
            self.picker_view = None

    def fit_picker_height(self):
        """面板固定大小：切换分类只重新布局网格，不改变窗口尺寸与位置。"""
        win, pv = self.picker_window, self.picker_view
        if win is None or pv is None:
            return
        pv.layoutNow()

    # ---- 单品选中状态与换装
    def is_value_selected(self, tab, val):
        if tab == "outfit":
            return self.cfg.get("outfit") == val
        # 保安服是一体装，其余分类不标选中，避免误导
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
        self.reload_look()
        if self.picker_view is not None:
            self.picker_view.setNeedsDisplay_(True)
            self.picker_view.grid.setNeedsDisplay_(True)
        self.view.setNeedsDisplay_(True)

    # ---------------- 绘制
    def draw_pet(self):
        if IS_SELFTEST and not getattr(self, "selftest_draw_ok", False):
            self.selftest_draw_ok = True
        if self.mic_mode and self.mic_frames:
            idx = min(len(self.mic_frames) - 1, int(self.mic_acc))
            self.drawImage_sx_sy_rot_dx_dy_(self.mic_frames[idx], 1.0, 1.0, 0.0, 0.0, 0.0)
            return
        if self.hug_mode and self.hug_frames:
            idx = int((time.time() - self.hug_start) * HUG_FPS)
            idx = max(0, min(len(self.hug_frames) - 1, idx))
            self.drawImage_sx_sy_rot_dx_dy_(self.hug_frames[idx], 1.0, 1.0, 0.0, 0.0, 0.0)
            return
        if self.look_img is None:
            return
        if self.hug_fade_start is not None and self.hug_frames:
            # 动画末帧打底，静态立绘按进度淡入，避免张开的手臂瞬间切回站姿
            p = (time.time() - self.hug_fade_start) / HUG_FADE
            p = max(0.0, min(1.0, p))
            self.drawImage_sx_sy_rot_dx_dy_alpha_(self.hug_frames[-1], 1.0, 1.0, 0.0, 0.0, 0.0, 1.0)
            self.drawImage_sx_sy_rot_dx_dy_alpha_(self.look_img, 1.0, 1.0, 0.0, 0.0, 0.0, p)
            return
        t = self.breath_t
        sx = 1.0
        sy = 1.0 + 0.022 * math.sin(t * 2 * math.pi / 3.6)
        rot = 0.8 * math.sin(t * 2 * math.pi / 5.3)
        dx = dy = 0.0
        if self.anim is not None:
            try:
                a = next(self.anim)
            except StopIteration:
                a = None
                self.anim = None
            if a:
                sx *= a[0]
                sy *= a[1]
                rot += a[2]
                dy += a[3]
                dx += a[4]
        img = self.look_img
        if self.sleeping:
            si = self.sleep_image_for_look()
            if si is not None:
                img = si
        self.drawImage_sx_sy_rot_dx_dy_(img, sx, sy, rot, dx, dy)

    def drawImage_sx_sy_rot_dx_dy_(self, img, sx, sy, rot, dx, dy):
        self.drawImage_sx_sy_rot_dx_dy_alpha_(img, sx, sy, rot, dx, dy, 1.0)

    def drawImage_sx_sy_rot_dx_dy_alpha_(self, img, sx, sy, rot, dx, dy, alpha):
        if img is None:
            return
        w, h = self.win_w, self.win_h
        ctx = NSGraphicsContext.currentContext()
        ctx.saveGraphicsState()
        cg = ctx.CGContext()
        cx = w / 2.0 + dx
        cy = h / 2.0 + dy
        CGContextTranslateCTM(cg, cx, cy)
        if abs(rot) > 0.05:
            CGContextRotateCTM(cg, math.radians(rot))
        CGContextScaleCTM(cg, sx, sy)
        r = NSMakeRect(-w / 2.0, -h / 2.0, w, h)
        img.drawInRect_fromRect_operation_fraction_(
            r, NSZeroRect, NSCompositingOperationSourceOver, max(0.0, min(1.0, float(alpha))))
        ctx.restoreGraphicsState()

    # ---------------- 动作生成器
    def gen_squash(self):
        t = 0.0
        while t < 0.9:
            t += TICK
            k = math.exp(-4.5 * t) * math.cos(14 * t)
            sy = 1 - 0.20 * k
            sx = 1 + 0.9 * (1 - sy)
            yield (sx, sy, 0.0, 0.0, 0.0)

    def gen_jump(self):
        for _ in range(3):
            yield (1.08, 0.86, 0.0, 0.0, 0.0)
        frames = 11
        for i in range(frames):
            tt = i / (frames - 1)
            arc = math.sin(math.pi * tt)
            yield (1 - 0.06 * arc, 1 + 0.10 * arc, 0.0, -46 * arc * self.win_h / 384.0, 0.0)
        t = 0.0
        while t < 0.35:
            t += TICK
            k = math.exp(-7 * t) * math.cos(20 * t)
            sy = 1 - 0.14 * k
            yield (1 + 0.9 * (1 - sy), sy, 0.0, 0.0, 0.0)

    def gen_wobble(self):
        t = 0.0
        while t < 0.7:
            t += TICK
            rot = 13 * math.exp(-4 * t) * math.sin(11 * t)
            yield (1.0, 1.0, rot, 0.0, 0.0)

    def gen_blink(self):
        for sy in (1.0, 0.94, 0.91, 0.94, 1.0):
            yield (1 + (1 - sy) * 0.6, sy, 0.0, 0.0, 0.0)

    # ---------------- 主循环
    def tick_(self, timer):
        now = time.time()
        dt = now - self.last_tick
        self.last_tick = now
        self.breath_t += TICK
        if self.hug_mode:
            if (not self.hug_audio_played) and (now - self.hug_start) >= HUG_AUDIO_AT:
                self.hug_audio_played = True
                self.playSound_(self.hug_audio_path)
            if now - self.hug_start >= self.hug_dur:
                self.hug_mode = False
                self.hug_fade_start = now
        elif self.hug_fade_start is not None and now - self.hug_fade_start >= HUG_FADE:
            self.hug_fade_start = None
        self.update_sleep_state(now)
        if self.mic_mode:
            self.mic_acc += dt * 16.0
            if self.mic_audio_pending and self.mic_acc >= 48.0:
                self.mic_audio_pending = False
                self.mic_audio_triggered = True
                self.mic_audio_start = now
                self.playSound_(self.mic_audio_path)
                self.mic_audio_done = True
            if self.mic_audio_triggered and self.audio_finished(now):
                self.mic_mode = False
                self.mic_audio_triggered = False
                self.mic_audio_start = None
                self.anim = self.gen_squash()
        self.view.setNeedsDisplay_(True)

    def slowTick_(self, timer):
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
        if (not self.mic_mode and not self.hug_mode and not self.sleeping and
                self.hug_fade_start is None and now >= self.idle_at):
            self.idle_at = now + random.uniform(20, 40)
            r = random.random()
            if r < 0.35:
                self.anim = self.gen_wobble()
            elif r < 0.65:
                self.anim = self.gen_squash()
            else:
                self.anim = self.gen_blink()

    def water_remind(self):
        self.stop_hug()
        self.anim = self.gen_jump()
        self.say_duration_("到点啦～该喝水了！💧", 6000)
        self.playSound_(self.water_audio_path)

    # ---------------- 声音
    def audio_finished(self, now):
        if now < self.mic_audio_start + self.mic_audio_dur:
            return False
        snd = getattr(self, "_sounds", {}).get(self.mic_audio_path)
        if snd is not None and snd.isPlaying():
            return False
        return True

    def playSound_(self, path):
        try:
            if not hasattr(self, "_sounds"):
                self._sounds = {}
            snd = self._sounds.get(path)
            if snd is None:
                snd = NSSound.alloc().initWithContentsOfFile_byReference_(path, True)
                self._sounds[path] = snd
            if snd is not None:
                if snd.isPlaying():
                    snd.stop()
                snd.play()
        except Exception:
            pass

    def stopSound_(self, path):
        try:
            snd = getattr(self, "_sounds", {}).get(path)
            if snd is not None and snd.isPlaying():
                snd.stop()
        except Exception:
            pass

    def click_action(self):
        if self.cfg["outfit"] != "guard":
            return
        if self.mic_frames:
            self.mic_mode = True
            self.mic_acc = 0.0
            self.anim = None
            self.mic_audio_pending = True
            self.mic_audio_triggered = False
            self.mic_audio_start = None
            self.mic_audio_done = False
        else:
            self.mic_audio_pending = False
            self.playSound_(self.mic_audio_path)
            self.mic_audio_done = True

    # ---------------- 鼠标事件
    def onMouseDown_(self, event):
        self.dragging = True
        self.drag_moved = False
        self.press_mouse = NSEvent.mouseLocation()
        fr = self.window.frame()
        self.press_origin = (fr.origin.x, fr.origin.y)

    def onMouseDrag_(self, event):
        if not self.dragging:
            return
        cur = NSEvent.mouseLocation()
        dx = cur.x - self.press_mouse.x
        dy = cur.y - self.press_mouse.y
        if math.hypot(dx, dy) > 4:
            self.drag_moved = True
        if self.drag_moved:
            self.window.setFrameOrigin_((self.press_origin[0] + dx, self.press_origin[1] + dy))
            self.syncBubble()

    def syncBubble(self):
        bw = getattr(self, "bubble_window", None)
        if bw is None:
            return
        rel = getattr(self, "bubble_rel", None)
        if rel is None:
            bfr = bw.frame()
            fr = self.window.frame()
            rel = (bfr.origin.x - fr.origin.x, bfr.origin.y - fr.origin.y)
            self.bubble_rel = rel
        fr = self.window.frame()
        bw.setFrameOrigin_((fr.origin.x + rel[0], fr.origin.y + rel[1]))

    def onMouseUp_(self, event):
        if not self.dragging:
            return
        self.dragging = False
        if self.drag_moved:
            fr = self.window.frame()
            self.cfg["pos"] = [fr.origin.x, fr.origin.y]
            save_json(CFG_PATH, self.cfg)
        else:
            # 单击不再弹出装扮面板：保安服 → 麦克风彩蛋；白衬衫+黑长裤+茄子眼罩 → 抱抱动画
            if self.cfg["outfit"] == "guard":
                self.click_action()
            elif is_hug_look(self.cfg):
                self.hug_action()

    # ---------------- 右键菜单
    def onRightClick_(self, event):
        menu = self.make_menu()
        loc = event.locationInWindow()
        menu.popUpMenuPositioningItem_atLocation_inView_(None, loc, self.view)

    def mkitem_action_rep_state_(self, title, action, rep=None, state=None):
        it = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(title, action, "")
        it.setTarget_(self)
        if rep is not None:
            it.setRepresentedObject_(rep)
        if state is not None:
            it.setState_(1 if state else 0)
        return it

    def make_menu(self):
        menu = NSMenu.alloc().init()
        menu.addItem_(self.mkitem_action_rep_state_("换个装扮", b"openPicker:", rep=None))
        menu.addItem_(NSMenuItem.separatorItem())

        water = NSMenu.alloc().init()
        cur_w = int(self.cfg.get("water_interval_min", 0) or 0)
        for mins, label in WATERS:
            water.addItem_(self.mkitem_action_rep_state_(label, b"chooseWater:", rep=mins, state=(mins == cur_w)))
        water_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("喝水提醒", None, "")
        water_item.setSubmenu_(water)
        menu.addItem_(water_item)

        size_menu = NSMenu.alloc().init()
        cur_z = float(self.cfg.get("zoom", 1.0))
        for z, label in ZOOMS:
            size_menu.addItem_(self.mkitem_action_rep_state_(label, b"chooseZoom:", rep=z, state=(abs(z - cur_z) < 0.01)))
        size_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("调整大小", None, "")
        size_item.setSubmenu_(size_menu)
        menu.addItem_(size_item)

        menu.addItem_(NSMenuItem.separatorItem())
        menu.addItem_(self.mkitem_action_rep_state_("退出 " + APP_NAME, b"quitApp:"))
        return menu

    def openPicker_(self, sender):
        self.open_picker()

    def chooseWater_(self, sender):
        mins = int(sender.representedObject())
        self.cfg["water_interval_min"] = mins
        save_json(CFG_PATH, self.cfg)
        if mins > 0:
            self.next_water_at = time.time() + mins * 60
            self.say_duration_("好的！每 %d 分钟提醒你喝水～" % mins, 2600)
        else:
            self.next_water_at = None
            self.say_duration_("已关闭喝水提醒", 1800)

    def chooseZoom_(self, sender):
        self.cfg["zoom"] = float(sender.representedObject())
        save_json(CFG_PATH, self.cfg)
        self.resize_window()

    def quitApp_(self, sender):
        save_json(CFG_PATH, self.cfg)
        NSApp.terminate_(None)

    # ---------------- 气泡
    def say_duration_(self, text, duration=3000):
        try:
            if self.bubble_window is not None:
                self.bubble_window.orderOut_(None)
                self.bubble_window = None
            if self.bubble_timer is not None:
                self.bubble_timer.invalidate()
                self.bubble_timer = None
            bw, bh = text_size(text)
            fr = self.window.frame()
            scr = self.screen_for_rect(fr)
            vf = scr.visibleFrame()
            bx = fr.origin.x + fr.size.width / 2.0 - bw / 2.0
            by = fr.origin.y + fr.size.height + 4
            if by + bh > vf.origin.y + vf.size.height - 6:
                by = fr.origin.y - bh - 4
            bx = max(vf.origin.x + 8, min(bx, vf.origin.x + vf.size.width - bw - 8))
            by = max(vf.origin.y + 6, by)
            w = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
                NSMakeRect(bx, by, bw, bh), NSWindowStyleMaskBorderless, NSBackingStoreBuffered, False)
            w.setOpaque_(False)
            w.setBackgroundColor_(NSColor.clearColor())
            w.setHasShadow_(False)
            w.setLevel_(NSFloatingWindowLevel + 1)
            w.setIgnoresMouseEvents_(True)
            w.setCollectionBehavior_(
                NSWindowCollectionBehaviorCanJoinAllSpaces | NSWindowCollectionBehaviorStationary)
            bv = BubbleView.alloc().initWithText_(text)
            bv.setFrame_(NSMakeRect(0, 0, bw, bh))
            w.setContentView_(bv)
            w.orderFrontRegardless()
            self.bubble_window = w
            self.bubble_rel = (bx - fr.origin.x, by - fr.origin.y)
            self.bubble_timer = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
                duration / 1000.0, self, b"hideBubble:", None, False)
        except Exception:
            import traceback
            traceback.print_exc()

    def hideBubble_(self, timer):
        if self.bubble_window is not None:
            self.bubble_window.orderOut_(None)
            self.bubble_window = None
        self.bubble_rel = None
        self.bubble_timer = None

    # ---------------- 自测
    def run_selftest(self):
        steps = []

        # 旧配置回退：优先「33桌宠·换装版」，没有则沿用上次上传 GitHub 的 v1.0.2（33桌宠）
        try:
            import tempfile
            tmp = tempfile.mkdtemp(prefix="pet-cfg-")
            g = globals()
            old = (g["CFG_DIR"], g["CFG_PATH"], g["LEGACY_CFG_PATHS"])
            g["CFG_DIR"] = os.path.join(tmp, "new")
            g["CFG_PATH"] = os.path.join(tmp, "new", "config.json")
            os.makedirs(os.path.join(tmp, "v102"), exist_ok=True)
            p102 = os.path.join(tmp, "v102", "config.json")
            with open(p102, "w") as f:
                f.write('{"outfit": "tec"}')
            g["LEGACY_CFG_PATHS"] = [os.path.join(tmp, "missing.json"), p102]
            ok = migrate_legacy_cfg() and os.path.exists(g["CFG_PATH"])
            if ok:
                ok = load_json(g["CFG_PATH"], {}).get("outfit") == "tec"
            g["CFG_DIR"], g["CFG_PATH"], g["LEGACY_CFG_PATHS"] = old
            shutil.rmtree(tmp, ignore_errors=True)
            steps.append(("legacy_cfg_fallback", bool(ok)))
        except Exception:
            steps.append(("legacy_cfg_fallback", False))

        def step_cycle():
            ok = True
            for o, _ in OUTFITS:
                for p, _ in PANTS:
                    for sh, _ in SHOES:
                        for m, _ in MASKS:
                            for i, _ in ITEMS:
                                self.cfg["outfit"], self.cfg["pants"], self.cfg["shoes"], self.cfg["mask"], self.cfg["item"] = o, p, sh, m, i
                                self.reload_look()
                                if self.look_img is None or self.look_img.size().width < 10:
                                    ok = False
            steps.append(("looks(109)", ok))
            steps.append(("water_audio", os.path.exists(self.water_audio_path)))
            steps.append(("mic_5s", len(self.mic_frames) == 80))

            # 单品切图：路径存在、可解码，且位于 pieces/ 下（不是整身立绘）
            piece_count = 0
            pieces_ok = True
            for key, _, vals in PICKER_CATS:
                for val, label, rel in vals:
                    if rel is None:
                        continue
                    piece_count += 1
                    p = os.path.join(PIECES, rel)
                    if not os.path.exists(p) or not p.startswith(PIECES):
                        pieces_ok = False
                        continue
                    img = NSImage.alloc().initWithContentsOfFile_(p)
                    if img is None or img.size().width < 10:
                        pieces_ok = False
            steps.append(("pieces(11)", pieces_ok and piece_count == 11))

            # 睡觉表情：109 套都有对应立绘；静置满 5 分钟换脸，鼠标一动即醒
            keys = set()
            for o, _ in OUTFITS:
                for p, _ in PANTS:
                    for sh, _ in SHOES:
                        for m, _ in MASKS:
                            for it, _ in ITEMS:
                                keys.add(look_key({"outfit": o, "pants": p, "shoes": sh,
                                                   "mask": m, "item": it}))
            steps.append(("sleep_looks(109)",
                          len(keys) == 109 and
                          all(os.path.exists(os.path.join(LOOKS_SLEEP, k + ".png"))
                              for k in keys)))
            steps.append(("sleep_timeout_300s", abs(SLEEP_AFTER - 300.0) < 1e-6))
            self.cfg.update(DEFAULT_LOOK)
            self.reload_look()
            self.last_activity = time.time() - 299.0
            st_early = self.update_sleep_state(None, False)
            self.anim = None
            self.last_activity = time.time() - 301.0
            st_due = self.update_sleep_state(None, False)
            si = self.sleep_image_for_look() if st_due else None
            size_ok = bool(si is not None and self.look_img is not None and
                           abs(si.size().width - self.look_img.size().width) < 1.0 and
                           abs(si.size().height - self.look_img.size().height) < 1.0)
            self.view.setNeedsDisplay_(True)
            steps.append(("sleep_after_5min",
                          (not st_early) and st_due and si is not None and size_ok))
            self._mouse_pos = (-9999.0, -9999.0)   # 模拟鼠标移动到别处
            st_wake = self.update_sleep_state()
            self.anim = None
            steps.append(("sleep_wakes_on_mouse_move", (not st_wake) and (not self.sleeping)))

            # 右键首项为「装扮…」，不再提单击
            try:
                m = self.make_menu()
                title = str(m.itemAtIndex_(0).title())
                steps.append(("menu_gaizhuang", title == "换个装扮"))
            except Exception:
                steps.append(("menu_gaizhuang", False))

            try:
                self.open_picker()
                steps.append(("picker_open", self.picker_window is not None))
                pv = self.picker_view
                counts = {}
                tabs = []
                for key, _ in PickerView.TABS:
                    tabs.append(key)
                    counts[key] = len(pv.items_for_tab(key))
                exp = {"outfit": 4, "pants": 2, "shoes": 2, "mask": 3, "item": 3}
                steps.append(("picker_tabs_no_all",
                              counts == exp and "all" not in tabs and len(tabs) == 5))
                if counts != exp:
                    print("tab counts:", counts, tabs, flush=True)

                # 面板应在屏幕正中间
                vf = self.screen_for_rect(self.window.frame()).visibleFrame()
                pf = self.picker_window.frame()
                cx = pf.origin.x + pf.size.width / 2.0
                cy = pf.origin.y + pf.size.height / 2.0
                cok = (abs(cx - (vf.origin.x + vf.size.width / 2.0)) < 1.5 and
                       abs(cy - (vf.origin.y + vf.size.height / 2.0)) < 1.5)
                steps.append(("picker_centered", cok))
                if not cok:
                    print("picker frame:", pf, "visible:", vf, flush=True)

                # 所有分类条目都是单品切图（或空槽占位），不出现整身 look
                all_pieces = True
                for key, _ in PickerView.TABS:
                    for label, val, path in pv.items_for_tab(key):
                        if path is not None and not (path.startswith(PIECES) and os.path.exists(path)):
                            all_pieces = False
                steps.append(("tab_items_are_pieces", all_pieces))

                # 弹窗固定尺寸：切换分类不改变窗口大小与位置
                self.cfg.update(DEFAULT_LOOK)
                self.reload_look()
                base_pf = self.picker_window.frame()
                switch_ok = True
                for key, _ in PickerView.TABS:
                    pv.tab = key
                    pv.reload_grid()
                    self.fit_picker_height()
                    pv.layoutNow()
                    pf = self.picker_window.frame()
                    if (abs(pf.size.width - base_pf.size.width) >= 0.5 or
                            abs(pf.size.height - base_pf.size.height) >= 0.5 or
                            abs(pf.origin.x - base_pf.origin.x) >= 0.5 or
                            abs(pf.origin.y - base_pf.origin.y) >= 0.5):
                        switch_ok = False
                steps.append(("fixed_size_on_tabs",
                              switch_ok and abs(base_pf.size.width - 560.0) < 0.5 and
                              abs(base_pf.size.height - 566.5) < 1.0))

                # 拖动：窗口跟随指针位移，且切分类后保持拖动后的位置
                pv.recordDragStart_((600.0, 500.0))
                pv.dragToPoint_((540.0, 465.0))
                df = self.picker_window.frame()
                drag_ok = (abs((df.origin.x - base_pf.origin.x) + 60.0) < 1.0 and
                           abs((df.origin.y - base_pf.origin.y) + 35.0) < 1.0)
                pv.tab = "pants"
                pv.reload_grid()
                self.fit_picker_height()
                pv.layoutNow()
                df2 = self.picker_window.frame()
                drag_ok = (drag_ok and abs(df2.origin.x - df.origin.x) < 0.5 and
                           abs(df2.origin.y - df.origin.y) < 0.5 and
                           abs(df2.size.height - df.size.height) < 0.5)
                pv.mouseUp_(None)
                steps.append(("picker_draggable", drag_ok))

                # 网格区域：按住卡片拖动也能移动窗口，且不会误触选中；不移动松开则选中
                pv.tab = "outfit"
                pv.reload_grid()
                self.fit_picker_height()
                pv.layoutNow()
                g = pv.grid
                gf0 = self.picker_window.frame()
                g.press_at(0, (700.0, 500.0))
                g.drag_to_screen((640.0, 460.0))
                g.finish_press()
                gf1 = self.picker_window.frame()
                grid_drag_ok = (abs((gf1.origin.x - gf0.origin.x) + 60.0) < 1.0 and
                                abs((gf1.origin.y - gf0.origin.y) + 40.0) < 1.0)
                steps.append(("grid_draggable", grid_drag_ok))

                # 防抖：指针在目标附近亚像素抖动（±0.3pt）时窗口位置必须完全不动
                jf_before = self.picker_window.frame()
                g.press_at(0, (500.0, 500.0))
                g.drag_to_screen((494.0, 497.0))     # 位移 (-6,-3) 超过阈值，先正常移动一次
                jf0 = self.picker_window.frame()
                jitter_ok = (abs((jf0.origin.x - jf_before.origin.x) + 6.0) < 1.0 and
                             abs((jf0.origin.y - jf_before.origin.y) + 3.0) < 1.0)
                for mp in [(494.3, 497.2), (493.8, 496.8), (494.25, 497.3),
                           (493.7, 496.7), (494.2, 497.25), (493.75, 496.75)]:
                    g.drag_to_screen(mp)
                    f = self.picker_window.frame()
                    if (f.origin.x, f.origin.y) != (jf0.origin.x, jf0.origin.y):
                        jitter_ok = False
                steps.append(("drag_no_subpixel_jitter", jitter_ok))
                g.finish_press()
                before_outfit = self.cfg.get("outfit")
                g.press_at(1, (700.0, 500.0))
                g.finish_press()
                steps.append(("grid_click_selects",
                              self.cfg.get("outfit") == "tec" and before_outfit != "tec"))

                # 点选单品生效 + 选中态
                pv.tab = "outfit"
                pv.reload_grid()
                self.fit_picker_height()
                self.apply_pick_value("outfit", "four")
                self.apply_pick_value("pants", "black_pants")
                self.apply_pick_value("shoes", "shoes")
                self.apply_pick_value("mask", "dove")
                self.apply_pick_value("item", "dove")
                steps.append(("apply_pick",
                              look_key(self.cfg) == "four__black_pants__shoes__dove__dove"))
                steps.append(("select_state",
                              self.is_value_selected("outfit", "four") and
                              not self.is_value_selected("outfit", "white")))
                steps.append(("footer_normal_one_line",
                              len(footer_lines(self.cfg)) == 1 and
                              footer_lines(self.cfg)[0][0].startswith("当前：")))
                self.apply_pick_value("outfit", "guard")
                steps.append(("guard_pick", look_key(self.cfg) == "guard"))
                fl = footer_lines(self.cfg)
                steps.append(("guard_footer_hint",
                              len(fl) == 2 and fl[0][0] == "当前：保安服" and
                              "不可选择其他装扮" in fl[1][0] and "彩蛋" in fl[1][0] and
                              fl[1][1] == "hint"))
                self.apply_pick_value("pants", "black_pants")
                steps.append(("leave_guard",
                              self.cfg["outfit"] == "white" and self.cfg["pants"] == "black_pants"))
                self.close_picker()
                steps.append(("picker_close", self.picker_window is None))
            except Exception:
                import traceback
                traceback.print_exc()
                steps.append(("picker_open", False))

            # 普通装扮单击不再弹窗
            self.cfg.update(DEFAULT_LOOK)
            self.reload_look()
            self.close_picker()
            self.dragging = True
            self.drag_moved = False
            self.onMouseUp_(None)
            steps.append(("click_no_picker", self.picker_window is None))
            # 默认造型（绿短裤）即使戴着茄子眼罩也不触发抱抱
            steps.append(("no_hug_default_look", not self.hug_mode))

            # 抱抱彩蛋：资源、条件、点击触发
            steps.append(("hug_assets(96)",
                          len(self.hug_frames) == 96 and abs(self.hug_dur - 4.0) < 0.01 and
                          os.path.exists(self.hug_audio_path) and
                          self.hug_audio_dur > 1.5))
            cond_ok = True
            for (o, p, m), exp in [(("white", "black_pants", "egg"), True),
                                   (("white", "black_pants", "none"), False),
                                   (("white", "black_pants", "dove"), False),
                                   (("white", "black_shorts", "egg"), False),
                                   (("tec", "black_pants", "egg"), False),
                                   (("four", "black_pants", "egg"), False)]:
                c = {"outfit": o, "pants": p, "shoes": "bare", "mask": m, "item": "none"}
                if is_hug_look(c) != exp:
                    cond_ok = False
            steps.append(("hug_condition", cond_ok))

            self.cfg.update(DEFAULT_LOOK)
            self.cfg.update({"outfit": "white", "pants": "black_pants",
                             "shoes": "bare", "mask": "egg", "item": "none"})
            self.reload_look()
            self.dragging = True
            self.drag_moved = False
            self.onMouseUp_(None)
            steps.append(("hug_click_start", self.hug_mode and not self.hug_audio_played))
            t0 = self.hug_start
            self.dragging = True
            self.drag_moved = True
            self.onMouseUp_(None)
            steps.append(("hug_drag_no_retrigger", self.hug_mode and self.hug_start == t0))
            # 音频延迟：动画播到第 0.9 秒才起音频（0.8s 时还不播，0.9s 后开播）
            steps.append(("hug_audio_at_0.9s", abs(HUG_AUDIO_AT - 0.9) < 1e-6))
            self.hug_start = time.time() - 0.8
            self.tick_(None)
            steps.append(("hug_audio_waits_0.9s",
                          self.hug_mode and not self.hug_audio_played))
            self.hug_start = time.time() - (HUG_AUDIO_AT + 0.05)
            self.tick_(None)
            steps.append(("hug_audio_starts_0.9s",
                          self.hug_mode and self.hug_audio_played))
            self.hug_start = time.time() - 4.2
            self.tick_(None)
            steps.append(("hug_finish_fade", (not self.hug_mode) and
                          self.hug_fade_start is not None))
            self.hug_fade_start = time.time() - 1.0
            self.tick_(None)
            steps.append(("hug_fade_done", self.hug_fade_start is None))
            self.dragging = True
            self.drag_moved = False
            self.onMouseUp_(None)
            replay_ok = self.hug_mode
            self.apply_pick_value("mask", "dove")
            steps.append(("hug_replay_and_stop_on_change",
                          replay_ok and not self.hug_mode and
                          self.hug_fade_start is None))

            self.mic_mode = False
            self.mic_audio_done = False
            self.click_action()
            steps.append(("white_no_mic", not self.mic_mode and not self.mic_audio_done))
            self.cfg["outfit"] = "guard"
            self.reload_look()
            self.click_action()
            steps.append(("guard_click_start", self.mic_mode and not self.mic_audio_done))

        def step_check_anim():
            steps.append(("mic_playing", self.mic_mode))
            steps.append(("audio_started_at_3s", self.mic_audio_done and self.mic_audio_triggered))
            self.cfg["water_interval_min"] = 30
            self.next_water_at = time.time() - 1
            self.slowTick_(None)

        def step_finish():
            steps.append(("mic_finished", not self.mic_mode))
            steps.append(("audio_after_mic", self.mic_audio_done))
            steps.append(("bubble", self.bubble_window is not None))
            try:
                if self.bubble_window is not None and self.bubble_rel is not None:
                    fr = self.window.frame()
                    self.window.setFrameOrigin_((fr.origin.x - 40, fr.origin.y - 30))
                    self.syncBubble()
                    bfr = self.bubble_window.frame()
                    nfr = self.window.frame()
                    ok = (abs((bfr.origin.x - nfr.origin.x) - self.bubble_rel[0]) < 0.5 and
                          abs((bfr.origin.y - nfr.origin.y) - self.bubble_rel[1]) < 0.5)
                    steps.append(("bubble_follow", ok))
                else:
                    steps.append(("bubble_follow", False))
            except Exception:
                steps.append(("bubble_follow", False))
            steps.append(("draw", bool(getattr(self, "selftest_draw_ok", False))))
            all_ok = all(ok for _, ok in steps)
            for name, ok in steps:
                print(("PASS " if ok else "FAIL ") + name, flush=True)
            print("SELFTEST " + ("PASS" if all_ok else "FAIL"), flush=True)
            NSApp.terminate_(None)

        self._st_cycle = step_cycle
        self._st_check = step_check_anim
        self._st_finish = step_finish
        NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(0.5, self, b"doCycle:", None, False)
        NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(4.5, self, b"doCheck:", None, False)
        NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(9.0, self, b"doFinish:", None, False)

    def doCycle_(self, timer):
        if hasattr(self, "_st_cycle"):
            self._st_cycle()

    def doCheck_(self, timer):
        if hasattr(self, "_st_check"):
            self._st_check()

    def doFinish_(self, timer):
        if hasattr(self, "_st_finish"):
            self._st_finish()

    def applicationDidFinishLaunching_(self, notification):
        NSApp.setActivationPolicy_(NSApplicationActivationPolicyAccessory)
        self.build_ui()
        if IS_SELFTEST:
            self.run_selftest()
        elif SHOT_PREFIX:
            NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
                0.6, self, b"doShot:", None, False)
        elif "--diag" in sys.argv:
            NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
                0.8, self, b"doDiag:", None, False)

    # ---------------- 离屏截图（验收用）
    def save_view_png(self, view, path):
        b = view.bounds()
        rep = view.bitmapImageRepForCachingDisplayInRect_(b)
        view.cacheDisplayInRect_toBitmapImageRep_(b, rep)
        data = rep.representationUsingType_properties_(4, {})   # 4 = PNG
        if data is not None:
            data.writeToFile_atomically_(path, True)
            print("shot:", path, flush=True)

    def doShot_(self, timer):
        try:
            self.cfg.update(DEFAULT_LOOK)
            self.reload_look()
            self.open_picker()
            pv = self.picker_view
            pv.layoutNow()
            for key, _ in PickerView.TABS:
                pv.tab = key
                pv.reload_grid()
                self.fit_picker_height()
                pv.layoutNow()
                self.save_view_png(pv, "%s-picker-%s.png" % (SHOT_PREFIX, key))
                print("shot tab %s frame: %s" % (key, self.picker_window.frame()), flush=True)
            # 保安服状态（底部提示文案）
            self.cfg["outfit"] = "guard"
            self.reload_look()
            pv.tab = "outfit"
            pv.reload_grid()
            self.fit_picker_height()
            pv.layoutNow()
            self.save_view_png(pv, SHOT_PREFIX + "-picker-guard.png")
            # 抱抱动画中间帧（白衬衫+黑长裤+茄子眼罩）
            self.cfg.update({"outfit": "white", "pants": "black_pants", "shoes": "bare",
                             "mask": "egg", "item": "none"})
            self.reload_look()
            self.hug_mode = True
            self.hug_fade_start = None
            self.hug_audio_played = True   # 截图模式不播音频
            self.hug_start = time.time() - 48.0 / HUG_FPS
            self.save_view_png(self.view, SHOT_PREFIX + "-pet-hug.png")
            self.hug_mode = False
            # 睡觉表情（鼠标静置 5 分钟）
            self.sleeping = True
            self.sleep_img = None
            self.save_view_png(self.view, SHOT_PREFIX + "-pet-sleep.png")
            self.sleeping = False
            self.cfg["outfit"] = "guard"
            self.reload_look()
            # 桌宠本体
            self.save_view_png(self.view, SHOT_PREFIX + "-pet.png")
        except Exception:
            import traceback
            traceback.print_exc()
        NSApp.terminate_(None)

    # ---------------- 诊断：模拟点击并枚举窗口
    def doDiag_(self, timer):
        import traceback
        try:
            print("=== screens ===", flush=True)
            for s in NSScreen.screens():
                print("  frame:", s.frame(), "visible:", s.visibleFrame(), flush=True)
            print("pet window screen:", self.window.screen(), flush=True)
            print("pet frame:", self.window.frame(), flush=True)
            pf = self.window.frame()
            area = 0.0
            for s in NSScreen.screens():
                f = s.frame()
                ix = min(pf.origin.x + pf.size.width, f.origin.x + f.size.width) - max(pf.origin.x, f.origin.x)
                iy = min(pf.origin.y + pf.size.height, f.origin.y + f.size.height) - max(pf.origin.y, f.origin.y)
                area = max(area, max(0.0, ix) * max(0.0, iy))
            print("pet visible on a display? area=%.0f/%0.f" % (area, pf.size.width * pf.size.height), flush=True)
            print("cfg pos:", self.cfg.get("pos"), flush=True)
            print("mouse:", NSEvent.mouseLocation(), flush=True)
            print("main screen:", NSScreen.mainScreen().frame(), flush=True)
            self.dragging = True
            self.drag_moved = False
            self.onMouseUp_(None)          # 走真实点击分支
            w = self.picker_window
            print("picker_window:", w, flush=True)
            if w is not None:
                print("frame:", w.frame(), "visible:", w.isVisible(),
                      "alpha:", w.alphaValue(), "level:", w.level(), flush=True)
        except Exception:
            traceback.print_exc()
        NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            1.0, self, b"doDiag2:", None, False)

    def doDiag2_(self, timer):
        import traceback
        try:
            w = self.picker_window
            print("=== after 1s ===", flush=True)
            if w is not None:
                print("frame:", w.frame(), "screen:", w.screen(),
                      "visible:", w.isVisible(), "occlusion:", w.occlusionState(), flush=True)
            import Quartz as Q
            wins = Q.CGWindowListCopyWindowInfo(Q.kCGWindowListOptionOnScreenOnly, Q.kCGNullWindowID)
            found = 0
            for wi in wins:
                if wi.get("kCGWindowOwnerPID") == os.getpid():
                    found += 1
                    print("onscreen win:", dict(wi.get("kCGWindowBounds")),
                          "alpha", wi.get("kCGWindowAlpha"),
                          "layer", wi.get("kCGWindowLayer"), flush=True)
            print("onscreen windows for pid:", found, flush=True)
        except Exception:
            traceback.print_exc()
        NSApp.terminate_(None)

    def applicationShouldTerminateAfterLastWindowClosed_(self, app):
        return False


def main():
    app = NSApplication.sharedApplication()
    delegate = PetApp.alloc().init()
    app.setDelegate_(delegate)
    app.run()


if __name__ == "__main__":
    main()
