# -*- coding: utf-8 -*-
"""生成B01测试数据：base图 + 带几何/光照变化与真实差异的compare图 + 真值掩膜."""
import argparse, json, os
import cv2, numpy as np
from PIL import Image

def make_base(w=512, h=384):
    """平滑渐变背景 + 大尺度形状 + 中等尺度纹理，保证SIFT特征且重采样残差低."""
    yy, xx = np.mgrid[0:h, 0:w]
    img = np.zeros((h, w, 3), dtype=np.uint8)
    img[:, :, 0] = (45 + 0.10 * xx + 0.04 * yy + 12 * np.sin(xx / 90.0)).astype(np.uint8)
    img[:, :, 1] = (70 + 0.06 * yy + 18 * np.cos(xx / 110.0)).astype(np.uint8)
    img[:, :, 2] = (110 + 0.08 * xx + 15 * np.cos(yy / 80.0)).astype(np.uint8)
    cv2.line(img, (0, h // 2), (w - 1, h // 2), (210, 210, 210), 3)
    cv2.line(img, (w // 2, 0), (w // 2, h - 1), (210, 210, 210), 3)
    cv2.putText(img, "REF 2026", (24, 48), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (250, 250, 250), 3, cv2.LINE_AA)
    cv2.putText(img, "SCENE A", (24, h - 24), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (240, 240, 200), 2, cv2.LINE_AA)
    cv2.rectangle(img, (55, 75), (175, 165), (235, 120, 60), -1)
    cv2.circle(img, (w - 95, 105), 48, (60, 220, 140), -1)
    cv2.ellipse(img, (w // 2, h - 85), (85, 42), 28, 0, 360, (185, 80, 225), -1)
    for i in range(8):
        cv2.circle(img, (40 + i * 60, h - 44), 8, (255, 255, 60), -1)
    return img

def make_changes(base, specs):
    img = base.copy(); mask = np.zeros(base.shape[:2], np.uint8); regions = []
    for s in specs:
        x, y, w, h = s["x"], s["y"], s["w"], s["h"]
        if s["kind"] == "rect":
            cv2.rectangle(img, (x, y), (x + w, y + h), s["color"], -1)
            cv2.rectangle(mask, (x, y), (x + w, y + h), 255, -1)
        elif s["kind"] == "circle":
            cv2.circle(img, (x + w//2, y + h//2), min(w, h)//2, s["color"], -1)
            cv2.circle(mask, (x + w//2, y + h//2), min(w, h)//2, 255, -1)
        elif s["kind"] == "erase":
            cv2.rectangle(img, (x, y), (x + w, y + h), (25, 25, 25), -1)
            cv2.rectangle(mask, (x, y), (x + w, y + h), 255, -1)
        elif s["kind"] == "text":
            cv2.putText(img, s["text"], (x, y + h - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.9, s["color"], 2, cv2.LINE_AA)
            cv2.rectangle(mask, (x, y), (x + w, y + h), 255, -1)
        regions.append({"x": x, "y": y, "w": w, "h": h, "area": int(w * h)})
    return img, mask, regions

def warp(img, angle, scale, tx, ty, interp):
    h, w = img.shape[:2]; cx, cy = w/2.0, h/2.0
    M = cv2.getRotationMatrix2D((cx, cy), angle, scale)
    M[0, 2] += tx; M[1, 2] += ty
    mode = cv2.BORDER_REFLECT_101 if interp == cv2.INTER_LINEAR else cv2.BORDER_CONSTANT
    return cv2.warpAffine(img, M, (w, h), flags=interp, borderMode=mode, borderValue=0)

def build_case(out, name, specs, geo, illum):
    base = make_base()
    changed, mask_ref, _ = make_changes(base, specs)
    compare = warp(changed, geo["angle"], geo["scale"], geo["tx"], geo["ty"], cv2.INTER_LINEAR)
    # 真值在参考图坐标系：compare 经配准回到参考图后，变化区域回到 mask_ref 原始位置
    gt = mask_ref.copy()
    noise = np.random.normal(0, illum["noise"], compare.shape).astype(np.float32)
    compare = np.clip(compare.astype(np.float32) * illum["alpha"] + illum["beta"] + noise, 0, 255).astype(np.uint8)
    n, _, stats, _ = cv2.connectedComponentsWithStats(gt, 8)
    regions = [{"x": int(stats[i][0]), "y": int(stats[i][1]), "w": int(stats[i][2]), "h": int(stats[i][3]), "area": int(stats[i][4])} for i in range(1, n) if stats[i][4] >= 20]
    Image.fromarray(base).save(os.path.join(out, name + "_base.png"))
    Image.fromarray(compare).save(os.path.join(out, name + "_compare.png"))
    Image.fromarray(gt).save(os.path.join(out, name + "_gt_mask.png"))
    meta = {"name": name, "note": "compare由base经相似变换+光照变化+真实差异生成；gt_mask为compare坐标系真值", "geometric": geo, "illumination": illum, "change_specs": specs, "gt_regions": regions, "ground_truth_pixel_count": int(np.count_nonzero(gt))}
    with open(os.path.join(out, name + "_meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    return meta

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="03_测试数据"); args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True); np.random.seed(2026)
    cases = [
        build_case(args.out, "case1_mild", [
            {"kind": "rect", "x": 380, "y": 60, "w": 58, "h": 58, "color": (10, 10, 220)},
            {"kind": "circle", "x": 60, "y": 250, "w": 66, "h": 66, "color": (240, 200, 20)}],
            {"angle": 4.0, "scale": 1.05, "tx": 8.0, "ty": -6.0}, {"alpha": 1.08, "beta": 6, "noise": 1.5}),
        build_case(args.out, "case2_hard", [
            {"kind": "text", "x": 300, "y": 300, "w": 150, "h": 36, "color": (255, 255, 255), "text": "NEW!"},
            {"kind": "rect", "x": 70, "y": 70, "w": 55, "h": 45, "color": (30, 200, 30)},
            {"kind": "erase", "x": 240, "y": 180, "w": 50, "h": 50, "color": (0, 0, 0)}],
            {"angle": -9.0, "scale": 0.94, "tx": -14.0, "ty": 12.0}, {"alpha": 0.85, "beta": -10, "noise": 2.5}),
        build_case(args.out, "case3_light_only", [],
                   {"angle": 2.0, "scale": 1.0, "tx": 3.0, "ty": 2.0}, {"alpha": 1.20, "beta": 18, "noise": 2.0}),
    ]
    with open(os.path.join(args.out, "summary.json"), "w", encoding="utf-8") as f:
        json.dump({"cases": cases, "seed": 2026}, f, ensure_ascii=False, indent=2)
    for c in cases: print("generated", c["name"], "regions", len(c["gt_regions"]), "pixels", c["ground_truth_pixel_count"])

if __name__ == "__main__": main()
