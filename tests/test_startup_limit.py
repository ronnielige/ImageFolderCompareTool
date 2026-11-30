# -*- coding: utf-8 -*-
"""启动/添加自动勾选上限 4 分屏测试:
1. 恢复历史记录 (6 个勾选) 只自动勾选前 4 个
2. _add_folder 单独添加时超过额度不自动勾选
3. 上限常量与提示逻辑
"""
import os, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication
import image_compare as ic

assert ic.STARTUP_MAX_CHECKED == 4, '启动自动勾选上限应为 4'

app = QApplication.instance() or QApplication(sys.argv)

# 准备 6 个真实文件夹 (含一张同名图片)
tmp = tempfile.mkdtemp()
dirs = []
for i in range(6):
    d = os.path.join(tmp, 'sub%d' % i)
    os.makedirs(d)
    with open(os.path.join(d, 'img.png'), 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n')
    dirs.append(d)

win = ic.CompareWindow()

# ---- 1. 模拟历史记录 6 个全勾选, 恢复时只自动勾选前 4 ----
win.settings.setValue('folderPaths', dirs)
win.settings.setValue('checkedFolders', dirs)
win._restore_or_autodiscover()
app.processEvents()
checked = [i for i, (p, w) in enumerate(win.folders) if w.checkbox.isChecked()]
assert len(win.folders) == 6, '应恢复 6 个文件夹'
assert checked == [0, 1, 2, 3], '启动只应自动勾选前 4 个: %s' % checked
print('1. 历史勾选 6 个, 启动只自动勾选前 4 OK')

# ---- 2. 已勾满 4 时, add_folders 的额度公式应为 0 (新文件夹不再自动勾选) ----
assert len(win.active_folders()) == 4
budget = max(0, ic.STARTUP_MAX_CHECKED - len(win.active_folders()))
assert budget == 0, '勾满 4 个后额度应为 0: %s' % budget
print('2. 勾满 4 个后自动勾选额度为 0 OK')

# ---- 2b. 额度内 (勾选 3 个) 时 budget=1, 添加 2 个只勾第 1 个 ----
win.folders[3][1].checkbox.setChecked(False)   # 变成 3 个勾选
app.processEvents()
budget = max(0, ic.STARTUP_MAX_CHECKED - len(win.active_folders()))
assert budget == 1, '勾选 3 个后额度应为 1: %s' % budget
new_d = ic.Path(os.path.join(tmp, 'extra1'))
win._add_folder(new_d, checked=(budget > 0), quiet=True)
w1 = win.folders[-1][1]
budget2 = max(0, ic.STARTUP_MAX_CHECKED - len(win.active_folders()))
win._add_folder(ic.Path(os.path.join(tmp, 'extra2')), checked=(budget2 > 0), quiet=True)
w2 = win.folders[-1][1]
assert w1.checkbox.isChecked() and not w2.checkbox.isChecked(), \
    '额度内只应自动勾选第一个新文件夹'
print('2b. 添加 2 个只自动勾选第 1 个 OK')

# ---- 3. 清空后添加 1 个仍自动勾选 (额度充足) ----
win.clear_folders()
win._add_folder(ic.Path(dirs[0]), checked=True, quiet=True)
assert win.folders[0][1].checkbox.isChecked()
print('3. 额度内添加自动勾选 OK')

win.close()
# 清理 QSettings, 不污染用户配置
win2 = ic.CompareWindow()
win2.settings.clear()
win2.close()
print('\nALL OK')
