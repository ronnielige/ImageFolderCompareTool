# -*- coding: utf-8 -*-
"""v22.8 验证: 默认窗口下左栏 2x2 按钮文字完整显示。

回归背景: 左栏默认 ~200px, "添加文件夹/自动发现子目录" 同行被截断。
修复: 按钮最小宽 = 文字完整宽; 左栏最小宽按按钮 sizeHint 总和计算;
横向 splitter 默认左栏 230px, 存档仅用户拖过才生效。
"""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QPushButton
import image_compare as ic

app = QApplication.instance() or QApplication(sys.argv)

win = ic.CompareWindow()
win.settings.remove('splitterSizes')     # 清掉历史存档, 验证新默认
win.settings.remove('splitterHasUser')
win.show()
app.processEvents()

# ---- 1. 四个按钮宽度 >= 文字完整宽度 (不截断) ----
btns = {}
for b in win.left_panel.findChildren(QPushButton):
    if b.text() in ('添加文件夹', '自动发现子目录', '刷新 (F5)', '清空'):
        btns[b.text()] = b
assert len(btns) == 4, '左栏按钮缺失: %s' % list(btns)
for t, b in btns.items():
    assert b.width() >= b.sizeHint().width() - 1, \
        '按钮 "%s" 被截断: w=%d < sizeHint=%d' % (t, b.width(), b.sizeHint().width())
print('1. 四个按钮文字完整显示 OK:', {t: b.width() for t, b in btns.items()})

# ---- 2. 左栏宽度足够容纳一行两个按钮 ----
lw = win.splitter.sizes()[0]
need = (btns['添加文件夹'].sizeHint().width()
        + btns['自动发现子目录'].sizeHint().width() + 3 + 16)
assert lw >= need, '左栏 %d < 按钮 need %d' % (lw, need)
print('2. 左栏宽 %d >= 需要 %d OK' % (lw, need))

# ---- 3. 旧版无标记存档被忽略 (默认 230 生效) ----
assert not win.settings.value('splitterHasUser')
assert lw >= 220, '默认左栏宽应 ~230, 实际 %d' % lw
print('3. 旧存档忽略, 新默认左栏宽生效 OK')

# ---- 4. 用户拖过才保存 + 重启恢复 ----
win.splitter.setSizes([300, 1200])
win.splitter.splitterMoved.emit(300, 1)
assert win._sp_user_moved
win.close()
app.processEvents()
saved = win.settings.value('splitterSizes')
assert saved, '拖动后应保存 splitterSizes'
assert win.settings.value('splitterHasUser')
win2 = ic.CompareWindow()
win2.show()
app.processEvents()
try:
    got = win2.splitter.sizes()
    assert abs(got[0] - 300) <= 5, '重启应恢复拖动宽度: %s' % got
    print('4. 用户拖动宽度持久化+恢复 OK (%s)' % got)
finally:
    win2.settings.remove('splitterSizes')
    win2.settings.remove('splitterHasUser')
    win2.close()

print('\nALL OK')
