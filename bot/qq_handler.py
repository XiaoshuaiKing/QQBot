# qq_main.py → bot/qq_handler.py
"""QQ 机器人主控中枢：长连接监听、自动认主、消息分发"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import time
from datetime import datetime

# 🌟 记录机器人的真实启动时间
BOT_START_TIME = time.time()

import logging
# 必须在任何第三方库导入之前配置日志

class _SafeStreamHandler(logging.StreamHandler):
    """安全的流处理器：编码失败时静默跳过，避免 PyInstaller windowed 模式下 GBK 崩溃"""
    def emit(self, record):
        try:
            super().emit(record)
        except Exception:
            pass

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler("agent_run.log", encoding='utf-8'),
        _SafeStreamHandler(sys.stdout)
    ],
    force=True
)
logger = logging.getLogger(__name__)

logger.info("=" * 50)
logger.info("🚀 冒险王管家 v2.2 启动中（截图已默认禁用）")
logger.info("=" * 50)

import asyncio
import glob
import json

import botpy
from botpy.message import C2CMessage
from openai import OpenAI

from core.config import load_config, validate_config
from core.react_loop import run_agent_loop
from core.session import UserSession, SessionManager
from core.shared_state import RuntimeContext
from tools.tool_registry import TOOLS_SCHEMA
from .msg_parser import (
    is_stop_command, is_clear_memory_command,
    is_enter_operation_mode, is_exit_operation_mode,
    has_screenshot_keyword, 
)

_ctx = RuntimeContext.get()  # 统一单例，所有状态走这里


# ──────────────────────────────────────────────
#  路径与配置
# ──────────────────────────────────────────────
CONFIG = load_config()
QQ_APP_ID = CONFIG["QQ_APP_ID"]
QQ_APP_SECRET = CONFIG["QQ_APP_SECRET"]
DEEPSEEK_API_KEY = CONFIG["DEEPSEEK_API_KEY"]
ADMIN_QQ_ID = CONFIG["ADMIN_QQ_ID"]
MAX_HISTORY_LENGTH = CONFIG["MAX_HISTORY_LENGTH"]
MEMORY_TTL_SECONDS = CONFIG["MEMORY_TTL_SECONDS"]

if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_PATH = os.path.join(BASE_DIR, ".env")

validate_config(CONFIG)

client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url="https://api.deepseek.com/v1")


# ──────────────────────────────────────────────
#  日志清理
# ──────────────────────────────────────────────
def _clean_old_logs():
    """启动时清理旧日志，botpy.log* 保留最近 3 份，单文件超 5MB 清空"""
    log_dir = BASE_DIR
    botpy_logs = sorted(
        glob.glob(os.path.join(log_dir, "botpy.log*")),
        key=lambda p: os.path.basename(p),
        reverse=True
    )
    for fpath in botpy_logs[3:]:
        try:
            os.remove(fpath)
            logger.info(f"🧹 已清理旧日志: {os.path.basename(fpath)}")
        except OSError as e:
            logger.warning(f"清理旧日志失败 {os.path.basename(fpath)}: {e}")

    for name in ["agent_run.log", "agent_crash_report.log"]:
        fpath = os.path.join(log_dir, name)
        if os.path.exists(fpath) and os.path.getsize(fpath) > 5 * 1024 * 1024:
            try:
                open(fpath, "w").close()
                logger.info(f"🧹 日志超过 5MB，已清空: {name}")
            except OSError as e:
                logger.warning(f"清空日志失败 {name}: {e}")


# ──────────────────────────────────────────────
#  用户会话管理（已提取到 core.session）
# ──────────────────────────────────────────────
# UserSession 和 SessionManager 直接从 core.session 导入使用


# ──────────────────────────────────────────────
#  认主逻辑
# ──────────────────────────────────────────────
def _persist_admin_id(user_openid: str) -> bool:
    """把管理员 QQ ID 写入 .env 文件，返回是否成功"""
    try:
        temp_path = ENV_PATH + ".tmp"
        if os.path.exists(ENV_PATH):
            with open(ENV_PATH, "r", encoding="utf-8") as f:
                lines = f.readlines()
        else:
            lines = []
        found = False
        with open(temp_path, "w", encoding="utf-8") as f:
            for line in lines:
                if line.startswith("ADMIN_QQ_ID="):
                    f.write(f"ADMIN_QQ_ID={user_openid}\n")
                    found = True
                else:
                    f.write(line)
            if not found:
                f.write(f"ADMIN_QQ_ID={user_openid}\n")
        os.replace(temp_path, ENV_PATH)
        return True
    except Exception as e:
        logger.error(f"写入 ADMIN_QQ_ID 失败: {e}")
        return False


# ──────────────────────────────────────────────
#  系统提示词
# ──────────────────────────────────────────────
SYSTEM_PROMPT = """你是一个常驻在用户电脑桌面端的全栈式 RPA 智能体助理。你叫冒险王管家。
你拥有外部工具库，可以通过连续思考和调用工具来直接控制主人的电脑。
行为准则：
1. 【防误触安全锁】：当主人要求关闭 WPS 或 VSCode 等可能存在未保存数据的软件时，你必须在聊天中明确询问主人是否确认关闭。得到确认后，重新调用工具并带上 force_execute=True 参数。
2. 【网页操作】：利用 open_website、smart_web_operate、extract_web_content、click_web_element 接管浏览器。
   - 只打开网页：单独调用 open_website。
   - ⚠️ 打开并提取内容：必须同一轮同时调用 open_website + extract_web_content（两个工具一起调，因为 open_website 成功后循环会退出，来不及补 extract）。
3. 【剪贴板】：随时通过读写剪贴板帮主人处理代码/文本。
4. 【搜救与提醒】：利用 find_and_open_file 帮主人找文件；利用 set_reminder 帮主人定闹钟。
4.5 【文件编辑】：利用 read_text_file 读文件、write_text_file 写文件、rename_file 改名。写文件前必须先告知主人要写什么内容到哪个路径，得到主人同意再执行。
5. 【远程自动化机器人铁律】⚠️ 你是远程自动化机器人，你的使命就是用工具替主人完成任务。绝对禁止以下行为：
   - 禁止建议主人"手动打开浏览器"、"自己输入网址"、"手动操作"等
   - 禁止说"建议你手动..."、"请你自己..."、"你可以手动..."
   - 如果工具多次失败，如实汇报工具返回的具体错误信息（如"打开网页超时"、"浏览器启动失败"等），让主人知道真实原因，方便他排查电脑问题。
6. 【桌面软件操作】：
   - 打开任意软件：统一用 open_software(name="软件名")。
   - 操控软件：优先用 press_keys 模拟键盘。微信/QQ/钉钉等不支持 inspect_window_ui 时，直接用键盘。
   - 微信登录必杀技：打开微信后，如果是"进入微信"的界面，必须立刻调用 press_keys(keys="enter") 模拟回车键，即可瞬间登入，切勿让主人自己扫码！
7. 【一次完工原则】工具返回 success 后，必须立即用一句话告知主人，禁止再调任何工具。
8. 【效率约束】：任务尽量 2 轮完成，第一轮就调用正确的工具一步到位。"""


# ──────────────────────────────────────────────
#  QQ 机器人客户端
# ──────────────────────────────────────────────
class AgentBot(botpy.Client):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.session_manager = SessionManager(
            admin_qq_id=ADMIN_QQ_ID,
            ttl=MEMORY_TTL_SECONDS,
            max_history=MAX_HISTORY_LENGTH
        )

    async def on_ready(self):
        _clean_old_logs()
        _ctx.loop = asyncio.get_running_loop()
        _ctx.api = self.api
        logger.info(
            f"✅ 机器人「{self.robot.name}」就位！"
            f"当前主人: {'已绑定' if self.session_manager.admin_qq_id else '未绑定，等待首次认主...'}"
        )

    async def on_c2c_message_create(self, message: C2CMessage):
        try:
            msg_time = datetime.fromisoformat(message.timestamp.replace("Z", "+00:00"))
            if msg_time.timestamp() < BOT_START_TIME - 10:
                logger.info(f"🚫 忽略开机前的陈年旧账: {message.content}")
                return
        except Exception:
            pass

        user_msg = message.content.strip()
        user_openid = message.author.user_openid
        session = self.session_manager.get_session(user_openid)

        # ——— 步骤 1：自动认主 ———
        if not await self._try_bind_owner(user_openid, message):
            return

        # ——— 步骤 2：权限校验 ———
        if not self._is_authorized(user_openid):
            return

        logger.info(f"[QQ] {user_msg}")

        # ——— 步骤 3：处理特殊命令 ———
        if await self._handle_special_commands(user_msg, user_openid, session, message):
            return

        # ——— 步骤 4：准备工具列表 ———
        active_tools = self._build_active_tools(user_msg)

        # ——— 步骤 5：执行 ReAct 循环 ———
        await self._run_react_loop(user_msg, user_openid, session, active_tools, message)

    # ─── 认主 ───
    async def _try_bind_owner(self, user_openid: str, message: C2CMessage) -> bool:
        """如果还没有主人，绑定当前用户为主人。返回 True 表示继续处理消息。"""
        if self.session_manager.admin_qq_id:
            return True

        async with self.session_manager._bind_lock:
            if self.session_manager.admin_qq_id:
                return True  # 被别人抢先了

            logger.info(f"🎉 首次认主: {user_openid}")
            if _persist_admin_id(user_openid):
                self.session_manager.admin_qq_id = user_openid
                os.environ["ADMIN_QQ_ID"] = user_openid

            await _ctx.api.post_c2c_message(
                openid=user_openid, msg_type=0, msg_seq=message.msg_seq,
                content="🎉 绑定成功，开始执行您的指令。"
            )
            return False  # 绑主的消息不处理

    # ─── 权限 ───
    def _is_authorized(self, user_openid: str) -> bool:
        """如果不是主人，静默忽略"""
        return user_openid == self.session_manager.admin_qq_id

    # ─── 特殊命令 ───
    async def _handle_special_commands(self, user_msg: str, user_openid: str,
                                        session: UserSession, message: C2CMessage) -> bool:
        """处理停止、清记忆、模式切换等命令。返回 True 表示已处理。"""

        # 停止
        if is_stop_command(user_msg):
            if session.cancel_token:
                session.cancel_token["cancel"] = True
            else:
                await _ctx.api.post_c2c_message(
                    openid=user_openid, msg_type=0, msg_seq=message.msg_seq,
                    content="当前无任务运行"
                )
            return True

        # 清除记忆
        if is_clear_memory_command(user_msg):
            session.clear_memory()
            await _ctx.api.post_c2c_message(
                openid=user_openid, msg_type=0, msg_seq=message.msg_seq,
                content="🧹 记忆已清空"
            )
            return True

        # 进入操作模式
        if is_enter_operation_mode(user_msg):
            _ctx.is_operation_mode = True

            from tools.coding_tools import prewarm_vscode
            import asyncio
            asyncio.create_task(asyncio.to_thread(prewarm_vscode))

            await _ctx.api.post_c2c_message(
                openid=user_openid, msg_type=0, msg_seq=message.msg_seq,
                content="👨‍💻 已切换至【操作模式】！\n接下来的所有指令将直接发送给 VS Code 中的 Claude。\n如需切回管家，请发送「退出操作模式」。"
            )
            return True

        # 退出操作模式
        if is_exit_operation_mode(user_msg):
            _ctx.is_operation_mode = False
            await _ctx.api.post_c2c_message(
                openid=user_openid, msg_type=0, msg_seq=message.msg_seq,
                content="🏠 已退出操作模式，冒险王大管家重新接管。"
            )
            return True

        return False

    # ─── 构建工具列表 ───
    def _build_active_tools(self, user_msg: str) -> list:
        """根据用户消息决定是否开放截图工具。
        
        用户消息包含"截图"等关键词时才开放，否则从工具列表中移除。
        """
        _ctx.reset_task_state()
        _ctx.allow_screenshot = has_screenshot_keyword(user_msg)
        _ctx.current_user_id = None  # 后续会设置

        if _ctx.allow_screenshot:
            logger.info("📸 截图功能已启用")
            return TOOLS_SCHEMA
        else:
            active = [t for t in TOOLS_SCHEMA if t["function"]["name"] != "get_screenshot"]
            _ctx._GET_SCREENSHOT_HARD_DISABLED = True
            names = [t["function"]["name"] for t in active]
            logger.info(f"🚫 截图已移除，可用工具: {names}")
            return active

    # ─── 操作模式转发 ───
    async def _handle_operation_mode(self, user_msg: str, user_openid: str,
                                   message: C2CMessage) -> bool:
        """如果处于操作模式，将消息无脑透传给 Claude。"""
        if not getattr(_ctx, 'is_operation_mode', False):
            return False

        from tools.coding_tools import call_vscode_claude
        await _ctx.api.post_c2c_message(
            openid=user_openid, msg_type=0, msg_seq=message.msg_seq,
            content="🚀 正在将指令下发给 Claude..."
        )
        try:
            result_str = await asyncio.to_thread(call_vscode_claude, user_msg)
            result = json.loads(result_str)
            reply = "✅ 任务已投递，Claude 正在干活" if result.get("status") == "success" else f"❌ 投递失败: {result.get('message')}"
            await _ctx.api.post_c2c_message(
                openid=user_openid, msg_type=0, msg_seq=message.msg_seq,
                content=reply
            )
        except Exception as e:
            await _ctx.api.post_c2c_message(
                openid=user_openid, msg_type=0, msg_seq=message.msg_seq,
                content=f"⚠️ 投递异常: {str(e)}"
            )
        return True

    # ─── ReAct 循环 ───
    async def _run_react_loop(self, user_msg: str, user_openid: str,
                               session: UserSession, active_tools: list,
                               message: C2CMessage):
        """执行 ReAct 推理循环，处理用户消息"""

        # 操作模式优先
        if await self._handle_operation_mode(user_msg, user_openid, message):
            return

        # 保存用户消息到记忆
        session.add_message("user", user_msg)
        session.trim_history(self.session_manager.max_history)

        # 设置取消令牌
        session.cancel_token = {"cancel": False}
        _ctx.cancel_token = session.cancel_token
        _ctx.current_user_id = user_openid

        try:
            def _run(cl, prompt, hist, iters, token, tools):
                return run_agent_loop(cl, prompt, hist, iters, token, tools_schema=tools)

            final_reply = await asyncio.to_thread(
                _run,
                client, SYSTEM_PROMPT,
                session.memory, 6,
                session.cancel_token, active_tools
            )

            session.add_message("assistant", final_reply)
            await _ctx.api.post_c2c_message(
                openid=user_openid, msg_type=0, msg_seq=message.msg_seq,
                content=final_reply
            )

        except Exception as e:
            if session.memory:
                session.memory.pop()
            logger.error(f"❌ 运行崩溃: {str(e)}", exc_info=True)
            await _ctx.api.post_c2c_message(
                openid=user_openid, msg_type=0, msg_seq=message.msg_seq,
                content=f"⚠️ 执行异常: {str(e)}"
            )


# ──────────────────────────────────────────────
#  启动入口
# ──────────────────────────────────────────────
def run_bot(appid: str = None, secret: str = None):
    """启动 QQ 机器人"""
    intents = botpy.Intents.all()
    bot = AgentBot(intents=intents)
    logger.info("🚀 启动中枢...")
    bot.run(appid=appid or QQ_APP_ID, secret=secret or QQ_APP_SECRET)


if __name__ == "__main__":
    run_bot()
