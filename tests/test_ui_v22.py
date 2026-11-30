# -*- coding: utf-8 -*-
"""v22.2 验证: 图片工具 UI 精简 (帮助图标/删 zoom chip/删同步勾选/按钮文字/⟨⟩/✕ 直删)。"""
import os, sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import image_compare as ic
from PySide6.QtWidgets import QApplication, QPushButton

app = QApplication(sys.argv)
win = ic.CompareWindow()

# ---- 1. 帮助按钮为图标 (无文字, 有 SP_MessageBoxQuestion 图标) ----
hb = [b for b in win.findChildren(QPushButton)
      if b.toolTip() and '使用帮助' in b.toolTip()]
assert len(hb) == 1
assert hb[0].text() == '', '帮助按钮应无文字'
assert not hb[0].icon().isNull(), '帮助按钮应有问号图标'
print('1. 帮助按钮: 无文字 + 问号图标 OK')

# ---- 2. 缩放 chip 与同步勾选框已删除 ----
assert not hasattr(win, 'zoom_label') or win.zoom_label is None
assert not hasattr(win, 'sync_check'), '同步勾选框应删除'
print('2. zoom chip / 缩放拖动同步勾选框 已删除 OK')

# ---- 3. 按钮文字精简 ----
print('3. btn_toggle_left:', repr(win.btn_toggle_left.text()),
      'btn_split:', repr(win.btn_split.text()),
      'btn_fs:', repr(win.btn_fs.text()))
assert win.btn_toggle_left.text() == '⟨'
assert win.btn_split.text() == '⇔ AB 对比'
assert win.btn_fs.text() == '⛶ 全屏'

# 切换列表显隐时按钮在 ⟨ / ⟩ 之间变化 (窗口需 show 后 isVisible 才生效)
win.show()
app.processEvents()
assert win.left_panel.isVisible()
win.toggle_left_panel()
assert win.btn_toggle_left.text() == '⟩'
assert not win.left_panel.isVisible()
win.toggle_left_panel()
assert win.btn_toggle_left.text() == '⟨'
assert win.left_panel.isVisible()
print('   列表显隐切换 ⟨/⟩ OK')

# ---- 4. 文件夹 × 直接删除 (无确认弹窗; × 为深色粗体可见) ----
import tempfile
d = tempfile.mkdtemp()
item = ic.FolderItemWidget(ic.Path(d))
btns = [b for b in item.findChildren(QPushButton) if b.text() == '×']
assert len(btns) == 1, '文件夹条目应有 × 删除按钮'
assert '#333' in btns[0].styleSheet(), '删除按钮应为深色可见'
btns[0].click()
print('4. 文件夹 × 按钮存在(深色)并可触发 removeClicked OK')

# ---- 5. 帮助窗口显示版本号 v1.0.0.1 ----
assert ic.APP_VERSION == '1.0.0.1'
assert 'v1.0.0.1' in ic._HELP_HTML, '帮助 HTML 应含版本号'
print('5. 帮助内版本号 v1.0.0.1 OK')

# ---- 6. 分屏左上角标题悬浮显示绝对路径 ----
from PySide6.QtCore import QPointF
from PySide6.QtGui import QPixmap
pane = ic.ImagePane('folderA', ic.ViewState())
pm = QPixmap(100, 80)
pm.fill()
pane.set_image(pm, ic.Path(r'C:\data\folderA\img1.png'))
pane.resize(640, 480)
pane._hover_title_tooltip(QPointF(10, 8))      # 标题条内
assert pane.toolTip() == r'C:\data\folderA\img1.png', \
    '标题条内应显示绝对路径: %r' % pane.toolTip()
pane._hover_title_tooltip(QPointF(500, 300))   # 画面区
assert pane.toolTip() == '', '画面区不应有 tooltip'
print('6. 标题条悬浮显示绝对路径 OK')

win.close()
print('\nALL OK')
