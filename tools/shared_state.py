"""向后兼容重导出：所有状态管理已迁移至 core.shared_state。

新代码请直接使用：
    from core.shared_state import RuntimeContext
"""
from core.shared_state import RuntimeContext, close_pw_browser, reset_task_state

# 保持原有 import 路径可用
__all__ = ["RuntimeContext", "close_pw_browser", "reset_task_state"]
