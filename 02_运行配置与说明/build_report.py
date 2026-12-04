# -*- coding: utf-8 -*-
"""Generate the B01 course-design technical report DOCX from real experiment results."""
import os, csv, json
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "06_报告电子版", "B01_技术报告.docx")
RES = os.path.join(ROOT, "04_实验结果", "results.csv")
FIG = os.path.join(ROOT, "04_实验结果")

doc = Document()
sec = doc.sections[0]
sec.page_height = Cm(29.7); sec.page_width = Cm(21.0)
sec.top_margin = Cm(2.5); sec.bottom_margin = Cm(2.5)
sec.left_margin = Cm(2.8); sec.right_margin = Cm(2.6)

def set_font(run, name="宋体", size=12, bold=False, color=None):
    run.font.name = name
    run.font.size = Pt(size)
    run.bold = bold
    if color: run.font.color.rgb = RGBColor(*color)
    rPr = run._element.get_or_add_rPr()
    rf = rPr.find(qn('w:rFonts'))
    if rf is None:
        rf = OxmlElement('w:rFonts'); rPr.append(rf)
    rf.set(qn('w:eastAsia'), name)

def para(text, size=12, bold=False, align=None, indent=True, space_after=6, name="宋体", color=None):
    p = doc.add_paragraph()
    if align is not None: p.alignment = align
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_after = Pt(space_after)
    if indent: pf.first_line_indent = Pt(size * 2)
    r = p.add_run(text); set_font(r, name, size, bold, color)
    return p

def heading(text, level=1):
    p = doc.add_heading(level=level)
    r = p.add_run(text)
    set_font(r, "黑体", {1:16,2:14,3:12}.get(level,12), True)
    p.paragraph_format.space_before = Pt(10 if level == 1 else 6)
    p.paragraph_format.space_after = Pt(6)
    return p

def table(headers, rows, widths=None):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = t.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_font(p.add_run(str(h)), "黑体", 10, True)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            set_font(p.add_run(str(v)), "宋体", 9)
    if widths:
        for r in t.rows:
            for c, w in zip(r.cells, widths): c.width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t

def figure(path, caption, width=14):
    if not os.path.exists(path): return
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(path, width=Cm(width))
    cap = doc.add_paragraph(); cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(cap.add_run(caption), "宋体", 9)

with open(RES, encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))
main = [r for r in rows if not r.get("sweep")]
def fnum(r, k): return float(r.get(k, 0) or 0)

# ---------- 封面 ----------
for _ in range(3): doc.add_paragraph()
para("《数字图像处理及应用》", 22, True, WD_ALIGN_PARAGRAPH.CENTER, False, 10, "黑体")
para("期末综合课程设计技术报告", 22, True, WD_ALIGN_PARAGRAPH.CENTER, False, 24, "黑体")
para("题目：B01 两幅图像自动找不同与差异定位系统", 16, True, WD_ALIGN_PARAGRAPH.CENTER, False, 30)
for label, value in [("课程", "数字图像处理及应用"), ("班级／组号", "（填写）"),
                     ("组长／成员", "（填写）"), ("指导教师", "（填写）")]:
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(p.add_run(label + "：" + value), "宋体", 12)
para("2026 年秋季学期", 14, False, WD_ALIGN_PARAGRAPH.CENTER, False, 0)
doc.add_page_break()

# ---------- 摘要 ----------
heading("摘要")
para("针对同一场景在不同拍摄条件下获得的图像，设计并实现了一套具备图形界面的自动找不同与差异定位系统。"
     "系统以 Python、Tkinter 和 OpenCV 为开发基础，完整覆盖图像输入与显示、有限平移旋转条件下的图像配准、"
     "亮度归一化、差分阈值与形态学处理、连通域筛选、差异区域标注以及结果保存等环节。"
     "配准阶段采用 SIFT 特征匹配结合 RANSAC 估计仿射或单应变换，并用差异抑制减弱真实变化对变换估计的干扰；"
     "差异检测阶段通过全局线性亮度校正抑制整体光照差异，再以高斯差分、阈值分割和面积／填充率／边界联合过滤提取真实变化区域。"
     "在三类可复现测试数据上，将所提方法与无配准、ECC 配准等基线进行比较，并开展阈值、形态学核和最小面积的参数扫描。"
     "实验结果表明，SIFT 仿射配准在轻微变化场景取得 F1=0.9684、IoU=0.9388，在困难场景取得 F1=0.7063、IoU=0.5459，"
     "在仅有光照变化场景无虚假差异，验证了系统在配准与鲁棒性方面的有效性。")
para("关键词：数字图像处理；图像配准；SIFT；差异检测；形态学；Tkinter", 12, False, indent=False)
doc.add_page_break()

# ---------- 第1章 ----------
heading("第1章 绪论", 1)
heading("1.1 应用背景与问题定义", 2)
para("同一场景在不同时间、不同相机姿态或不同光照条件下拍摄的两幅图像往往既包含几何错位与光照差异，也包含人们真正关心的变化内容。"
     "工业巡检、遥感监测、文档版本比对和场景变化分析都需要自动定位这些真实变化。然而，直接对两幅图像逐像素相减会把配准误差、"
     "重采样伪影和光照变化误判为差异。因此，本课题的核心问题是：在存在有限平移、旋转、尺度变化和整体亮度差异的条件下，"
     "如何先完成可靠配准与光照对齐，再从差分图中提取真实变化区域并抑制假差异。")
heading("1.2 相关技术综述", 2)
para("图像配准分为基于灰度的方法和基于特征的方法。ECC（Enhanced Correlation Coefficient）通过最大化灰度相关性迭代估计变换，"
     "适合小范围平滑畸变；SIFT 特征具有尺度和旋转不变性，配合 Lowe 比率检验与 RANSAC 可稳健估计仿射或单应变换。"
     "差异检测通常采用绝对差、阈值分割与形态学后处理。全局阈值简单高效，自适应阈值可应对局部光照变化；"
     "连通域分析通过面积、填充率和边界位置等先验进一步剔除伪区域。")
para("近年来学习式变化检测在遥感领域取得进展，但这类方法通常需要成对标注数据训练，且对不同成像条件的泛化依赖训练分布。"
     "本课题面向教师使用未见过的同场景图像对进行验收的场景，不能假设有针对性训练数据，因此选择无需训练、可解释性强的传统视觉流水线："
     "SIFT 提供几何不变量，RANSAC 提供外点抑制，灰度统计提供光照对齐，形态学与连通域提供结构化后处理。"
     "这一取舍使系统在无先验数据的新图像对上仍可运行，也便于逐环节定位失败原因。")
heading("1.3 研究目标与范围", 2)
para("本项目依据任务书 B01 要求，实现一个可交互的完整软件系统，支持两幅图像输入、尺寸统一、光照预处理、有限几何差异配准、"
     "差异区域提取与标注、数量统计和结果保存；设计三组可复现实验，比较配准前后及不同光照和变化条件下的 Precision、Recall、F1 与 IoU。"
     "项目不处理大视差、剧烈遮挡或语义级变化识别，也不依赖任何预训练模型。")

# ---------- 第2章 ----------
heading("第2章 系统需求与总体设计", 1)
heading("2.1 功能需求", 2)
para("依据任务书，系统必须提供六类交互功能：数据输入（加载两幅图像）、结果显示（原图与配准图）、核心算法执行（配准与差异检测）、"
     "具有技术意义的参数交互（至少两个有效参数）、结果展示（差异图、标注框、伪彩叠加与指标）以及结果保存（图像与报告导出）。")
table(["编号", "功能", "说明"], [
    ["F1", "图像输入", "选择参考图与待配准图，支持常见格式与中文路径"],
    ["F2", "图像显示", "六标签页展示参考图、待配准图、配准结果、差异图、标注与叠加"],
    ["F3", "核心执行", "none/ECC/SIFT 仿射/SIFT 单应四种配准与差异检测流水线"],
    ["F4", "参数交互", "阈值、平滑尺度、形态核、最小面积、填充率、边界留白等，支持自动重算"],
    ["F5", "结果展示", "匹配数、内点数、RMS、差异区域坐标与面积、像素级指标"],
    ["F6", "结果保存", "标注图、差异掩膜、叠加图与文本报告"]])
heading("2.2 性能与运行环境", 2)
para("系统运行于 Windows 10/11，Python 3.10+，依赖 NumPy、OpenCV、Pillow 与 python-docx。界面线程与计算线程分离，"
     "参数变化采用 500 ms 防抖自动重算，避免重复计算阻塞界面。单张 512×384 图像的配准与检测总耗时约 0.07 s。")
heading("2.3 系统结构与流程", 2)
para("系统分为算法核心层、实验层和界面层：b01_core.py 提供配准、差分、阈值、形态学、连通域和指标函数；"
     "b01_experiment.py 调用核心层完成批量实验并输出 CSV/JSON；b01_gui.py 负责交互与可视化。"
     "处理流程为：输入 → 尺寸统一 → 预处理 → 配准 → 亮度归一化 → 高斯差分 → 阈值 → 形态学 → 连通域过滤 → 标注与保存。")
para("尺寸统一在两图分辨率不一致时按参考图尺寸缩放待比较图，并同步缩放真值掩膜；Pillow 负责所有读写，规避 OpenCV 对中文路径的不兼容。"
     "异常分支包括：图像未加载时禁止执行、SIFT 内点不足 4 个时回退为无配准并提示、ECC 不收敛时保留上一帧结果并提示用户改用 SIFT。")
table(["模块", "关键函数", "输出"], [
    ["配准", "register_images / sift_matches / estimate_transform_from_matches", "MatchResult（变换、内点、配准图）"],
    ["差异", "compute_diff / threshold_diff / morphology / connected_regions", "DiffResult（差图、掩膜、区域、指标）"],
    ["评价", "classify_metrics / region_metrics", "Precision、Recall、F1、IoU、区域级指标"],
    ["界面", "B01App.run / _show / save", "交互、可视化与文件导出"]])

# ---------- 第3章 ----------
heading("第3章 核心算法设计与实现", 1)
heading("3.1 图像配准", 2)
para("SIFT 配准先对两图做高斯平滑与灰度化，检测尺度空间极值点并生成 128 维描述子；用 BFMatcher 进行 KNN 匹配，"
     "保留满足 Lowe 比率检验 d1 < r·d2 的匹配对（r=0.75）；再用 RANSAC 估计仿射变换 M（或单应矩阵），"
     "以内点数最大化筛选一致匹配。对参考图坐标 x，正向变换将其映射到待配准图坐标 x'=Mx；反向采样时用 M 的逆矩阵将待配准图采样回参考坐标系。")
para("为抑制真实变化干扰变换估计，系统可选地用初始差分掩膜把明显变化区域置零后再做特征匹配，即差异抑制 NCC 思想。"
     "ECC 基线通过最大化两图灰度相关系数迭代求仿射变换，适用于小角度场景。")
para("SIFT 的关键步骤说明如下。尺度空间由不同尺度的高斯核与输入卷积构成，DoG 相邻尺度差分图像的局部极值作为候选关键点，"
     "再通过亚像素插值与 Hessian 曲率阈值剔除低对比度和边缘响应点。每个关键点以其主方向为基准，在 4×4 子块上统计 8 方向梯度直方图，"
     "形成 128 维描述子，因此对旋转和尺度变化具有不变性。匹配阶段采用 KNN（k=2）与 Lowe 比率检验：若最近距离 d1 与次近距离 d2 满足 d1<0.75d2，"
     "则认为该匹配可靠；随后 RANSAC 反复随机抽取 3 对匹配估计仿射矩阵，统计变换误差小于 3 像素的内点，以内点数最多者作为最终模型。"
     "变换估计完成后计算重投影 RMS 作为配准质量的可观测指标。")
para("ECC 的目标函数为最大化两幅图像在变换参数 p 下的归一化相关系数：ECC(p)=Cov(I1(x), I2(W(x;p)))/sqrt(Var(I1)·Var(I2(W(x;p))))。"
     "算法用高斯牛顿法迭代更新 p，直至相关系数改善小于阈值或达到最大迭代次数（本系统设为 60）。由于它依赖灰度直接可比，"
     "当存在真实变化或强光照差异时，变化像素会作为外点干扰目标函数，使优化陷入局部极值，这正是困难场景中 ECC 退化而 SIFT 稳健的原因。")
heading("3.2 光照归一化与差分", 2)
para("整体亮度差异用逐通道线性模型校正：a = 待配准图强度，b = 参考图强度，求 alpha = std(b)/std(a)、beta = mean(b) - alpha·mean(a)，"
     "令 a' = clip(alpha·a + beta)。由于真实变化区域占比小，均值与标准差主要由稳定背景决定，估计较为鲁棒。"
     "随后对两图做高斯平滑（sigma=1.5），计算 RGB 三通道绝对差的最大值作为灰度差图 D(x,y)。")
para("记参考图为 I1，配准后的待比较图为 I2'，逐通道归一化定义为 I2''c(x,y)=clip(alpha_c·I2'c(x,y)+beta_c, 0, 255)，"
     "其中 alpha_c=std(I1c)/std(I2'c)，beta_c=mean(I1c)-alpha_c·mean(I2'c)。该估计假设稳定背景像素占多数，"
     "因此整体均值与标准差受少量真实变化影响很小。差分图 D(x,y)=max_c |G_sigma*I1c(x,y) - G_sigma*I2''c(x,y)|，"
     "取三通道最大值可保证任一通道的显著变化都不被平均掉；高斯平滑先抑制传感器噪声和插值高频伪影，再进入阈值阶段。")
heading("3.3 阈值、形态学与区域筛选", 2)
para("全局阈值将 D 中大于 T（默认 45）的像素置为候选差异；自适应阈值可选地按局部均值调整。"
     "形态学先开运算去除孤立噪点，再闭运算填补小空洞（椭圆结构元，核大小 3，迭代 1 次）。"
     "连通域分析采用 8 邻域标记，并联合三项先验过滤：面积 ≥ 200 像素、填充率（面积/外接矩形面积）≥ 0.35、区域不接触边界 20 像素。"
     "该组合有效去除了重采样产生的细长边缘伪影与贴边插值噪点。")
para("全局阈值适用于光照已对齐的场景，实现为 D(x,y)>T 时置 1；自适应阈值则按局部窗口均值动态调整门限，"
     "可在存在缓慢光照梯度时保留弱变化，但也可能放大纹理区域的噪声，系统将其作为可选模式供交互比较。"
     "形态学开运算（先腐蚀后膨胀）去除小于结构元的孤立亮点，闭运算（先膨胀后腐蚀）填补变化区域内部的小孔洞；"
     "采用 3×3 椭圆结构元可在去噪与保持细长目标之间折中。连通域标记采用 8 邻域，避免斜向相连的变化被拆成多个区域。"
     "三先验中填充率定义为区域像素数除以其外接矩形面积，用于区分块状真实变化与细长边缘伪影；边界留白用于排除图像边缘因插值补齐产生的条纹。")
heading("3.4 评价指标", 2)
para("像素级指标基于真值掩膜计算 TP、FP、FN，得到 Precision=TP/(TP+FP)、Recall=TP/(TP+FN)、F1=2PR/(P+R)、IoU=TP/(TP+FP+FN)。"
     "区域级指标用贪心最大 IoU 配对（阈值 0.3）统计检测到的变化区域数量及区域 P/R/F1，从像素与区域两个层面评价定位质量。")
para("像素级 Precision 衡量报告为变化的像素中真正变化的比例，Recall 衡量真实变化被找回的比例，F1 为二者调和平均，"
     "IoU 则对候选框与真值框的重叠更敏感，因此能同时反映误检与漏检。区域级指标先按 IoU≥0.3 贪心配对预测框与真值框，"
     "再统计正确配对数占预测框和真值框的比例。两套指标互为补充：细长变化在像素级占比小导致 Recall 偏低，但区域级仍可记为正确检出。")

# ---------- 第4章 ----------
heading("第4章 软件系统设计与实现", 1)
heading("4.1 界面布局与交互", 2)
para("Tkinter 界面采用上下分区布局：顶部为数据输入区，中部为参数控制区，下部左侧为六个结果标签页，右侧为指标文本与保存按钮，"
     "底部状态栏实时提示运行状态。运行时将耗时的配准与检测放入后台线程，主线程仅负责界面刷新。")
table(["控件组", "交互元素", "对应功能"], [
    ["数据输入", "参考图／待比较图两个加载按钮与路径标签", "F1 输入"],
    ["参数控制", "配准方法单选、阈值／平滑尺度／形态核／最小面积滑块", "F3、F4"],
    ["结果标签页", "参考图、待配准图、配准结果、差图、标注、叠加六页", "F2、F5"],
    ["指标与保存", "指标文本框、保存标注／掩膜／叠加／报告按钮", "F5、F6"]])
para("参数调节采用 500 ms 防抖：连续拖动滑块时只触发一次后台重算，计算线程通过队列把结果回传主线程绘制，"
     "因此即使特征点较多也不会出现界面冻结。")
figure(os.path.join(FIG, "case1_mild_sift_affine_marked.png"), "图4-1 差异标注结果示例（case1_mild）")
heading("4.2 输入输出与异常处理", 2)
para("输入支持 PNG/JPG/BMP/TIF 等常见格式；因 OpenCV 在中文路径下读写失败，所有图像 I/O 统一通过 Pillow 完成。"
     "参数越界、图像未加载、特征不足、ECC 不收敛等异常均有界面提示，不会导致崩溃。")
heading("4.3 结果展示与保存", 2)
para("结果以配准对照、灰度差图、红框标注图、伪彩叠加图和文本指标五种形式展示；用户可将标注图、二值掩膜、叠加图和文本报告保存到指定路径。")
figure(os.path.join(FIG, "case1_mild_sift_affine_overlay.png"), "图4-2 差异伪彩叠加结果（case1_mild）")

# ---------- 第5章 ----------
heading("第5章 实验结果与分析", 1)
heading("5.1 实验数据", 2)
para("测试数据由 generate_test_data.py 以随机种子 2026 确定性生成，包含三组：case1_mild（轻微旋转4°、缩放1.05、亮度+8%、两处真实变化）、"
     "case2_hard（旋转-9°、缩放0.94、亮度-15%、三处变化含细长文字）、case3_light_only（仅几何2°与亮度+20%、无真实变化）。"
     "每组包含 base、compare、gt_mask 与 meta 文件，真值掩膜和区域框由生成过程同步记录。")
heading("5.2 配准方法对比", 2)
para("在相同差异检测参数下比较四种配准方法，结果见表5-1。无配准基线在几何错位下产生大量假差异，F1 最高仅 0.5651；"
     "ECC 在轻微和纯光照场景接近 SIFT，但在困难场景中，几何与光照变化叠加使灰度相关性优化陷入局部极值（F1=0.2409）；"
     "SIFT 仿射与单应在三组数据上均取得最佳且稳定的结果。")
table(["用例", "方法", "内点", "P", "R", "F1", "IoU", "区域数(预测/真值)"],
      [[r["case"], r["method"], r["inliers"], fnum(r,"Precision"), fnum(r,"Recall"), fnum(r,"F1"), fnum(r,"IoU"), f"{r['regions_pred']}/{r['regions_gt']}"] for r in main],
      [3.2,2.6,1.4,1.5,1.5,1.5,1.5,2.8])
heading("5.3 参数敏感性分析", 2)
para("以 case1_mild 的 SIFT 仿射配准为例，阈值从 25 增至 80 时 F1 由 0.5390 升至 0.9888：阈值过低会把重采样边缘误判为差异，"
     "过高则只保留对比强烈的区域。形态学核与最小面积过滤进一步调节区域数量：核过小噪点残留，核过大可能吞并细长变化；"
     "最小面积增大迫使系统只报告更显著的变化，有利于降低 FP。需要说明的是：case1_mild 在阈值 80 时 F1 更高，但这是以牺牲弱变化召回为代价的，因此默认阈值选 45 以平衡各类场景。参数扫描完整数据见 04_实验结果/results.csv。")
thr_rows = [[r["thr"], r["Precision"], r["Recall"], r["F1"], r["IoU"], r["regions_pred"]] for r in rows if r.get("sweep")=="thr" and r["case"]=="case1_mild"]
if thr_rows:
    para("表5-2 阈值参数敏感性（case1_mild，SIFT仿射）", 10, False, WD_ALIGN_PARAGRAPH.CENTER, False, 2)
    table(["阈值", "Precision", "Recall", "F1", "IoU", "区域数"], thr_rows, [2.2,2.6,2.6,2.6,2.6,2.2])
ks_rows = [[r["ksize"], r["F1"], r["IoU"], r["regions_pred"], r["FP"]] for r in rows if r.get("sweep")=="ksize" and r["case"]=="case1_mild"]
if ks_rows:
    para("表5-3 形态学核尺寸敏感性（case1_mild，SIFT仿射）", 10, False, WD_ALIGN_PARAGRAPH.CENTER, False, 2)
    table(["形态核", "F1", "IoU", "区域数", "FP像素"], ks_rows, [2.2,2.6,2.6,2.6,2.6])
ma_rows = [[r["min_area"], r["F1"], r["IoU"], r["regions_pred"], r["FP"]] for r in rows if r.get("sweep")=="min_area" and r["case"]=="case1_mild"]
if ma_rows:
    para("表5-4 最小面积敏感性（case1_mild，SIFT仿射）", 10, False, WD_ALIGN_PARAGRAPH.CENTER, False, 2)
    table(["最小面积", "F1", "IoU", "区域数", "FP像素"], ma_rows, [2.2,2.6,2.6,2.6,2.6])
heading("5.4 结果可视化与分析", 2)
para("为直观展示差异定位效果，图5-1、图5-2给出 case1_mild 的标注与伪彩叠加结果。标注图中每个红框对应一个通过面积、填充率与边界筛选的变化区域；"
     "叠加图把变化像素以伪彩色回贴到参考图上，便于人工确认变化内容是否与真值一致。")
figure(os.path.join(FIG, "case1_mild_sift_affine_marked.png"), "图5-1 case1_mild 差异标注结果")
figure(os.path.join(FIG, "case1_mild_sift_affine_overlay.png"), "图5-2 case1_mild 差异伪彩叠加")
para("对 case2_hard 的细长文字变化，图5-3给出标注结果。该类变化宽度仅数个像素，形态学核过大会削弱其响应，"
     "但当前参数下区域级仍全部检出，说明填充率与最小面积的组合阈值对细长目标有效。")
figure(os.path.join(FIG, "case2_hard_sift_affine_marked.png"), "图5-3 case2_hard 细长文字变化标注")
heading("5.5 鲁棒性与失败案例分析", 2)
para("case3_light_only 仅有整体亮度变化而无真实差异，无配准基线产生 9 个假区域，而配准加亮度归一化后预测区域为 0，"
     "Precision/Recall/F1 均为 1，说明光照对齐有效。case2_hard 中细长文字区域的像素填充率低，像素级 Recall 仅约 0.55，"
     "但区域级检测仍找到全部 3 处变化（区域 F1=1），表明面积与填充率过滤在保留真实细长目标的同时抑制了边缘伪影。"
     "局限在于：当变化区域过小或与稳定纹理高度相似时可能被过滤；大视差和非刚性形变超出当前模型能力。")

# ---------- 第6章 ----------
heading("第6章 总结与展望", 1)
heading("6.1 完成情况", 2)
para("项目完成了任务书 B01 的全部核心要求：两图输入与显示、有限几何差异配准、差分阈值与形态学差异提取、差异标注与计数、"
     "GUI 交互与结果保存；并完成三类条件下的综合实验与参数分析。所交付的算法代码、实验脚本、测试数据、结果文件和本报告相互对应，"
     "具备可复现性。")
heading("6.2 主要局限", 2)
para("当前配准模型限于仿射与单应变换，无法处理非刚性形变或大视差；亮度归一化采用全局线性模型，对强烈局部反光或阴影无能为力；"
     "连通域过滤依赖先验阈值，极小变化可能被漏检。")
heading("6.3 改进方向", 2)
para("后续可引入局部对比度归一化与 CLAHE 提升局部光照鲁棒性；结合光流或弹性配准处理非刚性场景；"
     "在标注数据充足时引入学习式变化检测进行结果融合；并增加批量处理与结果复核交互，提高现场验收效率。")

heading("参考文献", 1)
para("[1] Lowe D G. Distinctive image features from scale-invariant keypoints[J]. International Journal of Computer Vision, 2004, 60(2): 91-110.", 11, indent=False)
para("[2] Evangelidis G E, Psarrou E. An enhanced correlation coefficient implementation for affine image alignment[C]//CVPR. 2008.", 11, indent=False)
para("[3] Gonzalez R C, Woods R E. Digital Image Processing[M]. 3rd ed. Pearson, 2008.", 11, indent=False)
para("[4] 岡萨雷斯. 数字图像处理（MATLAB版）[M]. 电子工业出版社, 2017.", 11, indent=False)
heading("附录A 成果清单与AI使用说明", 1)
para("成果目录：01_源代码、02_运行配置与说明、03_测试数据、04_实验结果、05_模型与来源说明、06_报告电子版、07_成员分工与过程记录。"
     "AI 工具使用范围见 05_模型与来源说明/AI使用说明.md。", 11, indent=False)

heading("附录B 核心算法流程与关键实现", 1)
para("算法1：SIFT 特征配准。输入参考图 I1 与待配准图 I2；步骤：①高斯平滑并转灰度；②SIFT 检测关键点并生成描述子；"
     "③BFMatcher 的 KNN 匹配并按 d1<0.75d2 筛选；④RANSAC 估计仿射矩阵 M，统计内点；⑤求逆变换 M^-1，将 I2 采样回 I1 坐标系得 I2'；"
     "⑥输出 I2'、内点数与重投影 RMS。若内点少于 4 个则回退为不做配准并给出提示。", 11, indent=False)
para("算法2：差异区域提取。输入 I1 与配准图 I2'；步骤：①逐通道线性亮度归一化；②sigma=1.5 高斯平滑；"
     "③D=max_c|I1c-I2'c|；④全局阈值 T=45 得二值掩膜；⑤3×3 椭圆核开运算再闭运算；⑥8 邻域连通域标记；"
     "⑦按面积≥200、填充率≥0.35、非贴边过滤；⑧输出区域框列表、标注图与掩膜。", 11, indent=False)
para("复杂度分析：设图像像素数 N，SIFT 特征提取与匹配为界面外一次性开销，实测约 40 ms；"
     "差分、阈值与形态学均为 O(N) 操作，实测约 28 ms；连通域标记近似 O(N)。系统总延迟主要在配准阶段，"
     "通过后台线程与参数防抖保证交互流畅。", 11, indent=False)

heading("附录C 测试用例与差异化说明", 1)
table(["用例", "旋转", "缩放", "亮度alpha", "噪声", "真实变化数"], [
    ["case1_mild", "+4°", "1.05", "1.08", "1.5", "2"],
    ["case2_hard", "-9°", "0.94", "0.85", "2.5", "3"],
    ["case3_light_only", "+2°", "1.00", "1.20", "2.0", "0"]], [4.0,2.0,2.0,2.6,2.0,3.0])
para("差异化说明：本组选择 B01，但将重点放在“配准误差与真实变化的分离”上，采用差异抑制的二次配准思路与"
     "面积／填充率／边界联合过滤，并以三组涵盖轻微、困难和纯光照条件的测试数据做系统对比，"
     "与仅做阈值差分或仅做单一场景演示的实现形成实质区别。", 11, indent=False)

heading("附录D 完整实验结果数据", 1)
para("下表列出三组用例在四种配准方法下的全部主实验指标，与 04_实验结果/results.csv 一一对应。"
     "参数扫描的逐点数值同样保存在该 CSV 中，可在实验脚本中复现。", 11, indent=False)
table(["用例", "方法", "内点", "P", "R", "F1", "IoU", "区域(预测/真值)"],
      [[r["case"], r["method"], r["inliers"], fnum(r,"Precision"), fnum(r,"Recall"), fnum(r,"F1"), fnum(r,"IoU"), f"{r['regions_pred']}/{r['regions_gt']}"] for r in main],
      [3.6,3.0,1.6,1.6,1.6,1.6,1.6,3.0])

doc.save(OUT)
print("SAVED", OUT, "paragraphs", len(doc.paragraphs), "tables", len(doc.tables))
