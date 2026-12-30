#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
33桌宠（Windows 版）—— tkinter 透明置顶桌面宠物
功能：
  1) 右键菜单「装扮」：衣服（白衬衫/TEC队服/4AM队服/保安服一体装）
                        裤子（黑短裤/黑长裤）
                        鞋子（不穿/黑皮鞋）
                        眼罩（无/茄子眼罩/白鸽眼罩）
                        手持物（无/茄子/白鸽）
     —— 保安服是一体装，自带裤子与皮鞋，不可更换裤子/鞋子/眼罩/手持物
  2) 右键菜单「喝水提醒」：关闭 / 每30分钟 / 每1小时 / 每2小时（提示音 assets/audio/water.wav）
  3) 单击桌宠：仅在「保安服」时触发右手拿出麦克风动画（5 秒，assets/mic5），
               第 3 秒开始播放音频（assets/audio/mic.wav），动画停在最后一帧直到音频播完；
               其他装扮单击无动画/音频
  4) 右键菜单「调整大小」：标准 / 大 / 小
  5) 出现气泡时拖动 IP 形象，气泡跟随 IP 一起移动

运行：
  python pet_win.py            正常运行
  python pet_win.py --selftest 自测模式（自动切换装扮后退出）
"""
import json
import math
import os
import random
import subprocess
import sys
import time
import traceback
import tkinter as tk
from tkinter import font as tkfont

try:
    from PIL import Image, ImageTk
except Exception:  # pragma: no cover
    Image = None
    ImageTk = None

APP_NAME = "33桌宠"
IS_SELFTEST = "--selftest" in sys.argv
IS_WIN = sys.platform.startswith("win")

# ---------------------------------------------------------------- 路径
if getattr(sys, "frozen", False):
    RES_DIR = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
else:
    RES_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(RES_DIR, "assets")

CFG_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP_NAME)
CFG_PATH = os.path.join(CFG_DIR, "config.json")
LOG_PATH = os.path.join(CFG_DIR, "error.log")

OUTFITS = [("white", "白衬衫"), ("tec", "TEC队服"), ("four", "4AM队服"), ("guard", "保安服")]
PANTS = [("black_shorts", "黑短裤"), ("black_pants", "黑长裤")]
SHOES = [("bare", "不穿"), ("shoes", "黑皮鞋")]
MASKS = [("none", "无"), ("egg", "茄子眼罩"), ("dove", "白鸽眼罩")]
ITEMS = [("none", "无"), ("egg", "茄子"), ("dove", "白鸽")]
WATERS = [(0, "关闭"), (30, "每30分钟"), (60, "每1小时"), (120, "每2小时")]
ZOOMS = [(1.0, "标准"), (1.3, "大"), (0.75, "小")]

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

TRANSP = "#ff00fe"   # Windows 透明键色（magenta-ish）
TICK_MS = 40         # 25 fps
MIN_VISIBLE = 40     # 桌宠至少留这么多像素在屏幕内，防止"跑到屏幕外面救不回来"


def log(msg):
    """把异常写进 %APPDATA%\\33桌宠\\error.log，方便定位用户端的卡死问题。"""
    try:
        os.makedirs(CFG_DIR, exist_ok=True)
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write("[%s] %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except Exception:
        pass


def enable_dpi_awareness():
    """声明 DPI 感知：否则高缩放屏上窗口位置/尺寸会被系统按比例虚拟化，
    出现"点不到 / 位置偏 / 界面发虚"的情况。必须在创建 Tk 之前调用。"""
    if not IS_WIN:
        return
    try:
        import ctypes
        try:
            # 1 = PROCESS_SYSTEM_DPI_AWARE
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def acquire_single_instance():
    """单实例：避免点了两次快捷方式后两只桌宠叠在同一个位置，
    看起来像"之前那只也点不动了"。返回句柄（需保持引用），拿不到返回 None。"""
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
        try:
            self.root.wm_attributes("-transparentcolor", TRANSP)
        except Exception:
            pass

        self.photo_cache = {}
        self.mic_cache = {}
        self.look_photo = None
        self.look_key = None
        self.mic_frames = []
        self.mic_mode = False
        self.mic_acc = 0.0
        self.mic_sound_started = False
        self.anim_frames = None
        self.anim_t = 0.0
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

        self.water_audio = os.path.join(ASSETS, "audio", "water.wav")
        self.mic_audio = os.path.join(ASSETS, "audio", "mic.wav")

        self.apply_zoom(init=True)
        self.load_mic()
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
        """调整大小。

        这里刻意 **不销毁 canvas** —— 旧实现 destroy() 之后重建画布，忘了重新
        bind_events()，于是「调整大小」之后左键拖动 / 右键菜单全部失效。
        现在只改画布尺寸，事件绑定挂在顶层窗口上（见 bind_events），
        即使画布重建也不会再丢事件。
        """
        self.photo_cache.clear()
        self.mic_cache.clear()
        w, h = self.win_size()
        self.win_w, self.win_h = w, h

        if init or self.canvas is None:
            self.canvas = tk.Canvas(self.root, width=w, height=h,
                                    bg=TRANSP, highlightthickness=0, bd=0)
            self.canvas.pack()
            self.item = self.canvas.create_image(w // 2, h // 2, anchor="center")
            self._placeholder = None     # 旧画布上的占位 item 已随画布消失
        else:
            try:
                self.canvas.config(width=w, height=h)
                self.canvas.coords(self.item, w // 2, h // 2)
                if self._placeholder is not None:
                    self.canvas.coords(self._placeholder, w // 2, h // 2)
            except Exception:
                # 兜底：画布真出问题时整体重建并重新绑定
                try:
                    self.canvas.destroy()
                except Exception:
                    pass
                self.canvas = tk.Canvas(self.root, width=w, height=h,
                                        bg=TRANSP, highlightthickness=0, bd=0)
                self.canvas.pack()
                self.item = self.canvas.create_image(w // 2, h // 2, anchor="center")
                self._placeholder = None
        self.bind_events()   # 幂等；无论新建还是复用，都保证事件是通的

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
        key = "%s__%s__%s__%s__%s" % (self.cfg["outfit"], self.cfg["pants"],
                                      self.cfg["shoes"], self.cfg["mask"], self.cfg["item"])
        return key, os.path.join(ASSETS, "looks_v4", key + ".png")

    def make_photo(self, path, h):
        """load RGBA png -> composite on TRANSP bg (binary alpha) -> PhotoImage."""
        if Image is None:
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
        return ImageTk.PhotoImage(bg)

    def reload_look(self):
        key, path = self.look_path()
        ck = (key, self.win_h)
        if ck not in self.photo_cache:
            self.photo_cache[ck] = self.make_photo(path, self.win_h)
        self.look_key = key
        self.look_photo = self.photo_cache[ck]
        if self.look_photo is None:
            # 素材缺失时不至于变成"看不见的一只"（用户会以为程序卡死），画个占位提示
            log("look image missing: %s" % path)
            self.show_placeholder()
            return
        self.clear_placeholder()
        if not self.mic_mode:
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
                text="33 桌宠\n素材缺失\n请重新安装",
                fill="#333333", justify="center", font=("Microsoft YaHei", 11))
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
        self.mic_paths = []
        try:
            files = sorted(f for f in os.listdir(d) if f.startswith("frame_") and f.endswith(".png"))
            self.mic_paths = [os.path.join(d, f) for f in files]
        except Exception:
            self.mic_paths = []

    def mic_frame_list(self):
        """按当前高度缓存麦克风帧，避免每次单击都重新解码 80 张 PNG（会卡一下）。"""
        h = self.win_h
        if h not in self.mic_cache:
            self.mic_cache[h] = [self.make_photo(p, h) for p in self.mic_paths]
        return [f for f in self.mic_cache[h] if f is not None]

    # ------------------------------------------------------------ sound
    def play(self, path):
        try:
            if not os.path.exists(path):
                return
            if IS_WIN:
                import winsound
                winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
            elif sys.platform == "darwin":
                subprocess.Popen(["afplay", path])
        except Exception:
            pass

    # ------------------------------------------------------------ events
    def bind_events(self):
        """事件绑到顶层窗口而不是画布。

        Tk 的事件会沿 bindtags 冒泡到所属 Toplevel，所以绑定在 root 上
        同样能收到画布上的点击，而且画布被重建/替换都不会再丢绑定。
        重复调用是安全的（同一个回调重复 bind 只会覆盖，不会叠加触发）。
        """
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
            self.sync_bubble()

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
            self.click_action()

    def click_action(self):
        # 仅保安服：单击触发 5 秒麦克风动画 + 音频；其他装扮无反应
        if self.cfg["outfit"] != "guard":
            return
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

    # ------------------------------------------------------------ menu
    def on_right_click(self, ev):
        # 右键时如果还在拖动状态，先复位，避免松开后误触发一次单击动作
        self.dragging = False
        self.drag_moved = False
        self.press_mouse = None

        m = tk.Menu(self.root, tearoff=0)
        self._menu_keepalive = []
        is_guard = self.cfg["outfit"] == "guard"
        dress = tk.Menu(m, tearoff=0)
        for key, title, options, action in (
            ("outfit", "衣服", OUTFITS, None),
            ("pants", "裤子", PANTS, None),
            ("shoes", "鞋子", SHOES, None),
            ("mask", "眼罩", MASKS, None),
            ("item", "手持物", ITEMS, None),
        ):
            sub = tk.Menu(dress, tearoff=0)
            var = tk.StringVar(value=self.cfg[key])
            self._menu_keepalive.append(var)   # 防止 StringVar 被回收后单选状态失效
            for val, label in options:
                if is_guard and key != "outfit":
                    sub.add_command(label=label, state="disabled")
                else:
                    sub.add_radiobutton(label=label, value=val, variable=var,
                                        command=(lambda k=key, v=val: self.defer(m, self.set_cfg, k, v)))
            dress.add_cascade(label=title, menu=sub, state=("disabled" if (is_guard and key != "outfit") else "normal"))
        m.add_cascade(label="装扮", menu=dress)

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
        """菜单回调里不要直接动窗口。

        菜单弹出时 Tk 在自己的嵌套事件循环 / grab 状态里，此时销毁画布或改窗口
        尺寸容易把菜单状态弄乱（表现为"选完调整大小之后整个程序都点不动了"）。
        这里等菜单真正消失之后再执行动作。
        """
        def run(attempt=0):
            still_open = False
            try:
                still_open = bool(menu is not None and menu.winfo_exists() and menu.winfo_ismapped())
            except Exception:
                still_open = False
            if still_open and attempt < 150:      # 最多等 3 秒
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
                           font=("Microsoft YaHei", 12), padx=12, pady=8,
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

    def sync_bubble(self):
        if self.bubble is None or self.bubble_rel is None:
            return
        try:
            px, py = self.root.winfo_x(), self.root.winfo_y()
            self.bubble.geometry("+%d+%d" % (px + self.bubble_rel[0], py + self.bubble_rel[1]))
        except Exception:
            pass

    # ------------------------------------------------------------ loop
    def gen_jump(self):
        fr = [(0.0, -1.0 * 0.0) for _ in range(3)]
        frames = []
        for i in range(11):
            tt = i / 10.0
            frames.append(0.0)
        return ("jump", 0.0)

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
            elif self.mic_acc >= 80.0 and self.mic_sound_started:
                # hold last frame until audio ends (~2.7s after start)
                pass
        # offsets
        dy = 2.5 * math.sin(self.breath_t * 2 * math.pi / 3.6)
        dx = 0.0
        if self.anim_frames is not None:
            self.anim_t += dt
            # consume simple frames list: (duration, dx, dy)
            while self.anim_frames and self.anim_t >= self.anim_frames[0][0]:
                d, fx, fy = self.anim_frames.pop(0)
                self.anim_t -= d
                self.anim_dx, self.anim_dy = fx, fy
            if not self.anim_frames:
                self.anim_frames = None
                self.anim_dx = self.anim_dy = 0.0
        dx += getattr(self, "anim_dx", 0.0)
        dy += getattr(self, "anim_dy", 0.0)

        img = self.look_photo
        if self.mic_mode and self.mic_frames:
            idx = min(len(self.mic_frames) - 1, int(self.mic_acc))
            img = self.mic_frames[idx]
        try:
            if img is not None and self.item is not None:
                self.canvas.itemconfigure(self.item, image=img)
            if self.item is not None:
                self.canvas.coords(self.item, self.win_w // 2 + dx, self.win_h // 2 + dy)
        except Exception:
            pass   # 画布正在切换尺寸时忽略这一帧，不要让 after 循环断掉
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
        if not self.mic_mode and now >= self.idle_at:
            self.idle_at = now + random.uniform(20, 40)
            r = random.random()
            if r < 0.4:
                self.anim_frames = [(0.06, 0, -8), (0.06, 0, 0), (0.06, 0, -5), (0.06, 0, 0)]
            elif r < 0.7:
                self.anim_frames = [(0.05, -5, 0), (0.05, 5, 0), (0.05, -4, 0), (0.05, 0, 0)]
            self.anim_t = 0.0
        self.root.after(1000, self.slow_tick)

    def water_remind(self):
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

        def step_cycle():
            ok = True
            for o, _ in OUTFITS:
                for p, _ in PANTS:
                    for sh, _ in SHOES:
                        for m, _ in MASKS:
                            for i, _ in ITEMS:
                                self.cfg.update(outfit=o, pants=p, shoes=sh, mask=m, item=i)
                                self.reload_look()
                                if self.look_photo is None:
                                    ok = False
            steps.append(("looks(109)", ok))
            steps.append(("water_audio", os.path.exists(self.water_audio)))
            steps.append(("mic_frames(80)", len(self.mic_paths) == 80))
            self.cfg.update(outfit="white", pants="black_shorts", shoes="bare", mask="egg", item="egg")
            self.reload_look()
            self.mic_mode = False
            self.click_action()
            steps.append(("white_no_click", not self.mic_mode))
            self.cfg["outfit"] = "guard"
            self.reload_look()
            self.click_action()
            steps.append(("guard_click", self.mic_mode))
            self.mic_mode = False
            self.say("测试气泡", 500)
            self.root.update()
            steps.append(("bubble", self.bubble is not None))
            if self.bubble is not None and self.bubble_rel is not None:
                fr = self.root.geometry().split("+")
                self.root.geometry("+%d+%d" % (int(fr[1]) - 30, int(fr[2]) - 20))
                self.sync_bubble()
                steps.append(("bubble_follow", self.bubble.winfo_x() == self.root.winfo_x() + self.bubble_rel[0]))
            else:
                steps.append(("bubble_follow", False))

            # 回归测试：调整大小之后事件必须仍然有效（本次修复的 bug）
            hits = []
            orig_press = self.on_press

            def probe(ev):
                hits.append(1)
                orig_press(ev)

            self.on_press = probe      # bind_events 会重新绑定到当前属性，所以能统计到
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
            steps.append(("resize_keeps_events(bind=%s,hit=%d)" % (binds_ok, len(hits)),
                          binds_ok and len(hits) == len(ZOOMS)))

            all_ok = all(ok for _, ok in steps)
            for n, ok in steps:
                print(("PASS " if ok else "FAIL ") + n, flush=True)
            print("SELFTEST " + ("PASS" if all_ok else "FAIL"), flush=True)
            self.quit()

        self.root.after(300, step_cycle)

    def run(self):
        if IS_SELFTEST:
            self.run_selftest()
        self.root.mainloop()


def main():
    guard = acquire_single_instance()
    if guard is None:
        # 已经有一只桌宠在跑了，直接退出，避免两只叠在一起互相"点不动"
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
