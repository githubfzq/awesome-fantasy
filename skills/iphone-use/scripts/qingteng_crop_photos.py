#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""青藤之恋（ivylove）：从截图里裁出「原 App 插图展示的范围」——照片卡片与圆形头像，
而不是整页截图。适配 1178x2556（「我喜欢的」资料页）与 723x1568（PUA 截图）两种分辨率，
阈值全部用相对比例。

用法:
  python3 qingteng_crop_photos.py profiles [--src ~/.hermes/cache/qingteng/profiles]
  python3 qingteng_crop_photos.py recommend <raw_dir> <out_dir>

规则（均以像素启发式实现，已实际验证）：
  * 非背景 = min(rgb) < 235 或 (max-min) > 18
  * 逐行非背景占比 > 0.5 的连续行段，且横向铺满（中位左缘 ≤ W*0.07、右缘 ≥ W*0.93）= 照片卡片候选
  * s < H*0.133 的段是顶部导航/封面，丢弃
  * 完整照片判据：左上/左下角小方块的背景占比 ≥0.3 / ≥0.35（圆角），且底边下一行与底边行的
    亮度差 > 20（锐利边界）。只看左侧两角——右上角常有悬浮圆点、右下角有「hi」按钮
  * 被屏幕底边截断/渐隐的照片（底行亮度高且下方渐变）丢弃，否则是半张脸；
    高度 < H*0.12 的条状碎片也丢弃
  * 去重：32x32 灰度平均差 < 6
  * 头像位置：资料页首屏 `_a.jpg` (70,480)-(370,780)；723 宽推荐页首屏 (45,278)-(250,485)

注意：启发式仍会漏出跨屏碎片（一张长图在相邻两屏各切一段，两段都可能过圆角判据）。
跑完必须把结果拼成带编号的 contact sheet 让 vision 逐张判「完整/截断」，删掉碎片并重命名 p1..pN 后再写档案。
"""
import glob
import json
import os
import sys

import numpy as np
from PIL import Image

BASE = os.path.expanduser("~/.hermes/cache/qingteng")
PROF = os.path.join(BASE, "profiles")
CROPS = os.path.join(BASE, "crops")


def _bg_frac(a, y0, y1, x0, x1):
    box = a[max(0, y0):y1, x0:x1].reshape(-1, 3)
    mn = box.min(axis=1); mx = box.max(axis=1)
    return float(((mn >= 235) & ((mx - mn) <= 20)).mean())


def detect_photo_cards(path):
    """返回 [(top, bottom)]，只要完整的照片卡片。"""
    im = Image.open(path).convert("RGB")
    a = np.asarray(im).astype(np.int16)
    g = np.asarray(im.convert("L")).astype(np.float32)
    H, W, _ = a.shape
    mx = a.max(axis=2); mn = a.min(axis=2)
    nonbg = (mn < 235) | ((mx - mn) > 18)
    frac = nonbg[:, int(W * 0.05):int(W * 0.95)].mean(axis=1)
    segs = []
    st = None
    for y in range(H):
        v = frac[y] > 0.5
        if v and st is None:
            st = y
        elif not v and st is not None:
            if y - st > H * 0.02:
                segs.append((st, y))
            st = None
    if st is not None and H - st > H * 0.02:
        segs.append((st, H))

    out = []
    for (s, e) in segs:
        if s < H * 0.133:
            continue  # 顶部导航/封面区
        rows = range(s + (e - s) // 10, e - (e - s) // 10, max(1, (e - s) // 20))
        L, R = [], []
        for y in rows:
            xs = np.where(nonbg[y])[0]
            if len(xs):
                L.append(xs.min()); R.append(xs.max())
        if not L or not (np.median(L) <= W * 0.07 and np.median(R) >= W * 0.93):
            continue
        dy = max(2, int(H * 0.012))
        dx0, dx1 = int(W * 0.03), int(W * 0.055)
        tl = _bg_frac(a, s, s + dy, dx0, dx1)
        bl = _bg_frac(a, e - dy, e, dx0, dx1)
        below = float(g[min(e + 4, H - 1), int(W * 0.05):int(W * 0.95)].mean())
        above = float(g[max(e - 4, 0), int(W * 0.05):int(W * 0.95)].mean())
        if tl >= 0.3 and bl >= 0.35 and (below - above) > 20 and (e - s) >= H * 0.12:
            out.append((s, e))
    return out


def _sig(img):
    return np.asarray(img.convert("L").resize((32, 32))).astype(np.float32)


def crop_dir(paths, out_dir, prefix, avatar_path=None, avatar_box=None):
    """裁出所有完整照片（去重）到 out_dir/{prefix}pN.jpg；可选再裁头像。"""
    os.makedirs(out_dir, exist_ok=True)
    kept = []
    for p in paths:
        for (s, e) in detect_photo_cards(p):
            im = Image.open(p).convert("RGB")
            W, H = im.size
            crop = im.crop((int(W * 0.0306), s, int(W * 0.9694), e))
            sig = _sig(crop)
            if any(c["h"] == crop.height and np.abs(c["sig"] - sig).mean() < 6 for c in kept):
                continue
            kept.append({"img": crop, "sig": sig, "h": crop.height, "src": p, "top": s, "bottom": e})
    manifest = []
    for i, c in enumerate(kept, 1):
        fn = os.path.join(out_dir, f"{prefix}p{i}.jpg")
        c["img"].save(fn, "JPEG", quality=92)
        manifest.append({"file": fn, "source_shot": os.path.basename(c["src"]),
                         "top": c["top"], "bottom": c["bottom"]})
    if avatar_path and avatar_box:
        Image.open(avatar_path).convert("RGB").crop(avatar_box).save(
            os.path.join(out_dir, "avatar.jpg"), "JPEG", quality=95)
        manifest.append({"file": os.path.join(out_dir, "avatar.jpg"), "kind": "avatar"})
    return manifest


def cmd_profiles(src_dir):
    total = 0
    for idx in range(1, 46):
        fp = os.path.join(src_dir, f"{idx:04d}_u{idx}.json")
        if not os.path.exists(fp):
            continue
        prof = json.load(open(fp))
        shots = [s for s in prof.get("shots", []) if s and os.path.exists(s)]
        out_dir = os.path.join(CROPS)
        os.makedirs(out_dir, exist_ok=True)
        a_shots = [s for s in shots if os.path.basename(s).endswith("_a.jpg")]
        man = crop_dir(shots, out_dir, f"{idx:04d}_u{idx}_",
                       a_shots[0] if a_shots else None, (70, 480, 370, 780))
        total += len(man)
        print(f"{idx:04d}: {len(man)} 张")
    print(f"[done] {total}")


def cmd_recommend(raw_dir, out_dir):
    paths = sorted(glob.glob(os.path.join(raw_dir, "*.jpg")))
    top = next((p for p in paths if os.path.basename(p).startswith("00_top")), paths[0] if paths else None)
    man = crop_dir(paths, out_dir, "p", top, (45, 278, 250, 485))
    print(json.dumps(man, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    if sys.argv[1] == "profiles":
        src = PROF
        if "--src" in sys.argv:
            src = sys.argv[sys.argv.index("--src") + 1]
        cmd_profiles(src)
    elif sys.argv[1] == "recommend":
        cmd_recommend(sys.argv[2], sys.argv[3])
    else:
        print(__doc__)
