# -*- coding: utf-8 -*-
"""左栏垂直分割线测试: 文件夹列表/图片列表之间可拖动调整高度, 并持久化。

v22.7: 默认比例 35/65 -> 45/55; 仅用户拖动过才持久化 (带 leftSplitHasUser
标记), 旧版无脑保存的默认值不再覆盖新默认。
"""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QSplitter
import image_compare as ic

app = QApplication.instance() or QApplication(sys.argv)

win = ic.CompareWindow()
# 清掉历史存档, 从干净状态验证默认比例
win.settings.remove('leftSplitSizes')
win.settings.remove('leftSplitHasUser')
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

# ---- 2. 默认比例 45/55 ----
sz = sp.sizes()
ratio = sz[0] / max(1, sz[0] + sz[1])
assert abs(ratio - 0.45) <= 0.02, '默认比例应为 45%%, 实际 %.3f (%s)' % (ratio, sz)
print('2. 默认比例 45/55 OK (%s, %.3f)' % (sz, ratio))

# ---- 3. 拖动 (setSizes) 后文件夹列表变矮 / 图片列表变高 ----
win.resize(600, 900)
app.processEvents()
h0 = win.folder_list.height()
f0 = win.file_list.height()
sp.setSizes([120, 600])
app.processEvents()
assert win.folder_list.height() < h0 - 50, '文件夹列表应变矮: %d -> %d' % (h0, win.folder_list.height())
assert win.file_list.height() > f0 + 50, '图片列表应变高: %d -> %d' % (f0, win.file_list.height())
print('3. 拖动分隔线调整高度 OK (%d/%d -> %d/%d)' %
      (h0, f0, win.folder_list.height(), win.file_list.height()))

# ---- 4. 未拖动就关闭: 不保存存档, 下次启动仍用新默认 ----
assert not win._ls_user_moved
win.close()
app.processEvents()
assert not win.settings.value('leftSplitSizes'), '未拖动不应保存 leftSplitSizes'
assert not win.settings.value('leftSplitHasUser')
print('4. 未拖动关闭不保存存档 OK')

# ---- 5. 用户拖动后关闭: 保存 + 打标记, 重启恢复 ----
win3 = ic.CompareWindow()
win3.show()
app.processEvents()
win3.left_splitter.setSizes([120, 600])
win3.left_splitter.splitterMoved.emit(120, 1)   # 模拟用户拖动(程序 setSizes 不发此信号)
assert win3._ls_user_moved
win3.close()
app.processEvents()
saved = win3.settings.value('leftSplitSizes')
assert saved, '拖动后 closeEvent 应保存 leftSplitSizes'
assert win3.settings.value('leftSplitHasUser'), '拖动后应打 leftSplitHasUser 标记'
print('5. 拖动后关闭保存 OK (saved=%s)' % saved)

win2 = ic.CompareWindow()
win2.show()
app.processEvents()
try:
    s2 = [int(v) for v in saved]
    got = win2.left_splitter.sizes()
    # 数值可能有 ±5px 事件循环误差, 宽容比较
    assert abs(got[0] - s2[0]) <= 5 and abs(got[1] - s2[1]) <= 5, \
        '重启应恢复拖动后高度: 期望 %s, 实际 %s' % (s2, got)
    print('6. 重启恢复用户拖动高度 OK (%s)' % got)
finally:
    win2.settings.remove('leftSplitSizes')
    win2.settings.remove('leftSplitHasUser')
    win2.close()

print('\nALL OK')
