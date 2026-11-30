#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
多目录图片对比工具 (Multi-folder Image Compare)
------------------------------------------------
- 选择 N 个文件夹(或自动发现)，左侧列出所有文件夹共有的图片
- 点击图片后主区 N 分屏，每屏显示一个文件夹里的同名图片
- 滚轮缩放(以鼠标为中心)、拖动平移，所有分屏同步显示同一图像区域
- 每屏显示文件夹名、图片尺寸、缩放比例
快捷键: ←/→ 切换图片, F 适配窗口, 1 = 100% 缩放, 空格 下一张
双击图片: 适配窗口 / 100% 显示切换 (100% 时以双击位置为中心, 全部分屏同步)
依赖: pip install PySide6
"""
import csv
import math
import re
import sys
import time
from pathlib import Path

from PySide6.QtCore import (Qt, QPointF, QRectF, Signal, QSettings, QTimer,
                            QObject, QRunnable, QThreadPool, QEvent, QSize)
from PySide6.QtGui import (QAction, QBrush, QColor, QPainter, QPixmap, QPen,
                           QKeySequence, QShortcut, QIcon, QImage, QImageReader,
                           QPalette, QFontMetrics)
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog,
                               QFrame, QGridLayout, QHBoxLayout, QInputDialog,
                               QListWidget, QListWidgetItem, QMainWindow, QMenu,
                               QMessageBox, QPushButton, QSplitter, QStyle,
                               QAbstractItemView, QVBoxLayout, QWidget,
                               QListView, QTreeView, QDialog, QTextBrowser,
                               QToolTip, QLabel)

IMAGE_EXTS = {'.png', '.jpg', '.jpeg', '.bmp', '.webp', '.tif', '.tiff'}
DEFAULT_BASE = r'\\172.17.35.42\local-disk3\lr\datasets'
ZOOM_MIN, ZOOM_MAX = 0.01, 32.0
MAX_PANES = 9          # 最多同时显示的分屏数 (3x3 网格)
STARTUP_MAX_CHECKED = 4   # 启动恢复/新添加文件夹时自动勾选的上限, 防止一开就铺满 9 分屏
LEFT_LIST_SHORTCUT = 'Ctrl+B'
APP_VERSION = '1.0.0.1'   # 重大更新后由用户指定升级


# ------------------------------------------------------------ 帮助窗口
_HELP_STYLE = (
    '<style>'
    'body { font-family: "Microsoft YaHei", sans-serif; font-size: 13px; color: #2b3440; }'
    'h1 { font-size: 17px; color: #16324f; margin: 2px 0 10px 0; }'
    'h2 { font-size: 14px; color: #24527d; margin: 16px 0 6px 0; }'
    'li { margin: 3px 0; }'
    'table { border-collapse: collapse; width: 100%; }'
    'td { padding: 4px 8px; border-bottom: 1px solid #e4e8ee; vertical-align: top; }'
    'td.k { color: #1b4b7a; font-weight: 600; white-space: nowrap; width: 130px; }'
    '</style>'
)

_HELP_HTML = _HELP_STYLE + '''
<h1>图片对比工具 - 使用帮助 <span style="color:#8a94a2;font-size:12px;">v{APP_VERSION}</span></h1>

<h2>功能说明</h2>
<ul>
<li><b>添加文件夹</b>：点「添加文件夹」按钮（支持一次多选），或直接把文件夹拖进窗口；按<b>文件名主干</b>匹配（不区分扩展名），各文件夹取共有图片的交集。</li>
<li><b>切换分屏</b>：勾选左侧列表实时切换分屏，最多 9 路（3×3 网格，4 屏自动铺满窗口）。</li>
<li><b>同步缩放平移</b>：滚轮以鼠标为中心缩放、拖拽平移，所有分屏显示同一区域；跨屏橙色准星指示鼠标对应位置。</li>
<li><b>LR 自动对齐</b>：低分辨率图按参考尺寸自动放大对齐（默认 4 倍），高倍率下逐屏对位。</li>
<li><b>左右单屏对比</b>：⇔ 按钮（恰好勾选 2 个文件夹时可用），拖中间分割线比较不同区域。</li>
<li><b>大图后台解码</b>：16K 级大图线程解码不卡界面，分屏右上角显示「加载中 X.Xs」。</li>
<li><b>路径粘贴</b>：添加文件夹对话框的输入框可直接粘贴 UNC 长路径回车跳转。</li>
<li><b>文件夹拖动重排序</b>：左侧列表拖动调整顺序；勾选状态与上次目录自动记住。</li>
<li><b>频域视图</b>：W 键在原图与频域视图间切换（用于观察压缩/超分块效应）。</li>
<li><b>沉浸全屏</b>：F11 零边距全屏，进出保留缩放与观察位置。</li>
</ul>

<h2>快捷键</h2>
<table>
<tr><td class="k">← / → 或 空格</td><td>上一张 / 下一张（所有分屏同步切换）</td></tr>
<tr><td class="k">滚轮</td><td>以鼠标为中心缩放</td></tr>
<tr><td class="k">拖拽</td><td>平移画面</td></tr>
<tr><td class="k">双击图片</td><td>适配窗口 ↔ 100% 切换（以双击位置为中心）</td></tr>
<tr><td class="k">F</td><td>适配窗口</td></tr>
<tr><td class="k">1</td><td>100% 像素显示</td></tr>
<tr><td class="k">S</td><td>切换左右单屏对比模式（仅 2 个文件夹时）</td></tr>
<tr><td class="k">W</td><td>原图 ↔ 频域视图切换</td></tr>
<tr><td class="k">Ctrl+B</td><td>隐藏 / 显示左侧文件列表</td></tr>
<tr><td class="k">F5</td><td>重新扫描文件夹</td></tr>
<tr><td class="k">F11</td><td>进入 / 退出全屏对比模式</td></tr>
<tr><td class="k">Esc</td><td>退出全屏</td></tr>
<tr><td class="k">F1</td><td>打开本帮助</td></tr>
</table>
'''.replace('{APP_VERSION}', APP_VERSION)


def show_help_dialog(parent=None):
    """模态帮助窗口: 功能项 + 快捷键。"""
    dlg = QDialog(parent)
    dlg.setWindowTitle('使用帮助 - 图片对比工具')
    if parent is not None:
        dlg.setWindowIcon(parent.windowIcon())
    dlg.resize(640, 660)
    lay = QVBoxLayout(dlg)
    lay.setContentsMargins(14, 14, 14, 12)
    tb = QTextBrowser()
    tb.setFrameShape(QFrame.NoFrame)
    tb.setHtml(_HELP_HTML)
    lay.addWidget(tb, 1)
    row = QHBoxLayout()
    row.addStretch(1)
    b_close = QPushButton('关闭')
    b_close.setFixedWidth(88)
    b_close.clicked.connect(dlg.accept)
    row.addWidget(b_close)
    lay.addLayout(row)
    dlg.exec()

# ------------------------------------------------- 现代浅色主题 (QSS)
MODERN_QSS = '''
* { font-size: 13px; }
QMainWindow { background: #f5f6f8; }

/* ---------- 按钮 ---------- */
QPushButton {
    background: #ffffff; color: #2b3440;
    border: 1px solid #d4dae2; border-radius: 6px;
    padding: 6px 14px;
}
QPushButton:hover  { border-color: #2d6ca3; color: #1b4b7a; background: #f4f8fc; }
QPushButton:pressed { background: #e4eef8; }
QPushButton:disabled { color: #a5aeb9; border-color: #e2e6ec; background: #f5f6f8; }
QPushButton:focus { outline: none; }

/* 强调按钮: 左右对比 / 全屏 */
QPushButton#btnSplit, QPushButton#btnFs {
    background: #eef4fb; color: #1b4b7a; border-color: #bcd0e4;
}
QPushButton#btnSplit:hover, QPushButton#btnFs:hover { background: #e0edf9; }
QPushButton#btnSplit:checked {
    background: #2563eb; color: #ffffff; border-color: #2563eb; font-weight: 600;
}

/* ---------- 列表 (卡片式) ---------- */
QListWidget {
    background: #ffffff; border: 1px solid #e2e6ec; border-radius: 8px;
    padding: 4px; outline: 0;
}
QListWidget::item { padding: 5px 8px; border-radius: 5px; margin: 1px 2px; color: #2b3440; }
QListWidget::item:hover { background: #f0f4f9; }
QListWidget::item:selected { background: #e1eefc; color: #1b4b7a; }

/* 文件夹列表放的是整行控件(setItemWidget), 不能再挤内边距, 否则文字被裁半截 */
QListWidget#folderList::item { padding: 0px 2px; margin: 0px; }

/* ---------- 复选框 (完全使用原生勾选框, 只调文字可读性) ---------- */
QCheckBox { color: #1f2733; spacing: 6px; background: transparent; }

/* ---------- 左栏 / 工具栏 ---------- */
QFrame#leftPanel { background: #f5f6f8; border: none; border-right: 1px solid #e4e8ee; }
QFrame#toolBar { background: #ffffff; border: none; border-bottom: 1px solid #e4e8ee; }
QLabel#sectionLabel { color: #8a94a2; font-size: 12px; font-weight: 600; padding: 2px; }

/* ---------- 分隔手柄 / 状态栏 ---------- */
QSplitter::handle { background: #f5f6f8; }
QSplitter::handle:hover { background: #cfe0f2; }
QStatusBar { background: #f5f6f8; color: #6b7684; border-top: 1px solid #e4e8ee; }
QStatusBar::item { border: none; }

/* ---------- 细滚动条 ---------- */
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: #c9d2dd; border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: #a8b6c6; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: #c9d2dd; border-radius: 4px; min-width: 30px; }
QScrollBar::handle:horizontal:hover { background: #a8b6c6; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

/* ---------- 提示气泡 ---------- */
QToolTip {
    background: #2b3440; color: #ffffff; border: none;
    padding: 6px 9px; border-radius: 4px; font-size: 12px;
}
'''


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def natural_key(s):
    return [int(t) if t.isdigit() else t.lower()
            for t in re.split(r'(\d+)', s)]


def list_image_files(folder: Path):
    try:
        return [f.name for f in folder.iterdir()
                if f.is_file() and f.suffix.lower() in IMAGE_EXTS]
    except OSError:
        return []


def stem_map(folder: Path):
    """{文件名主干(不含扩展名): 实际文件名}，用于跨 png/jpg 匹配同名图。"""
    return {Path(f).stem: f for f in list_image_files(folder)}


def folder_has_images(folder: Path):
    return len(list_image_files(folder)) > 0


def _mem_available():
    """系统当前可用物理内存 (字节); 查询失败返回 None。"""
    try:
        import ctypes

        class _MEMSTATUSEX(ctypes.Structure):
            _fields_ = [
                ('dwLength', ctypes.c_ulong),
                ('dwMemoryLoad', ctypes.c_ulong),
                ('ullTotalPhys', ctypes.c_ulonglong),
                ('ullAvailPhys', ctypes.c_ulonglong),
                ('ullTotalPageFile', ctypes.c_ulonglong),
                ('ullAvailPageFile', ctypes.c_ulonglong),
                ('ullTotalVirtual', ctypes.c_ulonglong),
                ('ullAvailVirtual', ctypes.c_ulonglong),
                ('ullAvailExtendedVirtual', ctypes.c_ulonglong),
            ]

        m = _MEMSTATUSEX()
        m.dwLength = ctypes.sizeof(_MEMSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            return int(m.ullAvailPhys)
    except Exception:
        pass
    try:
        import psutil
        return int(psutil.virtual_memory().available)
    except Exception:
        return None


def _estimate_image_bytes(path):
    """只读文件头估算解码后内存占用 (宽×高×4 字节); 读不到返回 None。"""
    try:
        r = QImageReader(str(path))
        r.setAllocationLimit(0)
        s = r.size()
        if s.isValid() and s.width() > 0 and s.height() > 0:
            return s.width() * s.height() * 4
    except Exception:
        pass
    return None


def load_pixmap(path):
    """加载图片为 QPixmap。

    Qt 6 的 QImageReader 默认有 256MB 解码内存上限, 16K 图(约 512MB+)会
    静默加载失败返回空图, 这里显式关闭上限以支持 16K/32K 超大图。
    """
    reader = QImageReader(str(path))
    reader.setAllocationLimit(0)
    img = reader.read()
    if img.isNull():
        return None
    return QPixmap.fromImage(img)


# ------------------------------------------------- 频域分析 (小波/DCT)
DWT_MAX_SIDE = 4096        # 小波计算输入降采样上限
DCT_MAX_SIDE = 1024        # DCT 计算输入降采样上限 (FFT 变换快但内存大)


def gray_from_qimage(img, max_side=DWT_MAX_SIDE):
    """QImage -> 灰度 numpy 数组 (H×W uint8), 最长边超过 max_side 时降采样。"""
    if img is None or img.isNull():
        return None
    try:
        import numpy as np
    except ImportError:
        return None
    img = img.convertToFormat(QImage.Format_Grayscale8)
    m = max(img.width(), img.height())
    if m > max_side:
        s = max_side / m
        img = img.scaled(max(1, round(img.width() * s)),
                         max(1, round(img.height() * s)),
                         Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    w, h = img.width(), img.height()
    arr = np.frombuffer(img.constBits(), dtype=np.uint8)
    arr = arr[:img.bytesPerLine() * h].reshape(h, img.bytesPerLine())
    return arr[:, :w].copy()


def gray_from_pixmap(pixmap):
    """QPixmap -> 灰度 numpy 数组 (H×W uint8), 最长边超过 DWT_MAX_SIDE 时降采样。"""
    if pixmap is None:
        return None
    return gray_from_qimage(pixmap.toImage())


def _dwt1(x):
    """单级 2D Haar 小波: 返回 LL, LH, HL, HH (各为输入半尺寸)。"""
    import numpy as np
    h2 = x.shape[0] // 2 * 2
    w2 = x.shape[1] // 2 * 2
    x = x[:h2, :w2]
    a1, b1 = x[0::2, 0::2], x[0::2, 1::2]
    c1, d1 = x[1::2, 0::2], x[1::2, 1::2]
    ll = (a1 + b1 + c1 + d1) * 0.5
    lh = (a1 + b1 - c1 - d1) * 0.5
    hl = (a1 - b1 + c1 - d1) * 0.5
    hh = (a1 - b1 - c1 + d1) * 0.5
    return ll, lh, hl, hh


def _norm_u8(x):
    """子带系数逐子带 abs 归一化到 0-255 (高频看得清)。"""
    import numpy as np
    m = float(np.max(np.abs(x))) if x.size else 0.0
    if m < 1e-6:
        return np.zeros(x.shape, np.uint8)
    return (np.abs(x) / m * 255).astype(np.uint8)


def dwt2_pixmap(gray, levels=2):
    """灰度数组 -> N 级 (默认 2) Haar 小波分解显示 QPixmap。

    标准金字塔布局: 左上 LL (逐级细分), 右上 HL, 左下 LH, 右下 HH;
    LL 保持原图亮度, 高频子带逐子带增强显示。
    """
    import numpy as np
    H2 = gray.shape[0] // 2 * 2
    W2 = gray.shape[1] // 2 * 2
    a = gray[:H2, :W2].astype(np.float32)
    h2, w2 = H2 // 2, W2 // 2
    ll1, lh1, hl1, hh1 = _dwt1(a)
    out = np.zeros((H2, W2), np.uint8)
    out[:h2, w2:] = _norm_u8(hl1)
    out[h2:, :w2] = _norm_u8(lh1)
    out[h2:, w2:] = _norm_u8(hh1)
    if levels >= 2 and h2 >= 2 and w2 >= 2:
        ll2, lh2, hl2, hh2 = _dwt1(ll1)
        h4, w4 = h2 // 2, w2 // 2
        out[:h4, :w4] = np.clip(ll2, 0, 255).astype(np.uint8)
        out[:h4, w4:2 * w4] = _norm_u8(hl2)
        out[h4:2 * h4, :w4] = _norm_u8(lh2)
        out[h4:2 * h4, w4:2 * w4] = _norm_u8(hh2)
    else:
        out[:h2, :w2] = np.clip(ll1, 0, 255).astype(np.uint8)
    img = QImage(out.data, W2, H2, W2, QImage.Format_Grayscale8)
    return QPixmap.fromImage(img.copy())


def _dct1(x, axis):
    """沿指定轴做 1D DCT-II (基于 FFT, O(n log n)), 未归一化。"""
    import numpy as np
    n = x.shape[axis]
    v = np.concatenate([x, np.flip(x, axis)], axis=axis)
    V = np.fft.fft(v, axis=axis)
    sl = [slice(None)] * V.ndim
    sl[axis] = slice(0, n)
    V = V[tuple(sl)]
    k = np.arange(n)
    shape = [1] * V.ndim
    shape[axis] = n
    phase = np.exp(-1j * np.pi * k / (2 * n)).reshape(shape)
    return (V * phase).real


def dct2_pixmap(gray):
    """灰度数组 -> 2D DCT-II 频谱显示 QPixmap。

    显示 log(1+|DCT2|) 谱, 低频在左上, 高频在右下; 最长边超过
    DCT_MAX_SIDE 时先降采样。
    """
    import numpy as np
    a = gray_from_qimage(
        QImage(gray.data, gray.shape[1], gray.shape[0],
               gray.shape[1], QImage.Format_Grayscale8).copy(),
        max_side=DCT_MAX_SIDE)
    if a is None:
        return None
    a = a.astype(np.float64)
    F = _dct1(_dct1(a, 0), 1)
    spec = np.log1p(np.abs(F))
    spec -= spec.min()
    mx = float(spec.max()) if spec.size else 0.0
    if mx > 1e-9:
        spec /= mx
    out = (spec * 255).astype(np.uint8)
    h, w = out.shape
    img = QImage(out.data, w, h, w, QImage.Format_Grayscale8)
    return QPixmap.fromImage(img.copy())


def _box_mean(x, r):
    """分离 box 均值滤波 (O(N), cumsum 实现, reflect 边界)。"""
    import numpy as np
    for axis in (0, 1):
        n = 2 * r + 1
        pad = [(0, 0), (0, 0)]
        pad[axis] = (r, r)
        xp = np.pad(x, pad, mode='reflect')
        cs = np.cumsum(xp, axis=axis)
        zshape = list(cs.shape)
        zshape[axis] = 1
        cs = np.concatenate([np.zeros(zshape, dtype=cs.dtype), cs], axis=axis)
        x = (np.take(cs, range(n, cs.shape[axis]), axis=axis)
             - np.take(cs, range(0, cs.shape[axis] - n), axis=axis)) / n
    return x


def _ssim_map(a, b):
    """两个同尺寸灰度 float 数组的 SSIM 逐像素谱图。

    标准 8 邻域 box 窗口 (r=4) 实现, 无 scipy/skimage 依赖;
    尺寸过小 (min<8) 时退化为全局统计量版本 (整图一个值)。
    """
    import numpy as np
    a = a.astype(np.float64)
    b = b.astype(np.float64)
    C1 = (0.01 * 255) ** 2
    C2 = (0.03 * 255) ** 2
    if min(a.shape) < 8:
        ma, mb = float(a.mean()), float(b.mean())
        va = float(a.var()) + 1e-9
        vb = float(b.var()) + 1e-9
        cov = float(((a - ma) * (b - mb)).mean())
        v = (2 * ma * mb + C1) * (2 * cov + C2) / \
            ((ma * ma + mb * mb + C1) * (va + vb + C2))
        return np.full(a.shape, v, dtype=np.float64)
    r = 4
    mu_a = _box_mean(a, r)
    mu_b = _box_mean(b, r)
    s_a = _box_mean(a * a, r) - mu_a * mu_a
    s_b = _box_mean(b * b, r) - mu_b * mu_b
    s_ab = _box_mean(a * b, r) - mu_a * mu_b
    num = (2 * mu_a * mu_b + C1) * (2 * s_ab + C2)
    den = (mu_a * mu_a + mu_b * mu_b + C1) * (s_a + s_b + C2)
    return num / den


def _ssim_arrays(a, b):
    """整图平均 SSIM (范围约 -1..1)。"""
    import numpy as np
    return float(np.clip(np.mean(_ssim_map(a, b)), -1.0, 1.0))


def _lowfreq_mask(shape):
    """频谱比较掩码: True = 参与指标计算。

    屏蔽左上角低频区 —— DWT 2 级金字塔的左上 1/4 是 LL2 低频
    (近似原图缩略图), DCT 谱的低频能量也集中在左上; 高频细节
    才是对比重点。屏蔽范围外扩 SSIM 窗口半径 (4px), 避免窗口
    统计被低频值污染。
    """
    import numpy as np
    h, w = shape
    r = 4
    cy = min(h // 2 + r, h)
    cx = min(w // 2 + r, w)
    mask = np.ones((h, w), dtype=bool)
    mask[:cy, :cx] = False
    return mask


# ------------------------------------------------- 后台加载 (防大图卡死界面)
class _PathJumpFilter(QObject):
    """Look In 输入框的事件过滤器: 拦截回车, 跳转到粘贴的目录而不关闭对话框。"""

    def __init__(self, dlg, combo):
        super().__init__(combo)
        self.dlg = dlg
        self.combo = combo

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.KeyPress and ev.key() in (Qt.Key_Return,
                                                         Qt.Key_Enter):
            path = self.combo.currentText().strip().strip('"').strip("'")
            if path:
                self.dlg.setDirectory(path)
                le = self.combo.lineEdit()
                if le:
                    le.clear()       # 清空输入, 提示已跳转
            return True              # 吞掉回车, 不传给对话框默认按钮
        return False


class _LoadSignals(QObject):
    """工作线程 -> 主线程的结果信使。

    所有 worker 共用同一个对象 (由主窗口持有), 避免信号发送者
    在排队事件送达前被销毁。
    """
    done = Signal(int, int, object, object)        # gen, folder_index, QImage|None, path_str|None
    scan_done = Signal(int, object, dict)          # gen, folder, {stem: filename}
    discover_done = Signal(int, str, list)         # gen, base_path, [子目录路径]


class _ImageLoadWorker(QRunnable):
    """在后台线程解码一张图片 (QImageReader 可安全用于非 GUI 线程)。"""

    def __init__(self, gen, folder_index, path, sig):
        super().__init__()
        self.gen = gen
        self.folder_index = folder_index
        self.path = path
        self.sig = sig

    def run(self):
        reader = QImageReader(str(self.path))
        reader.setAllocationLimit(0)   # 16K/32K 大图不受 256MB 上限影响
        img = reader.read()
        ok = not img.isNull()
        try:
            self.sig.done.emit(self.gen, self.folder_index,
                               img if ok else None,
                               str(self.path) if ok else None)
        except RuntimeError:
            pass   # 窗口已销毁, 结果无处可投递


class _ScanWorker(QRunnable):
    """在后台线程扫描一个文件夹的图片清单 (网络盘 iterdir 可能很慢)。"""

    def __init__(self, gen, folder, sig):
        super().__init__()
        self.gen = gen
        self.folder = folder
        self.sig = sig

    def run(self):
        try:
            names = stem_map(self.folder)
        except Exception:
            names = {}
        try:
            self.sig.scan_done.emit(self.gen, self.folder, names)
        except RuntimeError:
            pass   # 窗口已销毁, 结果无处可投递


class _DiscoverWorker(QRunnable):
    """在后台线程枚举根目录下所有含图片的子目录 (自动发现)。"""

    def __init__(self, gen, base, sig):
        super().__init__()
        self.gen = gen
        self.base = base
        self.sig = sig

    def run(self):
        subs = []
        try:
            subs = [str(d) for d in sorted(self.base.iterdir())
                    if d.is_dir() and folder_has_images(d)]
        except OSError:
            pass
        try:
            self.sig.discover_done.emit(self.gen, str(self.base), subs)
        except RuntimeError:
            pass   # 窗口已销毁, 结果无处可投递


# ---------------------------------------------------------------- ViewState
class ViewState:
    """缩放 + 视口中心(图像坐标)。所有分屏共享同一个实例即实现同步。"""

    def __init__(self):
        self.zoom = 1.0
        self.center = QPointF(0, 0)   # 视口中心对应的图像坐标

    def copy(self):
        st = ViewState()
        st.zoom = self.zoom
        st.center = QPointF(self.center)
        return st


# ---------------------------------------------------------------- checker
_CHECKER = None


def checker_brush():
    global _CHECKER
    if _CHECKER is None:
        pm = QPixmap(16, 16)
        pm.fill(QColor(230, 230, 230))
        p = QPainter(pm)
        p.fillRect(0, 0, 8, 8, QColor(200, 200, 200))
        p.fillRect(8, 8, 8, 8, QColor(200, 200, 200))
        p.end()
        _CHECKER = QBrush(pm)
    return _CHECKER


# ---------------------------------------------------------------- ImagePane
class ImagePane(QWidget):
    """单分屏：自绘图像，滚轮缩放 / 拖动平移，通过共享 ViewState 同步。

    视图坐标基于"参考分辨率"(通常为最大分辨率那张图, 如 HR)。
    scale = 参考宽 / 本图宽，因此低分辨率图(如 lr)会被自动放大对齐，
    所有分屏在同一参考坐标系下缩放/平移，显示区域严格对齐。
    """
    viewChanged = Signal()
    hoverMoved = Signal(object)   # 鼠标所在参考坐标 (QPointF) 或 None (离开)

    def __init__(self, title, shared_state, parent=None):
        super().__init__(parent)
        self.title = title
        self.shared = shared_state
        self.local = shared_state.copy()
        self.sync = True
        self.pixmap = None
        self.path = None
        self.placeholder = '未选择图片'
        self._panning = False
        self._last_pos = QPointF()
        self._smooth = True
        self._hover_ref = None    # 鼠标位置指示 (参考坐标)
        self.scale = 1.0          # 参考坐标 -> 本图像素 的比例
        self.ref_w = 0
        self.ref_h = 0
        self._loading_t0 = None   # 非 None 表示本屏图片正在后台加载 (计时用)
        self._loading_n = 0       # 加载中的槽位计数 (左右对比有 A/B 两张)
        self._retry_btn = None    # "加载"按钮 (内存可能不足被跳过时显示)
        self._retry_cb = None     # 点击"加载"后执行的重载回调
        self.prap_vals = None     # PRAP 六维分数 (dims, vals) 或 None
        self.prap_lookup = None   # 主窗口注入: Path -> (dims, vals) 或 None
        self.freq_mode = None     # 频域分析模式: None | 'dwt' | 'dct'
        self._freq_pm = None      # 当前视口的频域显示 QPixmap
        self.l1_text = None       # 与参考频谱的 L1 差距文本 (左下角徽章)
        self._freq_ref_cb = None     # 主窗口注入: (谱图pm, title) -> 设为参考
        self._freq_ref_clear = None  # 主窗口注入: 清除参考 (存在时才非 None)
        self._freq_changed_cb = None  # 主窗口注入: 谱图重算后刷新 L1 文本
        self.setMinimumSize(160, 120)
        self.setMouseTracking(True)   # 不按键也接收鼠标移动 (跨屏位置指示)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setFocusPolicy(Qt.NoFocus)

    # ---------- state ----------
    def state(self):
        return self.shared if self.sync else self.local

    def set_sync(self, on):
        if on:
            self.sync = True
        else:
            # 关闭同步时，以当前共享状态为各自起点
            self.local = self.shared.copy()
            self.sync = False
        self.update()

    # ---------- image ----------
    def set_reference(self, w, h):
        """设置参考分辨率(取本批图片中的最大宽/高)。"""
        self.ref_w, self.ref_h = w, h
        if self.pixmap is not None and w:
            self.scale = w / self.pixmap.width()
        self.update()

    def set_image(self, pixmap, path=None, note=None, retry=None):
        self.pixmap = pixmap
        self.path = path
        # note 优先 (如 '内存可能不足，未加载'); 否则 path 为空时显示默认占位
        if note is not None:
            self.placeholder = note
        else:
            self.placeholder = '缺少对应图片' if path is None else ''
        if pixmap is not None and self.ref_w:
            self.scale = self.ref_w / pixmap.width()
        else:
            self.scale = 1.0
        # 内存不足被跳过时显示"加载"按钮, 用户可手动强制加载
        self._retry_cb = retry if (pixmap is None and note and retry) else None
        if self._retry_cb is not None:
            if self._retry_btn is None:
                self._retry_btn = QPushButton('加载', self)
                self._retry_btn.setCursor(Qt.PointingHandCursor)
                self._retry_btn.setToolTip('内存可能不足, 点击强制加载本屏图片')
                self._retry_btn.clicked.connect(self._on_retry_clicked)
            self._retry_btn.setVisible(True)
            self._place_retry_btn()
            self._retry_btn.raise_()
        elif self._retry_btn is not None:
            self._retry_btn.hide()
        self.prap_vals = self._prap_for(path, pixmap)
        self.update_freq()
        self.update()

    def _prap_for(self, path, pixmap):
        """查询 PRAP 分数 (dims, vals); 无数据/无图/无路径时返回 None。"""
        if self.prap_lookup is None or path is None or pixmap is None:
            return None
        try:
            return self.prap_lookup(path)
        except Exception:
            return None

    # ---------- 频域分析 (小波/DCT, 基于当前视口内容) ----------
    def _current_pixmap(self):
        """当前应显示的 pixmap: 频域模式下返回频域谱图。"""
        if self.freq_mode and self._freq_pm is not None:
            return self._freq_pm
        return self.pixmap

    def _view_gray(self, pm=None):
        """当前视口可见图像内容 -> 灰度数组 (裁剪到图像显示区域)。

        pm=None 时固定取原图 self.pixmap —— 决不能用频域谱图作输入,
        否则会发生"对谱图再算谱"的反馈循环。
        """
        if pm is None:
            pm = self.pixmap
        if pm is None:
            return None
        img = self.render_view(pm)
        r = self._image_rect().toRect().intersected(self.rect())
        if r.isValid() and not r.isEmpty():
            img = img.copy(r)
        return gray_from_qimage(img)

    def _visible_image_rect(self):
        """图像矩形与窗口的交集; 频域谱图按 1:1 铺回这个区域。"""
        r = self._image_rect().intersected(QRectF(self.rect()))
        if r.isValid() and r.width() > 1 and r.height() > 1:
            return r
        return None

    def update_freq(self):
        """对当前视口内容实时重算频域谱图 (小波/DCT)。

        先算出新的谱图再赋值: 计算中途出错时保留旧谱 (分屏不会退回
        原图显示), 异常打印到控制台便于排查。
        """
        vis = self._visible_image_rect()
        if not (self.freq_mode and self.pixmap is not None
                and vis is not None):
            self._freq_pm = None
            self.update()
            return
        new_pm = None
        g = self._view_gray()
        if g is not None:
            try:
                new_pm = (dct2_pixmap(g) if self.freq_mode == 'dct'
                          else dwt2_pixmap(g))
            except Exception:
                import traceback
                traceback.print_exc()   # 保留旧谱, 不退回原图
        self._freq_pm = new_pm
        if self._freq_changed_cb is not None:
            self._freq_changed_cb()   # 参考频谱存在时刷新 L1 文本
        self.update()

    def set_freq_mode(self, mode):
        """切换频域分析模式: None | 'dwt' | 'dct'。"""
        self.freq_mode = mode
        self.update_freq()

    # ---------- 小波/DCT 兼容旧接口 ----------
    def set_dwt(self, on):
        self.set_freq_mode('dwt' if on else None)

    def _place_retry_btn(self):
        """把"加载"按钮放在占位文字下方居中。"""
        if self._retry_btn is not None and self._retry_btn.isVisible():
            b = self._retry_btn
            b.adjustSize()
            b.move(max(0, (self.width() - b.width()) // 2),
                   self.height() // 2 + 22)

    def _on_retry_clicked(self):
        cb = self._retry_cb
        if cb is None:
            return
        self._retry_cb = None
        if self._retry_btn is not None:
            self._retry_btn.hide()
        self.placeholder = ''
        self.update()
        cb()

    def resizeEvent(self, ev):
        self._place_retry_btn()
        super().resizeEvent(ev)

    # ---------- loading badge ----------
    def set_loading(self, on):
        """本屏图片开始/停止后台加载; 全部槽位完成才熄灭角标 (左右对比 A/B 各计一次)。"""
        if on:
            if self._loading_n == 0:
                self._loading_t0 = time.monotonic()
            self._loading_n += 1
        else:
            self._loading_n = max(0, self._loading_n - 1)
            if self._loading_n == 0:
                self._loading_t0 = None
        self.update()

    def _draw_loading_badge(self, p):
        """右上角橙色角标: '加载中 2.4s', 给用户加载耗时预期。"""
        if self._loading_t0 is None:
            return
        text = f'加载中 {time.monotonic() - self._loading_t0:.1f}s'
        fm = p.fontMetrics()
        tw = fm.horizontalAdvance(text) + 14
        th = fm.height() + 6
        x = self.width() - tw
        p.fillRect(x, 0, tw, th, QColor(214, 106, 20, 230))
        p.setPen(QColor(255, 255, 255))
        p.drawText(QRectF(x, 0, tw, th), Qt.AlignCenter, text)

    # ---------- geometry helpers ----------
    def _ref_size(self):
        if self.pixmap is None:
            return 0, 0
        return (self.ref_w or self.pixmap.width(),
                self.ref_h or self.pixmap.height())

    def _image_rect(self):
        """本屏图像的显示矩形。

        统一映射: widget(r) = w/2 - (r - center)*zoom, r 为参考坐标。
        scale 只影响矩形宽高(低分辨率图拉伸到与参考相同的显示尺寸),
        不影响中心偏移——这样所有屏显示的参考区域严格一致。
        图片尚未加载时退回参考尺寸 (rect 仍有效, 供频域计算/绘制使用)。
        """
        st = self.state()
        z = st.zoom                       # 参考缩放 (widget px / ref px)
        if self.pixmap is not None:
            z_img = z * self.scale        # 本图像素缩放
            pw, ph = self.pixmap.width(), self.pixmap.height()
        else:
            z_img = z
            pw, ph = self._ref_size()
        cx = self.width() / 2 - st.center.x() * z
        cy = self.height() / 2 - st.center.y() * z
        return QRectF(cx, cy, pw * z_img, ph * z_img)

    def _clamp_center(self):
        st = self.state()
        if self.pixmap is None:
            return
        w, h = self._ref_size()
        st.center = QPointF(clamp(st.center.x(), 0, w),
                            clamp(st.center.y(), 0, h))

    # ---------- interaction ----------
    def wheelEvent(self, e):
        if self.pixmap is None:
            return
        factor = 1.25 ** (e.angleDelta().y() / 120.0)
        self._zoom_at(QPointF(e.position()), factor)

    def _zoom_at(self, pos, factor):
        st = self.state()
        z0 = st.zoom                      # 全部按参考坐标计算, 与 scale 无关
        z1 = clamp(z0 * factor, ZOOM_MIN, ZOOM_MAX)
        if abs(z1 - z0) < 1e-9:
            return
        vx = pos.x() - self.width() / 2
        vy = pos.y() - self.height() / 2
        ix = st.center.x() + vx / z0
        iy = st.center.y() + vy / z0
        st.zoom = z1
        st.center = QPointF(ix - vx / z1, iy - vy / z1)
        self._clamp_center()
        self.viewChanged.emit()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.pixmap is not None:
            self._panning = True
            self._last_pos = QPointF(e.position())
            self.setCursor(Qt.ClosedHandCursor)
            self.grabMouse()

    def _hover_title_tooltip(self, pos):
        """悬浮左上角标题条 -> 浮窗显示当前文件绝对路径 (几何与绘制一致)。"""
        tip = ''
        if self.pixmap is not None and self.path is not None:
            f = self.font()
            f.setPointSize(9)
            fm = QFontMetrics(f)
            base, fname = self._title_parts(fm)
            sep = '   '
            tw = fm.horizontalAdvance(base) + 12
            if fname:
                tw += fm.horizontalAdvance(sep) + fm.horizontalAdvance(fname)
            th = fm.height() + 6
            if pos.x() <= tw and pos.y() <= th:
                tip = str(self.path)
        if self.toolTip() != tip:
            self.setToolTip(tip)
            if not tip:
                QToolTip.hideText()

    def mouseMoveEvent(self, e):
        self._hover_title_tooltip(e.position())
        pos = QPointF(e.position())
        if self._panning:
            d = pos - self._last_pos
            self._last_pos = pos
            st = self.state()
            z = st.zoom                    # 平移也按参考缩放, 各屏速度天然一致
            st.center = QPointF(st.center.x() - d.x() / z,
                                st.center.y() - d.y() / z)
            self._clamp_center()
            self.viewChanged.emit()
        # 广播鼠标所在参考坐标, 其他分屏在相同内容点上画指示标记
        self.hoverMoved.emit(self._pos_to_ref(pos))

    def _pos_to_ref(self, pos):
        """widget 坐标 -> 参考坐标。"""
        st = self.state()
        return QPointF(st.center.x() + (pos.x() - self.width() / 2) / st.zoom,
                       st.center.y() + (pos.y() - self.height() / 2) / st.zoom)

    def _ref_to_pos(self, ref):
        """参考坐标 -> widget 坐标。"""
        st = self.state()
        return QPointF(self.width() / 2 + (ref.x() - st.center.x()) * st.zoom,
                       self.height() / 2 + (ref.y() - st.center.y()) * st.zoom)

    def set_hover(self, ref):
        """接收其他分屏广播的鼠标位置 (参考坐标), None 表示鼠标离开。"""
        self._hover_ref = QPointF(ref) if ref is not None else None
        self.update()

    def mouseReleaseEvent(self, e):
        if self._panning:
            self._panning = False
            self.setCursor(Qt.ArrowCursor)
            self.releaseMouse()
            self._smooth = True
            self.update()

    def mouseDoubleClickEvent(self, e):
        self.toggle_fit_100(e.position())   # 适配 <-> 100% (鼠标点为中心)

    def enterEvent(self, e):
        self.setCursor(Qt.ArrowCursor)

    def leaveEvent(self, e):
        if self.toolTip():
            self.setToolTip('')
            QToolTip.hideText()
        if not self._panning:
            self.hoverMoved.emit(None)   # 鼠标离开分屏, 清除所有指示标记

    # ---------- actions ----------
    def _fit_zoom(self, padding=8, fill=False):
        """计算适配视口的缩放值 (不应用)。"""
        w, h = self._ref_size()
        if w == 0 or h == 0:
            return None
        vw = max(1, self.width() - padding * 2)
        vh = max(1, self.height() - padding * 2)
        if fill:
            return max(vw / w, vh / h)
        return min(vw / w, vh / h)

    def fit(self, padding=8, fill=False):
        """适配视口。padding=四周留白(像素); fill=True 时铺满并裁剪超出部分
        (边缘顶满, 沉浸模式), fill=False 时完整显示(允许一侧留边)。"""
        w, h = self._ref_size()
        if w == 0 or h == 0:
            return
        st = self.state()
        st.zoom = self._fit_zoom(padding, fill)
        st.center = QPointF(w / 2, h / 2)
        self.viewChanged.emit()

    def toggle_fit_100(self, pos=None):
        """双击切换: 适配窗口 <-> 100% 显示。

        切到 100% 时以鼠标点击位置为视图中心 (ref 坐标), 所有分屏同步。
        """
        w, h = self._ref_size()
        if w == 0 or h == 0:
            return
        st = self.state()
        fz = self._fit_zoom(padding=8)
        if fz and abs(st.zoom - fz) <= fz * 0.06:
            # 当前处于适配状态 -> 切到 100%, 鼠标点作为视图中心
            if pos is not None:
                ref = self._pos_to_ref(QPointF(pos))
            else:
                ref = QPointF(w / 2, h / 2)
            st.zoom = 1.0
            st.center = QPointF(ref)
            self._clamp_center()
            self.viewChanged.emit()
        else:
            self.fit()   # 非适配状态 (100%/放大中) -> 回到适配窗口

    def zoom_100(self):
        st = self.state()
        old = st.zoom
        st.zoom = 1.0
        if self.pixmap is not None and abs(old - 1.0) > 1e-9:
            self._clamp_center()
        self.viewChanged.emit()

    # ---------- painting ----------
    def paintEvent(self, ev):
        p = QPainter(self)
        st = self.state()
        p.fillRect(self.rect(), QColor(45, 45, 48))

        if self.pixmap is None:
            p.setPen(QColor(170, 170, 170))
            if self._retry_cb is not None:
                # 有"加载"按钮时文字略上移, 给按钮让位
                r = self.rect().adjusted(0, 0, 0, -46)
                p.drawText(r, Qt.AlignCenter, self.placeholder)
            else:
                p.drawText(self.rect(), Qt.AlignCenter, self.placeholder)
        else:
            target = self._image_rect()
            # 频域模式: 谱图由"可见区域"算出, 必须 1:1 铺回同一区域,
            # 否则谱图被拉伸到整幅图矩形上, LL 低频会跑到屏幕外
            vis = self._visible_image_rect()
            if self.freq_mode and self._freq_pm is not None and vis is not None:
                target = vis
                pm = self._freq_pm
            else:
                pm = self._current_pixmap()
            if pm is not None:
                p.fillRect(target, checker_brush())
                p.setRenderHint(QPainter.SmoothPixmapTransform, self._smooth)
                p.drawPixmap(target, pm, QRectF(
                    0, 0, pm.width(), pm.height()))
                # 边框
                p.setPen(QColor(255, 255, 255, 60))
                p.setBrush(Qt.NoBrush)
                p.drawRect(target)

        self._draw_overlays(p, st.zoom)
        self._draw_hover_marker(p)
        self._draw_loading_badge(p)

    def _draw_hover_marker(self, p):
        """跨屏鼠标位置指示: 圆圈 + 十字准星。"""
        if self._hover_ref is None or self.pixmap is None:
            return
        pos = self._ref_to_pos(self._hover_ref)
        # 仅当位置在本屏附近才画 (拖到视口外就没必要画)
        if not (-30 <= pos.x() <= self.width() + 30
                and -30 <= pos.y() <= self.height() + 30):
            return
        p.setRenderHint(QPainter.Antialiasing, True)
        pen = p.pen()
        pen.setColor(QColor(255, 110, 20))     # 橙色, 图像上足够醒目
        pen.setWidthF(2.0)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        r = 9.0
        p.drawEllipse(pos, r, r)
        d = 6.0
        p.drawLine(QPointF(pos.x() - d - 4, pos.y()), QPointF(pos.x() - d, pos.y()))
        p.drawLine(QPointF(pos.x() + d, pos.y()), QPointF(pos.x() + d + 4, pos.y()))
        p.drawLine(QPointF(pos.x(), pos.y() - d - 4), QPointF(pos.x(), pos.y() - d))
        p.drawLine(QPointF(pos.x(), pos.y() + d), QPointF(pos.x(), pos.y() + d + 4))
        p.setRenderHint(QPainter.Antialiasing, False)

    def _title_parts(self, fm):
        """左上角标题条内容: (base 文本, fname 文本)。

        base = 文件夹名+尺寸+频域标记; fname = 当前文件名 (超宽时中段
        省略, 防止徽章横出分屏)。绘制与悬浮热区必须共用本方法。
        """
        base = self.title
        if self.pixmap is not None:
            base += f'   {self.pixmap.width()}×{self.pixmap.height()}'
            if self.freq_mode and self._freq_pm is not None:
                base += ('   📊DCT' if self.freq_mode == 'dct'
                         else '   📊DWT 2级')
        fname = ''
        if self.path is not None:
            fname = Path(self.path).name
            sep = '   '
            avail = (self.width() - 6 - fm.horizontalAdvance(base)
                     - fm.horizontalAdvance(sep) - 12)
            if fm.horizontalAdvance(fname) > avail:
                fname = fm.elidedText(fname, Qt.ElideMiddle, max(30, avail))
        return base, fname

    def _draw_overlays(self, p, zoom):
        p.setRenderHint(QPainter.Antialiasing, False)
        f = p.font()
        f.setPointSize(9)
        p.setFont(f)

        # 左上角: 文件夹名+尺寸 (白) + 当前文件名 (蓝, 中段省略)
        fm = p.fontMetrics()
        base, fname = self._title_parts(fm)
        sep = '   '
        bw = fm.horizontalAdvance(base)
        tw = bw + 12
        if fname:
            tw += fm.horizontalAdvance(sep) + fm.horizontalAdvance(fname)
        th = fm.height() + 6
        p.fillRect(0, 0, int(tw), th, QColor(0, 0, 0, 150))
        p.setPen(QColor(235, 235, 235))
        p.drawText(QRectF(6, 2, bw + 2, th), Qt.AlignLeft | Qt.AlignVCenter, base)
        if fname:
            fx = 6 + bw + fm.horizontalAdvance(sep)
            p.setPen(QColor(150, 200, 255))
            p.drawText(QRectF(fx, 2, self.width() - fx - 4, th),
                       Qt.AlignLeft | Qt.AlignVCenter, fname)

        # 右下角: 缩放比例
        ztext = f'{zoom * 100:.1f}%'
        zw = fm.horizontalAdvance(ztext) + 12
        h_ = self.height()
        p.fillRect(self.width() - zw, h_ - th, zw, th, QColor(0, 0, 0, 150))
        p.drawText(QRectF(self.width() - zw, h_ - th, zw, th),
                   Qt.AlignCenter, ztext)

        # 左下角: PRAP 六维分数表 (两行, 列对齐)
        if self.prap_vals is not None:
            self._draw_prap_table(p, self.prap_vals, x=None, y=0)

        # 左下角: 与参考频谱的 L1 差距 (PRAP 表存在时画在其上方)
        if self.l1_text:
            self._draw_l1_badge(p)

    def _draw_l1_badge(self, p):
        """左下角 L1 差距徽章: 参考分屏标 ★, 其余显示 L1 数值。"""
        p.save()
        f = p.font()
        f.setPointSize(8)
        p.setFont(f)
        fm = p.fontMetrics()
        rh = fm.height() + 3
        w = fm.horizontalAdvance(self.l1_text) + 12
        y0 = self.height() - rh - 2
        if self.prap_vals is not None:
            y0 -= 2 * rh + 4          # 给 PRAP 两行表让位
        is_ref = '★' in self.l1_text
        p.fillRect(QRectF(0, y0, w, rh), QColor(0, 70, 120, 170))
        p.setPen(QColor(150, 205, 255) if is_ref else QColor(235, 235, 235))
        p.drawText(QRectF(6, y0, w - 6, rh),
                   Qt.AlignLeft | Qt.AlignVCenter, self.l1_text)
        p.restore()

    def _draw_prap_table(self, p, data, x, y):
        """底部两行列对齐的 PRAP 分数表: 第一行维度名, 第二行数值。

        x=None 贴左边缘 (同 title 样式); 否则为右边缘 x (向左展开, 贴边)。
        y 为向上抬升的像素 (给缩放徽章让位)。
        """
        dims, vals = data
        p.save()
        f = p.font()
        f.setPointSize(8)
        p.setFont(f)
        fm = p.fontMetrics()
        short = {'compression': 'comp'}
        head = [short.get(d, d) for d in dims]
        nums = [f'{v:.2f}' if v == v else '--' for v in vals]
        col_w = [max(fm.horizontalAdvance(head[i]),
                     fm.horizontalAdvance(nums[i])) + 8
                 for i in range(len(head))]
        rh = fm.height() + 3                # 行高
        total = sum(col_w)
        x0 = 0 if x is None else x - total
        y0 = self.height() - 2 * rh - 4 - y
        p.fillRect(QRectF(x0, y0, total, 2 * rh), QColor(0, 0, 0, 150))
        cx = x0
        for i, w in enumerate(col_w):
            p.setPen(QColor(150, 160, 172))
            p.drawText(QRectF(cx, y0, w, rh),
                       Qt.AlignRight | Qt.AlignVCenter, head[i])
            p.setPen(QColor(235, 235, 235))
            p.drawText(QRectF(cx, y0 + rh, w, rh),
                       Qt.AlignRight | Qt.AlignVCenter, nums[i])
            cx += w
        p.restore()

    # ---------- 右键菜单 ----------
    def contextMenuEvent(self, ev):
        if self.pixmap is None:
            return
        menu = QMenu(self)
        act = menu.addAction('💾 保存当前显示为 PNG')
        act.triggered.connect(
            lambda: self._save_view_as_png(self.render_view(), self.path))
        if self.freq_mode and self._freq_pm is not None:
            a2 = menu.addAction('🎯 设为参考频谱')
            a2.setToolTip('以本屏频谱为参考, 其他分屏显示与它的 L1 差距')
            a2.triggered.connect(
                lambda: self._freq_ref_cb(self._freq_pm, self.title))
        if self._freq_ref_clear is not None:
            a3 = menu.addAction('✖ 清除参考频谱')
            a3.triggered.connect(self._freq_ref_clear)
        menu.exec(ev.globalPos())

    def render_view(self, pm=None):
        """渲染当前视口显示内容为 QImage (窗口分辨率, 不含标题/PRAP 等
        覆盖层; 频域模式下保存的是频域显示图)。pm=None 用当前显示的图。"""
        img = QImage(self.size(), QImage.Format_ARGB32)
        p = QPainter(img)
        p.fillRect(self.rect(), QColor(45, 45, 48))
        if pm is None and self.freq_mode and self._freq_pm is not None:
            # 保存当前频域显示: 谱图 1:1 铺回可见区域 (与屏幕一致)
            vis = self._visible_image_rect()
            if vis is not None:
                p.drawPixmap(vis, self._freq_pm, QRectF(
                    0, 0, self._freq_pm.width(), self._freq_pm.height()))
                p.end()
                return img
            pm = self.pixmap
        if pm is None:
            pm = self._current_pixmap()
        if pm is not None:
            target = self._image_rect()
            p.fillRect(target, checker_brush())
            p.setRenderHint(QPainter.SmoothPixmapTransform, self._smooth)
            p.drawPixmap(target, pm, QRectF(0, 0, pm.width(), pm.height()))
            p.setPen(QColor(255, 255, 255, 60))
            p.setBrush(Qt.NoBrush)
            p.drawRect(target)
        p.end()
        return img

    def _save_view_as_png(self, img, path):
        """把当前分屏显示内容 (QImage, 窗口分辨率) 另存为 PNG。"""
        default = ''
        if path is not None:
            default = str(Path(path).with_suffix('.png'))
        fn, _ = QFileDialog.getSaveFileName(
            self, '保存当前显示为 PNG', default,
            'PNG 图片 (*.png);;所有文件 (*)')
        if not fn:
            return
        if not fn.lower().endswith('.png'):
            fn += '.png'
        win = self.window()
        if hasattr(win, 'statusBar'):
            win.statusBar().showMessage(f'正在保存 {Path(fn).name} ...')
        QApplication.processEvents()   # 大图编码较慢, 先刷新状态栏
        if img.save(fn, 'PNG'):
            if hasattr(win, 'statusBar'):
                win.statusBar().showMessage(
                    f'已保存: {fn} ({img.width()}×{img.height()})', 5000)
        else:
            QMessageBox.warning(win, '保存失败', f'无法保存到:\n{fn}')


# ---------------------------------------------------------------- SplitComparePane
class SplitComparePane(ImagePane):
    """两文件夹单屏对比: 一块画布, 中间可拖动分割线, 左侧画 A 右侧画 B。

    缩放/平移与普通分屏共用同一 ViewState 和参考坐标系, A/B 严格对齐。
    """

    def __init__(self, title_a, title_b, shared_state, parent=None):
        super().__init__(title_a, shared_state, parent)
        self.title_b = title_b
        self.pixmap_b = None
        self.path_b = None
        self.prap_vals_b = None  # B 侧 PRAP 分数 (dims, vals) 或 None
        self._freq_pm_b = None   # B 侧当前视口的频域谱图
        self.split = 0.5          # 分割线位置 (占宽度比例 0..1)
        self._drag_div = False

    # ---------- data ----------
    def set_images(self, pa, path_a, pb, path_b):
        self.set_image(pa, path_a)          # 复用基类: pixmap/scale/prap/更新
        self.pixmap_b = pb
        self.path_b = path_b
        self.prap_vals_b = self._prap_for(path_b, pb)
        self.update_freq()
        self.update()

    def _current_pixmap_b(self):
        if self.freq_mode and self._freq_pm_b is not None:
            return self._freq_pm_b
        return self.pixmap_b

    def update_freq(self):
        """对当前视口内容重算 A/B 两侧频域谱图 (先算后赋值, 出错保留旧谱)。"""
        vis = self._visible_image_rect()
        if not (self.freq_mode and vis is not None):
            self._freq_pm = None
            self._freq_pm_b = None
            self.update()
            return
        new_a = new_b = None
        if self.pixmap is not None:
            g = self._view_gray(self._current_pixmap_src('a'))
            if g is not None:
                try:
                    new_a = (dct2_pixmap(g) if self.freq_mode == 'dct'
                             else dwt2_pixmap(g))
                except Exception:
                    import traceback
                    traceback.print_exc()
        if self.pixmap_b is not None:
            g = self._view_gray(self._current_pixmap_src('b'))
            if g is not None:
                try:
                    new_b = (dct2_pixmap(g) if self.freq_mode == 'dct'
                             else dwt2_pixmap(g))
                except Exception:
                    import traceback
                    traceback.print_exc()
        self._freq_pm = new_a
        self._freq_pm_b = new_b
        if self._freq_changed_cb is not None:
            self._freq_changed_cb()   # 参考频谱存在时刷新 L1 文本
        self.update()

    def _current_pixmap_src(self, side):
        """频域计算输入: 该侧的真实图像 pixmap (非谱图)。"""
        if side == 'b':
            return self.pixmap_b
        return self.pixmap

    def set_freq_mode(self, mode):
        self.freq_mode = mode
        self.update_freq()

    # ---------- geometry ----------
    def _ref_size(self):
        if self.pixmap is None:
            if self.pixmap_b is not None:
                return (self.ref_w or self.pixmap_b.width(),
                        self.ref_h or self.pixmap_b.height())
            return (0, 0)
        return (self.ref_w or self.pixmap.width(),
                self.ref_h or self.pixmap.height())

    def _divider_x(self):
        return self.width() * self.split

    def _hit_divider(self, x):
        return abs(x - self._divider_x()) <= 6

    # ---------- interaction ----------
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self._hit_divider(e.position().x()):
            self._drag_div = True
            self.setCursor(Qt.SplitHCursor)
            self.grabMouse()
            return
        super().mousePressEvent(e)          # 其余区域: 正常拖动平移

    def _hover_title_tooltip(self, pos):
        """悬浮在 A(左上)/B(右上)标题条上时, 浮窗显示对应文件绝对路径。"""
        f = self.font()
        f.setPointSize(9)
        fm = QFontMetrics(f)
        W = self.width()
        sep = '   '
        base_a, fname_a = self._pane_title_parts(fm, 'a')
        base_b, fname_b = self._pane_title_parts(fm, 'b')
        w_a = fm.horizontalAdvance(base_a) + 12
        if fname_a:
            w_a += fm.horizontalAdvance(sep) + fm.horizontalAdvance(fname_a)
        w_b = fm.horizontalAdvance(base_b) + 12
        if fname_b:
            w_b += fm.horizontalAdvance(sep) + fm.horizontalAdvance(fname_b)
        tip = ''
        if pos.y() <= fm.height() + 6:
            # 左半区匹配 A 标题、右半区匹配 B 标题, 避免长标题横跨中线时误判
            if (self.pixmap is not None and self.path is not None
                    and pos.x() <= w_a + 6):
                tip = str(self.path)
            elif (self.pixmap_b is not None and self.path_b is not None
                    and pos.x() >= W - w_b - 6):
                tip = str(self.path_b)
        if self.toolTip() != tip:
            self.setToolTip(tip)
            if not tip:
                QToolTip.hideText()

    def mouseMoveEvent(self, e):
        self._hover_title_tooltip(e.position())
        if self._drag_div:
            self.split = clamp(e.position().x() / max(1, self.width()),
                               0.02, 0.98)
            self.update()
            # 拖分割线时也广播鼠标位置
            self.hoverMoved.emit(self._pos_to_ref(QPointF(e.position())))
            return
        if not self._panning:
            self.setCursor(Qt.SplitHCursor if self._hit_divider(e.position().x())
                           else Qt.ArrowCursor)
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self._drag_div:
            self._drag_div = False
            self.setCursor(Qt.ArrowCursor)
            self.releaseMouse()
            return
        super().mouseReleaseEvent(e)

    # ---------- painting ----------
    def paintEvent(self, ev):
        p = QPainter(self)
        st = self.state()
        p.fillRect(self.rect(), QColor(45, 45, 48))

        if self.pixmap is None and self.pixmap_b is None:
            p.setPen(QColor(170, 170, 170))
            p.drawText(self.rect(), Qt.AlignCenter, self.placeholder)
            self._draw_overlays(p, st.zoom)
            return

        target = self._image_rect()
        half = self._divider_x()

        # 频域模式: 谱图 1:1 铺回可见区域 (与计算来源一致, 避免错位)
        vis = self._visible_image_rect()
        use_freq_a = (self.freq_mode and self._freq_pm is not None
                      and vis is not None)
        use_freq_b = (self.freq_mode and self._freq_pm_b is not None
                      and vis is not None)
        ta = vis if use_freq_a else target
        tb = vis if use_freq_b else target

        # 左侧: A (clip 后绘制, 分割线两侧各画一次完整图像)
        pm_a = self._freq_pm if use_freq_a else self._current_pixmap()
        pm_b = self._freq_pm_b if use_freq_b else self._current_pixmap_b()
        if pm_a is not None:
            p.save()
            p.setClipRect(QRectF(0, 0, half, self.height()))
            p.fillRect(ta, checker_brush())
            p.setRenderHint(QPainter.SmoothPixmapTransform, self._smooth)
            p.drawPixmap(ta, pm_a, QRectF(
                0, 0, pm_a.width(), pm_a.height()))
            p.restore()
        # 右侧: B
        if pm_b is not None:
            p.save()
            p.setClipRect(QRectF(half, 0, self.width() - half, self.height()))
            p.fillRect(tb, checker_brush())
            p.setRenderHint(QPainter.SmoothPixmapTransform, self._smooth)
            p.drawPixmap(tb, pm_b, QRectF(
                0, 0, pm_b.width(), pm_b.height()))
            p.restore()

        # 分割线 (白线 + 中心小把手)
        p.setRenderHint(QPainter.Antialiasing, True)
        pen = p.pen()
        pen.setColor(QColor(255, 255, 255, 200))
        pen.setWidthF(2.0)
        p.setPen(pen)
        p.drawLine(QPointF(half, 0), QPointF(half, self.height()))
        p.setBrush(QColor(255, 255, 255, 200))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(half, self.height() / 2), 7, 7)
        p.setRenderHint(QPainter.Antialiasing, False)

        self._draw_split_overlays(p, st.zoom)
        self._draw_hover_marker(p)
        self._draw_loading_badge(p)

    def _pane_title_parts(self, fm, side):
        """A/B 标题条内容: (base 文本, fname 文本)。side='a'|'b'。

        base = 文件夹名+尺寸+频域标记; fname = 当前文件名 (超宽中段省略,
        A/B 徽章各以中线为界, 防止横跨分割线互相压盖)。
        """
        if side == 'a':
            base = self.title
            if self.pixmap is not None:
                base += f'   {self.pixmap.width()}×{self.pixmap.height()}'
                if self.freq_mode and self._freq_pm is not None:
                    base += ('   📊DCT' if self.freq_mode == 'dct'
                             else '   📊DWT 2级')
            fname = ''
            if self.path is not None:
                fname = Path(self.path).name
        else:
            base = self.title_b
            if self.pixmap_b is not None:
                base = (f'{self.pixmap_b.width()}×{self.pixmap_b.height()}'
                        f'   {base}')
                if self.freq_mode and self._freq_pm_b is not None:
                    base += ('   📊DCT' if self.freq_mode == 'dct'
                             else '   📊DWT 2级')
            fname = ''
            if self.path_b is not None:
                fname = Path(self.path_b).name
        if fname:
            avail = (self.width() // 2 - 12
                     - fm.horizontalAdvance(base)
                     - fm.horizontalAdvance('   '))
            if fm.horizontalAdvance(fname) > avail:
                fname = fm.elidedText(fname, Qt.ElideMiddle, max(30, avail))
        return base, fname

    def _draw_split_overlays(self, p, zoom):
        """左上 A 名 / 右上 B 名 / 右下缩放比例。"""
        p.setRenderHint(QPainter.Antialiasing, False)
        f = p.font()
        f.setPointSize(9)
        p.setFont(f)
        fm = p.fontMetrics()

        def tag(base, fname, x, align_right=False):
            sep = '   '
            tw = fm.horizontalAdvance(base) + 12
            if fname:
                tw += fm.horizontalAdvance(sep) + fm.horizontalAdvance(fname)
            th = fm.height() + 6
            if align_right:
                x -= tw
            p.fillRect(int(x), 0, int(tw), th, QColor(0, 0, 0, 150))
            p.setPen(QColor(235, 235, 235))
            p.drawText(QRectF(x, 2, fm.horizontalAdvance(base) + 2, th),
                       Qt.AlignLeft | Qt.AlignVCenter, base)
            if fname:
                fx = x + fm.horizontalAdvance(base) + fm.horizontalAdvance(sep)
                p.setPen(QColor(150, 200, 255))
                p.drawText(QRectF(fx, 2, fm.horizontalAdvance(fname) + 2, th),
                           Qt.AlignLeft | Qt.AlignVCenter, fname)

        base_a, fname_a = self._pane_title_parts(fm, 'a')
        base_b, fname_b = self._pane_title_parts(fm, 'b')
        tag(base_a, fname_a, 6)
        tag(base_b, fname_b, self.width() - 6, align_right=True)
        # 缩放比例: 右下角; 若 B 侧有 PRAP 表则上移让位
        ztext = f'{zoom * 100:.1f}%'
        zw = fm.horizontalAdvance(ztext) + 12
        th2 = fm.height() + 6
        h_ = self.height()
        zy = h_ - th2
        if self.prap_vals_b is not None:
            # PRAP 表用 8pt 字体两行, 按同一字体精确计算高度避免重叠
            f8 = p.font()
            f8.setPointSize(8)
            rh8 = QFontMetrics(f8).height() + 3
            zy -= 2 * rh8 + 8
        p.fillRect(self.width() - zw, zy, zw, th2, QColor(0, 0, 0, 150))
        p.setPen(QColor(235, 235, 235))
        p.drawText(QRectF(self.width() - zw, zy, zw, th2),
                   Qt.AlignCenter, ztext)

        # PRAP 表: A 侧左下角, B 侧右下角
        if self.prap_vals is not None:
            self._draw_prap_table(p, self.prap_vals, x=None, y=0)
        if self.prap_vals_b is not None:
            self._draw_prap_table(p, self.prap_vals_b,
                                  x=self.width(), y=0)

        # 左下角: 与参考频谱的 L1 差距 (A 侧)
        if self.l1_text:
            self._draw_l1_badge(p)

    def contextMenuEvent(self, ev):
        menu = QMenu(self)
        if self.pixmap is not None:
            a = menu.addAction('💾 保存左侧显示为 PNG')
            a.triggered.connect(
                lambda: self._save_view_as_png(
                    self._render_split_side(True), self.path))
        if self.pixmap_b is not None:
            b = menu.addAction('💾 保存右侧显示为 PNG')
            b.triggered.connect(
                lambda: self._save_view_as_png(
                    self._render_split_side(False), self.path_b))
        if self.freq_mode and self._freq_pm is not None:
            f = menu.addAction('🎯 设为参考频谱 (左侧)')
            f.setToolTip('以左侧频谱为参考, 其他分屏显示与它的 L1 差距')
            f.triggered.connect(
                lambda: self._freq_ref_cb(self._freq_pm, self.title))
        if self._freq_ref_clear is not None:
            c = menu.addAction('✖ 清除参考频谱')
            c.triggered.connect(self._freq_ref_clear)
        if menu.isEmpty():
            return
        menu.exec(ev.globalPos())

    def _render_split_side(self, left):
        """渲染分割线某一侧的当前显示内容 (无分割线、无覆盖层)。"""
        # 频域模式: 该侧画自己的谱图, 1:1 铺回可见区域
        vis = self._visible_image_rect()
        if self.freq_mode and vis is not None:
            fpm = self._freq_pm if left else self._freq_pm_b
            if fpm is not None:
                img = QImage(self.size(), QImage.Format_ARGB32)
                p = QPainter(img)
                p.fillRect(self.rect(), QColor(45, 45, 48))
                p.setRenderHint(QPainter.SmoothPixmapTransform, True)
                p.drawPixmap(vis, fpm, QRectF(
                    0, 0, fpm.width(), fpm.height()))
                p.end()
                w = round(self.width() * self.split)
                return img.copy(0, 0, w, self.height()) if left \
                    else img.copy(w, 0, self.width() - w, self.height())
        img = self.render_view()
        w = round(self.width() * self.split)
        return img.copy(0, 0, w, self.height()) if left \
            else img.copy(w, 0, self.width() - w, self.height())


# ---------------------------------------------------------------- FolderList
class FolderList(QListWidget):
    """支持拖动重排序的文件夹列表 (分屏顺序跟随列表顺序)。"""

    def __init__(self, win, parent=None):
        super().__init__(parent)
        self.win = win
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)

    def dropEvent(self, e):
        # 接管 drop: 默认的 InternalMove 会删掉 setItemWidget 的内容,
        # 所以自己计算插入位置并重排 folders, 然后重建列表 UI
        e.accept()
        src = self.currentRow()
        if src < 0 or src >= len(self.win.folders):
            return
        pos = e.position().toPoint()
        target_item = self.itemAt(pos)
        if target_item is None:
            dst = self.count()
        else:
            r = self.visualItemRect(target_item)
            dst = self.row(target_item)
            if pos.y() > r.center().y():
                dst += 1
        if dst > src:
            dst -= 1
        if dst == src:
            return
        entry = self.win.folders.pop(src)
        self.win.folders.insert(dst, entry)
        self.win.rebuild_folder_list()
        self.win.rebuild_panes()


# ---------------------------------------------------------------- FolderItem
def _x_icon(color):
    """用 QPainter 画一个 X 关闭图标 (与字体字形无关, 任何机器都可见)。"""
    pm = QPixmap(14, 14)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(color), 2.0, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(3, 3, 11, 11)
    p.drawLine(11, 3, 3, 11)
    p.end()
    return QIcon(pm)


class FolderItemWidget(QWidget):
    removeClicked = Signal(object)

    def __init__(self, path: Path, checked=True, parent=None):
        super().__init__(parent)
        self.path = path
        self._full_name = path.name
        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 3, 2, 3)
        lay.setSpacing(6)
        self.checkbox = QCheckBox(self._full_name)
        self.checkbox.setChecked(checked)
        self.checkbox.setCursor(Qt.PointingHandCursor)
        # 允许勾选框被压缩到比文字更窄: 文件名再长 X 也固定在最右可见,
        # 超宽部分由 resizeEvent 中段省略号截断
        self.checkbox.setMinimumWidth(1)
        self.checkbox.setToolTip(str(path))
        self.setToolTip(str(path))
        lay.addWidget(self.checkbox, 1)
        # 删除按钮用自绘 X 图标: 文本方案(✕/×)依赖字体字形, 打包后部分机器
        # 上会渲染成空白看不见; QPainter 画线 100% 与字体无关
        btn = QPushButton()
        btn.setFixedSize(20, 20)
        btn.setIcon(_x_icon('#3a4048'))
        btn.setIconSize(QSize(13, 13))
        btn.setStyleSheet('QPushButton{border:none;background:transparent;'
                          'border-radius:10px;}'
                          'QPushButton:hover{background:#fde3e1;}')
        btn.setToolTip('移除该文件夹')
        btn.setCursor(Qt.PointingHandCursor)
        btn.clicked.connect(lambda: self.removeClicked.emit(self))
        lay.addWidget(btn)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        # 勾选框文字中段省略 (images_valid_lr / _b15 这类名字两端不同,
        # 中段省略比尾部省略更容易区分), 避免文字把 X 挤出可视区
        fm = QFontMetrics(self.checkbox.font())
        # 勾选框可用文字宽 = 自身宽 - 指示框(15) - 间距(6) - 余量
        avail = self.checkbox.width() - 15 - 6 - 4
        t = fm.elidedText(self._full_name, Qt.ElideMiddle, max(24, avail))
        if t != self.checkbox.text():
            self.checkbox.setText(t)


def _drop_ancestor_dirs(dirs):
    """剔除是其他选中目录祖先的目录。

    非原生 QFileDialog 目录多选的怪癖: 在树里导航到父目录再勾选子目录时,
    selectedFiles() 会把父目录(树的当前目录)也带进来。对图片对比工具来说
    父目录本就不该和子目录一起加入(图片会重复统计), 统一剔除。
    """
    out = []
    ps = [Path(d) for d in dirs]
    for p in ps:
        # p 是某个其他选中目录的祖先 -> 丢弃 (o 在 p 里面)
        if any(o != p and o.is_relative_to(p) for o in ps):
            continue
        out.append(p)
    return out


# ---------------------------------------------------------------- MainWindow
class CompareWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('图片对比工具 - 多目录同步缩放')
        self.resize(1500, 900)
        self.settings = QSettings('ArcVideo', 'ImageCompare')

        self.folders = []          # [(Path, FolderItemWidget)]
        self.panes = []
        self.shared = ViewState()
        self.current_file = None
        self._fs_mode = False      # 全屏对比模式
        self._fs_prev_left = None
        self._first_image_load = True   # 首次载入图片时自动适配窗口(居中)
        self.split_mode = False    # 左右单屏对比模式 (仅 2 个文件夹时可用)

        # ---- PRAP 分数 (Topaz prap 六维评分 CSV) ----
        # 主键 (文件夹名小写, 文件名小写) -> [6 个 float]
        self._prap_by_dir_name = {}
        self._prap_by_name = {}    # 文件名小写 -> [(dir, row), ...] 兜底唯一匹配
        self._prap_dims = []       # 数值维度名 (与 row 一一对应)
        self._prap_path = ''       # 当前加载的 csv 路径 (展示用)

        # ---- 频域分析 (小波/DCT) ----
        self.freq_mode = None      # None | 'dwt' | 'dct'
        self._freq_last_mode = 'dwt'   # W 快捷键恢复用的最近一次频域模式
        self._freq_timer = QTimer(self)
        self._freq_timer.setSingleShot(True)
        self._freq_timer.setInterval(300)   # 视口变化后防抖重算
        self._freq_timer.timeout.connect(self._recalc_freq)

        # ---- 参考频谱 (L1 差距对比) ----
        self._freq_ref_title = ''   # 参考来源分屏标题 (动态跟随切图)

        # ---- 后台图片加载 ----
        self._load_gen = 0         # 加载代数: 快速切换文件时丢弃过期结果
        self._pending = 0          # 本代尚未完成的加载数
        self._load_total = 0
        self._load_any = False     # 本代是否加载到过图片
        self._load_stem = ''
        self._mem_warn = ''        # 内存不足时状态栏附带的警告文案
        self._ref_w_seen = 0       # 本代已加载图片的最大尺寸 (渐进更新参考系)
        self._ref_h_seen = 0
        self._load_sig = _LoadSignals()
        self._load_sig.done.connect(self._on_image_loaded)
        self._load_timer = QTimer(self)
        self._load_timer.setInterval(200)
        self._load_timer.timeout.connect(self._tick_loading)

        # ---- 后台文件夹扫描 ----
        self._scan_gen = 0
        self._scan_maps = {}       # {folder: {stem: filename}} 最新一次扫描缓存
        self._scan_pending = 0
        self._scan_total = 0
        self._scan_t0 = None
        self._scan_prev = None     # 扫描完成后要恢复的选中文件
        self._load_sig.scan_done.connect(self._on_scan_done)
        self._load_sig.discover_done.connect(self._on_discover_done)
        self._scan_timer = QTimer(self)
        self._scan_timer.setInterval(200)
        self._scan_timer.timeout.connect(self._tick_scan)

        self._build_ui()
        # 延迟到窗口显示后再扫描网络盘, 避免启动被 SMB 延迟卡住 (白屏等待)
        QTimer.singleShot(50, self._restore_or_autodiscover)

    # ---------------- UI ----------------
    def _mk_btn(self, text, slot):
        b = QPushButton(text)
        # 锁定最小宽度 = 文字完整宽度: 列宽不足时按钮变窄也不许截断文字
        b.setMinimumWidth(b.sizeHint().width())
        b.clicked.connect(slot)
        return b

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)   # 否则全屏时四周会留 ~10px 白边
        root.setSpacing(0)

        # ---- 左侧: 文件夹列表 + 文件列表 (中间分隔线可拖动调整高度) ----
        left = QFrame()
        left.setObjectName('leftPanel')
        lv = QVBoxLayout(left)
        lv.setContentsMargins(8, 8, 8, 8)
        lv.setSpacing(0)

        # 上组: 标题 + 文件夹列表 + 操作按钮 (作为一体与图片列表可拖动分割)
        top = QWidget()
        tv = QVBoxLayout(top)
        tv.setContentsMargins(0, 0, 0, 0)
        tv.setSpacing(6)
        lab1 = QLabel('文件夹 (勾选 = 显示分屏, 拖动可排序):')
        lab1.setObjectName('sectionLabel')
        tv.addWidget(lab1)
        self.folder_list = FolderList(self)
        self.folder_list.setObjectName('folderList')
        self.folder_list.setToolTip('拖动文件夹可调整分屏顺序')
        tv.addWidget(self.folder_list, 1)

        grid = QGridLayout()
        grid.setSpacing(3)
        b_add = self._mk_btn('添加文件夹', self.add_folders)
        b_auto = self._mk_btn('自动发现子目录', self.auto_discover)
        grid.addWidget(b_add, 0, 0)
        grid.addWidget(b_auto, 0, 1)
        b_refresh = self._mk_btn('刷新 (F5)', self.refresh_files)
        b_refresh.setToolTip('重新扫描勾选的文件夹, 更新同名图片列表\n(当前选中图片与缩放/位置保持不变)')
        grid.addWidget(b_refresh, 1, 0)
        grid.addWidget(self._mk_btn('清空', self.clear_folders), 1, 1)
        # 每列最小宽 = 该列最宽按钮的文字宽度 (两列文字宽不同, 平分列宽时
        # 宽按钮会被截断)
        grid.setColumnMinimumWidth(0, b_add.sizeHint().width())
        grid.setColumnMinimumWidth(1, b_auto.sizeHint().width())
        tv.addLayout(grid)

        # 下组: 标题 + 文件名列表
        bottom = QWidget()
        bv = QVBoxLayout(bottom)
        bv.setContentsMargins(0, 0, 0, 0)
        bv.setSpacing(6)
        lab2 = QLabel('图片 (所有文件夹共有的同名文件):')
        lab2.setObjectName('sectionLabel')
        bv.addWidget(lab2)
        self.file_list = QListWidget()
        self.file_list.currentItemChanged.connect(self.on_file_selected)
        bv.addWidget(self.file_list, 1)

        # 垂直分割: 上下两组之间可拖动, 调整文件夹列表/图片列表的高度占比
        self.left_splitter = QSplitter(Qt.Vertical)
        self.left_splitter.setHandleWidth(8)         # 加宽拖动手柄, 方便抓取
        self.left_splitter.setChildrenCollapsible(False)
        self.left_splitter.addWidget(top)
        self.left_splitter.addWidget(bottom)
        self.left_splitter.setStretchFactor(0, 45)
        self.left_splitter.setStretchFactor(1, 55)
        self.left_splitter.setSizes([450, 550])      # 默认 上45% / 下55%
        # 仅用户真正拖动过分隔线才持久化高度 (splitterMoved 只在用户拖动时发,
        # setSizes 不发), 否则默认比例调整会被旧存档永久覆盖
        self._ls_user_moved = False
        self.left_splitter.splitterMoved.connect(self._on_ls_moved)
        lv.addWidget(self.left_splitter, 1)
        self.left_panel = left

        # ---- 右侧 (颜色保持默认浅色; 全屏时由 toggle_fullscreen_mode 收边) ----
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.setSpacing(0)
        self.rv = rv

        tool = QHBoxLayout()
        self.btn_toggle_left = QPushButton('⟨')
        self.btn_toggle_left.setToolTip('隐藏/显示左侧文件夹与图片列表 (%s)' % LEFT_LIST_SHORTCUT)
        self.btn_toggle_left.clicked.connect(self.toggle_left_panel)
        b_prev = QPushButton('◀ 上一张')
        b_next = QPushButton('下一张 ▶')
        b_prev.clicked.connect(self.prev_file)
        b_next.clicked.connect(self.next_file)
        b_fit = QPushButton('适配窗口 (F)')
        b_fit.setToolTip(
            '完整显示整张图片, 居中 (快捷键 F)\n\n'
            '提示: 双击图片可在「适配窗口」和「100% 显示」之间切换,\n'
            '切到 100% 时以双击位置为视图中心 (所有分屏同步)')
        b_fit.clicked.connect(self.apply_fit)
        b_100 = QPushButton('100% (1)')
        b_100.setToolTip(
            '1:1 像素显示, 以图片中心为视图中心 (快捷键 1)\n\n'
            '提示: 双击图片可在「适配窗口」和「100% 显示」之间切换,\n'
            '切到 100% 时以双击位置为视图中心 (所有分屏同步)')
        b_100.clicked.connect(self.apply_100)
        tool.addWidget(self.btn_toggle_left)
        tool.addWidget(b_prev)
        tool.addWidget(b_next)
        tool.addStretch(1)
        tool.addWidget(b_fit)
        tool.addWidget(b_100)
        self.btn_split = QPushButton('⇔ AB 对比')
        self.btn_split.setObjectName('btnSplit')
        self.btn_split.setCheckable(True)
        self.btn_split.setToolTip(
            '仅 2 个文件夹时可用: 单屏模式, 中间分割线左边显示 A 右边显示 B,\n'
            '左右拖动分割线对比同一区域')
        self.btn_split.setEnabled(False)
        self.btn_split.clicked.connect(self.toggle_split_mode)
        tool.addSpacing(8)
        tool.addWidget(self.btn_split)
        self.btn_fs = QPushButton('⛶ 全屏')
        self.btn_fs.setObjectName('btnFs')
        self.btn_fs.setToolTip('只保留分屏，隐藏其他所有界面 (F11 或 Esc 退出)')
        self.btn_fs.clicked.connect(self.toggle_fullscreen_mode)
        tool.addWidget(self.btn_fs)
        tool.addSpacing(8)
        self.btn_prap = QPushButton('📊 PRAP 分数')
        self.btn_prap.setCheckable(True)
        self.btn_prap.setToolTip(
            '加载 Topaz PRAP 六维分数 CSV (preBlur/noise/details/halo/blur/compression),\n'
            '加载后每张图按 "所在文件夹名+文件名" 匹配, 分数显示在分屏标题后;\n'
            '再次点击可重新选择或清除')
        self.btn_prap.clicked.connect(self.load_prap)
        tool.addWidget(self.btn_prap)
        tool.addSpacing(8)
        self.btn_freq = QPushButton('📊 频域分析')
        self.btn_freq.setToolTip(
            '选择频域分析模式 (基于每个分屏当前显示的内容):\n'
            '小波频谱 = Haar 2 级小波分解金字塔; DCT 频谱 = log|DCT2| 谱;\n'
            '再次点击已选中的菜单项可关闭频域显示, 恢复原图\n\n'
            '快捷键 W = 原图 <-> 频域视图切换 (沿用最近一次的模式)')
        freq_menu = QMenu(self.btn_freq)
        self.act_dwt = freq_menu.addAction('小波频谱分析 (2 Level)')
        self.act_dwt.setCheckable(True)
        self.act_dwt.triggered.connect(lambda: self.set_freq_mode('dwt'))
        self.act_dct = freq_menu.addAction('DCT 频谱分析')
        self.act_dct.setCheckable(True)
        self.act_dct.triggered.connect(lambda: self.set_freq_mode('dct'))
        self.btn_freq.setMenu(freq_menu)
        tool.addWidget(self.btn_freq)
        b_help = QPushButton()
        b_help.setIcon(self.style().standardIcon(QStyle.SP_MessageBoxQuestion))
        b_help.setFixedSize(32, 26)
        b_help.setToolTip('使用帮助: 功能项与快捷键 (F1)')
        b_help.clicked.connect(lambda: show_help_dialog(self))
        tool.addWidget(b_help)
        tool_widget = QFrame()
        tool_widget.setObjectName('toolBar')
        tool_widget.setLayout(tool)
        tool.setContentsMargins(10, 8, 10, 8)
        tool.setSpacing(6)
        rv.addWidget(tool_widget)
        self.tool_bar_widget = tool_widget

        self.pane_host = QWidget()
        self.pane_layout = QGridLayout(self.pane_host)
        self.pane_layout.setContentsMargins(0, 0, 0, 0)
        self.pane_layout.setSpacing(2)
        rv.addWidget(self.pane_host, 1)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(8)          # 加宽拖动手柄, 方便抓取
        splitter.setChildrenCollapsible(False)   # 不允许拖到完全折叠
        self.left_panel.setMinimumWidth(120)
        # 左栏最小宽度按 2x2 按钮文字总宽计算: 保证"添加文件夹/自动发现子目录"
        # 同行完整显示 (两按钮 sizeHint 之和 + 列间距 3 + 边距 16 + 余量)
        _btn_min = (b_add.sizeHint().width() + b_auto.sizeHint().width()
                    + 3 + 16 + 6)
        self.left_panel.setMinimumWidth(max(120, _btn_min))
        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        saved = self.settings.value('splitterSizes')
        default_sizes = [230, 1270]   # 初始左栏 ~230px (按钮文字完整显示)
        # 只认带 splitterHasUser 标记的存档 (用户拖过); 旧版无脑保存的
        # 200px 默认值忽略, 否则左栏加宽后默认永不生效
        if saved and self.settings.value('splitterHasUser'):
            try:
                s = [int(v) for v in saved]
                # 只接受 >=160 的历史值 (过小的视为旧版默认, 直接用新默认)
                if len(s) == 2 and s[0] >= 160:
                    default_sizes = s
            except (TypeError, ValueError):
                pass
        default_sizes[0] = max(default_sizes[0], self.left_panel.minimumWidth())
        splitter.setSizes(default_sizes)
        self._sp_user_moved = False
        splitter.splitterMoved.connect(self._on_sp_moved)
        self.splitter = splitter
        root.addWidget(splitter)

        # 左栏内部 (文件夹列表/图片列表) 高度恢复: 窗口 show 布局定型后再应用,
        # 否则初始 setSizes 会被 layout 按 sizeHint 重排覆盖。
        # 只认带 leftSplitHasUser 标记的存档 (用户拖过), 旧版无脑保存的
        # 35/65 默认值一律忽略, 让新默认 45/55 生效
        saved_ls = self.settings.value('leftSplitSizes')
        has_user = self.settings.value('leftSplitHasUser')
        if saved_ls and has_user:
            try:
                s2 = [int(v) for v in saved_ls]
                if len(s2) == 2 and s2[0] >= 60 and s2[1] >= 60:
                    QTimer.singleShot(0, lambda: self.left_splitter.setSizes(s2))
            except (TypeError, ValueError):
                pass

        self.statusBar().showMessage('就绪')
        self._setup_shortcuts()

    def _setup_shortcuts(self):
        QShortcut(QKeySequence(Qt.Key_Left), self, self.prev_file)
        QShortcut(QKeySequence(Qt.Key_Right), self, self.next_file)
        QShortcut(QKeySequence(Qt.Key_Space), self, self.next_file)
        QShortcut(QKeySequence(Qt.Key_F), self, self.apply_fit)
        QShortcut(QKeySequence(Qt.Key_1), self, self.apply_100)
        QShortcut(QKeySequence(LEFT_LIST_SHORTCUT), self, self.toggle_left_panel)
        QShortcut(QKeySequence(Qt.Key_F5), self, self.refresh_files)
        QShortcut(QKeySequence(Qt.Key_F11), self, self.toggle_fullscreen_mode)
        QShortcut(QKeySequence(Qt.Key_S), self, self._shortcut_split)
        QShortcut(QKeySequence(Qt.Key_W), self, self.toggle_freq_view)
        QShortcut(QKeySequence(Qt.Key_F1), self, lambda: show_help_dialog(self))
        QShortcut(QKeySequence(Qt.Key_Escape), self, self._escape_pressed)

    def toggle_freq_view(self):
        """W 键: 原图 <-> 频域视图切换 (沿用最近一次选择的频域模式)。"""
        self.set_freq_mode(None if self.freq_mode else self._freq_last_mode)

    def toggle_split_mode(self):
        """左右单屏对比模式 (仅 2 个文件夹时可用)。"""
        if not self.btn_split.isEnabled():
            return
        self.split_mode = not self.split_mode
        self.btn_split.setChecked(self.split_mode)
        for pane in self.panes:
            pane.set_hover(None)          # 避免残留旧准星
        self.rebuild_panes()

    def _shortcut_split(self):
        if self.btn_split.isEnabled():
            self.toggle_split_mode()

    def update_split_button(self):
        """勾选文件夹数变化后维护按钮可用性; 数量≠2 时强制退出单屏对比。"""
        n = len(self.active_folders())
        if self.split_mode and n != 2:
            self.split_mode = False
            self.btn_split.setChecked(False)
        self.btn_split.setEnabled(n == 2)

    def _escape_pressed(self):
        if self._fs_mode:
            self.toggle_fullscreen_mode()

    def toggle_fullscreen_mode(self):
        """全屏对比模式: 隐藏列表/工具栏/状态栏/标题栏, 只留分屏。F11 切换。"""
        if not self._fs_mode:
            self._fs_prev_left = self.left_panel.isVisible()
            self.left_panel.setVisible(False)
            self.tool_bar_widget.setVisible(False)
            self.statusBar().setVisible(False)
            self.rv.setContentsMargins(0, 0, 0, 0)     # 全屏收掉边距
            self.pane_layout.setSpacing(2)             # 分屏间留 2px 缝
            # 缝隙显示为深灰分隔线 (pane_host 平时透明, 全屏才填色)
            self.pane_host.setAutoFillBackground(True)
            pal = self.pane_host.palette()
            pal.setColor(QPalette.Window, QColor(45, 45, 48))
            self.pane_host.setPalette(pal)
            self.showFullScreen()
            # 不做任何 fit: 缩放比例和观察位置 (共享 ViewState) 原样保留,
            # 视口变大只会显示更多周围区域。需要铺满可手动按 F。
            self.btn_fs.setText('退出全屏')
            self._fs_mode = True
        else:
            self._exit_fullscreen_mode()

    def _exit_fullscreen_mode(self):
        self.showNormal()
        self.rv.setContentsMargins(0, 0, 0, 0)        # 工具栏顶格, 无需边距
        self.pane_host.setAutoFillBackground(False)  # 恢复透明缝隙
        self.pane_layout.setSpacing(2)
        self.tool_bar_widget.setVisible(True)
        self.statusBar().setVisible(True)
        if self._fs_prev_left is not None:
            self.left_panel.setVisible(self._fs_prev_left)
        self.btn_fs.setText('⛶ 全屏')
        self._fs_mode = False

    def toggle_left_panel(self):
        vis = self.left_panel.isVisible()
        self.left_panel.setVisible(not vis)
        self.btn_toggle_left.setText('⟩' if vis else '⟨')

    def _on_sp_moved(self, pos, index):
        self._sp_user_moved = True

    def _on_ls_moved(self, pos, index):
        self._ls_user_moved = True

    def closeEvent(self, e):
        # 记住列表宽度; 左侧隐藏时不保存(否则下次启动列表会变成 0 宽)。
        # 横向宽度仅用户拖过才保存 (旧版无脑保存的默认值会卡死新默认)
        if self.left_panel.isVisible():
            if self._sp_user_moved:
                self.settings.setValue('splitterSizes', self.splitter.sizes())
                self.settings.setValue('splitterHasUser', True)
            if self._ls_user_moved:
                self.settings.setValue('leftSplitSizes', self.left_splitter.sizes())
                self.settings.setValue('leftSplitHasUser', True)
        super().closeEvent(e)

    # ---------------- folders ----------------
    def _restore_or_autodiscover(self):
        """启动恢复: 读取上次保存的文件夹列表和勾选状态。

        首次使用(无保存记录)时不自动选择任何文件夹, 由用户手动选择,
        选择结果会被记住, 以后每次启动自动恢复。
        """
        self.statusBar().showMessage('正在恢复上次的文件夹...')
        saved = self.settings.value('folderPaths')
        if isinstance(saved, str):            # 单条目时 QSettings 返回 str
            saved = [saved]
        if not saved:
            self.statusBar().showMessage(
                '初次使用: 请点 "添加文件夹" 或 "自动发现子目录" 选择对比目录 (选择会被记住)')
            return
        checked = self.settings.value('checkedFolders')
        if isinstance(checked, str):
            checked = [checked]
        checked_set = set(checked) if checked else set()
        n_checked = 0
        budget = STARTUP_MAX_CHECKED      # 启动自动勾选额度, 防止一开就 9 分屏卡顿
        truncated = 0
        for pth in saved:
            p = Path(pth)
            if not p.is_dir():
                continue                       # 文件夹已被移动/删除则跳过
            is_checked = str(p) in checked_set
            if is_checked and budget <= 0:
                is_checked = False             # 超出启动额度: 只加入列表不勾选
                truncated += 1
            if is_checked:
                budget -= 1
            n_checked += is_checked
            self._add_folder(p, checked=is_checked, quiet=True)
        self.refresh_files()
        msg = (f'已恢复上次的 {len(self.folders)} 个文件夹 ({n_checked} 个勾选分屏)')
        if truncated:
            msg += f', 为避免启动卡顿只自动勾选前 {STARTUP_MAX_CHECKED} 个, 其余可手动勾选'
        self.statusBar().showMessage(msg)

    def save_checked_state(self):
        """把当前文件夹列表(含顺序)和勾选状态存入配置, 启动时恢复。"""
        paths = [str(p) for p, w in self.folders]
        checked = [str(p) for p, w in self.folders if w.checkbox.isChecked()]
        self.settings.setValue('folderPaths', paths)
        self.settings.setValue('checkedFolders', checked)

    def on_folder_toggled(self, _checked=False):
        self.rebuild_panes()
        self.save_checked_state()

    def _add_folder(self, path: Path, checked=True, quiet=False):
        if any(str(p) == str(path) for p, _ in self.folders):
            return
        item = QListWidgetItem()
        self.folder_list.addItem(item)
        w = FolderItemWidget(path, checked)
        w.checkbox.toggled.connect(self.on_folder_toggled)
        w.removeClicked.connect(self.remove_folder_widget)
        item.setSizeHint(QSize(1, max(w.sizeHint().height(), 28)))
        # 宽度给最小值 1: 列表行宽自动取可视宽度, 行内容(勾选框)可压缩,
        # 文件名再长 X 也固定在行最右可见 (不会横向溢出/需要横向滚动)
        self.folder_list.setItemWidget(item, w)
        self.folders.append((path, w))
        if not quiet:
            self.refresh_files()

    def _pick_dirs_multi(self, title, start):
        """目录多选对话框 (Qt 原生对话框不支持目录多选, 用非原生 + MultiSelection)。"""
        dlg = QFileDialog(self, title, start)
        dlg.setFileMode(QFileDialog.Directory)
        dlg.setOption(QFileDialog.ShowDirsOnly, True)
        dlg.setOption(QFileDialog.DontUseNativeDialog, True)
        # 把内置的列表/树视图都切成多选
        for name in ('listView', 'treeView'):
            v = dlg.findChild(QListView, name) or dlg.findChild(QTreeView, name)
            if v:
                v.setSelectionMode(QAbstractItemView.MultiSelection)
        # "Look In" 位置栏改为可编辑: 支持直接粘贴路径 + 回车跳转。
        # 回车会被对话框当成"确定"导致直接关闭 (焦点在 ComboBox 上时
        # 事件穿透到默认 OK 按钮), 用事件过滤器在 combo 和其输入框上
        # 同时拦截: 回车 = 跳转到粘贴的目录并列出其中的文件夹, 不关闭。
        for combo in dlg.findChildren(QComboBox, 'lookInCombo'):
            combo.setEditable(True)
            combo.setInsertPolicy(QComboBox.NoInsert)
            le = combo.lineEdit()
            le.setPlaceholderText('粘贴路径, 回车跳转')
            flt = _PathJumpFilter(dlg, combo)
            combo.installEventFilter(flt)   # 焦点在 combo 上时拦截回车
            le.installEventFilter(flt)     # 焦点在内部输入框上时拦截回车
        if dlg.exec():
            return _drop_ancestor_dirs(
                [f for f in dlg.selectedFiles() if Path(f).is_dir()])
        return []

    def add_folders(self):
        # 记忆功能: 直接打开上次添加时用过的目录。
        # try/except: 旧版本曾把 Path 对象直接写入 QSettings, 该脏数据
        # 无法反序列化, value() 会抛 RuntimeError 导致按钮"没反应";
        # 读失败就删掉脏键回退到用户主目录。
        try:
            start = self.settings.value('lastAddDir', str(Path.home()))
        except RuntimeError:
            self.settings.remove('lastAddDir')
            start = str(Path.home())
        dirs = self._pick_dirs_multi('选择文件夹 (可按住 Ctrl 多选, 选择会被记住)', str(start))
        if dirs:
            # 必须存 str: QSettings 无法安全存取 Path 等 Python 对象
            self.settings.setValue('lastAddDir', str(dirs[0]))
            added = 0
            # 自动勾选额度: 已勾选不足上限时才自动勾选新文件夹,
            # 防止一次多选大量文件夹直接铺满 9 分屏导致卡顿
            budget = max(0, STARTUP_MAX_CHECKED - len(self.active_folders()))
            auto_checked = 0
            for d in dirs:
                before = len(self.folders)
                self._add_folder(Path(d), quiet=True,
                                 checked=budget > 0)
                if len(self.folders) > before:
                    added += 1
                    if budget > 0:
                        budget -= 1
                        auto_checked += 1
            self.refresh_files()
            self.save_checked_state()
            if added != len(dirs):
                self.statusBar().showMessage(
                    f'新添加 {added} 个文件夹 ({len(dirs) - added} 个已在列表中, 自动跳过)')
            n_auto_skipped = added - auto_checked
            if n_auto_skipped > 0:
                self.statusBar().showMessage(
                    f'新添加 {added} 个文件夹, 为避免启动卡顿只自动勾选前 {auto_checked} 个, '
                    f'其余 {n_auto_skipped} 个可手动勾选', 8000)

    def auto_discover(self):
        start = self.settings.value('lastBase', DEFAULT_BASE)
        base = QFileDialog.getExistingDirectory(
            self, '选择数据集根目录 (将列出其下所有含图片的子目录)', str(start))
        if not base:
            return
        base = Path(base)
        self.settings.setValue('lastBase', str(base))
        # 子目录枚举+图片检测放后台线程 (网络盘可能很慢)
        self._scan_gen += 1
        self._scan_t0 = time.monotonic()
        self.statusBar().showMessage(f'正在扫描 {base} 下的子目录 ...')
        QThreadPool.globalInstance().start(
            _DiscoverWorker(self._scan_gen, base, self._load_sig))

    def _on_discover_done(self, gen, base, subs):
        """自动发现完成 (主线程)。"""
        if gen != self._scan_gen:
            return
        self._scan_timer.stop()
        if not subs:
            QMessageBox.information(self, '提示', '该目录下没有含图片的子目录。')
            return
        self.clear_folders()
        budget = STARTUP_MAX_CHECKED         # 自动发现也只自动勾选前 N 个
        for d in subs:
            self._add_folder(Path(d), checked=budget > 0, quiet=True)
            if budget > 0:
                budget -= 1
        self.refresh_files()
        extra = max(0, len(subs) - STARTUP_MAX_CHECKED)
        if extra:
            self.statusBar().showMessage(
                f'已加载 {len(subs)} 个文件夹 (来自 {base}), 为避免卡顿只自动勾选前 '
                f'{STARTUP_MAX_CHECKED} 个, 其余 {extra} 个可手动勾选', 8000)
        else:
            self.statusBar().showMessage(f'已加载 {len(subs)} 个文件夹 (来自 {base})')

    def clear_folders(self):
        self.folders.clear()
        self.folder_list.clear()
        self.refresh_files()
        self.save_checked_state()

    def rebuild_folder_list(self):
        """按 self.folders 当前顺序重建列表 UI (拖动重排序后调用)。"""
        states = [(p, w.checkbox.isChecked()) for p, w in self.folders]
        self.folder_list.clear()          # 会删除旧 widget, 必须重建
        self.folders = []
        for p, checked in states:
            self._add_folder(p, checked=checked, quiet=True)
        self.save_checked_state()

    def remove_folder_widget(self, widget):
        self.folders = [(p, w) for p, w in self.folders if w is not widget]
        for i in range(self.folder_list.count()):
            if self.folder_list.itemWidget(self.folder_list.item(i)) is widget:
                self.folder_list.takeItem(i)
                break
        self.refresh_files()
        self.save_checked_state()

    def active_folders(self):
        return [p for p, w in self.folders if w.checkbox.isChecked()]

    # ---------------- files ----------------
    def refresh_files(self):
        """后台扫描勾选文件夹, 更新共有图片列表; 保持当前选中图片与视图状态。

        网络盘上 iterdir 很慢, 放后台线程并显示进度提示, 界面不卡死。
        """
        folders = self.active_folders()
        self._scan_gen += 1
        gen = self._scan_gen
        self._scan_prev = self.current_file
        self._scan_pending = len(folders)
        self._scan_total = len(folders)
        self.file_list.blockSignals(True)
        self.file_list.clear()
        if folders:
            # 占位提示 (扫描完成会被真实列表替换)
            it = QListWidgetItem('正在扫描文件夹, 请稍候...')
            it.setFlags(Qt.NoItemFlags)
            self.file_list.addItem(it)
        self.file_list.blockSignals(False)
        if not folders:
            self._scan_timer.stop()
            self._scan_maps = {}
            self.statusBar().showMessage('未选择文件夹')
            self.on_file_selected(None, None)
            self._check_pane_count(folders)
            return
        self._scan_t0 = time.monotonic()
        self.statusBar().showMessage(
            f'正在扫描 {len(folders)} 个文件夹 (0/{len(folders)}) ...')
        self._scan_timer.start()
        for f in folders:
            QThreadPool.globalInstance().start(
                _ScanWorker(gen, f, self._load_sig))

    def _check_pane_count(self, folders):
        """仅当可见分屏数变化时才重建分屏网格 (单屏对比模式下分屏数为 1)。"""
        expected = 1 if (self.split_mode and len(folders) == 2) \
            else min(len(folders), MAX_PANES)
        if len(self.panes) != expected:
            self.rebuild_panes()

    def _on_scan_done(self, gen, folder, names):
        """单个文件夹扫描完成 (主线程)。"""
        if gen != self._scan_gen:
            return
        self._scan_maps[folder] = names
        self._scan_pending = max(0, self._scan_pending - 1)
        if self._scan_pending == 0:
            self._finish_scan()

    def _finish_scan(self):
        """全部文件夹扫描完毕: 计算共有图片, 填充列表并恢复选中。"""
        self._scan_timer.stop()
        folders = self.active_folders()
        maps = [self._scan_maps.get(f, {}) for f in folders]
        sets = [set(m.keys()) for m in maps]
        common = set.intersection(*sets) if sets else set()
        names = sorted(common, key=natural_key)   # 主干名(不含扩展名)
        self.file_list.blockSignals(True)
        self.file_list.clear()
        self.file_list.addItems(names)
        self.file_list.blockSignals(False)
        elapsed = time.monotonic() - self._scan_t0
        self.statusBar().showMessage(
            f'{len(folders)} 个文件夹, {len(names)} 张共有图片 '
            f'(扫描 {elapsed:.1f}s, 按文件名主干匹配, 不区分扩展名)')

        # 恢复选中: 优先保持之前的图片, 否则选第一张
        prev = self._scan_prev
        if names:
            found = self.file_list.findItems(prev, Qt.MatchExactly) if prev else []
            if found:
                self.file_list.setCurrentItem(found[0])   # 触发 on_file_selected
            else:
                self.file_list.setCurrentRow(0)
        else:
            self.on_file_selected(None, None)
        self._check_pane_count(folders)

    def _tick_scan(self):
        """扫描进度提示 (每 200ms)。"""
        if self._scan_pending:
            n, total = self._scan_total - self._scan_pending, self._scan_total
            elapsed = time.monotonic() - self._scan_t0
            self.statusBar().showMessage(
                f'正在扫描 {total} 个文件夹 ({n}/{total}) {elapsed:.1f}s ...')

    def on_file_selected(self, cur, _prev):
        if cur is None:
            self.current_file = None
            for pane in self.panes:
                if isinstance(pane, SplitComparePane):
                    pane.set_images(None, None, None, None)
                else:
                    pane.set_image(None)
            return
        stem = cur.text()
        # 同一文件正在加载时忽略重复触发 (列表信号/刷新会多次调用,
        # 否则同一张大图会被重复解码多份, 角标计数也会漏清)
        if stem == self._load_stem and self._pending > 0:
            return
        self.current_file = stem
        folders = self.active_folders()
        # 大图解码放到后台线程池, 界面保持可交互; 分屏右上角显示加载角标
        n_load = min(len(folders), MAX_PANES)
        # 匹配文件名用扫描缓存 (不再现场 iterdir, 否则每次选图都卡网络盘)
        scan_maps = self._scan_maps
        self._load_gen += 1
        gen = self._load_gen
        self._pending = 0
        self._load_total = 0
        self._load_any = False
        self._load_stem = stem
        self._ref_w_seen = 0
        self._ref_h_seen = 0
        # 重置角标计数: 上一代的结果即使没回来也作废 (gen 不匹配直接丢弃)
        for pane in self.panes:
            pane._loading_n = 0
            pane._loading_t0 = None
            pane.update()

        # ---- 先收集各文件夹要加载的图片 ----
        candidates = []
        for i in range(n_load):
            fname = scan_maps.get(folders[i], {}).get(stem)
            path = (folders[i] / fname) if fname else None
            if path is not None and not path.exists():
                path = None
            candidates.append((i, path))

        # ---- 内存保护: 只读文件头估算解码后占用, 超预算的分屏不加载 ----
        # 预算 = 可用物理内存 - 500MB 保留 (保证系统最后仍有 500MB 以上空余)
        # 估算只是近似值, 所以提示用"内存可能不足"; 被跳过的分屏上有
        # "加载"按钮, 用户可手动强制加载。
        est_unknown = 512 * 1024 * 1024    # 文件头读不到时按 512MB 保守估计
        MEM_RESERVE = 500 * 1024 * 1024
        avail = _mem_available()
        budget = max(int(avail - MEM_RESERVE), 0) if avail else None
        plan = []                # (i, path, note)
        used = 0
        n_skip = 0
        est_total = 0
        for i, path in candidates:
            if path is None:
                plan.append((i, None, None))
                continue
            est = _estimate_image_bytes(path)
            acct = est if est is not None else est_unknown
            est_total += acct
            if budget is not None and used + acct > budget:
                plan.append((i, path, '内存可能不足，未加载'))
                n_skip += 1
            else:
                used += acct
                plan.append((i, path, None))

        if n_skip:
            # 内存吃紧: 先清掉当前显示的旧图, 降低峰值占用
            for pane in self.panes:
                if isinstance(pane, SplitComparePane):
                    pane.set_image(None, None, '')
                    pane.pixmap_b = None
                    pane.path_b = None
                    pane.prap_vals_b = None
                    pane._freq_pm_b = None
                    pane.update()
                else:
                    pane.set_image(None, None, '')
            avail_gb = avail / (1 << 30) if avail else 0
            self._mem_warn = (f'⚠ 内存可能不足: 本图 {n_load} 屏共需约 '
                              f'{est_total / (1 << 30):.1f}GB, 可用 '
                              f'{avail_gb:.1f}GB, 已跳过 {n_skip} 屏 '
                              f'(点分屏上"加载"可强制加载)')
        else:
            self._mem_warn = ''

        for i, path, note in plan:
            if path is None and note is None:
                # 无对应文件: 立即清屏显示"缺少对应图片", 无需等待
                self._clear_loading(i)
                self._apply_pane_image(i, None, None)
            elif note is not None:
                # 内存预算不足: 不派发解码, 显示提示占位 + "加载"按钮
                self._clear_loading(i)
                self._apply_pane_image(i, None, path, note=note,
                                       retry=self._make_retry(i, path))
            else:
                self._pending += 1
                self._mark_loading(i, True)
                w = _ImageLoadWorker(gen, i, path, self._load_sig)
                QThreadPool.globalInstance().start(w)
        self._load_total = self._pending
        idx = self.file_list.row(cur) + 1
        self._load_pos = f'({idx}/{self.file_list.count()})'
        if self._pending:
            self.statusBar().showMessage(
                f'正在加载 {stem} {self._load_pos} (0/{self._pending}) ...')
            self._load_timer.start()
        else:
            if n_skip:
                self.statusBar().showMessage(
                    f'{stem} {self._load_pos} {self._mem_warn}', 8000)
            else:
                self.statusBar().showMessage(
                    f'{stem} {self._load_pos}: 各文件夹中未找到对应图片', 4000)
            self._load_timer.stop()

    # ---------------- async loading ----------------
    def _each_target_pane(self, folder_index):
        """遍历负责第 folder_index 个文件夹的画格。"""
        for pane in self.panes:
            if isinstance(pane, SplitComparePane):
                if folder_index in (0, 1):
                    yield pane
            elif pane.folder_index == folder_index:
                yield pane

    def _mark_loading(self, folder_index, on):
        for pane in self._each_target_pane(folder_index):
            pane.set_loading(on)

    def _clear_loading(self, folder_index):
        self._mark_loading(folder_index, False)

    def _apply_pane_image(self, folder_index, pixmap, path, note=None,
                          retry=None):
        """把加载结果应用到对应画格 (支持普通分屏与左右对比两种布局)。"""
        for pane in self._each_target_pane(folder_index):
            if isinstance(pane, SplitComparePane):
                if folder_index == 0:
                    pane.set_image(pixmap, path, note, retry)   # 左侧 A
                else:
                    pane.pixmap_b = pixmap            # 右侧 B
                    pane.path_b = path
                    pane.prap_vals_b = pane._prap_for(path, pixmap)
                    pane.update_freq()
                    pane.update()
            else:
                pane.set_image(pixmap, path, note, retry)

    def _make_retry(self, folder_index, path):
        """被内存保护跳过的分屏: 点击"加载"后忽略预算强制加载本屏。"""
        def do_retry():
            gen = self._load_gen
            self._pending += 1
            self._load_total = max(self._load_total, self._pending)
            self._load_timer.start()
            self._mark_loading(folder_index, True)
            self.statusBar().showMessage(
                f'正在强制加载 {path.name} ...')
            QThreadPool.globalInstance().start(
                _ImageLoadWorker(gen, folder_index, path, self._load_sig))
        return do_retry

    # ---------------- PRAP 分数 ----------------
    def _parse_prap_csv(self, path):
        """解析 PRAP CSV: dir,name,preBlur,noise,details,halo,blur,compression。

        返回 (主键索引, 文件名索引, 维度名列表, 行数)。
        """
        rows = None
        for enc in ('utf-8-sig', 'gbk'):
            try:
                with open(path, newline='', encoding=enc) as f:
                    rows = list(csv.reader(f))
                break
            except UnicodeDecodeError:
                continue
        if not rows:
            raise ValueError('无法读取 CSV 文件')
        header = [h.strip().lower() for h in rows[0] if h.strip()]
        if 'name' not in header or 'dir' not in header:
            raise ValueError('CSV 需包含 dir 和 name 列')
        idx = {h: i for i, h in enumerate(header)}
        dims = [h for h in header if h not in ('dir', 'name')]
        if not dims:
            raise ValueError('CSV 中没有数值列')
        by_key, by_name = {}, {}
        n = 0
        for r in rows[1:]:
            if len(r) < len(header):
                continue
            d = r[idx['dir']].strip().lower()
            nm = r[idx['name']].strip().lower()
            if not nm:
                continue
            vals = []
            for h in dims:
                try:
                    vals.append(float(r[idx[h]]))
                except ValueError:
                    vals.append(float('nan'))
            by_key[(d, nm)] = vals
            by_name.setdefault(nm, []).append((d, vals))
            n += 1
        return by_key, by_name, dims, n

    def _prap_lookup(self, path):
        """按 "所在文件夹名 + 文件名" 匹配; 文件夹名不在表中时退化为
        全表唯一文件名匹配 (避免跨文件夹同名图错配)。
        返回 (维度名列表, 数值列表) 或 None。"""
        if not self._prap_by_dir_name:
            return None
        p = Path(path)
        key = (p.parent.name.lower(), p.name.lower())
        row = self._prap_by_dir_name.get(key)
        if row is None:
            cands = self._prap_by_name.get(key[1])
            if cands and len(cands) == 1:
                row = cands[0][1]
        if row is None:
            return None
        return (self._prap_dims, row)

    def _refresh_prap_display(self):
        """PRAP 数据变化后, 重算当前已显示图片的分数文本。"""
        for pane in self.panes:
            if isinstance(pane, SplitComparePane):
                pane.prap_vals = pane._prap_for(pane.path, pane.pixmap)
                pane.prap_vals_b = pane._prap_for(pane.path_b, pane.pixmap_b)
            else:
                pane.prap_vals = pane._prap_for(pane.path, pane.pixmap)
            pane.update()

    def load_prap(self):
        """加载/重新选择/清除 PRAP 分数 CSV。"""
        if self._prap_path:
            msg = QMessageBox(self)
            msg.setWindowTitle('PRAP 分数')
            msg.setText(f'当前已加载:\n{self._prap_path}\n\n请选择操作:')
            b_re = msg.addButton('重新选择文件', QMessageBox.ActionRole)
            b_clear = msg.addButton('清除', QMessageBox.DestructiveRole)
            msg.addButton('取消', QMessageBox.RejectRole)
            msg.exec()
            clicked = msg.clickedButton()
            if clicked is b_clear:
                self._prap_by_dir_name = {}
                self._prap_by_name = {}
                self._prap_dims = []
                self._prap_path = ''
                self.btn_prap.setChecked(False)
                self._refresh_prap_display()
                self.statusBar().showMessage('已清除 PRAP 分数', 3000)
                return
            if clicked is not b_re:
                return
        start = str(self.settings.value('prapDir', '') or '')
        fn, _ = QFileDialog.getOpenFileName(
            self, '选择 PRAP 分数 CSV', start,
            'CSV 文件 (*.csv);;所有文件 (*)')
        if not fn:
            self.btn_prap.setChecked(bool(self._prap_path))
            return
        try:
            by_key, by_name, dims, n = self._parse_prap_csv(fn)
        except Exception as e:
            self.btn_prap.setChecked(bool(self._prap_path))
            QMessageBox.warning(self, 'PRAP 分数', f'CSV 解析失败:\n{e}')
            return
        self._prap_by_dir_name = by_key
        self._prap_by_name = by_name
        self._prap_dims = dims
        self._prap_path = fn
        self.settings.setValue('prapDir', str(Path(fn).parent))
        self.btn_prap.setChecked(True)
        self._refresh_prap_display()
        self.statusBar().showMessage(
            f'PRAP 分数已加载: {n} 条  ({", ".join(dims)})', 8000)

    def set_freq_mode(self, mode):
        """设置频域分析模式 (None/'dwt'/'dct'); 同一模式再次选择即关闭。"""
        if self.freq_mode == mode:
            mode = None
        prev = self.freq_mode
        self.freq_mode = mode
        if mode:
            self._freq_last_mode = mode
        self.act_dwt.setChecked(mode == 'dwt')
        self.act_dct.setChecked(mode == 'dct')
        if prev is not None and mode is not None and prev != mode:
            self._clear_freq_ref()      # 换了谱图类型, 旧参考失效
        for pane in self.panes:
            pane.set_freq_mode(mode)
        if mode is None and self._freq_ref_title:
            # 关闭频域: 只隐藏徽章, 保留参考 (同模式再次开启时恢复显示)
            for pane in self.panes:
                pane.l1_text = None
                pane.update()
        self._freq_timer.stop()
        names = {'dwt': '小波频谱 (Haar 2 级)', 'dct': 'DCT 频谱'}
        self.statusBar().showMessage(
            f'频域分析: {names[mode]}' if mode else '频域分析: 关', 3000)

    def _recalc_freq(self):
        """视口缩放/平移防抖结束后, 重算各分屏频域谱图。"""
        if self.freq_mode:
            for pane in self.panes:
                pane.update_freq()

    # ---------------- 参考频谱 L1 对比 ----------------
    def _set_freq_ref(self, pm, title):
        """把某分屏设为参考分屏, 其余分屏实时计算与它的 L1 差距。

        只记录参考分屏的标题, 不存静态快照 —— 每次计算时实时取
        参考分屏当前的谱图, 这样切换图片/缩放后参考自动跟随,
        参考分屏的 L1 永远为 0。
        """
        self._freq_ref_title = title
        for pane in self.panes:
            pane._freq_ref_clear = self._clear_freq_ref
        self._update_freq_l1()
        self.statusBar().showMessage(
            f'已设为参考频谱: {title}  (右键菜单可清除)', 5000)

    def _clear_freq_ref(self):
        """清除参考频谱, 隐藏所有 L1 徽章。"""
        self._freq_ref_title = ''
        for pane in self.panes:
            pane._freq_ref_clear = None
            pane.l1_text = None
            pane.update()

    def _update_freq_l1(self):
        """参考分屏存在时, 重算各分屏与其当前谱图的 L1 差距。

        每次都实时取参考分屏的谱图作基准 —— 切换图片后参考屏的谱图
        已重算, 其他屏随之更新, 参考屏恒为 0, 无需重新指定参考。
        """
        if not self._freq_ref_title:
            return
        ref_pane = None
        for pane in self.panes:
            if pane.title == self._freq_ref_title:
                ref_pane = pane
                break
        if ref_pane is None:
            self._clear_freq_ref()   # 参考分屏已被重建/移除
            return
        if ref_pane._freq_pm is None:
            # 参考屏谱图尚未就绪 (图片加载中): 全部显示占位
            for pane in self.panes:
                pane.l1_text = 'L1 --  SSIM --'
                pane.update()
            return
        ref_arr = self._gray_arr_of(ref_pane._freq_pm)
        if ref_arr is None:
            return
        for pane in self.panes:
            if pane._freq_pm is None:
                pane.l1_text = 'L1 --  SSIM --'
            elif pane is ref_pane:
                pane.l1_text = '★ 参考  L1 0.00  SSIM 1.00'
            else:
                res = self._compare_vs_ref(pane._freq_pm, ref_arr)
                if res is None:
                    pane.l1_text = 'L1 --  SSIM --'
                else:
                    l1, ssim = res
                    pane.l1_text = f'L1 {l1:.2f}  SSIM {ssim:.2f}'
            pane.update()

    def _gray_arr_of(self, pm):
        """谱图 QPixmap -> 灰度 float32 数组 (不缩放)。"""
        try:
            import numpy as np
            arr = gray_from_qimage(pm.toImage(), max_side=1 << 30)
            return None if arr is None else arr.astype(np.float32)
        except Exception:
            import traceback
            traceback.print_exc()
            return None

    def _compare_vs_ref(self, pm, ref_arr):
        """谱图 pm 与参考数组比较, 返回 (L1, SSIM)。

        各分屏谱图尺寸随视口不同, 先缩放到参考尺寸再逐像素比较。
        左上角低频区 (DWT 2 级的 LL2 象限 / DCT 的低频能量集中区)
        被屏蔽, 不参与两个指标的计算 —— 高频细节才是对比重点。
        任一指标失败返回 None。
        """
        if ref_arr is None or pm is None:
            return None
        try:
            import numpy as np
            img = pm.toImage().convertToFormat(QImage.Format_Grayscale8)
            img = img.scaled(ref_arr.shape[1], ref_arr.shape[0],
                             Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            arr = gray_from_qimage(img, max_side=1 << 30)
            if arr is None:
                return None
            a = arr.astype(np.float32)
            mask = _lowfreq_mask(a.shape)
            if not mask.any():
                return None
            l1 = float(np.mean(np.abs(a - ref_arr)[mask]))
            ssim_map = _ssim_map(a, ref_arr)
            ssim = float(np.clip(np.mean(ssim_map[mask]), -1.0, 1.0))
            return (l1, ssim)
        except Exception:
            import traceback
            traceback.print_exc()
            return None

    def _on_image_loaded(self, gen, folder_index, img, path_str):
        """后台解码完成 (主线程): 过期代数直接丢弃。"""
        if gen != self._load_gen:
            return
        pm = QPixmap.fromImage(img) if img is not None else None
        self._pending = max(0, self._pending - 1)
        self._clear_loading(folder_index)
        self._apply_pane_image(folder_index, pm,
                               Path(path_str) if path_str else None)
        # 参考分辨率 = 本批最大宽/高, 渐进更新 (HR 通常最后加载完)
        if pm is not None:
            self._load_any = True
            self._ref_w_seen = max(self._ref_w_seen, pm.width())
            self._ref_h_seen = max(self._ref_h_seen, pm.height())
            for pane in self.panes:
                pane.set_reference(self._ref_w_seen, self._ref_h_seen)
            # 参考尺寸变化 → 图像矩形变化, 已算好的谱图会错位;
            # 防抖后统一重算 (等本批图片基本到齐, 避免逐张重复计算)
            if self.freq_mode:
                self._freq_timer.start()
        done = self._pending == 0
        if done:
            self._load_timer.stop()
            n = self._load_total
            pos = getattr(self, '_load_pos', '')
            if self._load_any:
                msg = f'{self._load_stem} {pos} 加载完成 ({n}/{n})'
                if getattr(self, '_mem_warn', ''):
                    msg += f'  |  {self._mem_warn}'
                self.statusBar().showMessage(msg, 8000)
            else:
                self.statusBar().showMessage(
                    f'{self._load_stem} {pos}: 未找到可加载的图片', 4000)
            # 首次载入: 图片就绪后自动适配居中 (保留重试机制)
            if self._first_image_load and self._load_any:
                QTimer.singleShot(0, self._apply_first_fit)

    def _tick_loading(self):
        """角标计时刷新 (每 200ms), 状态栏同步进度。"""
        n, total = self._load_total - self._pending, self._load_total
        if self._pending:
            msg = (f'正在加载 {self._load_stem} {self._load_pos} '
                   f'({n}/{total}) ...')
            if getattr(self, '_mem_warn', ''):
                msg += f'  |  {self._mem_warn}'
            self.statusBar().showMessage(msg)
        for pane in self.panes:
            if pane._loading_t0 is not None:
                pane.update()

    def _step(self, delta):
        n = self.file_list.count()
        if n == 0:
            return
        row = self.file_list.currentRow()
        row = clamp(row + delta, 0, n - 1) if row >= 0 else (0 if delta > 0 else n - 1)
        self.file_list.setCurrentRow(row)

    def next_file(self):
        self._step(1)

    def prev_file(self):
        self._step(-1)

    # ---------------- panes ----------------
    def rebuild_panes(self):
        self.update_split_button()        # 勾选数≠2 时强制退出单屏对比
        # 清空旧分屏
        for pane in self.panes:
            pane.viewChanged.disconnect(self.on_view_changed)
            pane.hoverMoved.disconnect(self.on_hover_moved)
            self.pane_layout.removeWidget(pane)
            pane.deleteLater()
        self.panes.clear()
        while self.pane_layout.count():
            it = self.pane_layout.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        folders_all = self.active_folders()
        folders = folders_all[:MAX_PANES]
        if len(folders_all) > MAX_PANES:
            self.statusBar().showMessage(
                f'勾选了 {len(folders_all)} 个文件夹，只显示前 {MAX_PANES} 个分屏'
                f'（多余: {", ".join(Path(f).name for f in folders_all[MAX_PANES:])}）')
        n = len(folders)
        # 清掉旧布局残留的行列拉伸, 否则减少分屏后空列/空行仍占空间 (4 分屏填不满窗口)
        for c in range(self.pane_layout.columnCount()):
            self.pane_layout.setColumnStretch(c, 0)
        for r in range(self.pane_layout.rowCount()):
            self.pane_layout.setRowStretch(r, 0)

        if self.split_mode and n == 2:
            # 左右单屏对比: 一块画布, 中间可拖动分割线
            pane = SplitComparePane(Path(folders[0]).name,
                                    Path(folders[1]).name,
                                    self.shared, self.pane_host)
            pane.folder_index = 0
            pane.prap_lookup = self._prap_lookup
            pane._freq_ref_cb = self._set_freq_ref
            pane._freq_changed_cb = self._update_freq_l1
            if self._freq_ref_title:
                pane._freq_ref_clear = self._clear_freq_ref
            if self.freq_mode:
                pane.set_freq_mode(self.freq_mode)
            pane.viewChanged.connect(self.on_view_changed)
            pane.hoverMoved.connect(self.on_hover_moved)
            self.panes.append(pane)
            self.pane_layout.addWidget(pane, 0, 0)
            self.pane_layout.setColumnStretch(0, 1)
            self.pane_layout.setRowStretch(0, 1)
        else:
            for i, folder in enumerate(folders):
                pane = ImagePane(Path(folder).name, self.shared, self.pane_host)
                pane.folder_index = i
                pane.prap_lookup = self._prap_lookup
                pane._freq_ref_cb = self._set_freq_ref
                pane._freq_changed_cb = self._update_freq_l1
                if self._freq_ref_title:
                    pane._freq_ref_clear = self._clear_freq_ref
                if self.freq_mode:
                    pane.set_freq_mode(self.freq_mode)
                pane.viewChanged.connect(self.on_view_changed)
                pane.hoverMoved.connect(self.on_hover_moved)
                self.panes.append(pane)
            if n:
                cols = max(1, math.ceil(math.sqrt(n)))
                rows = math.ceil(n / cols)
                for i, pane in enumerate(self.panes):
                    r, c = divmod(i, cols)
                    self.pane_layout.addWidget(pane, r, c)
                for c in range(cols):
                    self.pane_layout.setColumnStretch(c, 1)
                for r in range(rows):
                    self.pane_layout.setRowStretch(r, 1)
        # 重新载入当前文件 (清掉去重标记, 强制重放)
        self._load_stem = ''
        if self.current_file:
            cur = self.file_list.findItems(
                self.current_file, Qt.MatchExactly)
            if cur:
                self.on_file_selected(cur[0], None)
        else:
            self.on_file_selected(None, None)

    # ---------------- sync / zoom ----------------
    def on_view_changed(self):
        for pane in self.panes:
            pane.update()
        # 频域分析开启时, 视口变化 → 防抖后按新视口内容重算谱图
        if self.freq_mode:
            self._freq_timer.start()

    def on_hover_moved(self, ref):
        """某个分屏内鼠标移动 → 其他分屏在对应内容点画指示标记。

        - 鼠标所在的本屏不画 (那里有真实光标, 画了反而挡视野)
        - 左右单屏对比模式整屏只有一块画布, 完全不需要准星
        """
        if ref is None or self.split_mode:
            for pane in self.panes:
                pane.set_hover(None)
            return
        src = self.sender()
        for pane in self.panes:
            if pane is not src:
                pane.set_hover(ref)

    def apply_fit(self):
        if self.panes:
            self.panes[0].fit(padding=8)

    def _apply_first_fit(self):
        """首次载入的自动居中: 图片就绪才执行, 否则下一拍重试。"""
        if not self._first_image_load:
            return
        for pane in self.panes:
            ready = (pane.pixmap is not None
                     or getattr(pane, 'pixmap_b', None) is not None)
            if ready and pane._ref_size() != (0, 0):
                self._first_image_load = False
                pane.fit(padding=8)
                return
        QTimer.singleShot(0, self._apply_first_fit)   # 还没就绪, 下一拍再试

    def apply_100(self):
        if self.panes:
            self.panes[0].zoom_100()


# ---------------------------------------------------------------- main
def resource_path(rel):
    """兼容源码运行与 PyInstaller onefile (sys._MEIPASS)。"""
    base = getattr(sys, '_MEIPASS', None)
    if base:
        return Path(base) / rel
    return Path(__file__).resolve().parent / rel


def main():
    # 设置 AppUserModelID, 让任务栏图标显示自己的图标而不是 pythonw 的
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            'ArcVideo.ImageCompare.1')
    except Exception:
        pass
    app = QApplication(sys.argv)
    app.setApplicationName('ImageCompare')
    app.setStyle('Fusion')          # 统一基线风格, QSS 覆盖出现代观感
    app.setStyleSheet(MODERN_QSS)
    for name in ('icon.ico', 'icon.png'):
        p = resource_path(name)
        if p.exists():
            app.setWindowIcon(QIcon(str(p)))
            break
    win = CompareWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
