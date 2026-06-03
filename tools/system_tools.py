"""向后兼容重导出：所有系统工具已拆分到 web_tools / os_tools / ui_tools / coding_tools。

新代码请直接从具体的子模块导入：
    from tools.os_tools import open_software, close_software
    from tools.web_tools import open_website, extract_web_content
    from tools.ui_tools import press_keys, inspect_window_ui
    from tools.coding_tools import call_vscode_cline
"""
from .os_tools import (
    open_vscode, open_wps, open_software, find_latest_document, close_software,
    get_screenshot, read_clipboard, write_clipboard, manage_window,
    find_and_open_file, set_reminder, send_file_to_email, send_file_to_qq,
    read_text_file, write_text_file, rename_file,
)
from .web_tools import (
    open_website, smart_web_operate, extract_web_content, click_web_element, close_website,
)
from .ui_tools import (
    inspect_window_ui, operate_window_ui,
    press_keys, type_text,
    click_mouse, scroll_mouse,
)
from .coding_tools import (
    call_vscode_cline,
)

__all__ = [
    "open_vscode", "open_wps", "open_software", "find_latest_document", "close_software",
    "get_screenshot", "read_clipboard", "write_clipboard", "manage_window",
    "find_and_open_file", "set_reminder", "send_file_to_email", "send_file_to_qq",
    "read_text_file", "write_text_file", "rename_file",
    "open_website", "smart_web_operate", "extract_web_content",
    "click_web_element", "close_website",
    "inspect_window_ui", "operate_window_ui",
    "press_keys", "type_text",
    "click_mouse", "scroll_mouse",
    "call_vscode_cline",
]
