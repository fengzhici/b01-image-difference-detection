# -*- coding: utf-8 -*-
"""B01 综合实验：配准方法对比 + 阈值/参数敏感性 + 鲁棒性分析，结果写入04_实验结果。"""
import os, sys, csv, json, time
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "01_源代码"))
from b01_core import (load_rgb, load_gray, Region, register_images, evaluate_pipeline,
                      compute_diff, overlay_mask, save_rgb, to_bgr)
import cv2

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "03_测试数据")
OUT = os.path.join(ROOT, "04_实验结果")

def load_case(name):
    with open(os.path.join(DATA, name + "_meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    return (load_rgb(os.path.join(DATA, name + "_base.png")),
            load_rgb(os.path.join(DATA, name + "_compare.png")),
            load_gray(os.path.join(DATA, name + "_gt_mask.png")),
            [Region(**r) for r in meta["gt_regions"]], meta)

def run_case(name, method, thr=45, block=31, c=5, ksize=3, morph_iter=1,
             min_area=200, sigma=1.5, min_fill_ratio=0.35, border_margin=20,
             save_viz=False):
    ref, cmp, gt, gt_regions, meta = load_case(name)
    t0 = time.time()
    reg = register_images(ref, cmp, method=method)
    t_reg = time.time() - t0
    t1 = time.time()
    res = evaluate_pipeline(ref, reg.aligned, gt, gt_regions, method="global", thr=thr,
                            block=block, c=c, ksize=ksize, morph_iter=morph_iter,
                            min_area=min_area, sigma=sigma, min_fill_ratio=min_fill_ratio,
                            border_margin=border_margin)
    t_diff = time.time() - t1
    row = {"case": name, "method": method, "thr": thr, "ksize": ksize, "min_area": min_area,
           "sigma": sigma, "block": block, "c": c, "inliers": reg.inliers,
           "good_matches": reg.good_matches, "inlier_ratio": round(reg.inlier_ratio, 4),
           "rms": round(reg.rms, 3), "reg_error": reg.error,
           "t_reg": round(t_reg, 4), "t_diff": round(t_diff, 4),
           "regions_pred": res.components, "regions_gt": len(gt_regions)}
    for k in ["TP", "FP", "FN", "Precision", "Recall", "F1", "IoU", "Accuracy",
              "matched", "region_Precision", "region_Recall", "region_F1"]:
        row[k] = round(float(res.metrics.get(k, 0.0)), 4)
    if save_viz:
        save_rgb(os.path.join(OUT, name + "_" + method + "_overlay.png"),
                 overlay_mask(ref, res.mask))
        save_rgb(os.path.join(OUT, name + "_" + method + "_marked.png"), res.annotated)
        save_rgb(os.path.join(OUT, name + "_" + method + "_diff.png"),
                 np.dstack([res.diff_gray, res.diff_gray, res.diff_gray]))
    return row, res, reg

def main():
    os.makedirs(OUT, exist_ok=True)
    cases = ["case1_mild", "case2_hard", "case3_light_only"]
    methods = ["none", "ecc", "sift_affine", "sift_homography"]
    rows = []
    for name in cases:
        for m in methods:
            row, res, reg = run_case(name, m, save_viz=(m == "sift_affine"))
            rows.append(row)
            print("METHOD", name, m, "F1", row["F1"], "IoU", row["IoU"],
                  "regions", row["regions_pred"], "/", row["regions_gt"], flush=True)
    # 参数敏感性：阈值、形态学核、最小面积
    for name in cases:
        for thr in [25, 35, 45, 55, 65, 80]:
            row, _, _ = run_case(name, "sift_affine", thr=thr)
            row["sweep"] = "thr"; rows.append(row)
        for ksize in [1, 3, 5, 7]:
            row, _, _ = run_case(name, "sift_affine", ksize=ksize)
            row["sweep"] = "ksize"; rows.append(row)
        for min_area in [50, 100, 200, 400, 800]:
            row, _, _ = run_case(name, "sift_affine", min_area=min_area)
            row["sweep"] = "min_area"; rows.append(row)
    keys = ["case", "method", "thr", "ksize", "min_area", "sigma", "block", "c",
            "inliers", "good_matches", "inlier_ratio", "rms", "reg_error", "t_reg", "t_diff",
            "regions_pred", "regions_gt", "TP", "FP", "FN", "Precision", "Recall", "F1",
            "IoU", "Accuracy", "matched", "region_Precision", "region_Recall", "region_F1", "sweep"]
    with open(os.path.join(OUT, "results.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in keys})
    with open(os.path.join(OUT, "results.json"), "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    print("TOTAL ROWS", len(rows), "-> 04_实验结果/results.csv")

if __name__ == "__main__": main()
