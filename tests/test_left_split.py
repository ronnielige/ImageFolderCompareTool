# -*- coding: utf-8 -*-
"""左栏垂直分割线测试: 文件夹列表/图片列表之间可拖动调整高度, 并持久化。"""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QSplitter
import image_compare as ic

app = QApplication.instance() or QApplication(sys.argv)

win = ic.CompareWindow()
win.show()
app.processEvents()

# ---- 1. 存在垂直 splitter, 上=文件夹组, 下=图片组 ----
sp = win.left_splitter
assert isinstance(sp, QSplitter) and sp.orientation() == Qt.Vertical
assert sp.count() == 2
assert sp.widget(0) is win.folder_list.parentWidget(), '上组应含文件夹列表'
assert sp.widget(1) is win.file_list.parentWidget(), '下组应含图片列表'
assert not sp.childrenCollapsible(), '不允许完全折叠'
print('1. 左栏垂直 splitter 存在且结构正确 OK')

# ---- 2. 拖动 (setSizes) 后文件夹列表变矮 / 图片列表变高 ----
win.resize(600, 900)
app.processEvents()
h0 = win.folder_list.height()
f0 = win.file_list.height()
sp.setSizes([120, 600])
app.processEvents()
assert win.folder_list.height() < h0 - 50, '文件夹列表应变矮: %d -> %d' % (h0, win.folder_list.height())
assert win.file_list.height() > f0 + 50, '图片列表应变高: %d -> %d' % (f0, win.file_list.height())
print('2. 拖动分隔线调整高度 OK (%d/%d -> %d/%d)' %
      (h0, f0, win.folder_list.height(), win.file_list.height()))

# ---- 3. 关闭时保存高度, 重启恢复 ----
win.close()
app.processEvents()
saved = win.settings.value('leftSplitSizes')
assert saved, 'closeEvent 应保存 leftSplitSizes: %r' % saved
print('3. 关闭保存高度 OK (saved=%s)' % saved)

win2 = ic.CompareWindow()
win2.show()
app.processEvents()
try:
    s2 = [int(v) for v in saved]
    got = win2.left_splitter.sizes()
    # 数值可能有 ±5px 事件循环误差, 宽容比较
    assert abs(got[0] - s2[0]) <= 5 and abs(got[1] - s2[1]) <= 5, \
        '重启应恢复拖动后高度: 期望 %s, 实际 %s' % (s2, got)
    print('4. 重启恢复高度 OK (%s)' % got)
finally:
    win2.settings.remove('leftSplitSizes')
    win2.close()

print('\nALL OK')
