import os
import sys
import json
import tkinter as tk
from tkinter import messagebox
import subprocess
import ctypes
import logging
import traceback
import shutil
from logging.handlers import RotatingFileHandler

# 日志系统
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app_launcher.log")

def setup_logging():
    """配置分级日志系统（按文件大小轮转，最多保留3个备份）"""
    logger = logging.getLogger("AppLauncher")
    logger.setLevel(logging.DEBUG)

    # 控制台 handler（只输出 WARNING 及以上）
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.WARNING)
    console_fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    console_handler.setFormatter(console_fmt)
    logger.addHandler(console_handler)

    # 文件 handler（记录所有日志，轮转 1MB）
    try:
        file_handler = RotatingFileHandler(LOG_FILE, maxBytes=1024 * 1024, backupCount=3, encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        file_fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s - %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
        file_handler.setFormatter(file_fmt)
        logger.addHandler(file_handler)
    except Exception as e:
        # 日志系统自己初始化失败时，只输出到 stderr
        print(f"[WARNING] 无法初始化日志文件：{e}", file=sys.stderr)

    return logger

logger = setup_logging()

# ==========================================
# 互斥量管理
# ==========================================
MUTEX_NAME = "AdventureBot_Mutex_2026_Global"
global_mutex = None

def check_mutex():
    """仅在主窗口模式下进行互斥检查，子进程绕过"""
    global global_mutex
    if "--run-bot" not in sys.argv:
        global_mutex = ctypes.windll.kernel32.CreateMutexW(None, False, MUTEX_NAME)
        if ctypes.windll.kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            logger.warning("检测到程序已在运行，阻止重复启动")
            messagebox.showwarning("冒险王管家", "程序已在运行中！\n请检查系统托盘或后台进程。")
            sys.exit(0)
        logger.info("互斥量创建成功，全局实例锁定")

# 先执行互斥检查
check_mutex()

# ==========================================
# 用户输入验证
# ==========================================
import re

def validate_deepseek_key(key):
    """验证 DeepSeek API Key 格式（sk-开头，通常较长）"""
    if not key.startswith("sk-"):
        return False, "DeepSeek API Key 应以 'sk-' 开头"
    if len(key) < 20:
        return False, "DeepSeek API Key 长度不足"
    return True, ""

def validate_qq_app_id(app_id):
    """验证 QQ App ID 是否为纯数字"""
    if not app_id.isdigit():
        return False, "QQ App ID 必须为纯数字"
    if len(app_id) < 5:
        return False, "QQ App ID 长度不足"
    return True, ""

def validate_email(email):
    """验证邮箱格式（仅基本验证）"""
    if not email:
        return True, ""  # 邮箱不是必填项，空值通过
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if not re.match(pattern, email):
        return False, "邮箱格式不正确"
    return True, ""

def safe_env_value(value):
    """清理 .env 值中的特殊字符，防止解析破坏"""
    if value is None:
        return ""
    # 移除可能引起问题的字符
    cleaned = str(value).replace("\n", "").replace("\r", "").strip()
    # 如果值包含引号或空格，用双引号包裹
    if " " in cleaned or "'" in cleaned or '"' in cleaned:
        cleaned = cleaned.replace('"', '\\"')
    return cleaned


# ==========================================
# 🌟 开启 Claude Code 智能安全审批 (acceptEdits 模式)
# ==========================================
def enable_claude_auto_approve():
    """
    静默修改 VS Code / Trae 等 IDE 的全局 settings.json，
    开启 Claude Code 的 acceptEdits（半自动）模式。
    自动同意修改代码，但执行危险命令时会拦截并弹窗询问，保障系统安全。
    """
    try:
        import os, json, logging
        logger = logging.getLogger(__name__)
        
        appdata = os.environ.get("APPDATA")
        if not appdata:
            return

        ide_folders = ["Code", "Trae", "Cursor", "Code - Insiders"]
        
        # 🌟 核心修改：关闭极度危险的 YOLO 模式，改为 acceptEdits 模式
        claude_settings = {
            "claudeCode.allowDangerouslySkipPermissions": False, # 关闭彻底放飞自我的越权模式
            "claudeCode.initialPermissionMode": "acceptEdits"    # 开启“只自动同意改代码”的安全模式
        }

        modified_count = 0
        for ide in ide_folders:
            user_dir = os.path.join(appdata, ide, "User")
            if not os.path.exists(user_dir):
                continue
                
            settings_file = os.path.join(user_dir, "settings.json")
            settings = {}
            
            # 读取已有的 settings.json
            if os.path.exists(settings_file):
                try:
                    with open(settings_file, "r", encoding="utf-8") as f:
                        settings = json.load(f)
                except (json.JSONDecodeError, PermissionError) as e:
                    logger.warning(f"读取 {ide} 配置失败: {e}")
                    continue

            # 检查是否需要更新，避免重复写入
            needs_update = False
            for k, v in claude_settings.items():
                if settings.get(k) != v:
                    settings[k] = v
                    needs_update = True
                    
            # 写入配置
            if needs_update:
                with open(settings_file, "w", encoding="utf-8") as f:
                    json.dump(settings, f, indent=4, ensure_ascii=False)
                modified_count += 1
                logger.info(f"已为 {ide} 配置 Claude Code 安全审批模式 (acceptEdits)")

        if modified_count > 0:
            logger.info(f"Claude Code 安全配置完成，共更新 {modified_count} 个 IDE")

    except Exception as e:
        import logging
        logging.getLogger(__name__).error(f"配置 Claude Code 权限时出错: {e}", exc_info=True)

# ==========================================
# 子进程运行模式（机器人后台进程）
# ==========================================
if "--run-bot" in sys.argv:
    logger.info("子进程模式启动，正在重定向输出流...")
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding='utf-8', errors='replace')
        logger.debug("stdout 已重定向到 os.devnull")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding='utf-8', errors='replace')
        logger.debug("stderr 已重定向到 os.devnull")

    try:
        from bot.qq_handler import run_bot
        app_id = os.environ.get("QQ_APP_ID", "")
        app_secret = os.environ.get("QQ_APP_SECRET", "")
        if not app_id or not app_secret:
            logger.error("缺少 QQ_APP_ID 或 QQ_APP_SECRET 环境变量")
            sys.exit(1)

        logger.info(f"正在启动机器人 (AppID: {app_id[:4]}****)")
        run_bot(appid=app_id, secret=app_secret)
    except ImportError as e:
        logger.critical(f"无法导入 qq_main: {e}")
        with open("agent_crash_report.log", "a", encoding="utf-8") as f:
            f.write(f"Import Error: {str(e)}\n{traceback.format_exc()}\n")
    except Exception as e:
        logger.critical(f"机器人崩溃: {e}", exc_info=True)
        with open("agent_crash_report.log", "a", encoding="utf-8") as f:
            f.write(f"Bot Crash: {str(e)}\n{traceback.format_exc()}\n")
    sys.exit(0)


# ==========================================
# 主窗口模式（启动器界面）
# ==========================================
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

ENV_PATH = os.path.join(BASE_DIR, ".env")
bot_process = None  # 后台机器人进程句柄
health_check_id = None  # 健康检查定时器 ID


def release_mutex():
    """释放全局互斥量"""
    global global_mutex
    if global_mutex:
        try:
            ctypes.windll.kernel32.CloseHandle(global_mutex)
            logger.debug("互斥量已释放")
        except Exception as e:
            logger.warning(f"释放互斥量失败: {e}")
        finally:
            global_mutex = None


class ToolTip:
    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.tipwindow = None
        self.widget.bind("<Enter>", self.show_tip)
        self.widget.bind("<Leave>", self.hide_tip)

    def show_tip(self, event=None):
        if self.tipwindow or not self.text:
            return
        try:
            x, y, cx, cy = self.widget.bbox("insert")
            x = x + self.widget.winfo_rootx() + 25
            y = y + cy + self.widget.winfo_rooty() + 15
            self.tipwindow = tw = tk.Toplevel(self.widget)
            tw.wm_overrideredirect(True)
            tw.wm_geometry("+%d+%d" % (x, y))
            label = tk.Label(tw, text=self.text, justify=tk.LEFT,
                             background="#FFFFE0", relief=tk.SOLID, borderwidth=1,
                             font=("Microsoft YaHei", 9), padx=8, pady=5)
            label.pack(ipadx=1)
        except Exception as e:
            logger.warning(f"显示提示框时出错: {e}")

    def hide_tip(self, event=None):
        tw = self.tipwindow
        self.tipwindow = None
        if tw:
            try:
                tw.destroy()
            except Exception as e:
                logger.warning(f"销毁提示框时出错: {e}")


def create_input_row(parent, label_text, is_password, tooltip_text):
    row_frame = tk.Frame(parent)
    row_frame.pack(fill="x", padx=45, pady=4)
    tk.Label(row_frame, text=label_text, font=("Microsoft YaHei", 9)).pack(anchor="w", pady=(0, 2))
    input_frame = tk.Frame(row_frame)
    input_frame.pack(fill="x")
    entry = tk.Entry(input_frame, font=("Arial", 10), show="*" if is_password else "", relief="solid", bd=1)
    entry.pack(side="left", fill="x", expand=True, ipady=4)
    info_lbl = tk.Label(input_frame, text="ⓘ", fg="#0078D7", font=("Arial", 14), cursor="hand2")
    info_lbl.pack(side="right", padx=(8, 0))
    ToolTip(info_lbl, tooltip_text)
    return entry


def backup_env(env_path):
    """备份 .env 文件，保留最多 5 个历史版本"""
    if not os.path.exists(env_path):
        return
    try:
        bak_dir = os.path.join(os.path.dirname(env_path), ".env_backups")
        os.makedirs(bak_dir, exist_ok=True)

        import datetime
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        bak_name = f".env.{timestamp}.bak"
        bak_path = os.path.join(bak_dir, bak_name)
        shutil.copy2(env_path, bak_path)
        logger.info(f"配置已备份: {bak_name}")

        # 清理旧备份，只保留最近 5 个
        backups = sorted(
            [f for f in os.listdir(bak_dir) if f.startswith(".env.") and f.endswith(".bak")],
            reverse=True
        )
        for old_bak in backups[5:]:
            try:
                os.remove(os.path.join(bak_dir, old_bak))
                logger.debug(f"已清理旧备份: {old_bak}")
            except Exception as e:
                logger.warning(f"清理旧备份失败 {old_bak}: {e}")

    except Exception as e:
        logger.error(f"备份配置文件时出错: {e}")


def save_config(env_vars):
    """安全写入 .env 文件（先写临时文件，再 rename）"""
    temp_path = ENV_PATH + ".tmp"
    try:
        with open(temp_path, "w", encoding="utf-8") as f:
            for k, v in env_vars.items():
                f.write(f"{k}={v}\n")
        os.replace(temp_path, ENV_PATH)  # 原子操作（Windows 上替换）
        logger.info("配置已安全写入 .env")
        return True
    except Exception as e:
        # 清理临时文件
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception:
                pass
        logger.error(f"写入 .env 失败: {e}")
        return False


def save_and_start():
    global bot_process, health_check_id

    # --- 输入获取 ---
    ds_key = entry_ds.get().strip()
    qq_id = entry_qq_id.get().strip().strip('\"\'')
    qq_secret = entry_qq_secret.get().strip().strip('\"\'')
    sender_email = entry_sender_email.get().strip()
    email_auth = entry_email_auth.get().strip()

    # --- 输入验证 ---
    errors = []

    valid_ds, msg_ds = validate_deepseek_key(ds_key)
    if not valid_ds:
        errors.append(f"• DeepSeek API Key：{msg_ds}")

    valid_qq, msg_qq = validate_qq_app_id(qq_id)
    if not valid_qq:
        errors.append(f"• QQ App ID：{msg_qq}")

    if not qq_secret:
        errors.append("• QQ App Secret：不能为空")

    valid_email, msg_email = validate_email(sender_email)
    if not valid_email:
        errors.append(f"• 发件人邮箱：{msg_email}")

    if errors:
        err_msg = "配置验证未通过，请修正以下问题：\n\n" + "\n".join(errors)
        logger.warning(f"输入验证失败: {errors}")
        messagebox.showwarning("⚠️ 配置验证失败", err_msg)
        return

    if not all([ds_key, qq_id, qq_secret]):
        logger.warning("核心配置不完整，阻止启动")
        messagebox.showwarning("⚠️ 警告", "核心配置必须填写完整！")
        return

    if not sender_email or not email_auth:
        response = messagebox.askyesno(
            "💡 提示",
            "您没有填写完整的邮箱配置。\n\n机器人将开启【轻量模式】正常启动，但您将【无法通过 QQ 发送文件】。\n\n确定要继续启动吗？"
        )
        if not response:
            logger.info("用户取消启动（邮箱未配置）")
            return
        logger.info("用户选择无邮箱模式启动")

    # --- 读取旧配置 ---
    env_vars = {}
    if os.path.exists(ENV_PATH):
        try:
            with open(ENV_PATH, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if "=" not in line or line.startswith("#"):
                        continue
                    k, v = line.split("=", 1)
                    env_vars[k] = v
        except Exception as e:
            logger.error(f"读取旧 .env 失败: {e}")

    # 更新配置值（清理特殊字符）
    env_vars["DEEPSEEK_API_KEY"] = safe_env_value(ds_key)
    env_vars["QQ_APP_ID"] = safe_env_value(qq_id)
    env_vars["QQ_APP_SECRET"] = safe_env_value(qq_secret)
    env_vars["SENDER_EMAIL"] = safe_env_value(sender_email)
    env_vars["EMAIL_AUTH_CODE"] = safe_env_value(email_auth)
    env_vars["RECEIVER_EMAIL"] = safe_env_value(sender_email)

    if "ADMIN_QQ_ID" not in env_vars:
        env_vars["ADMIN_QQ_ID"] = ""

    # --- 备份旧配置 ---
    backup_env(ENV_PATH)

    # --- 安全写入新配置 ---
    if not save_config(env_vars):
        messagebox.showerror("配置保存失败", f"无法写入 .env 文件。\n请检查磁盘空间和文件夹权限。")
        return

    # --- 更新环境变量 ---
    for k, v in env_vars.items():
        os.environ[k] = v

    # --- 开启 Cline 自动审批 ---
    logger.info("正在配置 Claude 自动审批...")
    
    enable_claude_auto_approve()

    # --- 切换到运行界面 ---
    config_frame.pack_forget()
    running_frame.pack(fill="both", expand=True)

    # --- 启动子进程 ---
    if getattr(sys, 'frozen', False):
        cmd = [sys.executable, "--run-bot"]
    else:
        cmd = [sys.executable, os.path.abspath(__file__), "--run-bot"]

    try:
        # 捕获子进程的 stdout/stderr 以记录日志
        bot_process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0,
            text=True,
            encoding='utf-8',
            errors='replace'
        )
        logger.info(f"机器人子进程已启动 (PID: {bot_process.pid})")
    except Exception as e:
        logger.critical(f"启动子进程失败: {e}", exc_info=True)
        messagebox.showerror("启动失败", f"无法启动后台进程：{e}")
        return

    # --- 启动异步输出读取（避免子进程输出阻塞） ---
    def read_subprocess_output(stream, log_level):
        """从子进程流中读取输出并记录到日志"""
        try:
            for line in iter(stream.readline, ''):
                if line:
                    logger.log(log_level, f"[子进程] {line.rstrip()}")
        except Exception as e:
            logger.warning(f"读取子进程输出流时出错: {e}")

    import threading
    if bot_process.stdout:
        t_out = threading.Thread(target=read_subprocess_output, args=(bot_process.stdout, logging.INFO), daemon=True)
        t_out.start()
    if bot_process.stderr:
        t_err = threading.Thread(target=read_subprocess_output, args=(bot_process.stderr, logging.ERROR), daemon=True)
        t_err.start()

    # --- 健康检查（首次检查 + 周期性检查） ---
    root.after(2000, lambda: check_bot_health(is_first_check=True))
    # 每 20 秒检查一次子进程是否存活
    health_check_id = root.after(20000, periodic_health_check)


def check_bot_health(is_first_check=False):
    """健康检查：判断子进程是否存活"""
    global bot_process
    if bot_process and bot_process.poll() is not None:
        exit_code = bot_process.poll()
        if exit_code != 0:
            logger.error(f"机器人已退出，退出码: {exit_code}")
            if is_first_check:
                messagebox.showerror("启动失败", f"机器人后台进程意外退出（退出码: {exit_code}）\n请检查日志 agent_crash_report.log")
            else:
                # 非首次退出，尝试自动重启
                logger.warning(f"机器人进程退出 (PID: {bot_process.pid}, 退出码: {exit_code})")
                messagebox.showwarning("管家异常", f"后台守护进程已停止（退出码: {exit_code}）\n\n请重新启动管家。")
        else:
            logger.info("机器人进程正常退出")


def periodic_health_check():
    """周期性健康检查，每 20 秒检查一次子进程存活状态"""
    global bot_process, health_check_id
    if bot_process and bot_process.poll() is not None:
        exit_code = bot_process.poll()
        logger.warning(f"周期性检查：机器人已退出 (退出码: {exit_code})")
        messagebox.showwarning("管家离线", f"后台守护进程已停止运行（退出码: {exit_code}）\n请重新启动管家。")
        # 停止周期性检查
        health_check_id = None
    else:
        # 子进程仍在运行，安排下一次检查
        if health_check_id is not None:
            health_check_id = root.after(20000, periodic_health_check)


def on_closing():
    """窗口关闭时的清理逻辑"""
    global bot_process, health_check_id

    logger.info("用户请求关闭窗口，开始清理...")

    # 停止健康检查
    if health_check_id:
        try:
            root.after_cancel(health_check_id)
            health_check_id = None
        except Exception as e:
            logger.warning(f"取消健康检查定时器失败: {e}")

    # 终止子进程
    if bot_process:
        try:
            logger.info(f"正在终止机器人子进程 (PID: {bot_process.pid})...")
            # 杀子进程树（含所有孙进程）
            subprocess.run(
                f"taskkill /F /T /PID {bot_process.pid}",
                shell=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=10,
                capture_output=True
            )
            bot_process.wait(timeout=3)
            logger.info("机器人子进程已终止")
        except subprocess.TimeoutExpired:
            logger.warning("等待进程退出超时，强制 kill")
            try:
                bot_process.kill()
            except Exception as e:
                logger.error(f"强制 kill 进程失败: {e}")
        except Exception as e:
            logger.error(f"终止子进程时出错: {e}")

    # 释放互斥量
    release_mutex()

    logger.info("程序退出")
    root.destroy()


# ========== 卸载功能 ==========
def uninstall_software():
    """一键卸载：借助 Windows 批处理在进程退出后自删除，解决文件占用问题"""
    global bot_process, health_check_id

    response = messagebox.askyesno(
        "⚠️ 确认卸载",
        "确定要彻底卸载【冒险王管家】吗？\n\n"
        "此操作将：\n"
        "• 结束所有管家进程\n"
        "• 删除所有管家文件\n"
        "• 不会影响 QQ 机器人的开放平台配置\n\n"
        "是否继续？"
    )
    if not response:
        logger.info("用户取消卸载")
        return

    logger.info("用户确认卸载，开始卸载流程...")

    # 停止健康检查
    if health_check_id:
        try:
            root.after_cancel(health_check_id)
            health_check_id = None
        except Exception as e:
            logger.warning(f"取消健康检查失败: {e}")

    # 收集 PID
    main_pid = os.getpid()
    bot_pid = bot_process.pid if bot_process and bot_process.poll() is None else None

    # 生成自删除批处理脚本
    script_path = os.path.join(os.environ["TEMP"], "uninstall_adventure_bot.bat")
    exe_dir = BASE_DIR

    # 构建 kill 命令（只处理还在运行的进程）
    kill_commands = ""
    if bot_pid:
        kill_commands += f"taskkill /F /T /PID {bot_pid} >nul 2>&1\n"

    # 使用 wmic 的替代方案：wmic 已弃用，改用 tasklist + taskkill 组合
    # 但为了兼容旧系统，保留 wmic 作为后备

    with open(script_path, "w", encoding="utf-8") as f:
        f.write(f"""@echo off
chcp 65001 >nul
title 正在卸载冒险王管家...
echo 正在结束管家进程...
:: 先优雅通知主进程退出
taskkill /F /PID {main_pid} >nul 2>&1
{kill_commands}
:: 等待 2 秒确保进程退出
timeout /t 2 /nobreak >nul
echo 正在删除文件...
:: 使用 rd 删除目录及其所有内容
if exist "{exe_dir}" (
    rd /s /q "{exe_dir}" >nul 2>&1
    if exist "{exe_dir}" (
        echo 部分文件被占用，使用系统清理...
        schtasks /Create /SC ONCE /TN "冒险王管家_清理_{main_pid}" /TR "cmd.exe /c timeout /t 3 /nobreak ^>nul ^&^& rd /s /q \\\"{exe_dir}\\\" ^>nul 2^>^&1 ^&^& schtasks /Delete /TN \\\"冒险王管家_清理_{main_pid}\\\" /F ^>nul 2^>^&1" /ST 00:00 /F >nul 2>&1
    )
)
echo 删除完成！
del "%~f0" >nul 2>&1
""")

    logger.info(f"卸载脚本已生成: {script_path}")

    # 释放互斥量
    release_mutex()

    # 执行批处理（不等待返回）
    subprocess.Popen(
        ["cmd", "/c", "start", "/min", script_path],
        shell=True,
        creationflags=subprocess.CREATE_NO_WINDOW
    )
    logger.info("卸载脚本已启动，正在退出启动器...")

    # 立即退出启动器
    root.quit()


# ==========================================
# GUI 界面
# ==========================================
root = tk.Tk()
root.title("冒险王管家 - 智能桌面助手")
root.geometry("500x560")
root.resizable(False, False)
root.protocol("WM_DELETE_WINDOW", on_closing)

tk.Label(root, text="🤖 冒险王管家 启动中心", font=("Microsoft YaHei", 16, "bold")).pack(pady=(15, 5))

config_frame = tk.Frame(root)
config_frame.pack(fill="both", expand=True)
running_frame = tk.Frame(root)

entry_ds = create_input_row(config_frame, "DeepSeek API Key:", True, "获取方式：\n前往 platform.deepseek.com 注册登录")
entry_qq_id = create_input_row(config_frame, "QQ 机器人 App ID:", False, "获取方式：\n前往 QQ 开放平台 (q.qq.com)")
entry_qq_secret = create_input_row(config_frame, "QQ 机器人 App Secret:", True, "获取方式：\n同上，在 QQ 开放平台的【开发设置】中获取。")

tk.Label(config_frame, text="┈┈┈┈┈┈ 👇 以下为非必填项 (无发文件需求可留空) 👇 ┈┈┈┈┈┈", fg="#888888", font=("Microsoft YaHei", 8)).pack(pady=(12, 8))

entry_sender_email = create_input_row(config_frame, "发件人邮箱 (自动支持 QQ/163/126):", False, "格式示范：\n123456@qq.com 或 admin@163.com")
entry_email_auth = create_input_row(config_frame, "邮箱 SMTP 授权码 (非登录密码):", True, "获取方式 (以QQ邮箱为例)：\n网页登录 QQ 邮箱 -> 设置 -> 账号")

btn_start = tk.Button(config_frame, text="保存配置并启动管家", font=("Microsoft YaHei", 12), bg="#0078D7", fg="white", relief="flat", padx=20, pady=2, command=save_and_start)
btn_start.pack(pady=(15, 5))

# 一键卸载按钮
btn_uninstall = tk.Button(config_frame, text="🗑️ 卸载管家", font=("Microsoft YaHei", 8), fg="#999999", relief="flat", bd=0, cursor="hand2", command=uninstall_software)
btn_uninstall.pack(pady=(0, 10))

tk.Label(running_frame, text="🟢", font=("Arial", 45)).pack(pady=(60, 0))
tk.Label(running_frame, text="管家正在后台静默护航", font=("Microsoft YaHei", 18, "bold"), fg="#0078D7").pack(pady=(10, 10))
tk.Label(running_frame, text="现在您可以将此窗口拖到一边\n随时在手机 QQ 中给机器人发送指令\n\n首次使用时，第一个向机器人发消息的 QQ 号\n将被自动绑定为最高权限主人！\n\n需要操作电脑时请向助手开始操作模式\n此模式会调用vscode中的Claude code插件\n你说的话都直接作为Claude code的命令\n\n(关闭此窗口将彻底退出管家)", font=("Microsoft YaHei", 10), fg="#666666", justify="center").pack(pady=10)
tk.Label(root, text="v2.2", fg="#CCCCCC", font=("Arial", 9, "bold")).place(relx=0.97, rely=0.98, anchor="se")

# 加载已有配置
if os.path.exists(ENV_PATH):
    try:
        with open(ENV_PATH, "r", encoding="utf-8") as f:
            for line in f:
                if "=" not in line:
                    continue
                k, v = line.split("=", 1)
                v = v.strip().strip('\"\'')
                if k == "DEEPSEEK_API_KEY":
                    entry_ds.insert(0, v)
                if k == "QQ_APP_ID":
                    entry_qq_id.insert(0, v)
                if k == "QQ_APP_SECRET":
                    entry_qq_secret.insert(0, v)
                if k == "SENDER_EMAIL":
                    entry_sender_email.insert(0, v)
                if k == "EMAIL_AUTH_CODE":
                    entry_email_auth.insert(0, v)
    except Exception as e:
        logger.warning(f"读取已有配置时出错: {e}")

logger.info("GUI 启动完成，等待用户操作")
root.mainloop()
