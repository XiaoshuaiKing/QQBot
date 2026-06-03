"""🟢 主入口 B：纯净的命令行机器人启动脚本。

直接运行即可启动 QQ 机器人，不启动 GUI。

用法：
    python run_bot.py
"""
from bot.qq_handler import run_bot

if __name__ == "__main__":
    run_bot()
