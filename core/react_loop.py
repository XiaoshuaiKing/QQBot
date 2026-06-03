"""ReAct 思考引擎：将大模型推理循环拆分为清晰的步骤"""
import json
import re
import logging
from tools.tool_registry import AVAILABLE_TOOLS, TOOLS_SCHEMA
from core.shared_state import RuntimeContext
_ctx = RuntimeContext.get()

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────
#  第 1 步：构建初始消息
# ──────────────────────────────────────────────
def _build_messages(system_prompt: str, chat_history: list) -> list:
    """组装发送给大模型的系统提示 + 对话历史"""
    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(chat_history)
    return messages


# ──────────────────────────────────────────────
#  第 2 步：调用大模型
# ──────────────────────────────────────────────
def _call_llm(client, messages: list, tools_schema: list):
    """向 DeepSeek 发送请求，返回响应消息"""
    try:
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=messages,
            tools=tools_schema,
            tool_choice="auto",
            temperature=0.1
        )
        return response.choices[0].message
    except Exception as e:
        logger.error(f"API 请求失败: {e}")
        return None


# ──────────────────────────────────────────────
#  第 3 步：执行工具
# ──────────────────────────────────────────────
def _parse_arguments(raw: str) -> dict:
    """容错解析大模型返回的参数 JSON（清理尾逗号、代码块标记等）"""
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.strip("`").strip()
        if raw.startswith("json"):
            raw = raw[4:].strip()
    raw = re.sub(r",\s*([}\]])", r"\1", raw)  # 清理尾逗号
    kwargs = json.loads(raw)
    if not isinstance(kwargs, dict):
        raise ValueError("参数不是合法 JSON 对象")
    return kwargs


def _execute_single_tool(function_name: str, kwargs: dict) -> str:
    """执行单个工具调用，返回 JSON 结果字符串"""
    # 执行层拦截：截图功能未启用时禁止调用
    if function_name == "get_screenshot" and not _ctx.allow_screenshot:
        logger.critical(f"🛑 执行层拦截 LLM 试图违规调用 get_screenshot")
        return json.dumps({"status": "error", "message": "截图功能未启用，请用其他方式完成任务。"}, ensure_ascii=False)

    if function_name not in AVAILABLE_TOOLS:
        return json.dumps({"status": "error", "message": f"找不到工具: {function_name}"})

    try:
        result = AVAILABLE_TOOLS[function_name](**kwargs)
        return str(result)
    except Exception as e:
        return json.dumps({"status": "error", "message": f"工具执行异常: {str(e)}"})


def _execute_tools(response_message, cancellation_token) -> tuple:
    """执行大模型要求的所有工具调用。
    
    返回 (tool_results, any_success)，其中 tool_results 是追加到 messages 的列表。
    """
    results = []
    any_success = False

    for tool_call in response_message.tool_calls:
        if cancellation_token and cancellation_token.get("cancel"):
            return results, any_success  # 中断

        function_name = tool_call.function.name
        function_args_str = tool_call.function.arguments
        logger.info(f"  👉 {function_name} | 参数: {function_args_str}")

        try:
            kwargs = _parse_arguments(function_args_str)
            tool_result = _execute_single_tool(function_name, kwargs)
        except Exception as e:
            tool_result = json.dumps({"status": "error", "message": f"参数解析失败: {str(e)}"})

        logger.info(f"  📥 结果: {tool_result[:200]}")

        # 判断本轮是否有成功（截图成功不算）
        try:
            result_dict = json.loads(tool_result)
            if result_dict.get("status") == "success" and function_name != "get_screenshot":
                any_success = True
        except (json.JSONDecodeError, ValueError):
            pass

        results.append({
            "tool_call_id": tool_call.id,
            "role": "tool",
            "name": function_name,
            "content": str(tool_result)
        })

    return results, any_success


# ──────────────────────────────────────────────
#  第 4 步：生成最终回复
# ──────────────────────────────────────────────
def _summarize_errors(messages: list) -> str:
    """从 messages 中收集本轮所有工具错误信息"""
    parts = []
    for msg in messages:
        if msg.get("role") != "tool":
            continue
        try:
            d = json.loads(msg["content"])
            if d.get("status") == "error":
                parts.append(f"[{msg.get('name', '')}] {d.get('message', '')}")
        except Exception:
            pass
    return "; ".join(parts[:3]) if parts else "未知错误"


def _generate_final_reply(client, messages: list, any_success: bool, max_iterations: int) -> str:
    """生成最终回复给用户：成功时让模型总结，失败时让模型汇报错误。
    
    返回回复文本。
    """
    if any_success:
        messages.append({
            "role": "system",
            "content": "任务已成功完成，请直接向主人报告结果，禁止再调用任何工具。"
        })
    else:
        error_detail = _summarize_errors(messages)
        messages.append({
            "role": "system",
            "content": (
                f"已达到最大步数仍未成功。工具返回的具体错误: {error_detail}。"
                "请直接向主人汇报具体失败原因（工具返回的真实错误信息），"
                "绝对禁止建议主人\"手动操作\"、\"自己打开浏览器\"、\"手动输入网址\"等。"
                "你是远程自动化机器人，你的职责就是用工具完成任务，而不是让主人替你干活。"
            )
        })

    try:
        final_response = client.chat.completions.create(
            model="deepseek-chat",
            messages=messages,
            temperature=0.1
        )
        return final_response.choices[0].message.content or "任务已完成。"
    except Exception as e:
        return f"任务执行完毕，但生成回复失败: {str(e)}"


# ──────────────────────────────────────────────
#  主循环
# ──────────────────────────────────────────────
def run_agent_loop(client, system_prompt, chat_history, max_iterations=6,
                    cancellation_token=None, tools_schema=None):
    """ReAct 主循环：思考 → 调用工具 → 观察结果 → 继续思考

    参数：
        client: OpenAI 兼容客户端（实际是 DeepSeek）
        system_prompt: 系统提示词
        chat_history: 对话历史
        max_iterations: 最大循环次数（默认 6）
        cancellation_token: {"cancel": bool} 用于外部中断
        tools_schema: 工具列表 Schema
    """
    if tools_schema is None:
        tools_schema = TOOLS_SCHEMA

    latest_query = chat_history[-1]["content"]
    logger.info(f"🤖 收到任务: {latest_query}")

    messages = _build_messages(system_prompt, chat_history)

    for iteration in range(1, max_iterations + 1):
        # ——— 刹车检测 ———
        if cancellation_token and cancellation_token.get("cancel"):
            logger.warning("🛑 紧急刹车")
            return "🛑 任务已强行中断"

        logger.info(f"🔄 第 {iteration} 轮思考")

        # ——— 调用大模型 ———
        response_message = _call_llm(client, messages, tools_schema)
        if response_message is None:
            return "❌ API 请求失败"
        
        # 🌟 【新增补丁】拦截 DeepSeek 泄露的 DSML 底层代码
        if response_message.content and "<| |DSML|" in response_message.content:
            logger.warning("检测到大模型泄露 DSML 标签，拦截处理。")
            # 删掉所有 DSML 相关的乱码
            clean_content = re.sub(r'<\|\s*\|DSML\|.*?$', '', response_message.content, flags=re.DOTALL).strip()
            
            # 强制清空 tool_calls（因为它已经乱码了，没法执行）
            response_message.tool_calls = None
            
            if clean_content:
                response_message.content = clean_content + "\n\n⚠️ 抱歉主人，我的动作执行模块刚才卡壳了，请您重新下达指令。"
            else:
                response_message.content = "⚠️ 动作执行出现乱码，请重新下达指令。"

        messages.append(response_message)

        # ——— 没有工具调用 → 任务完成 ———
        if not response_message.tool_calls:
            logger.info("✅ 任务完成（无工具调用）")
            return response_message.content or "任务已完成。"

        # ——— 执行工具 ———
        logger.info(f"🛠️ 调用 {len(response_message.tool_calls)} 个工具")
        tool_results, any_success = _execute_tools(response_message, cancellation_token)

        # 刹车检测（执行过程中被中断）
        if cancellation_token and cancellation_token.get("cancel"):
            return "🛑 任务已中断"

        messages.extend(tool_results)

        # ——— 判断是继续还是生成最终回复 ———
        if any_success or iteration >= max_iterations:
            final_reply = _generate_final_reply(client, messages, any_success, max_iterations)
            logger.info(f"📤 最终回复: {final_reply[:200]}")
            return final_reply

    return "⚠️ 循环异常终止"
