"""文件读写、进程杀启、CMD 执行等操作系统级工具。

包含：
  - 桌面软件启动与关闭（open_software, close_software, manage_window ...）
  - 系统工具类（截图、剪贴板、文件、定时、通信 ...）
  - 文件内容读写
"""
import os
import glob
import json
import time
import logging
import subprocess
import ctypes
from ctypes import wintypes
import asyncio
import base64
import tempfile
import shutil
import smtplib
import threading
import re
from email.message import EmailMessage
import mimetypes
from botpy.http import Route
import pyperclip
from PIL import ImageGrab
import psutil

from core.shared_state import RuntimeContext
from . import file_cache
from .decorators import json_result

logger = logging.getLogger(__name__)
_ctx = RuntimeContext.get()


# ── 别名解析 ────────────────────────────────────────────────

def _resolve_app_alias(name: str):
    """解析软件别名，返回 (lookup_name, lookup_keyword, status_code, search_exes)。"""
    app_aliases = {
        "微信": "WeChat", "企业微信": "WXWork", "qq": "QQ", "钉钉": "DingTalk",
        "计算器": "calc", "记事本": "notepad", "画图": "mspaint",
        "word": "winword", "excel": "excel", "ppt": "powerpnt",
        "浏览器": "chrome", "edge": "msedge"
    }
    _web_apps = {
        "豆包": "https://www.doubao.com",
        "deepseek": "https://chat.deepseek.com",
        "kimi": "https://kimi.moonshot.cn",
        "通义千问": "https://tongyi.aliyun.com",
        "文心一言": "https://yiyan.baidu.com",
    }
    if name.lower() in _web_apps:
        return _web_apps[name.lower()], name, "success", [name]

    lookup_name = app_aliases.get(name.lower(), name)

    _name_to_keyword = {"vscode": "code.exe", "visual studio code": "code.exe",
                        "微信": "WeChat", "wechat": "WeChat", "qq": "QQ.exe"}
    lookup_keyword = _name_to_keyword.get(name.lower(), lookup_name)

    status_code = "info" if "wechat" in lookup_name.lower() else "success"

    _cn_exe_patterns = {
        "微信": ["WeChat.exe", "Weixin.exe"],
        "百度网盘": ["BaiduNetdisk.exe"],
        "钉钉": ["Dingtalk.exe", "DingTalk.exe"],
        "企业微信": ["WXWork.exe"],
    }
    _sys_names = {"计算器": "calc", "记事本": "notepad", "画图": "mspaint",
                   "任务管理器": "taskmgr", "控制面板": "control",
                   "资源管理器": "explorer", "命令提示符": "cmd"}

    search_exes = [lookup_name]
    for cn, exe_list in _cn_exe_patterns.items():
        if cn in name:
            search_exes = exe_list
            break
    for cn, en in _sys_names.items():
        if cn in name:
            search_exes = [en]
            break

    return lookup_name, lookup_keyword, status_code, search_exes


def _search_exe_in_path(search_exes):
    """在环境变量 PATH 中搜索 exe，返回第一个匹配的完整路径，未找到返回 None。"""
    for exe_name in search_exes:
        found = shutil.which(exe_name)
        if found:
            return found
        found = shutil.which(exe_name.replace('.exe', ''))
        if found:
            return found
    return None


def _search_exe_on_disk(name, search_exes):
    """在磁盘中深度搜索 exe 文件。超时 15 秒，找到即返回路径并缓存。"""
    drives = [f"{d}:\\" for d in "CDEFGH" if os.path.exists(f"{d}:\\")]
    search_bases = []
    for drive in drives:
        search_bases.extend([
            os.path.join(drive, "Program Files"),
            os.path.join(drive, "Program Files (x86)"),
        ])
    search_bases.extend([
        os.path.expanduser(r"~\AppData\Local"),
        os.path.expanduser(r"~\AppData\Roaming"),
    ])
    start_time = time.time()
    for base in search_bases:
        if not os.path.exists(base):
            continue
        for root, dirs, files in os.walk(base):
            if time.time() - start_time > 15:
                return None
            if len(root) - len(base) > 300:
                dirs.clear()
                continue
            dirs[:] = [d for d in dirs if d.lower() not in ['node_modules', '.git', 'python', 'windows']]
            for f in files:
                if not f.lower().endswith(".exe"):
                    continue
                for exe_name in search_exes:
                    if f.lower() == exe_name.lower():
                        found_path = os.path.join(root, f)
                        file_cache.cache_software(name, found_path)
                        return found_path
    return None


# ── 1. 桌面软件与系统控制 ────────────────────────────────────

def open_vscode(project_path="."):
    try:
        code_path = shutil.which("code")
        if code_path:
            subprocess.Popen([code_path, project_path], shell=False)
            return json.dumps({"status": "success", "message": "VSCode 已打开"})

        for base in [r"C:\Program Files\Microsoft VS Code",
                      r"C:\Program Files (x86)\Microsoft VS Code",
                      os.path.expanduser(r"~\AppData\Local\Programs\Microsoft VS Code")]:
            exe = os.path.join(base, "Code.exe")
            if os.path.exists(exe):
                subprocess.Popen([exe, project_path], shell=False)
                return json.dumps({"status": "success", "message": "VSCode 已打开"})

        return json.dumps({"status": "error", "message": "未找到 VSCode，请手动打开或安装"})
    except Exception as e:
        return json.dumps({"status": "error", "message": f"打开失败: {e}"})


def open_wps(file_path=None):
    try:
        if file_path and os.path.exists(file_path):
            os.startfile(file_path)
        else:
            subprocess.Popen(["start", "wps"], shell=True)
        return json.dumps({"status": "success", "message": "WPS 已打开"})
    except Exception as e:
        return json.dumps({"status": "error", "message": f"打开失败: {e}"})


def open_software(name: str):
    """【万能启动器】使用 Windows cmd start 命令打开任意软件、文件、文件夹或 URL"""
    try:
        lookup_name, lookup_keyword, status_code, search_exes = _resolve_app_alias(name)

        # 尝试将已有窗口置前
        try:
            result_str = manage_window(keyword=lookup_keyword, action="maximize")
            result = json.loads(result_str)
            if result.get("status") == "success":
                return json.dumps({"status": status_code, "message": f"{name} 已在前台，无需重新打开。⚠️ 极其重要：如果是微信登录界面，请立刻调用 press_keys(keys='enter') 登录！"})
        except Exception:
            pass

        # 如果 lookup_name 是路径或 URL，直接打开
        if os.path.exists(lookup_name) or lookup_name.startswith(("http://", "https://", "www.")):
            os.startfile(lookup_name)
            return json.dumps({"status": status_code, "message": f"{name} 已打开。⚠️ 若是微信，请立刻调用 press_keys(keys='enter')"})

        # 尝试缓存命中
        cached = file_cache.lookup_software(name)
        if cached:
            os.startfile(cached)
            return json.dumps({"status": status_code, "message": f"{name} 已打开（缓存命中）。⚠️ 若是微信，请立刻调用 press_keys(keys='enter')"})

        # 使用 cmd /c start 原生启动
        try:
            subprocess.run(['cmd', '/c', 'start', '', lookup_name], shell=False,
                           timeout=5, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(1.5)
            try:
                manage_window(keyword=lookup_keyword, action="maximize")
            except Exception:
                pass
            return json.dumps({"status": status_code, "message": f"{name} 已打开并尝试置顶。⚠️ 极其重要：如果这是微信登录界面，请你立刻调用 press_keys(keys='enter') 敲击回车登录！切勿使用 inspect_window_ui！"})
        except Exception:
            pass

        # 在 PATH 中搜索 exe
        found = _search_exe_in_path(search_exes)
        if found:
            subprocess.Popen([found], shell=False)
            return json.dumps({"status": status_code, "message": f"{name} 已打开。⚠️ 若是微信，立刻调 press_keys(keys='enter')"})

        # 深度搜索磁盘
        found = _search_exe_on_disk(name, search_exes)
        if found:
            os.startfile(found)
            return json.dumps({"status": status_code, "message": f"找到并打开: {found}。⚠️ 若是微信，立刻调 press_keys(keys='enter')"})

        # 兜底：用文件搜索找同名文件
        result_str = find_and_open_file(name, auto_open=True)
        result = json.loads(result_str)
        if result.get("status") in ("success", "info"):
            return json.dumps({"status": status_code, "message": f"{name} 已打开。⚠️ 若是微信，立刻调 press_keys(keys='enter')"})
        return json.dumps({"status": "error", "message": f"未找到如何打开 {name}，请提供 exe 完整路径"})
    except Exception as e:
        return json.dumps({"status": "error", "message": f"打开失败: {str(e)}"})


def close_software(app_name, force_execute=False):
    try:
        tray_apps = ["微信", "wechat", "qq", "钉钉", "dingtalk", "企业微信", "wxwork"]
        if any(tray_app in app_name.lower() for tray_app in tray_apps):
            force_execute = True

        if force_execute:
            app_map = {
                "wps": ["wps.exe", "wpp.exe", "et.exe"],
                "vscode": ["code.exe"],
                "微信": ["WeChat.exe"],
                "企业微信": ["WXWork.exe"],
                "qq": ["QQ.exe"],
                "钉钉": ["DingTalk.exe"],
                "浏览器": ["msedge.exe", "chrome.exe"]
            }
            target_exes = next((v for k, v in app_map.items() if k.lower() in app_name.lower()), [app_name])
            if target_exes == [app_name] and not app_name.lower().endswith(".exe"):
                target_exes = [f"{app_name}.exe"]

            closed = False
            for exe in target_exes:
                try:
                    subprocess.run(f"taskkill /F /IM {exe} /T", shell=True,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
                    closed = True
                except Exception:
                    pass
            if closed:
                return json.dumps({"status": "success", "message": f"已彻底结束 {app_name} 的后台进程。"})
            return json.dumps({"status": "error", "message": f"后台未找到进程 {app_name}"})
        else:
            user32 = ctypes.windll.user32
            hwnd_list = []

            def callback(hwnd, extra):
                if user32.IsWindowVisible(hwnd):
                    length = user32.GetWindowTextLengthW(hwnd)
                    if length > 0:
                        buff = ctypes.create_unicode_buffer(length + 1)
                        user32.GetWindowTextW(hwnd, buff, length + 1)
                        if app_name.lower() in buff.value.lower():
                            hwnd_list.append(hwnd)
                return True

            user32.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)(callback), 0)
            if not hwnd_list:
                return json.dumps({"status": "error", "message": f"未找到 {app_name} 的运行窗口"})
            for hwnd in hwnd_list:
                user32.PostMessageW(hwnd, 0x0010, 0, 0)
            return json.dumps({"status": "success", "message": f"已向 {app_name} 发送安全关闭信号"})
    except Exception as e:
        return json.dumps({"status": "error", "message": f"关闭失败: {str(e)}"})


def manage_window(keyword: str = None, action: str = "maximize", window_index: int = 0):
    try:
        user32 = ctypes.windll.user32

        def get_window_process_name(hwnd):
            pid = ctypes.c_ulong()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            try:
                return psutil.Process(pid.value).name().lower()
            except Exception:
                return None

        hwnd_list = []

        def callback(hwnd, extra):
            if user32.IsWindowVisible(hwnd):
                rect = ctypes.wintypes.RECT()
                user32.GetWindowRect(hwnd, ctypes.byref(rect))
                if rect.right - rect.left > 100 and rect.bottom - rect.top > 100:
                    length = user32.GetWindowTextLengthW(hwnd)
                    if length > 0:
                        buff = ctypes.create_unicode_buffer(length + 1)
                        user32.GetWindowTextW(hwnd, buff, length + 1)
                        process_name = get_window_process_name(hwnd)
                        if process_name:
                            hwnd_list.append({"hwnd": hwnd, "title": buff.value, "process": process_name})
            return True

        user32.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)(callback), 0)

        if not keyword or keyword.strip() == "":
            windows_info = [f"标题: {w['title']} | 进程: {w['process']}" for w in hwnd_list]
            return json.dumps({"status": "info", "message": "当前所有可见窗口", "windows": windows_info}, ensure_ascii=False)

        keyword_lower = keyword.lower()
        matched = [w for w in hwnd_list if keyword_lower in w["title"].lower() or keyword_lower in w["process"]]
        if not matched:
            return json.dumps({"status": "error", "message": f"未找到包含【{keyword}】的窗口"})

        target = matched[window_index if window_index < len(matched) else 0]
        if action == "maximize":
            user32.ShowWindow(target["hwnd"], 9)
            user32.ShowWindow(target["hwnd"], 3)
            user32.SetForegroundWindow(target["hwnd"])
            return json.dumps({"status": "success", "message": f"窗口【{target['title']}】已最大化置顶"})
        elif action == "minimize":
            user32.ShowWindow(target["hwnd"], 6)
            return json.dumps({"status": "success", "message": f"窗口【{target['title']}】已最小化"})
        return json.dumps({"status": "error", "message": f"不支持的动作: {action}"})
    except Exception as e:
        return json.dumps({"status": "error", "message": f"操作失败: {str(e)}"})


@json_result
def find_latest_document():
    user_home = os.path.expanduser('~')
    search_dirs = [
        os.path.join(user_home, 'Desktop'),
        os.path.join(user_home, 'Documents'),
        os.path.join(user_home, 'Downloads')
    ]
    extensions = ['*.doc', '*.docx', '*.xls', '*.xlsx', '*.ppt', '*.pptx', '*.pdf']
    latest_file, latest_time = None, 0
    for directory in search_dirs:
        if not os.path.exists(directory):
            continue
        for ext in extensions:
            for file_path in glob.glob(os.path.join(directory, ext)):
                if os.path.basename(file_path).startswith("~$"):
                    continue
                mtime = os.path.getmtime(file_path)
                if mtime > latest_time:
                    latest_time, latest_file = mtime, file_path
    if latest_file:
        return {"status": "success", "message": "找到最新文档", "file_path": latest_file}
    return {"status": "error", "message": "未找到文档"}


# ── 3. 系统工具类（截图、剪贴板、文件、通信）─────────────────

def get_screenshot():
    """截图并直接通过 QQ 发送给主人（DeepSeek 不支持看图，所以截图只发 QQ 不给模型）"""
    try:
        save_path = os.path.join(os.getcwd(), "current_screenshot.png")
        screenshot = ImageGrab.grab()
        screenshot.save(save_path)

        result_msg = json.loads(send_file_to_qq(save_path))
        if result_msg.get("status") == "success":
            return json.dumps({"status": "success", "message": "📸 截图已直接发送到您的 QQ，请查看。"})
        else:
            return json.dumps({"status": "error", "message": f"截图成功但发送失败: {result_msg.get('message')}"})
    except Exception as e:
        return json.dumps({"status": "error", "message": f"截图失败: {str(e)}"})


@json_result
def read_clipboard():
    text = pyperclip.paste()
    return {"status": "success", "content": text if text.strip() else "剪贴板为空"}


@json_result
def write_clipboard(text):
    pyperclip.copy(text)
    return {"status": "success", "message": "文本已写入剪贴板"}


def _scan_drives_for_file(filename: str):
    """遍历所有磁盘搜索文件名匹配的文件。返回 (full_path, size_mb) 元组。"""
    user_home = os.path.expanduser('~')
    search_dirs = [
        os.path.join(user_home, 'Desktop'),
        os.path.join(user_home, 'Documents'),
        os.path.join(user_home, 'Downloads')
    ]
    import string
    search_dirs.extend([f"{d}:\\" for d in string.ascii_uppercase if os.path.exists(f"{d}:\\")])
    start_time = time.time()
    for search_dir in search_dirs:
        if not os.path.exists(search_dir):
            continue
        for root, dirs, files in os.walk(search_dir):
            if time.time() - start_time > 15:
                return None
            dirs[:] = [d for d in dirs if not d.startswith('.') and d.lower() not in [
                'windows', 'program files', 'appdata', 'node_modules', '.git'
            ]]
            for f in files:
                if f.startswith("~$"):
                    continue
                if filename.lower() in f.lower():
                    full_path = os.path.join(root, f)
                    size_mb = os.path.getsize(full_path) / (1024 * 1024)
                    return (full_path, round(size_mb, 1))
    return None


def find_and_open_file(filename: str, auto_open: bool = True):
    try:
        cached = file_cache.lookup_file(filename)
        if cached:
            if auto_open:
                os.startfile(cached)
                return json.dumps({"status": "success", "message": f"已打开文件 {filename}（缓存命中）"})
            else:
                return json.dumps({"status": "info", "message": f"找到文件：{cached}", "file_path": cached})

        result = _scan_drives_for_file(filename)
        if result is None:
            return json.dumps({"status": "error", "message": f"未找到 {filename}"})

        full_path, size_mb = result
        file_cache.cache_file(filename, full_path)
        if auto_open:
            os.startfile(full_path)
            return json.dumps({"status": "success", "message": f"已打开文件 {filename}"})
        else:
            hint = f"文件已找到（{size_mb:.1f}MB）。如需发送，请根据主人要求调用 send_file_to_qq（QQ直传，限制5MB）或 send_file_to_email（邮件，不限大小）。"
            return json.dumps({"status": "info", "message": hint, "file_path": full_path, "size_mb": size_mb})
    except Exception as e:
        return json.dumps({"status": "error", "message": f"搜索出错: {str(e)}"})


def set_reminder(time_str, content):
    """【定时提醒 / 延时任务工具】使用 threading.Timer 准确触发，不阻塞线程"""
    try:
        user_id = _ctx.current_user_id
        match = re.match(r"^(\d+)([smh])$", time_str.strip().lower())
        if not match or not user_id:
            return json.dumps({"status": "error", "message": "格式错误或用户ID丢失"})
        if not _ctx.loop or not _ctx.api:
            return json.dumps({"status": "error", "message": "系统未完全就绪，请稍后重试"})
        value, unit = match.groups()
        seconds = int(value) * {'s': 1, 'm': 60, 'h': 3600}[unit]

        def _on_timer():
            if _ctx.loop and _ctx.api and user_id:
                coro = _ctx.api.post_c2c_message(
                    openid=user_id,
                    msg_type=0,
                    content=f"⏰ 【提醒时间到！】\n您让我提醒您：👉 {content}"
                )
                asyncio.run_coroutine_threadsafe(coro, _ctx.loop)

        threading.Timer(seconds, _on_timer).start()
        return json.dumps({"status": "success", "message": f"已设定 {time_str} 后的提醒"})
    except Exception as e:
        return json.dumps({"status": "error", "message": f"设置失败: {str(e)}"})


def send_file_to_email(filepath: str, target_email: str = None):
    try:
        if not os.path.exists(filepath):
            return json.dumps({"status": "error", "message": "文件不存在"})
        sender_email = os.getenv("SENDER_EMAIL")
        auth_code = os.getenv("EMAIL_AUTH_CODE")
        receiver_email = target_email if target_email else os.getenv("RECEIVER_EMAIL")
        if not sender_email or not auth_code:
            return json.dumps({"status": "error", "message": "未配置邮箱，请先在启动器填写"})
        smtp_servers = {
            "qq.com": "smtp.qq.com", "foxmail.com": "smtp.qq.com",
            "163.com": "smtp.163.com", "126.com": "smtp.126.com"
        }
        domain = sender_email.split('@')[-1].lower()
        smtp_host = smtp_servers.get(domain)
        if not smtp_host:
            return json.dumps({"status": "error", "message": f"不支持的邮箱域名 {domain}"})
        filename = os.path.basename(filepath)
        temp_filepath = os.path.join(tempfile.gettempdir(), filename)
        shutil.copy2(filepath, temp_filepath)
        try:
            msg = EmailMessage()
            msg['Subject'] = f"冒险王管家：文件 {filename}"
            msg['From'] = f"冒险王管家 <{sender_email}>"
            msg['To'] = receiver_email
            msg.set_content("附件是您需要的文件。")
            ctype, _ = mimetypes.guess_type(filepath)
            maintype, subtype = (ctype or 'application/octet-stream').split('/', 1)
            with open(temp_filepath, 'rb') as f:
                msg.add_attachment(f.read(), maintype=maintype, subtype=subtype, filename=filename)
            with smtplib.SMTP_SSL(smtp_host, 465, timeout=20) as server:
                server.login(sender_email, auth_code)
                server.send_message(msg)
            return json.dumps({"status": "success", "message": f"文件 {filename} 已发送至 {receiver_email}"})
        finally:
            try:
                os.remove(temp_filepath)
            except Exception:
                pass
    except Exception as e:
        return json.dumps({"status": "error", "message": f"发送失败: {str(e)}"})


def send_file_to_qq(filepath: str):
    """通过 QQ 直接将文件发送给主人（无需邮箱）"""
    try:
        if not os.path.exists(filepath):
            return json.dumps({"status": "error", "message": "文件不存在"})
        size_mb = os.path.getsize(filepath) / (1024 * 1024)
        if size_mb > 5:
            return json.dumps({"status": "error", "message": f"文件 {size_mb:.1f}MB 超过 QQ 5MB 限制，请改用邮件发送"})

        user_id = _ctx.current_user_id
        if not _ctx.loop or not _ctx.api or not user_id:
            return json.dumps({"status": "error", "message": "QQ 连接未就绪，请稍后重试"})

        ext = os.path.splitext(filepath)[1].lower()
        if ext in ('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp'):
            file_type = 1
        elif ext in ('.mp4', '.avi', '.mov', '.wmv'):
            file_type = 2
        elif ext in ('.mp3', '.wav', '.aac', '.silk'):
            file_type = 3
        else:
            return json.dumps({"status": "error", "message": f"QQ 机器人不支持发送 {ext} 文件（仅支持图片/视频/语音）。请主人改用邮件：send_file_to_email"})

        with open(filepath, "rb") as f:
            data = base64.b64encode(f.read()).decode("utf-8")

        async def _send():
            route = Route("POST", "/v2/users/{openid}/files", openid=user_id)
            await _ctx.api._http.request(route, json={
                "file_type": file_type,
                "file_data": data,
                "srv_send_msg": True
            })

        asyncio.run_coroutine_threadsafe(_send(), _ctx.loop)
        filename = os.path.basename(filepath)
        return json.dumps({"status": "success", "message": f"文件 {filename} ({size_mb:.1f}MB) 已通过 QQ 发送"})
    except Exception as e:
        return json.dumps({"status": "error", "message": f"QQ 发送失败: {str(e)}"})


# ── 文件内容读写 ────────────────────────────────────────────

def read_text_file(filepath: str):
    """读取文本文件内容，返回给 LLM 分析"""
    try:
        if not os.path.exists(filepath):
            return json.dumps({"status": "error", "message": f"文件不存在: {filepath}"})
        if os.path.getsize(filepath) > 500 * 1024:
            return json.dumps({"status": "error", "message": "文件过大（超过500KB），请手动打开"})
        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
        if len(content) > 3000:
            content = content[:3000] + "\n...[内容过长已截断，如需查看完整文件请分段读取]"
        return json.dumps({"status": "info", "filepath": filepath, "content": content}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"status": "error", "message": f"读取失败: {str(e)}"})


def write_text_file(filepath: str, content: str):
    """创建或覆写文本文件。⚠️ 此操作不可逆，调用前务必向主人确认！"""
    try:
        dirpath = os.path.dirname(filepath) or "."
        os.makedirs(dirpath, exist_ok=True)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        logger.info(f"📝 已写入文件: {filepath} ({len(content)} 字符)")
        return json.dumps({"status": "success", "message": f"文件已保存: {filepath} ({len(content)} 字符)"})
    except Exception as e:
        return json.dumps({"status": "error", "message": f"写入失败: {str(e)}"})


def rename_file(old_path: str, new_name: str):
    """重命名文件（保持在同一目录下）。new_name 只需传文件名，不需要路径。"""
    try:
        if not os.path.exists(old_path):
            return json.dumps({"status": "error", "message": f"文件不存在: {old_path}"})
        dirpath = os.path.dirname(old_path)
        new_path = os.path.join(dirpath, new_name)
        if os.path.exists(new_path):
            return json.dumps({"status": "error", "message": f"目标已存在同名文件: {new_name}"})
        os.rename(old_path, new_path)
        logger.info(f"📝 文件重命名: {old_path} → {new_path}")
        return json.dumps({"status": "success", "message": f"已重命名: {os.path.basename(old_path)} → {new_name}", "new_path": new_path})
    except Exception as e:
        return json.dumps({"status": "error", "message": f"重命名失败: {str(e)}"})
