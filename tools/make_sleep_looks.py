#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成「睡觉表情」立绘：只把脸部（睁眼 + 小 w 嘴）换成参考图里的闭眼 + 小 o 嘴；
头发、眼罩、眼镜、衣服、手持物等全部保持原本立绘不动。

来源：
  参考图 IMG_2134.JPG（1024x1536，与立绘画布/构图一致，仅脸部与 白衬衫+黑长裤+茄子眼罩+空手 立绘不同）
方法：
  1) 基准立绘（白衬衫+黑长裤+茄子眼罩+空手）与参考图求差，得到脸部特征改动掩膜（两眼眼窝 + 嘴巴，含抗锯齿边）；
  2) 对每张立绘，用 ECC 在脸部区域（遮掉眼睛嘴巴）估计出该立绘相对基准的微小平移/缩放 W
     （实测各套装 0~2px 位移），把基准、参考图、掩膜都按 W 对齐到该立绘；
  3) 对齐后掩膜内与基准图一致的像素 → 换成参考图（按肤色增益校正）；被手持物/衣领等遮住的像素保留原样。
"""
import os
import sys
import cv2
import numpy as np
from PIL import Image
import scipy.ndimage as ndi

APP = "/Applications/pet33-custom"
LOOKS = os.path.join(APP, "assets", "looks_v4")
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(APP, "assets", "looks_sleep")
REF = "/Users/wangyaqi/Downloads/IMG_2134.JPG"
BASE_NAME = "white__black_pants__bare__egg__none.png"
ROI = (250, 600, 820, 860)      # 脸部配准区域 x0,y0,x1,y1


def base_mask(ref, basec):
    diff = np.abs(ref - basec).max(2)
    box = np.zeros(diff.shape, bool)
    box[630:845, 290:800] = True
    m = (diff > 18) & box
    mask = ndi.binary_dilation(m, iterations=2)
    mask = ndi.binary_closing(mask, iterations=2)
    mask = ndi.binary_dilation(mask & box, iterations=1)
    # 真正的脸部特征核心（两眼 + 嘴巴）：diff 大且面积成块；掩膜外圈只是抗锯齿过渡带
    lab, n = ndi.label(m)
    core = np.zeros_like(m)
    for i in range(1, n + 1):
        if int((lab == i).sum()) >= 150:
            core |= (lab == i)
    return mask, core


def ecc_warp(base_rgb, target_rgb):
    """估计 W: base 坐标 -> target 坐标（仅脸部区域，遮掉眼/嘴）。返回 2x3 全图仿射矩阵。"""
    x0, y0, x1, y1 = ROI
    A = cv2.cvtColor(base_rgb[y0:y1, x0:x1], cv2.COLOR_RGB2GRAY)
    B = cv2.cvtColor(target_rgb[y0:y1, x0:x1], cv2.COLOR_RGB2GRAY)
    m = np.full(A.shape, 255, np.uint8)
    # 遮掉眼睛/嘴巴（基准坐标 -> ROI 局部）
    for (ax0, ay0, ax1, ay1) in [(336, 666, 489, 798), (583, 643, 731, 771), (506, 771, 580, 817)]:
        m[max(0, ay0 - y0):max(0, ay1 - y0), max(0, ax0 - x0):max(0, ax1 - x0)] = 0
    W = np.eye(2, 3, dtype=np.float32)
    try:
        cc, W = cv2.findTransformECC(A, B, W, cv2.MOTION_AFFINE,
                                     (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 200, 1e-5), m)
    except Exception:
        W = np.eye(2, 3, dtype=np.float32)
        cc = 0.0
    # ROI 局部 -> 全图
    T1 = np.array([[1, 0, x0], [0, 1, y0], [0, 0, 1]], np.float32)
    T0 = np.array([[1, 0, -x0], [0, 1, -y0], [0, 0, 1]], np.float32)
    Wf = T1 @ np.vstack([W, [0, 0, 1]]) @ T0
    return Wf[:2].astype(np.float32), float(cc)


def main():
    os.makedirs(OUT, exist_ok=True)
    ref = np.array(Image.open(REF).convert("RGB")).astype(np.float32)
    base_rgba = np.array(Image.open(os.path.join(LOOKS, BASE_NAME)).convert("RGBA")).astype(np.float32)
    balpha = base_rgba[:, :, 3:4] / 255.0
    basec = base_rgba[:, :, :3] * balpha + 255.0 * (1.0 - balpha)
    mask_b, core_b = base_mask(ref, basec)
    mask0 = mask_b.astype(np.float32)
    core0 = core_b.astype(np.float32)
    # 参考图相对基准的明亮度/色调增益（JPEG 略亮），先整体归一，再用每张立绘自身增益微调
    skin_probe = np.zeros(ref.shape[:2], bool)
    skin_probe[630:840, 300:780] = True
    skin_probe &= ~ndi.binary_dilation(mask0 > 0, iterations=2)
    skin_like_b = ((basec[:, :, 0] > 195) & (basec[:, :, 1] > 175) & (basec[:, :, 2] > 155) &
                   ((basec[:, :, 0] - basec[:, :, 2]) < 75) & ((basec[:, :, 0] - basec[:, :, 2]) > 10))
    sel = skin_probe & skin_like_b
    ref_norm = ref.copy()
    for c in range(3):
        g = float(np.median(basec[:, :, c][sel] / np.maximum(1.0, ref[:, :, c][sel])))
        ref_norm[:, :, c] *= g

    files = sorted(f for f in os.listdir(LOOKS) if f.endswith(".png"))
    info = []
    for f in files:
        L = np.array(Image.open(os.path.join(LOOKS, f)).convert("RGBA")).astype(np.float32)
        lrgb = L[:, :, :3] * (L[:, :, 3:4] / 255.0) + 255.0 * (1.0 - L[:, :, 3:4] / 255.0)
        W, cc = ecc_warp(basec, lrgb)
        if cc < 0.90:      # 兜底：配准不可靠时退回恒等
            W = np.array([[1, 0, 0], [0, 1, 0]], np.float32)
        # 把基准、参考图、掩膜对齐到目标立绘坐标（从 base 坐标 -> target 坐标：W）
        base_w = cv2.warpAffine(basec, W, (1024, 1536), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        ref_w = cv2.warpAffine(ref_norm, W, (1024, 1536), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        mask_w = cv2.warpAffine(mask0, W, (1024, 1536), flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT)
        core_w = cv2.warpAffine(core0, W, (1024, 1536), flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT) > 0.5
        inmask = mask_w > 0.5

        # 目标立绘相对对齐基准的肤色增益
        gain = np.ones(3, np.float32)
        try:
            s = sel & (L[:, :, 3] > 200)
            if s.sum() > 200:
                for c in range(3):
                    gain[c] = float(np.clip(np.median(L[:, :, c][s] / np.maximum(1.0, base_w[:, :, c][s])), 0.92, 1.08))
        except Exception:
            pass

        # 对齐后与基准一致（5x5 最小滤波容忍 ±2px 描线抖动）= 没有被遮挡的脸部像素
        d0 = np.abs(L[:, :, :3] - base_w).max(2)
        dmin = ndi.minimum_filter(d0, size=5)
        free = inmask & (dmin <= 30.0)
        # 外圈过渡带里若是目标立绘自己的深色线稿（镜框/描边）且离眼睛嘴巴核心较远，保持不动，
        # 避免把镜框吃掉出现白点；紧贴核心 4px 内的深色抗锯齿仍照常替换，避免残留旧眼描边
        near_core = ndi.binary_dilation(core_w, iterations=4)
        free &= core_w | near_core | (L[:, :, :3].max(2) > 150.0)
        out = L.copy()
        src = np.clip(ref_w * gain[None, None, :], 0, 255)
        out[:, :, :3][free] = src[free]
        out[:, :, 3][free] = 255.0
        Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA").save(os.path.join(OUT, f))
        info.append((f, int(inmask.sum() - free.sum()), cc, W.tolist(), [round(float(x), 3) for x in gain]))
    print("generated", len(info), "->", OUT)
    occ = [(f, o, cc) for f, o, cc, _, _ in info if o > 0]
    print("occluded px inside mask:", len(occ))
    for f, o, cc in sorted(occ, key=lambda t: -t[1])[:10]:
        print("   ", o, "cc=%.3f" % cc, f)
    bad = [(f, cc) for f, o, cc, _, _ in info if cc < 0.97]
    print("low cc:", bad[:10])


if __name__ == "__main__":
    main()
