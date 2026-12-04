# -*- coding: utf-8 -*-
"""B01 两幅图像自动找不同与差异定位系统 - 核心算法与实验模块."""
import cv2
import numpy as np
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

# ----------------------------- 数据结构 -----------------------------

@dataclass
class Region:
    x: int
    y: int
    w: int
    h: int
    area: int

@dataclass
class MatchResult:
    """goto: B01 配准结果对象，包含变换矩阵、匹配点诊断与配准后图像."""
    transform: Optional[np.ndarray] = None
    W: int = 0
    H: int = 0
    aligned: Optional[np.ndarray] = None
    method: str = "none"
    inliers: int = 0
    good_matches: int = 0
    rms: float = 0.0
    inlier_ratio: float = 0.0
    error: str = ""
    Matches_debug: dict = field(default_factory=dict)

@dataclass
class DiffResult:
    """goto: B01 差异检测结果对象，包含灰度差图、掩膜、标注图与指标."""
    diff_gray: np.ndarray
    mask: np.ndarray
    annotated: np.ndarray
    regions: List[Region]
    metrics: Dict[str, float]
    components: int = 0
    mask_before_morph: Optional[np.ndarray] = None

# ----------------------------- 输入与预处理 -----------------------------

def load_rgb(path: str) -> np.ndarray:
    """goto: 读取图像为RGB，支持中文路径，失败时抛出可读异常."""
    try:
        from PIL import Image
        return np.asarray(Image.open(path).convert("RGB"))
    except Exception:
        img = cv2.imread(path, cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError("无法读取图像: %s" % path)
        return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

def save_rgb(path: str, rgb: np.ndarray) -> None:
    """goto: 保存RGB图像，支持中文路径."""
    from PIL import Image
    Image.fromarray(np.asarray(rgb, dtype=np.uint8)).save(path)

def load_gray(path: str) -> np.ndarray:
    """goto: 读取灰度图像，支持中文路径."""
    from PIL import Image
    return np.asarray(Image.open(path).convert("L"))

def to_bgr(rgb: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)

def resize_pair(ref: np.ndarray, cmp: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """goto: 两图尺寸不一致时，以参考图为基准将待配准图缩放."""
    if ref.shape[:2] == cmp.shape[:2]:
        return ref, cmp
    h, w = ref.shape[:2]
    return ref, cv2.resize(cmp, (w, h), interpolation=cv2.INTER_AREA)

def preprocess_registration(rgb: np.ndarray) -> np.ndarray:
    """goto: 高斯平滑后转灰度，减弱噪声对特征匹配的干扰."""
    smooth = cv2.GaussianBlur(rgb, (3, 3), 0.8)
    return cv2.cvtColor(smooth, cv2.COLOR_RGB2GRAY)

# ----------------------------- 差异抑制与配准 -----------------------------

def suppress_changed_regions(gray: np.ndarray, mask: np.ndarray, radius: int = 11) -> np.ndarray:
    """goto: 差异抑制归一化互相关——把明显变化区域置0，避免真实变化干扰变换估计.

    参数 radius: 变化区域向外扩张的像素半径. 返回float32灰度图.
    """
    out = gray.astype(np.float32).copy()
    if mask is None:
        return out
    m = mask.astype(np.uint8)
    if cv2.countNonZero(m) == 0:
        return out
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))
    dilated = cv2.dilate(m, kernel, iterations=1)
    out[dilated > 0] = 0.0
    return out

def sift_matches(
    ref_gray: np.ndarray,
    cmp_gray: np.ndarray,
    ratio: float = 0.75,
    max_features: int = 3000,
) -> Tuple[List, List, List, np.ndarray]:
    """goto: SIFT + BFMatcher + Lowe比率检验，返回(ref_kp, cmp_kp, good_matches, 所有kp数)."""
    sift = cv2.SIFT_create(nfeatures=max_features)
    kp1, des1 = sift.detectAndCompute(ref_gray, None)
    kp2, des2 = sift.detectAndCompute(cmp_gray, None)
    if des1 is None or des2 is None or len(des1) < 4 or len(des2) < 4:
        return [], [], [], np.array([len(kp1) if kp1 else 0, len(kp2) if kp2 else 0])
    matcher = cv2.BFMatcher(cv2.NORM_L2)
    knn = matcher.knnMatch(des1, des2, k=2)
    good = []
    for pair in knn:
        if len(pair) == 2:
            m, n = pair
            if m.distance < ratio * n.distance:
                good.append(m)
    return kp1, kp2, good, np.array([len(kp1), len(kp2)])

def estimate_transform_from_matches(
    kp1: List, kp2: List, good: List, mode: str, ransac_thresh: float
) -> Tuple[Optional[np.ndarray], int, int]:
    """goto: 由匹配点估计正向变换. mode: translation|euclidean|affine|homography.

    返回(transform, inlier_count, good_count)，正向变换把参考图坐标映射到待配准图坐标.
    """
    if len(good) < 4:
        return None, 0, len(good)
    src = np.float32([kp1[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
    dst = np.float32([kp2[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
    if mode == "homography":
        M, inliers = cv2.findHomography(src, dst, cv2.RANSAC, ransac_thresh, maxIters=3000)
    else:
        M, inliers = cv2.estimateAffinePartial2D(
            src, dst, method=cv2.RANSAC, ransacReprojThreshold=ransac_thresh, maxIters=3000
        ) if mode in ("translation", "euclidean") else cv2.estimateAffine2D(
            src, dst, method=cv2.RANSAC, ransacReprojThreshold=ransac_thresh, maxIters=3000
        )
    if M is None or inliers is None:
        return None, 0, len(good)
    return M, int(inliers.sum()), len(good)

def invert_transform(M: np.ndarray, mode: str) -> np.ndarray:
    """goto: 求逆变换，用于把待配准图采样回参考图坐标系."""
    if mode == "homography":
        return np.linalg.inv(M)
    full = np.eye(3, dtype=np.float64)
    full[:2, :] = M
    return np.linalg.inv(full)[:2, :]

def warp_to_reference(cmp_rgb: np.ndarray, invM: np.ndarray, H: int, W: int) -> np.ndarray:
    """goto: 用逆变换把待配准图采样到参考图坐标系，保持RGB通道顺序."""
    bgr = to_bgr(cmp_rgb)
    M = np.asarray(invM, dtype=np.float64)
    if M.shape == (3, 3):
        warped = cv2.warpPerspective(bgr, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    else:
        warped = cv2.warpAffine(bgr, M.reshape(2, 3), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    return cv2.cvtColor(warped, cv2.COLOR_BGR2RGB)

def register_images(
    ref_rgb: np.ndarray,
    cmp_rgb: np.ndarray,
    method: str = "sift_affine",
    ratio: float = 0.75,
    ransac_thresh: float = 3.0,
    ecc_iters: int = 60,
    diff_mask: Optional[np.ndarray] = None,
) -> MatchResult:
    """goto: B01配准主入口.

    method: none|ecc|sift_affine|sift_homography
    diff_mask: 可选的变化区域掩膜，用于差异抑制后再配准.
    """
    ref, cmp = resize_pair(ref_rgb, cmp_rgb)
    H, W = ref.shape[:2]
    g1 = preprocess_registration(ref)
    g2 = preprocess_registration(cmp)
    res = MatchResult(W=W, H=H, method=method)

    if method == "none":
        res.transform = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
        res.aligned = cmp
        res.inliers = 0
        res.good_matches = 0
        return res

    if diff_mask is not None and method.startswith("sift"):
        g1 = suppress_changed_regions(g1, diff_mask)
        g2 = suppress_changed_regions(g2, diff_mask)

    if method == "ecc":
        warp = np.eye(2, 3, dtype=np.float32)
        try:
            criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, ecc_iters, 1e-6)
            cc, warp = cv2.findTransformECC(g1, g2, warp, cv2.MOTION_AFFINE, criteria, None, 5)
            res.transform = warp
            res.aligned = warp_to_reference(cmp, invert_transform(warp, "affine"), H, W)
            res.inliers = int(round(cc * 100))
            res.good_matches = 0
            res.inlier_ratio = float(cc)
        except Exception as e:
            res.error = "ECC失败: %s" % e
            res.transform = np.eye(3)
            res.aligned = cmp
        return res

    mode = "homography" if method == "sift_homography" else "affine"
    kp1, kp2, good, kp_counts = sift_matches(g1, g2, ratio=ratio)
    M, inliers, good_n = estimate_transform_from_matches(kp1, kp2, good, mode, ransac_thresh)
    res.good_matches = good_n
    res.inliers = inliers
    res.inlier_ratio = inliers / max(good_n, 1)
    res.Matches_debug = {"kp1": int(kp_counts[0]), "kp2": int(kp_counts[1])}
    if M is None:
        res.error = "特征匹配点不足或变换估计失败"
        res.transform = np.eye(3)
        res.aligned = cmp
        return res
    res.transform = M
    invM = invert_transform(M, mode)
    res.aligned = warp_to_reference(cmp, invM, H, W)
    # 正向重投影RMS: 用内点估计的残差
    src = np.float32([kp1[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
    dst = np.float32([kp2[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
    if mode == "homography":
        pred = cv2.perspectiveTransform(src, M)
    else:
        pred = cv2.transform(src, M[:2])
    if len(pred) and len(dst):
        res.rms = float(np.mean(np.linalg.norm(pred - dst, axis=2)))
    return res

# ----------------------------- 差异检测与指标 -----------------------------

def normalize_intensity(ref: np.ndarray, aligned: np.ndarray) -> np.ndarray:
    """goto: 用全局线性亮度校正把配准图对齐到参考图的光照，抑制整体亮度差异.

    变化区域占比小，全局均值/标准差主要由稳定背景决定，因此估计鲁棒.
    """
    a = aligned.reshape(-1, 3).astype(np.float64)
    b = ref.reshape(-1, 3).astype(np.float64)
    sa, sb = a.std(axis=0), b.std(axis=0)
    alpha = np.where(sa > 1e-3, sb / np.maximum(sa, 1e-3), 1.0)
    beta = b.mean(axis=0) - alpha * a.mean(axis=0)
    out = a * alpha + beta
    return np.clip(out.reshape(aligned.shape), 0, 255).astype(np.uint8)

def compute_diff(ref: np.ndarray, aligned: np.ndarray, sigma: float = 1.0, normalize: bool = True) -> np.ndarray:
    """goto: 可选亮度归一化 + 高斯平滑 + RGB绝对差取通道最大值，得到灰度差图."""
    if normalize:
        aligned = normalize_intensity(ref, aligned)
    a = cv2.GaussianBlur(ref, (0, 0), sigma)
    b = cv2.GaussianBlur(aligned, (0, 0), sigma)
    d = np.abs(a.astype(np.int16) - b.astype(np.int16)).astype(np.uint8)
    return d.max(axis=2)

def threshold_diff(diff_gray: np.ndarray, method: str, thr: int, block: int = 31, c: int = 5) -> np.ndarray:
    """goto: 自适应或全局阈值二值化差分图."""
    if method == "adaptive":
        blk = block if block % 2 == 1 else block + 1
        if blk < 3:
            blk = 3
        return cv2.adaptiveThreshold(diff_gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, blk, c)
    _, mask = cv2.threshold(diff_gray, thr, 255, cv2.THRESH_BINARY)
    return mask

def morphology(mask: np.ndarray, ksize: int, iterations: int = 1) -> np.ndarray:
    """goto: 开运算去小噪点后闭运算填补空洞，结构元素为椭圆."""
    if ksize < 1:
        return mask
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ksize, ksize))
    opened = cv2.morphologyEx(mask, cv2.MORPH_OPEN, k, iterations=iterations)
    closed = cv2.morphologyEx(opened, cv2.MORPH_CLOSE, k, iterations=iterations)
    return closed

def connected_regions(mask: np.ndarray, min_area: int = 200, min_fill_ratio: float = 0.35, border_margin: int = 20) -> Tuple[List[Region], np.ndarray, np.ndarray]:
    """goto: 连通域分析，按面积/填充率/贴边过滤伪区域，返回区域列表与标注图(BGR).

    填充率=面积/外接矩形面积：真实变化是实心块，重采样伪影是细长边缘，填充率低.
    贴边区域多为插值边界伪影，用border_margin排除.
    """
    H, W = mask.shape[:2]
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    keep = np.zeros_like(mask)
    regions: List[Region] = []
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        fill = area / max(w * h, 1)
        touches = (x <= border_margin or y <= border_margin or x + w >= W - border_margin or y + h >= H - border_margin)
        if area >= min_area and fill >= min_fill_ratio and not touches:
            keep[labels == i] = 255
            regions.append(Region(int(x), int(y), int(w), int(h), int(area)))
    annotated = cv2.cvtColor(keep, cv2.COLOR_GRAY2BGR)
    for i, r in enumerate(regions, 1):
        cv2.rectangle(annotated, (r.x, r.y), (r.x + r.w, r.y + r.h), (0, 0, 255), 2)
        cv2.putText(annotated, str(i), (r.x, max(r.y - 4, 12)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1, cv2.LINE_AA)
    return regions, annotated, keep

def classify_metrics(gt: np.ndarray, pred: np.ndarray) -> Dict[str, float]:
    """goto: 像素级二分类指标 Precision/Recall/F1/IoU，输入为0/1或0/255掩膜."""
    g = (gt > 0).astype(np.uint8).ravel().astype(bool)
    p = (pred > 0).astype(np.uint8).ravel().astype(bool)
    tp = int(np.sum(g & p)); fp = int(np.sum(~g & p)); fn = int(np.sum(g & ~p)); tn = int(np.sum(~g & ~p))
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    if tp == 0 and fp == 0 and fn == 0:
        prec, rec, f1, iou = 1.0, 1.0, 1.0, 1.0
    else:
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        iou = tp / (tp + fp + fn) if tp + fp + fn else 0.0
    acc = (tp + tn) / g.size if g.size else 0.0
    return {"TP": tp, "FP": fp, "FN": fn, "TN": tn, "Precision": prec, "Recall": rec, "F1": f1, "IoU": iou, "Accuracy": acc}

def region_metrics(gt_regions: List[Region], pred_regions: List[Region], iou_thresh: float = 0.3) -> Dict[str, float]:
    """goto: 区域级匹配指标，用贪心最大IoU配对，输出匹配数/正确数/精确率/召回率/F1."""
    def iou(a: Region, b: Region) -> float:
        ix1, iy1 = max(a.x, b.x), max(a.y, b.y)
        ix2, iy2 = min(a.x + a.w, b.x + b.w), min(a.y + a.h, b.y + b.h)
        if ix2 <= ix1 or iy2 <= iy1:
            return 0.0
        inter = (ix2 - ix1) * (iy2 - iy1)
        return inter / (a.area + b.area - inter)
    pairs = []
    for i, p in enumerate(pred_regions):
        for j, g in enumerate(gt_regions):
            v = iou(p, g)
            if v >= iou_thresh:
                pairs.append((v, i, j))
    pairs.sort(reverse=True)
    matched_p, matched_g = set(), set()
    hits = 0
    for v, i, j in pairs:
        if i not in matched_p and j not in matched_g:
            matched_p.add(i); matched_g.add(j); hits += 1
    tp = hits
    fp = len(pred_regions) - tp
    fn = len(gt_regions) - tp
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"gt_count": len(gt_regions), "pred_count": len(pred_regions), "matched": tp, "region_Precision": prec, "region_Recall": rec, "region_F1": f1}

def detect_changes(
    ref: np.ndarray,
    aligned: np.ndarray,
    method: str = "global",
    thr: int = 45,
    block: int = 31,
    c: int = 5,
    ksize: int = 3,
    morph_iter: int = 1,
    min_area: int = 200,
    sigma: float = 1.5,
    min_fill_ratio: float = 0.35,
    border_margin: int = 20,
) -> DiffResult:
    """goto: B01差异检测主入口，返回DiffResult；默认参数经三组测试数据调优."""
    diff = compute_diff(ref, aligned, sigma)
    raw = threshold_diff(diff, method, thr, block, c)
    cleaned = morphology(raw, ksize, morph_iter)
    regions, annotated, cleaned = connected_regions(cleaned, min_area, min_fill_ratio, border_margin)
    return DiffResult(diff_gray=diff, mask=cleaned, annotated=annotated, regions=regions,
                      metrics={}, components=len(regions), mask_before_morph=raw)

def evaluate_pipeline(
    ref: np.ndarray,
    aligned: np.ndarray,
    gt_mask: np.ndarray,
    gt_regions: List[Region],
    method: str = "global",
    thr: int = 45,
    block: int = 31,
    c: int = 5,
    ksize: int = 3,
    morph_iter: int = 1,
    min_area: int = 200,
    sigma: float = 1.5,
    min_fill_ratio: float = 0.35,
    border_margin: int = 20,
    iou_thresh: float = 0.3,
) -> DiffResult:
    """goto: 运行差异检测并把像素级与区域级指标写入DiffResult.metrics."""
    res = detect_changes(ref, aligned, method, thr, block, c, ksize, morph_iter, min_area, sigma, min_fill_ratio, border_margin)
    res.metrics.update(classify_metrics(gt_mask, res.mask))
    res.metrics.update(region_metrics(gt_regions, res.regions, iou_thresh))
    return res

# ----------------------------- 诊断可视化 -----------------------------

def match_debug_image(ref: np.ndarray, cmp: np.ndarray, kp1: List, kp2: List, good: List, inlier_mask: Optional[np.ndarray] = None, max_draw: int = 60) -> np.ndarray:
    """goto: 绘制前max_draw条匹配线，内点绿色、外点红色，用于界面展示."""
    a = to_bgr(ref); b = to_bgr(cmp)
    h, w = a.shape[:2]
    h2, w2 = b.shape[:2]
    canvas = np.zeros((max(h, h2), w + w2, 3), dtype=np.uint8)
    canvas[:h, :w] = a; canvas[:h2, w:w+w2] = b
    draw = good[:max_draw]
    for idx, m in enumerate(draw):
        p1 = tuple(int(round(x)) for x in kp1[m.queryIdx].pt)
        p2 = tuple(int(round(x + w)) for x in kp2[m.trainIdx].pt)
        color = (0, 255, 0)
        if inlier_mask is not None and idx < len(inlier_mask):
            color = (0, 255, 0) if inlier_mask[idx] else (0, 0, 255)
        cv2.line(canvas, p1, p2, color, 1, cv2.LINE_AA)
    return cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)

def overlay_mask(image: np.ndarray, mask: np.ndarray, alpha: float = 0.45) -> np.ndarray:
    """goto: 将差异掩膜以伪彩色叠加到图像上，便于结果展示."""
    base = to_bgr(image)
    overlay = base.copy()
    overlay[mask > 0] = (0, 0, 255)
    return cv2.cvtColor(cv2.addWeighted(base, 1 - alpha, overlay, alpha, 0), cv2.COLOR_BGR2RGB)
