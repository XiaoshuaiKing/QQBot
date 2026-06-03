"""网页与浏览器控制工具 —— Playwright 相关。

提供浏览器生命周期管理（启动/连接/关闭）与网页操作（打开/搜索/提取/点击）。
"""
import os
import json
import time
import logging
import subprocess
import functools
import urllib.request

from core.shared_state import RuntimeContext

logger = logging.getLogger(__name__)
_ctx = RuntimeContext.get()


# ── 浏览器辅助函数 ──────────────────────────────────────────

def _wait_for_cdp(timeout=20):
    """轮询等待 localhost:9222 调试端口就绪"""
    for _ in range(timeout):
        try:
            resp = urllib.request.urlopen("http://localhost:9222/json/version", timeout=2)
            if resp.status == 200:
                return True
        except Exception:
            pass
        time.sleep(1)
    return False


def _get_cdp_browser(p):
    """智能获取浏览器实例：优先直连，连不上则强行重启默认浏览器并恢复标签页"""
    if _ctx.cancel_token and _ctx.cancel_token.get("cancel"):
        raise InterruptedError("操作被用户取消")

    # 1. 尝试直接连接（既然你已经改了快捷方式，这里 99% 的情况会直接秒连成功！）
    for port in [9222, 9223]:
        try:
            browser = p.chromium.connect_over_cdp(f"http://localhost:{port}", timeout=2000)
            logger.info(f"✅ 成功连接至已有的调试端口 {port}。")
            return browser
        except Exception:
            continue

    logger.info("🔄 未检测到调试端口，准备重启默认浏览器注入端口...")
    
    # 2. 从注册表动态获取系统的“默认浏览器”路径
    import winreg
    browser_path = None
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\http\UserChoice") as key:
            prog_id = winreg.QueryValueEx(key, "Progid")[0]
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, rf"{prog_id}\shell\open\command") as key:
            cmd = winreg.QueryValue(key, None)
            import re
            match = re.search(r'"([^"]*\.exe)"', cmd, re.IGNORECASE)
            if match:
                browser_path = match.group(1)
    except Exception as e:
        logger.warning(f"读取默认浏览器失败: {e}")

    if not browser_path or not os.path.exists(browser_path):
        browser_path = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

    exe_name = os.path.basename(browser_path)

    # 3. 杀掉当前未开端口的后台进程
    subprocess.run(f"taskkill /F /IM {exe_name} /T", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    # 4. 用主人的原生配置强行拉起，带上恢复标签页参数（原汁原味，不加沙盒参数）
    logger.info(f"🚀 正在注入调试端口并重启: {exe_name}")
    _ctx._browser_process = subprocess.Popen([
        browser_path,
        '--remote-debugging-port=9222',
        '--remote-allow-origins=*',
        '--restore-last-session'  # 自动恢复刚才杀掉的网页，无缝衔接！
    ], shell=False)

    time.sleep(3) 
    return p.chromium.connect_over_cdp("http://localhost:9222", timeout=10000)


def _get_safe_context(browser):
    if not browser.contexts:
        return browser.new_context()
    return browser.contexts[0]


def _format_url(url):
    url = url.strip()
    if url.startswith("http"):
        return url
    shortcuts = {
        "deepseek": "chat.deepseek.com",
        "baidu": "www.baidu.com",
        "bilibili": "www.bilibili.com",
        "taobao": "www.taobao.com",
        "jd": "www.jd.com",
        "github": "github.com",
        "douyin": "www.douyin.com",
        "weibo": "weibo.com",
        "doubao": "www.doubao.com"
    }
    url_lower = url.lower()
    if url_lower in shortcuts:
        return "https://" + shortcuts[url_lower]
    if "." not in url:
        return url
    return "https://" + url


def _safe_goto(page, url, timeout_sec=15):
    if _ctx.cancel_token and _ctx.cancel_token.get("cancel"):
        raise InterruptedError("跳转被取消")
    try:
        page.goto(url, timeout=timeout_sec * 1000, wait_until="domcontentloaded")
    except Exception as e:
        if "timeout" in str(e).lower():
            raise TimeoutError(f"网页加载超时（{timeout_sec}秒）")
        raise


# ── Playwright 上下文装饰器 ─────────────────────────────────

def _with_browser(func):
    """装饰器：局部建立 Playwright 连接，利用后台常驻进程实现秒连"""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = _get_cdp_browser(p)
            context = _get_safe_context(browser)
            return func(*args, browser=browser, context=context, **kwargs)
    return wrapper


# ── 网页工具函数 ────────────────────────────────────────────

@_with_browser
def open_website(url, browser=None, context=None):
    try:
        url = _format_url(url)
        if not url.startswith("http"):
            return json.dumps({"status": "error", "message": f"无效的网址: {url}"})
        from urllib.parse import urlparse
        main_domain = (urlparse(url).hostname or "").lower()
        if main_domain.startswith("www."):
            main_domain = main_domain[4:]
        target_page = next((page for page in context.pages if main_domain in page.url.lower()), None)
        if target_page:
            target_page.bring_to_front()
            msg = "网页已切换至前台"
        else:
            if len(context.pages) == 1 and context.pages[0].url in ["about:blank", "chrome://newtab/", "edge://newtab/"]:
                target_page = context.pages[0]
            else:
                target_page = context.new_page()
            _safe_goto(target_page, url)
            msg = "网页已打开"
        return json.dumps({"status": "success", "message": msg})
    except InterruptedError:
        return json.dumps({"status": "error", "message": "操作被用户取消"})
    except TimeoutError as e:
        return json.dumps({"status": "error", "message": str(e)})
    except Exception as e:
        return json.dumps({"status": "error", "message": f"打开失败: {str(e)}"})


@_with_browser
def smart_web_operate(url, css_selector, keyword, browser=None, context=None):
    try:
        url = _format_url(url)
        if not url.startswith("http"):
            return json.dumps({"status": "error", "message": f"无效的网址: {url}"})
        domain = url.replace("https://", "").replace("http://", "").split("/")[0]
        target_page = next((page for page in context.pages if domain in page.url), None)
        if target_page:
            target_page.bring_to_front()
        else:
            target_page = context.new_page()
            _safe_goto(target_page, url)
        success = False
        for sel in [css_selector, "textarea", "input[type='text']", "#kw", ".search-input"]:
            try:
                target_page.fill(sel, keyword, timeout=3000)
                success = True
                break
            except Exception:
                continue
        if not success:
            return json.dumps({"status": "error", "message": "未找到输入框"})
        target_page.keyboard.press("Enter")
        return json.dumps({"status": "success", "message": f"已在 {url} 输入关键词并搜索"})
    except InterruptedError:
        return json.dumps({"status": "error", "message": "操作被取消"})
    except Exception as e:
        return json.dumps({"status": "error", "message": f"操作失败: {str(e)}"})


@_with_browser
def extract_web_content(url, css_selector, browser=None, context=None):
    try:
        url = _format_url(url)
        if not url.startswith("http"):
            return json.dumps({"status": "error", "message": f"无效的网址: {url}"})
        domain = url.replace("https://", "").replace("http://", "").split("/")[0]
        target_page = next((page for page in reversed(context.pages) if domain in page.url), None)
        if not target_page:
            target_page = context.new_page()
            _safe_goto(target_page, url)
        else:
            target_page.bring_to_front()

        try:
            target_page.wait_for_load_state("domcontentloaded", timeout=10000)
        except Exception:
            pass
        target_page.wait_for_timeout(5000)

        try:
            target_page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            target_page.wait_for_timeout(1000)
            target_page.evaluate("window.scrollTo(0, 0)")
            target_page.wait_for_timeout(500)
        except Exception:
            pass

        elements = target_page.locator(css_selector).all_inner_texts()
        if not elements or all(t.strip() == "" for t in elements):
            elements = target_page.locator("body").all_inner_texts()
        if not elements or all(t.strip() == "" for t in elements):
            try:
                js_text = target_page.evaluate("document.body.innerText")
                if js_text and js_text.strip():
                    elements = [js_text]
            except Exception:
                pass

        if elements:
            content = "\n\n".join(elements)
            if len(content) > 3000:
                content = content[:3000] + "\n...[内容过长已截断]"
            return json.dumps({"status": "success", "content": content})
        return json.dumps({"status": "error", "message": "页面无内容（可能是空白页或需登录的 SPA 应用如豆包，建议改为用 smart_web_operate 输入搜索关键词后再提取）"})
    except InterruptedError:
        return json.dumps({"status": "error", "message": "操作被取消"})
    except Exception as e:
        return json.dumps({"status": "error", "message": f"提取失败: {str(e)}"})


@_with_browser
def click_web_element(url, keyword_or_selector, browser=None, context=None):
    try:
        url = _format_url(url)
        if not url.startswith("http"):
            return json.dumps({"status": "error", "message": f"无效的网址: {url}"})
        if _ctx.cancel_token and _ctx.cancel_token.get("cancel"):
            return json.dumps({"status": "error", "message": "操作被用户取消"})
        domain = url.replace("https://", "").replace("http://", "").split("/")[0]
        target_page = next((page for page in reversed(context.pages) if domain in page.url), None)
        if not target_page:
            return json.dumps({"status": "error", "message": "请先调用 open_website 打开网页"})
        target_page.bring_to_front()
        selector = keyword_or_selector if keyword_or_selector.startswith((".", "#", "div", "span", "a", "button", "xpath=", "text=")) else f"text={keyword_or_selector}"
        try:
            target_page.locator(selector).first.click(timeout=3000, force=True)
        except Exception:
            return json.dumps({"status": "error", "message": f"未找到元素: {keyword_or_selector}"})
        target_page.wait_for_timeout(2000)
        return json.dumps({"status": "success", "message": f"已点击 {keyword_or_selector}"})
    except InterruptedError:
        return json.dumps({"status": "error", "message": "操作被取消"})
    except Exception as e:
        return json.dumps({"status": "error", "message": f"点击失败: {str(e)}"})


@_with_browser
def close_website(keyword, browser=None, context=None):
    try:
        pages_to_close = [
            page for page in context.pages
            if keyword.lower() in page.url.lower() or keyword.lower() in page.title().lower()
        ]
        if not pages_to_close:
            return json.dumps({"status": "error", "message": f"未找到包含 {keyword} 的标签页"})
        for page in pages_to_close:
            page.close()
        return json.dumps({"status": "success", "message": f"已关闭 {len(pages_to_close)} 个标签页"})
    except Exception as e:
        return json.dumps({"status": "error", "message": f"关闭失败: {str(e)}"})
