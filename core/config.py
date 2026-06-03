"""配置管理：专门负责读取 .env、校验配置项。

从 .env 文件加载所有运行所需的环境变量，并对外提供统一的配置访问接口。
"""
import os
import sys
import logging

logger = logging.getLogger(__name__)

# ── 基础路径 ────────────────────────────────────────────────

if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ENV_PATH = os.path.join(BASE_DIR, ".env")


# ── 配置加载 ────────────────────────────────────────────────

def load_config():
    """从 .env 文件读取配置，返回配置字典，必要时退出进程。

    只在 bot 子进程（--run-bot 模式）中调用；GUI 模式的配置由 app_launcher 的 save_config 写入。
    """
    from dotenv import load_dotenv
    load_dotenv(ENV_PATH)

    config = {
        "QQ_APP_ID": os.getenv("QQ_APP_ID", "").strip(),
        "QQ_APP_SECRET": os.getenv("QQ_APP_SECRET", "").strip(),
        "DEEPSEEK_API_KEY": os.getenv("DEEPSEEK_API_KEY", "").strip(),
        "ADMIN_QQ_ID": os.getenv("ADMIN_QQ_ID", "").strip(),
        "MAX_HISTORY_LENGTH": int(os.getenv("MAX_HISTORY_LENGTH", "10")),
        "MEMORY_TTL_SECONDS": int(os.getenv("MEMORY_TTL_SECONDS", "3600")),
    }
    return config


def validate_config(config: dict):
    """验证核心配置的完整性与格式，失败则打印错误并退出。"""
    errors = []

    if not config["QQ_APP_ID"]:
        errors.append("QQ_APP_ID 缺失")
    elif not config["QQ_APP_ID"].isdigit():
        errors.append("QQ_APP_ID 必须为纯数字")

    if not config["QQ_APP_SECRET"]:
        errors.append("QQ_APP_SECRET 缺失")

    if not config["DEEPSEEK_API_KEY"]:
        errors.append("DEEPSEEK_API_KEY 缺失")
    elif not config["DEEPSEEK_API_KEY"].startswith("sk-"):
        errors.append("DEEPSEEK_API_KEY 格式错误，应以 'sk-' 开头")

    if errors:
        logger.critical("配置验证失败: " + "; ".join(errors))
        print("❌ 致命错误：配置验证未通过！")
        for err in errors:
            print(f"   • {err}")
        sys.exit(1)

    logger.info(f"配置验证通过 (AppID: {config['QQ_APP_ID'][:4]}****)")
