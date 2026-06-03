"""全局状态管理：RuntimeContext 单例，所有状态集中管理"""
import time
import os
import shutil
import logging

logger = logging.getLogger(__name__)

class RuntimeContext:
    """统一的应用上下文单例。

    所有共享状态集中管理，避免各模块随意 import 模块变量直接赋值。
    需要新增状态时在这里加属性，方便全局搜索引用点。
    """
    _instance = None

    def __init__(self):
        # ————— QQ 连接 —————
        self.loop = None           # asyncio 事件循环
        self.api = None            # QQ 机器人 API 实例
        self.current_user_id = None

        # ————— 任务控制 —————
        self.cancel_token = None   # {"cancel": bool} 用于紧急刹车
        self.allow_screenshot = False
        self.screenshot_call_count = 0
        self._GET_SCREENSHOT_HARD_DISABLED = True
        self.is_operation_mode = False

        # ————— 浏览器子进程（避免僵尸） —————
        self._browser_process = None   # subprocess.Popen 对象
        self._browser_temp_dir = None  # 独立 user-data-dir 路径，close 时一并清理

    @classmethod
    def get(cls) -> 'RuntimeContext':
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def close_browser(self):
        """释放浏览器资源并清理僵尸进程与临时目录"""
        # 1) 杀后台浏览器子进程（防止僵尸）
        if self._browser_process:
            try:
                self._browser_process.kill()
                self._browser_process.wait(timeout=5)
                logger.info("🧹 已终止浏览器子进程")
            except Exception as e:
                logger.warning(f"终止浏览器进程失败: {e}")
            self._browser_process = None

        # 3) 清理 Temp 中的独立 user-data-dir（防止撑爆 C 盘）
        if self._browser_temp_dir and os.path.exists(self._browser_temp_dir):
            try:
                shutil.rmtree(self._browser_temp_dir, ignore_errors=True)
                logger.info(f"🧹 已清理临时浏览器目录: {self._browser_temp_dir}")
            except Exception as e:
                logger.warning(f"清理临时目录失败: {e}")
            self._browser_temp_dir = None

    def reset_task_state(self):
        """每轮新任务开始时重置状态"""
        self.allow_screenshot = False
        self.cancel_token = None
        self.screenshot_call_count = 0
        self._GET_SCREENSHOT_HARD_DISABLED = True


def close_pw_browser():
    RuntimeContext.get().close_browser()


def reset_task_state():
    RuntimeContext.get().reset_task_state()
