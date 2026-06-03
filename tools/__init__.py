"""tools 动作执行层 —— 按领域拆分的工具集。

- os_tools      — 文件读写、进程杀启、cmd 执行、系统工具
- web_tools     — 纯网页与浏览器控制 (Playwright 相关)
- ui_tools      — uiautomation 透视与 pyautogui 模拟
- coding_tools  — VSCode / Cline 联动等极客工具
- tool_registry — 登记处：汇总所有工具并提供给大模型
- decorators    — 工具通用的装饰器 (如 @json_result)
- file_cache    — 文件路径缓存逻辑
- shared_state  — 向后兼容重导出 → core.shared_state.RuntimeContext
"""
