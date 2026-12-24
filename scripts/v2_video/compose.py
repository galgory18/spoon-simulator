#!/usr/bin/env python3
"""Compose the 70s 1920x1080 30fps demo video from live screencast frames + overlays + BGM."""
import bisect
import json
import math
import os
import subprocess
import sys
import time

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
OV = os.path.join(ROOT, "overlay")
STILLS = os.path.join(ROOT, "stills")
os.makedirs(STILLS, exist_ok=True)

W, H, FPS, DUR = 1920, 1080, 30, 70.0
N = int(round(FPS * DUR))
T_MOB, T_END = 54.0, 63.0
MOB_OFFSET = 3.6          # video t in [54,63) -> mobile recording t = 3.6 + (t-54)
MOB_XFADE = 0.30
END_XFADE = 0.45
FADE_OUT_START = 69.0

# ---------------- camera keys (t, zoom, fx, fy) ----------------
CAM_KEYS = [
    (0.0, 1.000, 960, 430),
    (7.7, 1.036, 960, 430),
    (8.0, 1.000, 960, 540),
    (9.6, 1.000, 1160, 700),
    (19.9, 1.018, 1160, 700),
    (31.3, 1.030, 1160, 700),
    (32.0, 1.000, 960, 540),
    (33.2, 1.000, 1184, 420),
    (34.9, 1.050, 1184, 420),
    (35.2, 1.000, 960, 540),
    (36.3, 1.000, 1120, 470),
    (38.3, 1.032, 1120, 470),
    (38.4, 1.000, 960, 540),
    (39.3, 1.000, 1184, 420),
    (40.6, 1.045, 1184, 420),
    (40.7, 1.000, 960, 540),
    (42.5, 1.000, 960, 540),
    (43.6, 1.000, 960, 470),
    (45.6, 1.028, 960, 470),
    (45.8, 1.000, 960, 540),
    (47.3, 1.000, 1184, 341),
    (48.3, 1.075, 1184, 341),
    (53.8, 1.145, 1184, 341),
    (54.0, 1.145, 1184, 341),
]
CAM_T = [k[0] for k in CAM_KEYS]


def cam_at(t):
    if t <= CAM_T[0]:
        return CAM_KEYS[0][1:]
    if t >= CAM_T[-1]:
        return CAM_KEYS[-1][1:]
    i = bisect.bisect_right(CAM_T, t) - 1
    a, b = CAM_KEYS[i], CAM_KEYS[i + 1]
    u = (t - a[0]) / (b[0] - a[0])
    s = 0.5 - 0.5 * math.cos(math.pi * u)
    return (a[1] + (b[1] - a[1]) * s, a[2] + (b[2] - a[2]) * s, a[3] + (b[3] - a[3]) * s)


# ---------------- load data ----------------
d_frames = json.load(open(os.path.join(ROOT, "desktop", "frames.json")))
d_ts = [f["ts"] for f in d_frames]
m_frames = json.load(open(os.path.join(ROOT, "mobile", "frames.json")))
m_ts = [f["ts"] for f in m_frames]
CUES = json.load(open(os.path.join(ROOT, "cues.json"), encoding="utf-8"))
GEOM = json.load(open(os.path.join(ROOT, "mobile_geom.json")))

HERO = cv2.imread(os.path.join(ROOT, "desktop", "hero_1920.png"))  # BGR
ENDING = cv2.imread(os.path.join(OV, "ending_1920.png")).astype(np.float32)
MOBILE_BASE = cv2.imread(os.path.join(OV, "mobile_base.png"))
CALL = cv2.imread(os.path.join(OV, "mobile_callout.png"), cv2.IMREAD_UNCHANGED)  # BGRA
cue_imgs = []
for i in range(len(CUES)):
    im = cv2.imread(os.path.join(OV, f"cue_{i:02d}.png"), cv2.IMREAD_UNCHANGED)  # BGRA
    cue_imgs.append(im.astype(np.float32))

# callout bbox
ca = CALL[:, :, 3]
ys, xs = np.where(ca > 0)
CALL_BOX = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
CALL_CROP = CALL[CALL_BOX[1]:CALL_BOX[3], CALL_BOX[0]:CALL_BOX[2]].astype(np.float32)

# mobile screen geometry + rounded mask
SX, SY, SW, SH = GEOM["screen"]
ss = 4
mk = Image.new("L", (SW * ss, SH * ss), 0)
ImageDraw.Draw(mk).rounded_rectangle([0, 0, SW * ss - 1, SH * ss - 1], radius=46 * ss, fill=255)
mask = np.asarray(mk.resize((SW, SH), Image.LANCZOS), dtype=np.float32) / 255.0
mask3 = mask[:, :, None]

# ---------------- helpers ----------------
_src_cache = {}
_xf_cache = {}


def get_desk_src(fi):
    if fi not in _src_cache:
        if len(_src_cache) > 6:
            _src_cache.clear()
        _src_cache[fi] = cv2.imread(os.path.join(ROOT, "desktop", "frames", f"f_{fi:05d}.jpg"))
    return _src_cache[fi]


def desk_index(t):
    i = bisect.bisect_right(d_ts, t) - 1
    return i  # -1 -> hero still


def desk_cam_frame(t):
    z, fx, fy = cam_at(t)
    fi = desk_index(t)
    if z <= 1.0005:
        img = HERO if fi < 0 else get_desk_src(fi)
        return img
    w = W / z
    h = H / z
    left = min(max(fx - w / 2, 0.0), W - w)
    top = min(max(fy - h / 2, 0.0), H - h)
    key = (fi, round(left, 1), round(top, 1), round(w, 1))
    if key in _xf_cache:
        return _xf_cache[key]
    img = HERO if fi < 0 else get_desk_src(fi)
    x0 = int(round(left)); y0 = int(round(top))
    x1 = min(W, x0 + int(round(w))); y1 = min(H, y0 + int(round(h)))
    crop = img[y0:y1, x0:x1]
    out = cv2.resize(crop, (W, H), interpolation=cv2.INTER_LANCZOS4)
    if len(_xf_cache) > 8:
        _xf_cache.clear()
    _xf_cache[key] = out
    return out


_mob_cache = {}


def get_mob_src(fi):
    if fi not in _mob_cache:
        if len(_mob_cache) > 8:
            _mob_cache.clear()
        _mob_cache[fi] = cv2.imread(os.path.join(ROOT, "mobile", "frames", f"f_{fi:05d}.jpg"))
    return _mob_cache[fi]


def mobile_scene(t_video, callout_alpha=1.0):
    mt = MOB_OFFSET + (t_video - T_MOB)
    mi = bisect.bisect_right(m_ts, mt) - 1
    if mi < 0:
        mi = 0
    if mi >= len(m_frames):
        mi = len(m_frames) - 1
    fr = get_mob_src(m_frames[mi]["i"])
    if fr.shape[0] != SH or fr.shape[1] != SW:
        fr = cv2.resize(fr, (SW, SH), interpolation=cv2.INTER_AREA)
    base = MOBILE_BASE.copy()
    reg = base[SY:SY + SH, SX:SX + SW].astype(np.float32)
    base[SY:SY + SH, SX:SX + SW] = (reg * (1 - mask3) + fr.astype(np.float32) * mask3).astype(np.uint8)
    if callout_alpha > 0:
        _blend_bgra(base, CALL_CROP, CALL_BOX[0], CALL_BOX[1], callout_alpha)
    return base


def _blend_bgra(dst_bgr, ov_bgra, x, y, alpha=1.0):
    h, w = ov_bgra.shape[:2]
    a = (ov_bgra[:, :, 3:4] / 255.0) * alpha
    roi = dst_bgr[y:y + h, x:x + w].astype(np.float32)
    rgb = ov_bgra[:, :, :3]
    dst_bgr[y:y + h, x:x + w] = (roi * (1 - a) + rgb * a).astype(np.uint8)


def ease_out(u):
    u = min(max(u, 0.0), 1.0)
    return 1 - (1 - u) ** 2


def apply_captions(frame, t):
    # one active cue at a time: fade in over 0.20s, fade out over the last 0.10s (no overlap ghosting)
    for i, (cs, ce, ch, main, sub) in enumerate(CUES):
        if cs <= t < ce:
            a_in = ease_out((t - cs) / 0.20)
            a_out = min(1.0, (ce - t) / 0.10)
            a = min(a_in, a_out)
            if a <= 0.0:
                continue
            yoff = int(round((1 - a_in) * 10))
            _blend_bgra(frame, cue_imgs[i], 40, 950 + yoff, a)
    return frame


STILL_TIMES = {
    1.8: "v2_frame_01_title",
    23.2: "v2_frame_02_rate_chart",
    50.8: "v2_frame_03_api_kb_mapping",
    59.8: "v2_frame_04_mobile_share_card",
}
SHEET_TIMES = [1.8, 10.8, 13.6, 23.2, 28.4, 34.4, 37.4, 40.8, 44.8, 50.8, 59.8, 66.5]


def render_frame(t):
    if t < T_MOB:
        frame = desk_cam_frame(t).copy()
    elif t < T_MOB + MOB_XFADE:
        a = (t - T_MOB) / MOB_XFADE
        d = desk_cam_frame(T_MOB - 1.0 / FPS).astype(np.float32)
        m = mobile_scene(t).astype(np.float32)
        frame = (d * (1 - a) + m * a).astype(np.uint8)
        return apply_captions(frame, t)
    elif t < T_END:
        ca = ease_out((t - T_MOB - 0.3) / 0.3) if t < T_MOB + 0.6 else 1.0
        ca *= 1.0 if t < T_END - 0.3 else max(0.0, (T_END - t) / 0.3)
        frame = mobile_scene(t, ca)
    elif t < T_END + END_XFADE:
        a = (t - T_END) / END_XFADE
        a = 0.5 - 0.5 * math.cos(math.pi * a)
        m = mobile_scene(T_END - 1.0 / FPS, 0.0).astype(np.float32)
        frame = (m * (1 - a) + ENDING * a).astype(np.uint8)
        return frame
    else:
        frame = ENDING.copy()
        if t > FADE_OUT_START:
            u = (t - FADE_OUT_START) / (DUR - FADE_OUT_START - 1.0 / FPS)
            u = min(max(u, 0.0), 1.0)
            u = u * u
            frame = frame * (1 - u) + np.array([18.0, 13.0, 11.0], dtype=np.float32) * u
            frame = np.clip(frame, 0, 255)
        return frame.astype(np.uint8)
    return apply_captions(frame, t)


def main():
    out_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "video_only.mp4")
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
        "-profile:v", "high", "-level", "4.1", "-movflags", "+faststart",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        out_path,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t_start = time.time()
    for i in range(N):
        t = i / FPS
        frame = render_frame(t)
        if i in [int(round(s * FPS)) for s in STILL_TIMES]:
            pass
        proc.stdin.write(frame.tobytes())
        if i % 150 == 0:
            print(f"frame {i}/{N} t={t:.1f}s elapsed={time.time()-t_start:.1f}s", flush=True)
    proc.stdin.close()
    rc = proc.wait()
    print("ffmpeg rc", rc, "elapsed", round(time.time() - t_start, 1), flush=True)

    # stills for review
    for st in sorted(set(SHEET_TIMES) | set(STILL_TIMES)):
        i = int(round(st * FPS))
        fr = render_frame(i / FPS)
        name = STILL_TIMES.get(st, f"sheet_{st:05.1f}")
        cv2.imwrite(os.path.join(STILLS, name + ".png"), fr)
    print("stills written", flush=True)


if __name__ == "__main__":
    main()
