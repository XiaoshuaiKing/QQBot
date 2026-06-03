🤖 冒险王管家 - 桌面全栈智能体 (Desktop AI Agent)
这是一个基于大模型 ReAct 架构打造的本地 RPA 数字伴侣。通过接入 QQ 机器人通道，你可以随时随地使用手机发送自然语言指令，让它自动接管并操控你的 Windows 电脑，完成包括文件搜救、网页交互、系统 UI 透视、代码开发等一系列复杂的跨应用任务。

<img width="800" height="450" alt="1" src="https://github.com/user-attachments/assets/6aa4e752-07e4-4a72-98a8-b607d7c00877" />
<img width="800" height="450" alt="3" src="https://github.com/user-attachments/assets/2a849040-9b9e-4aac-bcf5-66eca67b7ec1" />

✨ 核心特性 (Key Features)
🎮 桌面级全能控制 (Desktop Automation)
- 【独家功能】UI 结构透视与手术刀操控：无需截图！管家自带“X光透视眼”，能直接扫描并读取 Windows 桌面软件（如微信、ERP系统等）的底层控件树，精准锁定目标按钮进行点击或文本输入，零延迟、绝对精准！
- 雷达级文件搜救与投递：全盘纵深秒搜文件，不仅能直接在电脑上为你打开，更能将指定文件通过邮件或 QQ 一键投递到你的手机。
- 千里眼与剪贴板接管：说出"截屏"即可捕捉电脑全屏高清快照推送至手机 QQ；双向自由读写电脑剪贴板。

👨‍💻 AI 编程自动化 (AI Coding Agent)
- 【独家黑科技】Claude Code / Trae 无缝接管：只需发送“打开操作模式”，管家将化身研发项目经理，自动唤醒 VS Code，强行夺取系统焦点，并将你的开发需求精准投递给 Claude Code。支持自动授权与连续对话上下文保持，实现真正的无人值守 AI 编程。

🌐 网页特工 (Web Automation)
- 无感接管 (CDP 引擎)：智能探测并挂载用户电脑现有的 Edge/Chrome 浏览器，实现无缝接管，共享账号登录状态。全自动交互爬取，支持自然语言驱动的网页定位与点击。

🛡️ 安全防御 (Ultimate Safety)
- 基因级自动认主：摒弃繁琐的账号配置，首次启动时，第一个向机器人发送消息的 QQ 号将被静默锁定为最高权限管理员。
- 一键物理刹车 (Kill Switch)：随时发送“停止”，系统瞬间切断底层网络与操作动作。

📂 项目架构 (Project Structure)
本项目采用了工业级的模块化设计：
- app_launcher.py：(GUI 启动器) 多进程网关与系统互斥锁守护。
- bot/qq_handler.py：(主控中枢) 负责长链接监听、认主鉴权与模式分发。
- core/react_loop.py：(思考引擎) ReAct 决策核心，内置 LLM 幻觉纠错拦截。
- tools/*：(超能力兵器库) 按照 OS、Web、UI、Coding 严格拆分的系统级底层执行工具。


## 🛠️ 开发者指南 (Developer Guide)

### 1. 环境准备
本项目要求 Python 3.10+ 环境。建议使用虚拟环境：
`pip install -r requirements.txt`

### 2. 浏览器自动化预备
本项目使用 Playwright 进行网页接管，首次运行前需安装浏览器内核：
`playwright install chromium`

### 3. 运行与调试
* **GUI 启动**：运行 `python app_launcher.py`
* **无界面纯净启动**：配置好 `.env` 后，运行 `python run_bot.py`

### 4. 重新打包为 EXE
`python build.py`
打包产物将生成在 `dist/冒险王管家` 目录下。

<img width="800" height="450" alt="3" src="https://github.com/user-attachments/assets/42f18f34-eaa2-4606-aa0d-ebbe0b34abef" />





<img width="800" height="450" alt="1" src="https://github.com/user-attachments/assets/6aa4e752-07e4-4a72-98a8-b607d7c00877" />

