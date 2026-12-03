# -*- coding: utf-8 -*-
"""窗口度量档的自带跑道：起一个临时宿主 + 一个开在 9339 的浏览器，再跑 smoke.py --ui。

为什么要有它：`python tools/smoke.py` 的窗口度量档要求「应用正开着 STRATA_DEVTOOLS=1」，
而真机窗口是用户在用的，度量脚本还会新建对话、改页面状态。这一层把整套跑在临时
STRATA_HOME 上，用完即删，不碰用户的对话、设置和模型。

用法：
  python tools/smoke_ui.py              # 全自动：先跑单元测试 → 起宿主 → 起浏览器 → 跑窗口度量
  CHET_CHROME=/path/to/chrome python tools/smoke_ui.py   # 指定浏览器

两段是串行的：单元测试跑完才起浏览器。浏览器常驻时跑测试会抢 CPU，
实测 196s 的套件能拖到 682s，并让一个用例撞上内部超时（rc=1 而 fail=0）。

前置：pip install playwright && playwright install chromium
退出码：0 全绿；1 有失败；2 环境缺失（没有 playwright / 宿主起不来）。
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOST = os.path.join(REPO, "src", "app", "host")
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # 本机代理会把 127.0.0.1 也拦掉
SKIP_WELCOME = (
    "() => { const a = [...document.querySelectorAll('a,button')]"
    ".find(x => /直接进入应用|Enter the app|Skip/.test(x.textContent || ''));"
    " if (!a) return 'no-skip'; a.click(); return 'clicked'; }"
)


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def port_listening(port=9339):
    """9339 是度量档的固定入口，被别人占着时本跑道就失去隔离性。

    2026-12-03 实测：真机窗口开着（用户在用，停在 MCP 页）时跑本脚本，chromium 起不来
    自己的调试口，run_ui() 的 cdp_alive() 却是真——于是度量连到真机窗口上，三条断言
    量到「3 行会话、高亮 0 个」，报成回归。量错对象比失败更危险，所以这里直接拒绝跑。
    """
    s = socket.socket()
    s.settimeout(0.5)
    try:
        return s.connect_ex(("127.0.0.1", port)) == 0
    finally:
        s.close()


def debug_urls():
    try:
        ts = json.loads(OPENER.open("http://127.0.0.1:9339/json/list", timeout=3).read())
        return [t.get("url") or "" for t in ts if t.get("type") == "page"]
    except Exception:
        return []


def start_host():
    """隔离宿主：临时 STRATA_HOME，端口现取。返回 (proc, base_url, home)。"""
    port = free_port()
    home = tempfile.mkdtemp(prefix="chet-smoke-ui-")
    env = dict(os.environ)
    env.update({
        "STRATA_HOME": home,
        "STRATA_PORT": str(port),
        "STRATA_WORKSPACE": os.path.join(home, "ws"),
        "STRATA_PACKAGED": "1",
        "STRATA_NO_ACQUIRE": "1",
        "STRATA_REAL_ENGINE": "1",
        "NODE_ENV": "production",
    })
    proc = subprocess.Popen(
        ["node", "server/index.mjs", "--dist", "dist"],
        cwd=HOST, env=env,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace",
    )
    base = "http://127.0.0.1:%d" % port
    for _ in range(120):
        if proc.poll() is not None:
            out = proc.stdout.read() if proc.stdout else ""
            raise RuntimeError("宿主启动即退出：\n%s" % out[:1500])
        try:
            OPENER.open(base + "/", timeout=1).read(200)
            return proc, base, home
        except Exception:
            time.sleep(0.25)
    raise RuntimeError("宿主 30 秒内没起来：%s" % base)


def run_smoke(extra):
    r = subprocess.run(
        [sys.executable, os.path.join(REPO, "tools", "smoke.py")] + list(extra),
        cwd=REPO, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=3600,
    )
    print(((r.stdout or "") + (r.stderr or ""))[-5000:])
    return r.returncode


def main():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("缺少 playwright：pip install playwright && playwright install chromium")
        return 2

    # 先确认入口没被占：被占着跑下去只会量错对象，白跑六分钟还不一定报对错。
    if port_listening():
        print("9339 已被占用：先关掉正在运行的应用（或任何开着调试口的浏览器）再跑。\n"
              "否则 chromium 起不来自己的调试口，度量会连到那个窗口上，量的不是你这份构建。")
        return 2

    # 先跑单元测试，浏览器还没起。两者重叠会抢 CPU：实测 196s 的套件在 chromium
    # 常驻时拖到 682s，还让一个用例撞上内部超时（rc=1 而 fail=0）。
    rc_unit = run_smoke(["--no-ui"])

    try:
        proc, base, home = start_host()
    except RuntimeError as e:
        print(e)
        return 2

    print("宿主:", base)
    try:
        with sync_playwright() as pw:
            opts = {"args": ["--no-sandbox", "--disable-gpu", "--remote-debugging-port=9339"]}
            chrome = os.environ.get("CHET_CHROME")
            if chrome and os.path.exists(chrome):
                opts["executable_path"] = chrome
            browser = pw.chromium.launch(**opts)
            page = browser.new_page(viewport={"width": 1512, "height": 1110}, device_scale_factor=1)
            page.goto(base + "/#/launch", wait_until="domcontentloaded")
            page.wait_for_timeout(1800)
            print("跳过新手引导:", page.evaluate(SKIP_WELCOME))
            page.wait_for_timeout(1200)
            page.evaluate("location.hash = '#/'")
            page.wait_for_timeout(1500)

            # 度量脚本按固定端口 9339 找页面；这里确认 9339 上就是刚起的这个实例。
            urls = []
            for _ in range(24):
                urls = debug_urls()
                if any(u.startswith(base) for u in urls):
                    break
                time.sleep(0.25)
            if not any(u.startswith(base) for u in urls):
                print("9339 上的调试目标不是隔离宿主（%s），实际：%s" % (base, urls[:3]))
                return 2

            rc_ui = run_smoke(["--ui-only"])
            browser.close()
            return 1 if (rc_unit or rc_ui) else 0
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        shutil.rmtree(home, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
