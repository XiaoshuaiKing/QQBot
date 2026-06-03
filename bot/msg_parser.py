"""消息解析器：解析用户指令、判断特殊命令。

负责判断停止、清记忆、代码模式切换等特殊指令，把逻辑从 qq_handler 中抽离。
"""
import logging

logger = logging.getLogger(__name__)


def is_stop_command(user_msg: str) -> bool:
    """是否为停止 / 中断命令"""
    return user_msg in ["停止", "别动", "停", "停止任务"]


def is_clear_memory_command(user_msg: str) -> bool:
    """是否为清除记忆命令"""
    return user_msg in ["清除记忆", "洗脑"]


def is_enter_operation_mode(user_msg: str) -> bool:
    """是否为进入操作模式命令（已升级为模糊匹配）"""
    # 🌟 【修复】必须先排除带有“退出”的命令，防止误判为进入！
    if "退出" in user_msg:
        return False
        
    keywords = ["进入操作模式", "开启操作", "操作模式", "claude", "打开操作模式"]
    return any(k in user_msg for k in keywords)

def is_exit_operation_mode(user_msg: str) -> bool:
    """是否为退出操作模式命令"""
    keywords = ["退出操作模式", "退出操作", "退出代码"]
    # 为防止你单发一个“退出”引发误触，如果只发两个字必须是绝对相等
    if user_msg == "退出":
        return True
    return any(k in user_msg for k in keywords)


def has_screenshot_keyword(user_msg: str) -> bool:
    """用户消息是否包含截图相关关键词"""
    kw = ["截图", "截屏", "屏幕", "快照", "看看", "截个"]
    return any(k in user_msg for k in kw)
