# -*- coding: utf-8 -*-
"""B01 两幅图像自动找不同与差异定位系统 - Tkinter图形界面."""
import os, sys, threading, traceback
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import numpy as np
import cv2
from PIL import Image, ImageTk
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from b01_core import (load_rgb, save_rgb, load_gray, register_images, detect_changes,
                      compute_diff, overlay_mask, Region, match_debug_image)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_TEST = os.path.join(ROOT, "03_测试数据")

class B01App:
    def __init__(self, root):
        self.root = root
        root.title("B01 两幅图像自动找不同与差异定位系统")
        root.geometry("1280x860")
        self.ref = None; self.cmp = None; self.aligned = None
        self.reg = None; self.diff = None
        self.gt = None; self.gt_regions = None
        self.photo = {}
        self.busy = False
        self._build()

    def _build(self):
        top = ttk.Frame(self.root, padding=8); top.pack(fill=tk.X)
        ttk.Label(top, text="B01 两幅图像自动找不同与差异定位系统", font=("SimHei", 15, "bold")).pack(side=tk.LEFT)
        ttk.Label(top, text="Python + Tkinter + OpenCV", foreground="#555").pack(side=tk.RIGHT)

        inp = ttk.LabelFrame(self.root, text="① 数据输入与显示", padding=8)
        inp.pack(fill=tk.X, padx=8, pady=4)
        self.lbl_ref = ttk.Label(inp, text="参考图：未加载", width=24)
        self.lbl_cmp = ttk.Label(inp, text="待配准图：未加载", width=24)
        ttk.Button(inp, text="加载参考图…", command=lambda: self.pick("ref")).pack(side=tk.LEFT, padx=4)
        ttk.Button(inp, text="加载待配准图…", command=lambda: self.pick("cmp")).pack(side=tk.LEFT, padx=4)
        self.lbl_ref.pack(side=tk.LEFT, padx=12)
        self.lbl_cmp.pack(side=tk.LEFT, padx=12)
        ttk.Button(inp, text="载入示例用例", command=self.load_demo).pack(side=tk.RIGHT, padx=4)

        ctl = ttk.LabelFrame(self.root, text="② 核心算法执行与 ③ 参数交互", padding=8)
        ctl.pack(fill=tk.X, padx=8, pady=4)
        r1 = ttk.Frame(ctl); r1.pack(fill=tk.X, pady=3)
        ttk.Label(r1, text="配准方法：").pack(side=tk.LEFT)
        self.method = ttk.Combobox(r1, values=["none", "ecc", "sift_affine", "sift_homography"], state="readonly", width=16)
        self.method.set("sift_affine"); self.method.pack(side=tk.LEFT, padx=4)
        ttk.Label(r1, text="阈值 thr：").pack(side=tk.LEFT, padx=(12, 0))
        self.thr = tk.IntVar(value=45); tk.Scale(r1, from_=5, to=120, orient=tk.HORIZONTAL, variable=self.thr, length=150, showvalue=True).pack(side=tk.LEFT)
        ttk.Label(r1, text="平滑 σ：").pack(side=tk.LEFT, padx=(12, 0))
        self.sigma = tk.DoubleVar(value=1.5); tk.Scale(r1, from_=0.0, to=4.0, resolution=0.1, orient=tk.HORIZONTAL, variable=self.sigma, length=120, showvalue=True).pack(side=tk.LEFT)
        ttk.Label(r1, text="形态核：").pack(side=tk.LEFT, padx=(12, 0))
        self.ksize = tk.IntVar(value=3); ttk.Spinbox(r1, from_=1, to=15, textvariable=self.ksize, width=4).pack(side=tk.LEFT)
        ttk.Label(r1, text="最小面积：").pack(side=tk.LEFT, padx=(12, 0))
        self.min_area = tk.IntVar(value=200); ttk.Spinbox(r1, from_=20, to=5000, textvariable=self.min_area, width=6).pack(side=tk.LEFT)
        r2 = ttk.Frame(ctl); r2.pack(fill=tk.X, pady=3)
        self.normalize = tk.BooleanVar(value=True)
        ttk.Checkbutton(r2, text="亮度归一化", variable=self.normalize).pack(side=tk.LEFT, padx=4)
        self.thr_mode = ttk.Combobox(r2, values=["global", "adaptive"], state="readonly", width=10)
        self.thr_mode.set("global"); self.thr_mode.pack(side=tk.LEFT, padx=4)
        self.morph_iter = tk.IntVar(value=1); ttk.Label(r2, text="形态迭代：").pack(side=tk.LEFT, padx=(8,0)); ttk.Spinbox(r2, from_=0, to=5, textvariable=self.morph_iter, width=4).pack(side=tk.LEFT)
        self.min_fill = tk.DoubleVar(value=0.35); ttk.Label(r2, text="最小填充率：").pack(side=tk.LEFT, padx=(8,0)); ttk.Spinbox(r2, from_=0.0, to=1.0, increment=0.05, textvariable=self.min_fill, width=5).pack(side=tk.LEFT)
        self.border = tk.IntVar(value=20); ttk.Label(r2, text="边界留白：").pack(side=tk.LEFT, padx=(8,0)); ttk.Spinbox(r2, from_=0, to=100, textvariable=self.border, width=5).pack(side=tk.LEFT)
        self.auto = tk.BooleanVar(value=False)
        ttk.Checkbutton(r2, text="参数改变后自动重算（防抖500ms）", variable=self.auto, command=self._maybe_auto).pack(side=tk.LEFT, padx=(10,0))
        self.run_btn = ttk.Button(r2, text="运行配准与差异检测", command=self.run, style="Accent.TButton")
        self.run_btn.pack(side=tk.RIGHT, padx=6)
        for var in [self.thr, self.sigma]:
            var.trace_add("write", lambda *a: self._maybe_auto())
        for var in [self.ksize, self.min_area, self.morph_iter, self.min_fill, self.border]:
            var.trace_add("write", lambda *a: self._maybe_auto())
        self.method.bind("<<ComboboxSelected>>", lambda e: self._maybe_auto())
        self.thr_mode.bind("<<ComboboxSelected>>", lambda e: self._maybe_auto())
        self.normalize.trace_add("write", lambda *a: self._maybe_auto())
        self._after_id = None

        out = ttk.LabelFrame(self.root, text="④ 结果展示（配准对照 / 差异图 / 标注结果 / 叠加显示）", padding=8)
        out.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)
        panes = ttk.PanedWindow(out, orient=tk.HORIZONTAL); panes.pack(fill=tk.BOTH, expand=True)
        left = ttk.Frame(panes); right = ttk.Frame(panes)
        panes.add(left, weight=3); panes.add(right, weight=1)
        self.tabs = ttk.Notebook(left); self.tabs.pack(fill=tk.BOTH, expand=True)
        self.tab_ref = ttk.Frame(self.tabs); self.tab_cmp = ttk.Frame(self.tabs)
        self.tab_align = ttk.Frame(self.tabs); self.tab_diff = ttk.Frame(self.tabs)
        self.tab_mark = ttk.Frame(self.tabs); self.tab_overlay = ttk.Frame(self.tabs)
        for tab, name in [(self.tab_ref, "参考图"), (self.tab_cmp, "待配准图"), (self.tab_align, "配准结果"),
                          (self.tab_diff, "差异图"), (self.tab_mark, "差异标注"), (self.tab_overlay, "伪彩叠加")]:
            self.tabs.add(tab, text=name)
        self.canvas = {}
        for tab in [self.tab_ref, self.tab_cmp, self.tab_align, self.tab_diff, self.tab_mark, self.tab_overlay]:
            c = tk.Label(tab, bg="#202020", anchor=tk.CENTER)
            c.pack(fill=tk.BOTH, expand=True)
            self.canvas[tab] = c
        rtxt = tk.Text(right, wrap=tk.WORD, height=10); rtxt.pack(fill=tk.BOTH, expand=True)
        self.report = rtxt
        save = ttk.LabelFrame(right, text="⑤ 结果保存", padding=8); save.pack(fill=tk.X, pady=6)
        ttk.Button(save, text="保存标注图…", command=lambda: self.save("marked")).pack(fill=tk.X, pady=2)
        ttk.Button(save, text="保存差异掩膜…", command=lambda: self.save("mask")).pack(fill=tk.X, pady=2)
        ttk.Button(save, text="保存叠加图…", command=lambda: self.save("overlay")).pack(fill=tk.X, pady=2)
        ttk.Button(save, text="保存结果报告…", command=lambda: self.save("report")).pack(fill=tk.X, pady=2)
        self.status = ttk.Label(self.root, text="就绪：请加载两幅图像，或点击“载入示例用例”。", relief=tk.SUNKEN, anchor=tk.W, padding=4)
        self.status.pack(fill=tk.X, side=tk.BOTTOM)

    def _set_status(self, s):
        self.status.config(text=s); self.root.update_idletasks()

    def pick(self, which):
        p = filedialog.askopenfilename(title="选择图像", filetypes=[("图像文件", "*.png *.jpg *.jpeg *.bmp *.tif"), ("所有文件", "*.*")], initialdir=DEFAULT_TEST)
        if not p: return
        try:
            img = load_rgb(p)
        except Exception as e:
            messagebox.showerror("读取失败", str(e)); return
        setattr(self, which, img)
        (self.lbl_ref if which == "ref" else self.lbl_cmp).config(text=os.path.basename(p))
        self._show(self.tab_ref if which == "ref" else self.tab_cmp, img)
        self._set_status("已加载 %s，尺寸 %dx%d" % (os.path.basename(p), img.shape[1], img.shape[0]))

    def load_demo(self):
        names = ["case1_mild", "case2_hard", "case3_light_only"]
        d = os.path.join(DEFAULT_TEST, names[0])
        if not os.path.exists(d + "_base.png"):
            messagebox.showerror("缺少测试数据", "请先运行 generate_test_data.py 生成测试数据"); return
        try:
            self.ref = load_rgb(d + "_base.png"); self.cmp = load_rgb(d + "_compare.png")
            self.lbl_ref.config(text="case1_mild_base.png"); self.lbl_cmp.config(text="case1_mild_compare.png")
            self._show(self.tab_ref, self.ref); self._show(self.tab_cmp, self.cmp)
            gp = d + "_gt_mask.png"
            if os.path.exists(gp):
                self.gt = load_gray(gp)
                import json
                with open(d + "_meta.json", encoding="utf-8") as f: meta = json.load(f)
                self.gt_regions = [Region(**r) for r in meta["gt_regions"]]
            self._set_status("示例用例已载入（case1_mild）。可调参数并运行。")
        except Exception as e:
            messagebox.showerror("加载示例失败", str(e))

    def _show(self, tab, rgb):
        if rgb is None: return
        h, w = rgb.shape[:2]
        maxw, maxh = 760, 520
        scale = min(maxw / w, maxh / h, 1.0)
        if scale < 1:
            rgb = cv2.resize(rgb, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
        im = Image.fromarray(rgb.astype(np.uint8))
        tkimg = ImageTk.PhotoImage(im)
        self.photo[tab] = tkimg
        self.canvas[tab].config(image=tkimg)

    def _maybe_auto(self):
        if not self.auto.get(): return
        if self._after_id: self.root.after_cancel(self._after_id)
        self._after_id = self.root.after(500, self.run)

    def run(self):
        if self.busy: return
        if self.ref is None or self.cmp is None:
            messagebox.showwarning("缺少输入", "请先加载两幅图像。"); return
        self.busy = True
        self.run_btn.config(state=tk.DISABLED)
        self._set_status("正在配准并检测差异，请稍候…")
        def work():
            try:
                method = self.method.get()
                thr = int(self.thr.get()); sigma = float(self.sigma.get())
                ksize = int(self.ksize.get()); min_area = int(self.min_area.get())
                morph_iter = int(self.morph_iter.get()); min_fill = float(self.min_fill.get())
                border = int(self.border.get())
                normalize = bool(self.normalize.get())
                if sigma < 0 or ksize < 1 or thr < 0 or min_area < 0:
                    raise ValueError("参数超出允许范围")
                reg = register_images(self.ref, self.cmp, method=method)
                aligned = reg.aligned
                if normalize:
                    from b01_core import normalize_intensity
                    aligned = normalize_intensity(self.ref, aligned)
                from b01_core import threshold_diff, morphology, connected_regions, classify_metrics
                diff = compute_diff(self.ref, aligned, sigma=sigma, normalize=False)
                raw = threshold_diff(diff, self.thr_mode.get(), thr, 31, 5)
                cleaned = morphology(raw, ksize, morph_iter)
                regions, annotated, cleaned = connected_regions(cleaned, min_area, min_fill, border)
                marked = cv2.cvtColor(cleaned, cv2.COLOR_GRAY2RGB)
                for i, r in enumerate(regions, 1):
                    cv2.rectangle(marked, (r.x, r.y), (r.x + r.w, r.y + r.h), (255, 0, 0), 2)
                    cv2.putText(marked, str(i), (r.x, max(r.y - 4, 12)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 1, cv2.LINE_AA)
                annotated_rgb = cv2.cvtColor(annotated, cv2.COLOR_BGR2RGB)
                overlay = overlay_mask(self.ref, cleaned)
                metrics = {}
                if self.gt is not None and self.gt.shape == diff.shape:
                    metrics = classify_metrics(self.gt, cleaned)
                self.root.after(0, lambda: self._finish(reg, aligned, diff, marked, annotated_rgb, overlay, regions, metrics))
            except Exception as e:
                tb = traceback.format_exc()
                self.root.after(0, lambda: self._fail(str(e), tb))
        threading.Thread(target=work, daemon=True).start()

    def _finish(self, reg, aligned, diff, marked, annotated, overlay, regions, metrics):
        self.reg, self.aligned, self.diff = reg, aligned, diff
        self.last = {"marked": marked, "annotated": annotated, "overlay": overlay, "mask": diff}
        self._show(self.tab_align, aligned)
        self._show(self.tab_diff, cv2.cvtColor(diff, cv2.COLOR_GRAY2RGB))
        self._show(self.tab_mark, marked if regions else annotated)
        self._show(self.tab_overlay, overlay)
        lines = ["配准方法：%s" % reg.method,
                 "匹配点：%d，内点：%d，内点率：%.3f" % (reg.good_matches, reg.inliers, reg.inlier_ratio),
                 "重投影RMS：%.2f px" % reg.rms]
        if reg.error: lines.append("配准提示：" + reg.error)
        lines.append("检测到差异区域：%d 处" % len(regions))
        for i, r in enumerate(regions, 1):
            lines.append("  #%d  位置(%d,%d)  尺寸%dx%d  面积%d" % (i, r.x, r.y, r.w, r.h, r.area))
        if metrics:
            lines.append("像素指标：Precision=%.4f Recall=%.4f F1=%.4f IoU=%.4f" %
                         (metrics.get("Precision", 0), metrics.get("Recall", 0), metrics.get("F1", 0), metrics.get("IoU", 0)))
        self.report.delete("1.0", tk.END); self.report.insert(tk.END, "\n".join(lines))
        self._set_status("完成：检测到 %d 处差异区域。" % len(regions))
        self.busy = False; self.run_btn.config(state=tk.NORMAL)

    def _fail(self, msg, tb):
        self.busy = False; self.run_btn.config(state=tk.NORMAL)
        self._set_status("运行失败：" + msg)
        self.report.delete("1.0", tk.END); self.report.insert(tk.END, "运行失败：" + msg + "\n\n" + tb)
        messagebox.showerror("运行失败", msg)

    def save(self, kind):
        if self.diff is None:
            messagebox.showwarning("无结果", "请先运行检测。"); return
        ext = ".png" if kind != "report" else ".txt"
        p = filedialog.asksaveasfilename(title="保存结果", defaultextension=ext,
            initialfile="b01_result_" + kind + ext,
            filetypes=[("图像", "*.png"), ("文本", "*.txt")] if kind == "report" else [("图像", "*.png")])
        if not p: return
        try:
            if kind == "report":
                with open(p, "w", encoding="utf-8") as f: f.write(self.report.get("1.0", tk.END))
            elif kind == "mask":
                m = (self.last["mask"] > 0).astype(np.uint8) * 255
                save_rgb(p, np.dstack([m, m, m]))
            else:
                save_rgb(p, self.last[kind])
            self._set_status("已保存：" + p)
        except Exception as e:
            messagebox.showerror("保存失败", str(e))

def main():
    root = tk.Tk()
    try:
        root.call("tk", "scaling", 1.0)
    except Exception:
        pass
    B01App(root)
    root.mainloop()

if __name__ == "__main__": main()
