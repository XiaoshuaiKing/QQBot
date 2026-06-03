# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = [('README.md', '.'), ('用户手册.md', '.')]
binaries = []

# 🌟 核心修改区：更新了全部新架构的隐式导入模块，并移除了已废弃的模块
hiddenimports = [
    # 第三方核心依赖
    'pyautogui', 'pyscreeze', 'pyperclip', 'psutil', 
    'PIL', 'PIL._tkinter_finder', 'PIL.Image', 'PIL.ImageGrab', 
    'aiohttp', 'openai', 'botpy', 'dotenv', 'playwright',
    'uiautomation', 'easyocr', 'cv2', 'numpy',
    'json', 'logging', 'asyncio',
    
    # 你的项目新架构模块 (必须全量声明，防止 PyInstaller 漏打)
    'bot.qq_handler', 
    'bot.msg_parser',
    'core.config', 
    'core.react_loop', 
    'core.session', 
    'core.shared_state',
    'tools.tool_registry', 
    'tools.decorators', 
    'tools.file_cache',
    'tools.os_tools', 
    'tools.web_tools', 
    'tools.ui_tools', 
    'tools.coding_tools'
]

tmp_ret = collect_all('playwright')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['app_launcher.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='冒险王管家',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='冒险王管家',
)