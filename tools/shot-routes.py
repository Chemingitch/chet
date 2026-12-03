"""Capture the same routes from one running window, for side-by-side review.

python tools/shot-routes.py <title-substring> <out-dir> [width] [height] [routes]

The window title has to be given because the original Strata and this build can
share a machine: whatever is running is captured by its own title.
"""
import base64, ctypes, json, os, sys, time, urllib.request
import websocket

PORT = 9339
USER32 = ctypes.windll.user32


def target(title):
    raw = urllib.request.urlopen(f'http://127.0.0.1:{PORT}/json/list', timeout=5).read()
    pages = [t for t in json.loads(raw) if t['type'] == 'page']
    # the page title comes from the loaded bundle (the original says "Strata"), so
    # the app is picked by its URL, not by what it calls itself
    xs = [t for t in pages if '127.0.0.1' in (t.get('url') or '')] or \
         [t for t in pages if title.lower() in (t.get('title') or '').lower()]
    if not xs:
        raise SystemExit(f'no page for {title}')
    return xs[0]


class C:
    def __init__(self, title):
        self.ws = websocket.create_connection(target(title)['webSocketDebuggerUrl'], timeout=25)
        self.i = 0

    def call(self, m, p=None):
        self.i += 1
        self.ws.send(json.dumps({'id': self.i, 'method': m, 'params': p or {}}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get('id') == self.i:
                return r.get('result', r)

    def js(self, e):
        return self.call('Runtime.evaluate', {'expression': e, 'returnByValue': True, 'awaitPromise': True}).get('result', {}).get('value')

    def shot(self, path):
        # without these two flags WebView2 hands back a cached frame from before the last route change
        r = self.call('Page.captureScreenshot', {'format': 'png', 'captureBeyondViewport': True, 'fromSurface': True})
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as f:
            f.write(base64.b64decode(r['data']))


def hwnd(title):
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(h, l):
        buf = ctypes.create_unicode_buffer(256)
        USER32.GetWindowTextW(h, buf, 256)
        cls = ctypes.create_unicode_buffer(256)
        USER32.GetClassNameW(h, cls, 256)
        if USER32.IsWindowVisible(h) and cls.value == 'Tauri Window' and title.lower() in buf.value.lower():
            found.append(h)
        return True

    USER32.EnumWindows(cb, 0)
    return found[0] if found else None


def main():
    title = sys.argv[1] if len(sys.argv) > 1 else 'Strata'
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join('docs', '.shots', 'orig')
    w = int(sys.argv[3]) if len(sys.argv) > 3 else 1280
    h = int(sys.argv[4]) if len(sys.argv) > 4 else 800
    routes = sys.argv[5].split(',') if len(sys.argv) > 5 else [
        'chat', 'models', 'serving', 'monitor', 'tasks', 'skills', 'settings']

    h_ = hwnd(title)
    if not h_:
        raise SystemExit(f'no {title} window')
    USER32.ShowWindow(h_, 9)
    USER32.MoveWindow(h_, 60, 30, w, h, True)
    time.sleep(1.4)

    c = C(title)
    c.call('Page.enable')
    for r in routes:
        c.js(f"location.hash = '#/{r}'")
        time.sleep(1.4)
        c.shot(os.path.join(out, f'{r}-{w}.png'))
        print('shot', r, c.js('document.documentElement.clientWidth'))
    c.ws.close()


if __name__ == '__main__':
    main()
