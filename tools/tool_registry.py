# tools/tool_registry.py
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
    press_keys, click_mouse, scroll_mouse,
)
from .coding_tools import (
    call_vscode_claude,
)


AVAILABLE_TOOLS = {
    "open_vscode": open_vscode,
    "open_wps": open_wps,
    "open_software": open_software,
    "find_latest_document": find_latest_document,
    "close_software": close_software,
    "open_website": open_website,
    "smart_web_operate": smart_web_operate,
    "extract_web_content": extract_web_content,
    "click_web_element": click_web_element,
    "close_website": close_website,
    "get_screenshot": get_screenshot,
    "read_clipboard": read_clipboard,
    "write_clipboard": write_clipboard,
    "set_reminder": set_reminder,
    "find_and_open_file": find_and_open_file,
    "send_file_to_email": send_file_to_email,
    "send_file_to_qq": send_file_to_qq,
    "manage_window": manage_window,
    "inspect_window_ui": inspect_window_ui,
    "operate_window_ui": operate_window_ui,
    "read_text_file": read_text_file,
    "write_text_file": write_text_file,
    "rename_file": rename_file,
    "press_keys": press_keys,
    "call_vscode_claude": call_vscode_claude,
    "click_mouse": click_mouse,
    "scroll_mouse": scroll_mouse
}


TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "open_vscode",
            "description": "打开 VSCode 代码编辑器。",
            "parameters": {"type": "object", "properties": {"project_path": {"type": "string"}}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "open_wps",
            "description": "打开 WPS 办公软件。如果有具体文件路径，请通过 file_path 参数传入。",
            "parameters": {"type": "object", "properties": {"file_path": {"type": "string"}}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "open_software",
            "description": "【万能软件启动器】打开任意 Windows 软件。支持中文名（微信、计算器、记事本、钉钉、企业微信）和英文名（chrome、vscode、cmd）。如果不知道软件名，写名称即可，工具会自动搜索常见安装目录。",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "软件名称，如 '微信'、'计算器'、'chrome'、'vscode'"}
                },
                "required": ["name"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "find_latest_document",
            "description": "【本地文件雷达】扫描电脑，返回最新修改的办公文档的绝对路径。可将此路径传给 open_wps。",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "close_software",
            "description": "【软件进程关闭】关闭指定的本地软件（如 wps, vscode, 微信等）。默认采用优雅发送关闭信号，若用户未保存数据将弹出提示。仅当用户明确授权【强制关闭】时，才将 force_execute 设为 True。",
            "parameters": {
                "type": "object",
                "properties": {
                    "app_name": {"type": "string", "description": "软件名称"},
                    "force_execute": {"type": "boolean", "description": "是否强制杀进程（可能丢失数据）。必须先询问用户并得到允许！"}
                }, 
                "required": ["app_name"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "open_website",
            "description": "【极速直达】调用默认浏览器直接打开网址（无需搜索）。",
            "parameters": {
                "type": "object",
                "properties": {"url": {"type": "string", "description": "完整 URL，包含 https://"}}
                , "required": ["url"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "smart_web_operate",
            "description": "【万能网页打字机】接管浏览器，定位输入框并发送文本。工具底层已自带 CSS 轮询方案。",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string"},
                    "css_selector": {"type": "string", "description": "首选 CSS 选择器，例如 'textarea' 或 '#kw'"},
                    "keyword": {"type": "string", "description": "要输入的文字"}
                },
                "required": ["url", "css_selector", "keyword"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "extract_web_content",
            "description": "【网页爬虫】读取网页中特定元素的文本。⚠️ 重要的：要打开网页并提取内容时，必须同一轮同时调用 open_website + extract_web_content，不要分成两轮。用 body 或具体 CSS 选择器。文本过长会自动截断。",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string"},
                    "css_selector": {"type": "string", "description": "目标区域的 CSS 选择器"}
                },
                "required": ["url", "css_selector"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "click_web_element",
            "description": "【网页点击工具】点击页面上的指定按钮或特定文本。",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string"},
                    "keyword_or_selector": {"type": "string", "description": "要点击的文字内容或 CSS 选择器"}
                },
                "required": ["url", "keyword_or_selector"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "close_website",
            "description": "【关闭特定标签页】遍历浏览器，关闭包含指定关键字的网页。",
            "parameters": {
                "type": "object",
                "properties": {"keyword": {"type": "string", "description": "网站名称或网址关键字"}}
                , "required": ["keyword"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_screenshot",
            "description": "【系统屏幕快照】仅当用户明确要求“截屏”、“看屏幕”时调用。⚠️警告：此工具只会将图片发送给用户的手机，大模型你自身是【绝对看不到】截图内容的！严禁为了“确认操作结果”而调用此工具，否则你会陷入疯狂截图的死循环！",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "read_clipboard",
            "description": "【读取剪贴板】当用户说“看看我刚复制了什么”或需要获取用户在电脑上 Ctrl+C 复制的文本时调用。",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "write_clipboard",
            "description": "【写入剪贴板】当用户要求你“帮我生成一段代码/文本并复制”、或者需要把某些处理结果塞进电脑剪贴板供用户直接粘贴时调用。",
            "parameters": {
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "准备写入剪贴板的纯文本内容"}
                },
                "required": ["text"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "set_reminder",
            "description": "【定时提醒 / 延时任务工具】当用户要求“5分钟后叫我”、“半小时后提醒我开会”时调用。允许大模型在后台定一个闹钟，时间到了主动私聊用户。",
            "parameters": {
                "type": "object",
                "properties": {
                    "time_str": {"type": "string", "description": "延迟时间，如 '10s', '5m', '1h'"},
                    "content": {"type": "string", "description": "提醒的具体事件内容"}
                },
                "required": ["time_str", "content"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "find_and_open_file",
            "description": "在电脑上搜索并查找文件。如果要【发送/传】文件，请务必将 auto_open 设为 false，只需静默获取路径！",
            "parameters": {
                "type": "object",
                "properties": {
                    "filename": {"type": "string", "description": "要搜索的文件名"},
                    "auto_open": {"type": "boolean", "description": "是否自动打开文件"}
                },
                "required": ["filename"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "send_file_to_email",
            "description": "将电脑里的文件通过邮件发送。必须先用 find_and_open_file 找到绝对路径。如需直接通过 QQ 发送请用 send_file_to_qq。",
            "parameters": {
                "type": "object",
                "properties": {
                    "filepath": {"type": "string", "description": "要发送的文件的绝对路径"},
                    "target_email": {"type": "string", "description": "可选参数！如未指明邮箱则留空。"}
                },
                "required": ["filepath"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "send_file_to_qq",
            "description": "【QQ 直传】直接将文件通过 QQ 发送给主人，无需邮箱。支持图片、视频、语音等。文件限制 5MB，超大文件请用 send_file_to_email。必须先用 find_and_open_file 找到文件路径。",
            "parameters": {
                "type": "object",
                "properties": {
                    "filepath": {"type": "string", "description": "要发送的文件的绝对路径"}
                },
                "required": ["filepath"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "manage_window",
            "description": "控制窗口。支持通过窗口标题或进程名（如 code.exe）查找。如果有多个匹配窗口，可以使用 window_index 指定第几个（0表示第一个）。如果不提供 keyword，则返回所有窗口列表。",
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {"type": "string", "description": "要操作的窗口特征词，例如 'vscode' 或 'code.exe' 或窗口标题的一部分"},
                    "action": {
                        "type": "string",
                        "enum": ["maximize", "minimize"],
                        "description": "执行动作：maximize(全屏) 还是 minimize(隐藏)"
                    },
                    "window_index": {"type": "integer", "description": "当有多个匹配窗口时，选择第几个（从0开始）。默认0。如果不确定，可以先不传此参数，工具会返回所有匹配列表。"}
                },
                "required": ["action"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "inspect_window_ui",
            "description": "【系统 UI 透视】像X光一样扫描桌面软件（如微信、记事本等）的内部结构。它会返回该软件内部所有的按钮、输入框的精确名字，便于你后续用 operate_window_ui 操控它们。",
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {"type": "string", "description": "要透视的窗口标题关键字，如 '微信'"}
                },
                "required": ["keyword"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "operate_window_ui",
            "description": "【系统 UI 精准操控】操控桌面软件内部的具体元素。在调用前，你通常需要先用 inspect_window_ui 探查该软件，获取到按钮的准确名字，再用此工具去点击或打字。",
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {"type": "string", "description": "窗口标题关键字，如 '微信'"},
                    "element_name": {"type": "string", "description": "目标按钮或输入框的名字（必须是从 inspect 结果中查到的）"},
                    "action": {
                        "type": "string",
                        "enum": ["click", "write"],
                        "description": "操作类型：'click' 为点击，'write' 为输入文字"
                    },
                    "text_value": {"type": "string", "description": "如果要输入文字，填写你要输入的文本。如果是点击，请留空。"}
                },
                "required": ["keyword", "element_name", "action"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "read_text_file",
            "description": "【文件阅读器】读取文本文件内容（.txt .py .md .json .log .csv 等）。返回文件文本供分析。超过500KB或8000字符会自动截断。",
            "parameters": {
                "type": "object",
                "properties": {
                    "filepath": {"type": "string", "description": "文件的绝对路径"}
                },
                "required": ["filepath"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "write_text_file",
            "description": "【文件写入器】创建新文件或覆写已有文件的内容。⚠️ 此操作不可逆！调用前必须先向主人确认路径和内容。支持 .txt .py .md .json .bat .ps1 .csv .html 等纯文本格式。",
            "parameters": {
                "type": "object",
                "properties": {
                    "filepath": {"type": "string", "description": "文件的绝对路径"},
                    "content": {"type": "string", "description": "要写入的完整文本内容"}
                },
                "required": ["filepath", "content"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "rename_file",
            "description": "【文件改名】重命名指定文件。new_name 只需给文件名（不含路径），文件会保留在原目录。",
            "parameters": {
                "type": "object",
                "properties": {
                    "old_path": {"type": "string", "description": "文件的当前完整路径"},
                    "new_name": {"type": "string", "description": "新文件名（不含路径），如 '报告_v2.txt'"}
                },
                "required": ["old_path", "new_name"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "press_keys",
            "description": "【键盘模拟器】模拟键盘按键，用于无法通过 UI 控件操控的应用（如微信）。支持单键（enter/tab/escape/space/上/下/左/右）、组合键（ctrl+v/alt+f4/ctrl+shift+s）和纯文本输入。微信的\"进入微信\"只需调 press_keys(keys=\"enter\")。",
            "parameters": {
                "type": "object",
                "properties": {
                    "keys": {"type": "string", "description": "按键内容，如 'enter'、'ctrl+v'、'alt+f4'、'你好'"},
                    "delay": {"type": "number", "description": "按键前等待秒数，默认 0.5 秒"}
                },
                "required": ["keys"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "call_vscode_claude",
            "description": "【万能操作代理】极其重要：当主人明确要求 '让 Claude 去做'、'交给 Claude'，或者主人的任务涉及复杂的代码修改、脚本开发、系统排查时，必须调用此工具。它会唤醒 Claude 智能体来接管复杂任务。",
            "parameters": {
                "type": "object",
                "properties": {
                    "task": {"type": "string", "description": "主人的具体需求，直接原封不动地传给 Claude"}
                },
                "required": ["task"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "click_mouse",
            "description": "【鼠标点击】在当前鼠标位置执行点击操作。",
            "parameters": {
                "type": "object",
                "properties": {
                    "clicks": {"type": "integer", "description": "点击次数，双击传 2，默认 1"},
                    "button": {"type": "string", "enum": ["left", "right", "middle"], "description": "鼠标键，默认 left"}
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "scroll_mouse",
            "description": "【鼠标滚轮】在当前鼠标位置滚动滚轮。正数向上，负数向下。",
            "parameters": {
                "type": "object",
                "properties": {
                    "clicks": {"type": "integer", "description": "滚动格数，正数向上滚，负数向下滚"}
                },
                "required": ["clicks"]
            }
        }
    }
]


