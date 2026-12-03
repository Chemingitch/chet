# -*- coding: utf-8 -*-
"""在已运行的应用上执行一段 JS（或改视口尺寸），用于现场取证。"""
import base64
import io
import json
import os
import sys
import urllib.request

import websocket

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, 'docs', '.shots')


def main_target(timeout=10):
    """The app window, skipping the settings window.

    Both windows are pages on the same port and `/json/list` order is not stable, so `page_target`
    sometimes hands back the settings one (`?settingsWindow=1`) — measuring the main window then
    silently reports `null` for every selector, which reads like a broken page.
    """
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    import time
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            pages = [t for t in json.loads(op.open('http://127.0.0.1:9339/json/list', timeout=1).read())
                     if t.get('type') == 'page' and '127.0.0.1' in (t.get('url') or '')]
            for t in pages:
                if 'settingsWindow' not in (t.get('url') or ''):
                    return t
            if pages:
                return pages[0]
        except Exception:
            pass
        time.sleep(0.2)
    return None


def page_target(timeout=10):
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    import time
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            for t in json.loads(op.open('http://127.0.0.1:9339/json/list', timeout=1).read()):
                if t.get('type') == 'page' and '127.0.0.1' in (t.get('url') or ''):
                    return t
        except Exception:
            pass
        time.sleep(0.2)
    return None


class Cdp:
    def __init__(self, url):
        self.ws = websocket.create_connection(url, timeout=40)
        self.n = 0

    def call(self, method, params=None):
        self.n += 1
        self.ws.send(json.dumps({'id': self.n, 'method': method, 'params': params or {}}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get('id') == self.n:
                return r.get('result', {}) or {}

    def js(self, expr):
        r = self.call('Runtime.evaluate', {'expression': expr, 'returnByValue': True, 'awaitPromise': True})
        res = r.get('result') or {}
        if res.get('subtype') == 'error':
            raise RuntimeError(res.get('description', 'js error'))
        return res.get('value')

    def png(self):
        from PIL import Image
        d = self.call('Page.captureScreenshot', {'format': 'png', 'fromSurface': True})
        return Image.open(io.BytesIO(base64.b64decode(d['data']))).convert('RGB')


def main():
    tgt = page_target()
    if not tgt:
        print('应用没在跑（或没开 STRATA_DEVTOOLS=1）')
        raise SystemExit(1)
    cdp = Cdp(tgt['webSocketDebuggerUrl'])
    cdp.call('Runtime.enable')
    cdp.call('Page.enable')
    for expr in sys.argv[1:]:
        if expr.startswith('shot:'):
            p = os.path.join(SHOTS, expr[5:])
            cdp.png().save(p)
            print('shot ->', p)
        elif expr.startswith('viewport:'):
            w, h = (int(v) for v in expr[9:].split('x'))
            cdp.call('Emulation.setDeviceMetricsOverride', {'width': w, 'height': h, 'deviceScaleFactor': 1.5, 'mobile': False})
            print('viewport ->', w, h)
        elif expr == 'viewport:clear':
            cdp.call('Emulation.clearDeviceMetricsOverride')
            print('viewport cleared')
        else:
            print(json.dumps(cdp.js(expr), ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
