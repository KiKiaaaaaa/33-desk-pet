#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
33桌宠（Mac 版）—— 原生 Cocoa 透明桌面宠物
功能：
  1) 右键菜单「装扮」：衣服（白衬衫/TEC队服/4AM队服/保安服一体装）
                        裤子（黑短裤/黑长裤）
                        鞋子（不穿/黑皮鞋）
                        眼罩（无/茄子眼罩/白鸽眼罩）
                        手持物（无/茄子/白鸽）
     —— 保安服是一体装，自带裤子与皮鞋，不可更换裤子/鞋子/眼罩/手持物
  2) 右键菜单「喝水提醒」：关闭 / 每30分钟 / 每1小时 / 每2小时（提示音 assets/audio/water.m4a）
  3) 单击桌宠：仅在「保安服」时触发右手拿出麦克风动画（5 秒，assets/mic5），
               第 3 秒开始播放音频（assets/audio/mic.m4a），动画停在最后一帧直到音频播完；
               其他装扮单击无动画/音频
  4) 出现气泡时拖动 IP 形象，气泡跟随 IP 一起移动

运行：
  python3 pet_mac.py            正常运行
  python3 pet_mac.py --selftest 自测模式（自动切换装扮/触发动作后退出）
"""
import json
import math
import os
import random
import subprocess
import sys
import time

import objc
import Foundation
from Foundation import NSObject, NSString, NSTimer, NSMutableDictionary
from AppKit import (
    NSApplication, NSApp, NSWindow, NSView, NSMenu, NSMenuItem, NSImage,
    NSColor, NSBezierPath, NSFont, NSParagraphStyle, NSMutableParagraphStyle,
    NSGraphicsContext, NSEvent, NSScreen, NSSound,
    NSApplicationActivationPolicyAccessory,
    NSWindowStyleMaskBorderless, NSBackingStoreBuffered, NSFloatingWindowLevel,
    NSWindowCollectionBehaviorCanJoinAllSpaces, NSWindowCollectionBehaviorStationary,
    NSCompositingOperationSourceOver,
    NSFontAttributeName, NSForegroundColorAttributeName, NSParagraphStyleAttributeName,
    NSMakeRect, NSZeroRect, NSRectFill,
)
from Quartz import (
    CGContextSaveGState, CGContextRestoreGState, CGContextTranslateCTM,
    CGContextRotateCTM, CGContextScaleCTM,
)

APP_NAME = "33桌宠"
IS_SELFTEST = "--selftest" in sys.argv

# ---------------------------------------------------------------- 路径
if getattr(sys, "frozen", False):
    RES_DIR = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
else:
    RES_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(RES_DIR, "assets")

# 用户可写配置目录
CFG_DIR = os.path.join(os.path.expanduser("~"), "Library", "Application Support", APP_NAME)
CFG_PATH = os.path.join(CFG_DIR, "config.json")

OUTFITS = [("white", "白衬衫"), ("tec", "TEC队服"), ("four", "4AM队服"), ("guard", "保安服")]
PANTS = [("black_shorts", "黑短裤"), ("black_pants", "黑长裤")]
SHOES = [("bare", "不穿"), ("shoes", "黑皮鞋")]
MASKS = [("none", "无"), ("egg", "茄子眼罩"), ("dove", "白鸽眼罩")]
ITEMS = [("none", "无"), ("egg", "茄子"), ("dove", "白鸽")]
WATERS = [(0, "关闭"), (30, "每30分钟"), (60, "每1小时"), (120, "每2小时")]
ZOOMS = [(1.0, "标准"), (1.3, "大"), (0.75, "小")]

DEFAULT_CFG = {
    "outfit": "white",        # 白衬衫（默认）
    "pants": "black_shorts",  # 黑短裤（默认）
    "shoes": "bare",          # 不穿鞋（默认）
    "mask": "egg",            # 茄子眼罩（默认）
    "item": "egg",            # 茄子（默认）
    "water_interval_min": 0,  # 0 = 关闭
    "pet_height_px": 200,
    "zoom": 1.0,
    "pos": None,              # [x, y]
}

TICK = 0.04  # 25 fps

LINES_IDLE = [
    "我在这儿陪着你～",
    "今天也要开开心心！",
    "需要喝水的时候喊我！",
    "点我试试看？",
    "33 随时待命！",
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


# ---------------------------------------------------------------- 主控制器
class PetApp(NSObject):
    def init(self):
        self = objc.super(PetApp, self).init()
        if self is None:
            return None
        self.cfg = load_json(CFG_PATH, DEFAULT_CFG)
        self.frames_cache = {}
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
        self.breath_t = random.uniform(0, 3)
        self.anim = None            # 一次性动作生成器
        self.dragging = False
        self.drag_moved = False
        self.press_mouse = None
        self.press_origin = None
        self.next_water_at = None
        self.bubble_window = None
        self.bubble_timer = None
        self.bubble_rel = None      # 气泡相对宠物窗口原点的偏移（拖动时跟随）
        self.idle_at = time.time() + random.uniform(18, 35)
        self.quit_after = None
        self.reload_look()
        self.load_mic()
        self.last_tick = time.time()
        return self

    # ---------------- 资源
    def look_path(self):
        if self.cfg["outfit"] == "guard":
            return "guard", os.path.join(ASSETS, "looks_v4", "guard.png")
        key = "%s__%s__%s__%s__%s" % (self.cfg["outfit"], self.cfg["pants"],
                                      self.cfg["shoes"], self.cfg["mask"], self.cfg["item"])
        return key, os.path.join(ASSETS, "looks_v4", key + ".png")

    def reload_look(self):
        key, path = self.look_path()
        if key not in self.look_cache:
            img = NSImage.alloc().initWithContentsOfFile_(path)
            self.look_cache[key] = img
        self.look_img = self.look_cache[key]
        # 若正在播放麦克风动作，结束后自然恢复

    def load_mic(self):
        d = os.path.join(ASSETS, "mic5")
        files = sorted(f for f in os.listdir(d) if f.startswith("frame_") and f.endswith(".png"))
        self.mic_frames = [NSImage.alloc().initWithContentsOfFile_(os.path.join(d, f)) for f in files]
        self.mic_frames = [i for i in self.mic_frames if i is not None]

    # ---------------- 窗口搭建
    def build_ui(self):
        self.win_h = float(self.cfg.get("pet_height_px", 200)) * float(self.cfg.get("zoom", 1.0))
        self.win_w = self.win_h * 512.0 / 768.0
        screen = NSScreen.mainScreen().frame()
        w, h = self.win_w, self.win_h
        pos = self.cfg.get("pos")
        if isinstance(pos, (list, tuple)) and len(pos) == 2:
            x, y = float(pos[0]), float(pos[1])
        else:
            x, y = screen.size.width - w - 60, 60
        rect = NSMakeRect(x, y, w, h)
        self.window = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            rect, NSWindowStyleMaskBorderless, NSBackingStoreBuffered, False)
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
        # 计时器
        self.anim_timer = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            TICK, self, b"tick:", None, True)
        self.slow_timer = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            1.0, self, b"slowTick:", None, True)

    def resize_window(self):
        new_h = float(self.cfg.get("pet_height_px", 200)) * float(self.cfg.get("zoom", 1.0))
        fr = self.window.frame()
        # 保持底部中心不动
        cx = fr.origin.x + fr.size.width / 2.0
        y = fr.origin.y
        w = new_h * 512.0 / 768.0
        self.window.setFrame_display_(NSMakeRect(cx - w / 2.0, y, w, new_h), True)
        self.win_w, self.win_h = w, new_h
        self.syncBubble()

    # ---------------- 绘制
    def draw_pet(self):
        if IS_SELFTEST and not getattr(self, "selftest_draw_ok", False):
            self.selftest_draw_ok = True
        if self.mic_mode and self.mic_frames:
            idx = min(len(self.mic_frames) - 1, int(self.mic_acc))
            img = self.mic_frames[idx]
            self.drawImage_sx_sy_rot_dx_dy_(img, 1.0, 1.0, 0.0, 0.0, 0.0)
            return
        if self.look_img is None:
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
        self.drawImage_sx_sy_rot_dx_dy_(self.look_img, sx, sy, rot, dx, dy)

    def drawImage_sx_sy_rot_dx_dy_(self, img, sx, sy, rot, dx, dy):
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
        img.drawInRect_fromRect_operation_fraction_(r, NSZeroRect, NSCompositingOperationSourceOver, 1.0)
        ctx.restoreGraphicsState()

    # ---------------- 动作生成器（与模板同款弹簧缓动，防僵硬）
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
        if self.mic_mode:
            self.mic_acc += dt * 16.0  # 帧序列按 16fps 抽取（80 帧 = 5.0 秒）
            # 第 3 秒（48 帧）开始播放音频
            if self.mic_audio_pending and self.mic_acc >= 48.0:
                self.mic_audio_pending = False
                self.mic_audio_triggered = True
                self.mic_audio_start = now
                self.playSound_(self.mic_audio_path)
                self.mic_audio_done = True
            # 动画到最后一帧后保持，直到音频播放完毕
            if self.mic_audio_triggered and self.audio_finished(now):
                self.mic_mode = False
                self.mic_audio_triggered = False
                self.mic_audio_start = None
                self.anim = self.gen_squash()
        self.view.setNeedsDisplay_(True)

    def slowTick_(self, timer):
        now = time.time()
        # 喝水提醒
        interval = int(self.cfg.get("water_interval_min", 0) or 0)
        if interval > 0:
            if self.next_water_at is None:
                self.next_water_at = now + interval * 60
            elif now >= self.next_water_at:
                self.next_water_at = now + interval * 60
                self.water_remind()
        else:
            self.next_water_at = None
        # 空闲小动作
        if not self.mic_mode and now >= self.idle_at:
            self.idle_at = now + random.uniform(20, 40)
            r = random.random()
            if r < 0.35:
                self.anim = self.gen_wobble()
            elif r < 0.65:
                self.anim = self.gen_squash()
            else:
                self.anim = self.gen_blink()

    def water_remind(self):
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

    def click_action(self):
        # 仅「保安服」一体装时单击触发 5 秒麦克风动画 + 音频；其他装扮单击无反应
        if self.cfg["outfit"] != "guard":
            return
        if self.mic_frames:
            self.mic_mode = True
            self.mic_acc = 0.0
            self.anim = None
            self.mic_audio_pending = True   # 第 4 秒在 tick_ 里触发音频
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
            nx = self.press_origin[0] + dx
            ny = self.press_origin[1] + dy
            self.window.setFrameOrigin_((nx, ny))
            self.syncBubble()

    def syncBubble(self):
        """气泡跟随：按相对偏移把自己挂到宠物窗口上（拖动/缩放都调用）。"""
        bw = getattr(self, "bubble_window", None)
        if bw is None:
            return
        rel = getattr(self, "bubble_rel", None)
        if rel is None:
            # 没有记录相对位置时，以当前状态补算一次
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
            self.click_action()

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

        # 装扮 → 衣服 / 裤子 / 眼罩 / 手持物（保安服一体装时裤子/眼罩/手持物禁用）
        is_guard = (self.cfg["outfit"] == "guard")
        dress = NSMenu.alloc().init()
        for key, title, options, cur, action in (
            ("outfit", "衣服", OUTFITS, self.cfg["outfit"], b"chooseOutfit:"),
            ("pants", "裤子", PANTS, self.cfg["pants"], b"choosePants:"),
            ("shoes", "鞋子", SHOES, self.cfg["shoes"], b"chooseShoes:"),
            ("mask", "眼罩", MASKS, self.cfg["mask"], b"chooseMask:"),
            ("item", "手持物", ITEMS, self.cfg["item"], b"chooseItem:"),
        ):
            sub = NSMenu.alloc().init()
            for val, label in options:
                it = self.mkitem_action_rep_state_(label, action, rep=val, state=(val == cur))
                if is_guard and key != "outfit":
                    it.setEnabled_(False)
                sub.addItem_(it)
            mi = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(title, None, "")
            if is_guard and key != "outfit":
                mi.setEnabled_(False)
            mi.setSubmenu_(sub)
            dress.addItem_(mi)
        dress_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("装扮", None, "")
        dress_item.setSubmenu_(dress)
        menu.addItem_(dress_item)

        # 喝水提醒
        water = NSMenu.alloc().init()
        cur_w = int(self.cfg.get("water_interval_min", 0) or 0)
        for mins, label in WATERS:
            water.addItem_(self.mkitem_action_rep_state_(label, b"chooseWater:", rep=mins, state=(mins == cur_w)))
        water_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("喝水提醒", None, "")
        water_item.setSubmenu_(water)
        menu.addItem_(water_item)

        # 大小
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

    def chooseOutfit_(self, sender):
        self.cfg["outfit"] = str(sender.representedObject())
        save_json(CFG_PATH, self.cfg)
        self.reload_look()

    def choosePants_(self, sender):
        self.cfg["pants"] = str(sender.representedObject())
        save_json(CFG_PATH, self.cfg)
        self.reload_look()

    def chooseShoes_(self, sender):
        self.cfg["shoes"] = str(sender.representedObject())
        save_json(CFG_PATH, self.cfg)
        self.reload_look()

    def chooseMask_(self, sender):
        self.cfg["mask"] = str(sender.representedObject())
        save_json(CFG_PATH, self.cfg)
        self.reload_look()

    def chooseItem_(self, sender):
        self.cfg["item"] = str(sender.representedObject())
        save_json(CFG_PATH, self.cfg)
        self.reload_look()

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
            bx = fr.origin.x + fr.size.width / 2.0 - bw / 2.0
            by = fr.origin.y + fr.size.height + 4
            screen = NSScreen.mainScreen().frame()
            if by + bh > screen.size.height - 10:
                by = fr.origin.y - bh - 4
            bx = max(10, min(bx, screen.size.width - bw - 10))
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
            # 默认白衬衫+黑短裤：单击不触发动画/音频
            self.cfg.update({"outfit": "white", "pants": "black_shorts", "shoes": "bare", "mask": "egg", "item": "egg"})
            self.reload_look()
            self.mic_mode = False
            self.mic_audio_done = False
            self.click_action()
            steps.append(("white_no_click", not self.mic_mode and not self.mic_audio_done))
            # 保安服：单击触发 5 秒动画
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
            # 气泡跟随拖动：移动宠物后，气泡相对偏移应保持一致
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
        NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(3.6, self, b"doCheck:", None, False)
        NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(7.6, self, b"doFinish:", None, False)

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

    def applicationShouldTerminateAfterLastWindowClosed_(self, app):
        return False


def main():
    app = NSApplication.sharedApplication()
    delegate = PetApp.alloc().init()
    app.setDelegate_(delegate)
    app.run()


if __name__ == "__main__":
    main()
