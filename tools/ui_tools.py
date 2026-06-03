"""桌面 UI 透视与操控 —— uiautomation 透视 + pyautogui 模拟。

提供窗口 UI 控件扫描、点击、文本输入、键盘鼠标模拟等能力。
"""
import json
import time
import logging
import pyautogui
import pyperclip

from core.shared_state import RuntimeContext

logger = logging.getLogger(__name__)
_ctx = RuntimeContext.get()


# ── 窗口 UI 透视 ────────────────────────────────────────────

def inspect_window_ui(keyword: str):
    try:
        if _ctx.cancel_token and _ctx.cancel_token.get("cancel"):
            return json.dumps({"status": "error", "message": "操作被用户取消"})
        import uiautomation as auto
        from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout

        def _scan():
            import ctypes
            ctypes.windll.ole32.CoInitialize(None)
            try:
                auto.uiautomation.SetGlobalSearchTimeout(2)
                target_win = next(
                    (w for w in auto.GetRootControl().GetChildren()
                     if w.ControlType == auto.ControlType.WindowControl
                     and keyword.lower() in w.Name.lower()),
                    None
                )
                if not target_win:
                    return None
                target_win.SetActive()
                time.sleep(0.5)
                elements = [
                    f"[{c.ControlTypeName}] {c.Name}"
                    for c, _ in auto.WalkControl(target_win, maxDepth=5)
                    if c.Name and c.ControlType in [
                        auto.ControlType.ButtonControl,
                        auto.ControlType.EditControl,
                        auto.ControlType.MenuItemControl,
                        auto.ControlType.ListItemControl,
                        auto.ControlType.TabItemControl
                    ]
                ]
                return (target_win.Name, elements)
            finally:
                ctypes.windll.ole32.CoUninitialize()

        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(_scan)
            result = future.result(timeout=15)

        if result is None:
            return json.dumps({"status": "error", "message": f"未找到窗口【{keyword}】"})
        win_name, ui_elements = result
        if not ui_elements:
            return json.dumps({"status": "error", "message": "窗口不支持UI自动化扫描（该应用可能使用了自绘UI，无法通过控件树操控）。请改用 pyautogui 模拟键盘快捷键操作，或告知主人此应用无法自动点击。"})
        return json.dumps(
            {"status": "success", "window_name": win_name,
             "interactive_elements": list(dict.fromkeys(ui_elements))[:50]},
            ensure_ascii=False
        )
    except FutureTimeout:
        return json.dumps({"status": "error", "message": "窗口扫描超时（15秒），微信可能未响应，请重试"})
    except Exception as e:
        return json.dumps({"status": "error", "message": f"扫描失败: {str(e)}"})


def operate_window_ui(keyword: str, element_name: str, action: str = "click", text_value: str = ""):
    try:
        if _ctx.cancel_token and _ctx.cancel_token.get("cancel"):
            return json.dumps({"status": "error", "message": "操作被用户取消"})
        import uiautomation as auto
        from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout

        def _operate():
            import ctypes
            ctypes.windll.ole32.CoInitialize(None)
            try:
                auto.uiautomation.SetGlobalSearchTimeout(3)
                target_win = next(
                    (w for w in auto.GetRootControl().GetChildren()
                     if w.ControlType == auto.ControlType.WindowControl
                     and keyword.lower() in w.Name.lower()),
                    None
                )
                if not target_win:
                    return ("找不到窗口", None)
                target_win.SetActive()
                time.sleep(0.5)
                target_control = next(
                    (c for c, _ in auto.WalkControl(target_win, maxDepth=6)
                     if c.Name and element_name.lower() in c.Name.lower()),
                    None
                )
                if not target_control:
                    return ("未找到元素", None)
                if action == "click":
                    target_control.Click(simulateMove=False)
                elif action == "write":
                    if target_control.ControlType == auto.ControlType.EditControl:
                        target_control.GetValuePattern().SetValue(text_value)
                    else:
                        target_control.Click()
                        _saved = pyperclip.paste()
                        try:
                            pyperclip.copy(text_value)
                            time.sleep(0.2)
                            pyautogui.hotkey('ctrl', 'v')
                        finally:
                            pyperclip.copy(_saved)
                return ("ok", None)
            finally:
                ctypes.windll.ole32.CoUninitialize()

        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(_operate)
            msg, _ = future.result(timeout=15)

        if msg == "找不到窗口":
            return json.dumps({"status": "error", "message": f"找不到窗口【{keyword}】"})
        if msg == "未找到元素":
            return json.dumps({"status": "error", "message": f"未找到元素【{element_name}】"})
        return json.dumps({"status": "success", "message": f"已{action} {element_name}"})
    except FutureTimeout:
        return json.dumps({"status": "error", "message": "窗口操作超时（15秒），请重试"})
    except Exception as e:
        return json.dumps({"status": "error", "message": f"操作失败: {str(e)}"})


# ── 键盘模拟 ────────────────────────────────────────────────

def press_keys(keys: str, delay: float = 0.5):
    """模拟键盘按键。用于无法通过 UI 控件操控的应用（如微信）。
    支持单键（'enter', 'tab', 'escape', 'space', 'backspace', 'up', 'down', 'left', 'right'）
    和组合键（'ctrl+v', 'ctrl+c', 'ctrl+a', 'alt+f4', 'ctrl+shift+s', 'win+r' 等）。
    """
    try:
        time.sleep(delay)
        if '+' in keys:
            parts = keys.split('+')
            pyautogui.hotkey(*parts)
        else:
            pyautogui.press(keys)
        return json.dumps({"status": "success", "message": f"已执行按键: {keys}"})
    except Exception as e:
        return json.dumps({"status": "error", "message": f"按键失败: {str(e)}"})


def type_text(text: str):
    """在当前位置逐字输入文本（用 pyautogui 模拟键盘，支持中文）"""
    try:
        _saved = pyperclip.paste()
        try:
            pyperclip.copy(text)
            time.sleep(0.2)
            pyautogui.hotkey('ctrl', 'v')
        finally:
            pyperclip.copy(_saved)
        return json.dumps({"status": "success", "message": "文本已输入"})
    except Exception as e:
        return json.dumps({"status": "error", "message": f"输入失败: {str(e)}"})


# ── 鼠标模拟 ────────────────────────────────────────────────

def click_mouse(clicks: int = 1, button: str = 'left'):
    """在当前鼠标位置执行点击操作"""
    try:
        pyautogui.click(clicks=clicks, button=button)
        return json.dumps({"status": "success", "message": f"已在当前位置{button}键点击{clicks}次"})
    except Exception as e:
        return json.dumps({"status": "error", "message": f"点击失败: {str(e)}"})


def scroll_mouse(clicks: int = -1):
    """滚动鼠标滚轮（正数=上滚，负数=下滚）"""
    try:
        pyautogui.scroll(clicks)
        return json.dumps({"status": "success", "message": f"已滚动 {clicks} 步"})
    except Exception as e:
        return json.dumps({"status": "error", "message": f"滚动失败: {str(e)}"})
