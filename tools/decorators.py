"""可读性提升：用装饰器消除 25+ 个工具函数中重复的 try/except + json.dumps 模板代码"""
import json
import functools
import logging

logger = logging.getLogger(__name__)


def json_result(func):
    """自动包裹 try/except + json.dumps，消除重复模板代码。

    用法：
        @json_result
        def my_tool(param: str):
            # 只管写业务逻辑，成功直接返回 dict
            return {"status": "success", "message": "搞定"}
            # 或直接抛异常
            raise ValueError("参数不对")

        无论成功/失败，装饰器自动转为 JSON 字符串。
    """
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            result = func(*args, **kwargs)
            if isinstance(result, str):
                return result  # 已序列化，直接透传
            return json.dumps(result, ensure_ascii=False)
        except Exception as e:
            logger.warning(f"工具 {func.__name__} 异常: {e}", exc_info=True)
            return json.dumps({"status": "error", "message": str(e)}, ensure_ascii=False)
    return wrapper
