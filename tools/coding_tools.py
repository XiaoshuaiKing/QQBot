"""VSCode / Claude 插件联动工具。"""
import os
import json
import time
import logging
import subprocess
import shutil
import winreg
import re

logger = logging.getLogger(__name__)

def _get_vscode_path():
    """全网追踪 VS Code 真实 exe 路径（仅用于预热冷启动）"""
    cmd_path = shutil.which("code")
    if cmd_path:
        exe_path = os.path.normpath(os.path.join(os.path.dirname(cmd_path), "..", "Code.exe"))
        if os.path.exists(exe_path): return exe_path
    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"vscode\shell\open\command") as key:
            cmd = winreg.QueryValue(key, None)
            match = re.search(r'"([^"]*Code\.exe)"', cmd, re.IGNORECASE)
            if match and os.path.exists(match.group(1)): return match.group(1)
    except Exception: pass
    for d in ["C", "D", "E"]:
        for p in [f"{d}:\\Program Files\\Microsoft VS Code\\Code.exe", f"{d}:\\Program Files (x86)\\Microsoft VS Code\\Code.exe", f"{d}:\\Software\\Microsoft VS Code\\Code.exe"]:
            if os.path.exists(p): return p
    user_path = os.path.expanduser(r"~\AppData\Local\Programs\Microsoft VS Code\Code.exe")
    if os.path.exists(user_path): return user_path
    return None

def call_vscode_claude(task: str):
    """🌟 终极万能物理外挂（连续对话版：防抢焦点强化）"""
    try:
        import pyperclip
        import pyautogui
        import ctypes
        import time

        # 1. 强行把 VS Code 拽到最前
        user32 = ctypes.windll.user32
        found_hwnd = 0
        def force_focus(hwnd, extra):
            nonlocal found_hwnd
            if user32.IsWindowVisible(hwnd):
                length = user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buff = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buff, length + 1)
                    title = buff.value
                    if "Visual Studio Code" in title or "Trae" in title:
                        found_hwnd = hwnd
                        return False
            return True
        user32.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)(force_focus), 0)

        if found_hwnd:
            pyautogui.press('alt')
            time.sleep(0.1)
            if user32.IsIconic(found_hwnd):
                user32.ShowWindow(found_hwnd, 9)
            else:
                user32.ShowWindow(found_hwnd, 5)
            user32.SetForegroundWindow(found_hwnd)
            time.sleep(0.8) 
        else:
            return json.dumps({"status": "error", "message": "未找到运行中的 VS Code 窗口"})

        # 🌟 新增防弹机制：连按 3 次 Esc，关掉任何可能干扰的悬浮窗、代码提示框
        pyautogui.press('esc', presses=3, interval=0.1)
        time.sleep(0.3)

        # 2. 模拟人手操作：打开命令面板
        pyautogui.press('f1')
        time.sleep(0.8) # 给命令面板弹出的时间

        # 3. 强行聚焦当前会话
        _saved = pyperclip.paste()
        try:
            pyperclip.copy("Claude Code: Focus input")
            pyautogui.hotkey('ctrl', 'v')
            time.sleep(0.5)
            pyautogui.press('enter')
            
            # 🌟 核心修复：大幅增加等待时间！
            # 插件面板加载并抢夺系统焦点需要时间，给足 2.5 秒，绝不会再把焦点漏给代码编辑器！
            time.sleep(2.5) 

            # 4. 投喂真正的任务并执行
            pyperclip.copy(task)
            pyautogui.hotkey('ctrl', 'v')
            time.sleep(0.5)
            pyautogui.press('enter')
        finally:
            pyperclip.copy(_saved)

        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"🚀 已向 Claude 投递任务: {task[:60]}...")
        return json.dumps({"status": "success", "message": "任务已投递，Claude 正在干活"})
    except Exception as e:
        return json.dumps({"status": "error", "message": f"投递失败: {str(e)}"})

def prewarm_vscode():
    """提前唤醒 VS Code（利用注册表精准定位）"""
    try:
        vscode_path = _get_vscode_path()
        if vscode_path:
            subprocess.Popen([vscode_path], shell=False)
            logger.info("🚀 操作模式启动，已精准唤醒 VS Code")
    except Exception as e:
        logger.warning(f"唤醒 VS Code 失败: {e}")

