"""Width audit: for each route, measure how the main content column reacts to
window width. A container whose width is identical at 1600 and 2560 is hard-coded.

Usage: python tools/probe-adaptive.py [routes]
Writes docs/.widths.json and clean screenshots docs/.shots/r16/w-<route>-<w>.png
"""
import base64, ctypes, json, os, sys, time, urllib.request
import websocket

PORT = 9339
SHOTS = os.path.join('docs', '.shots', 'r16')
USER32 = ctypes.windll.user32

PROBE = r"""
(() => {
  const pick = [
    ['main', '.app main, .main'],
    ['content', '.content, .pane, .page'],
    ['inner', '.content__inner, .settingspage, .route'],
    ['grid', '.modelsgrid, .cardgrid, .grid'],
    ['card', '.card, .settingscard'],
  ];
  const out = { vw: document.documentElement.clientWidth };
  for (const [k, sel] of pick) {
    const el = document.querySelector(sel);
    if (!el) { out[k] = null; continue; }
    const r = el.getBoundingClientRect();
    out[k] = { w: Math.round(r.width), x: Math.round(r.left), cls: (el.className || '').toString().slice(0, 40) };
  }
  return out;
})()
"""


def target():
    raw = urllib.request.urlopen(f'http://127.0.0.1:{PORT}/json/list', timeout=5).read()
    xs = [t for t in json.loads(raw) if t['type'] == 'page' and ('Chet' in t.get('title', '') or 'Chgent' in t.get('title', ''))]
    if not xs:
        raise SystemExit('no Chet page')
    return xs[0]


class CDP:
    def __init__(self):
        self.ws = websocket.create_connection(target()['webSocketDebuggerUrl'], timeout=25)
        self.id = 0

    def call(self, m, p=None):
        self.id += 1
        self.ws.send(json.dumps({'id': self.id, 'method': m, 'params': p or {}}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get('id') == self.id:
                return r.get('result', r)

    def js(self, expr):
        return self.call('Runtime.evaluate', {'expression': expr, 'returnByValue': True, 'awaitPromise': True}) \
            .get('result', {}).get('value')

    def shot(self, name):
        r = self.call('Page.captureScreenshot', {'format': 'png'})
        os.makedirs(SHOTS, exist_ok=True)
        with open(os.path.join(SHOTS, name), 'wb') as f:
            f.write(base64.b64decode(r['data']))


def hwnd():
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(h, l):
        buf = ctypes.create_unicode_buffer(256)
        USER32.GetWindowTextW(h, buf, 256)
        cls = ctypes.create_unicode_buffer(256)
        USER32.GetClassNameW(h, cls, 256)
        if USER32.IsWindowVisible(h) and cls.value == 'Tauri Window' and buf.value in ('Chet', 'Chgent'):
            found.append(h)
        return True

    USER32.EnumWindows(cb, 0)
    return found[0] if found else None


def resize(w, h):
    h_ = hwnd()
    if not h_:
        raise SystemExit('no Chet window')
    USER32.ShowWindow(h_, 9)
    USER32.MoveWindow(h_, 60, 30, w, h, True)
    time.sleep(1.2)


def main():
    c = CDP()
    c.call('Page.enable')
    routes = sys.argv[1].split(',') if len(sys.argv) > 1 else [
        'chat', 'models', 'serving', 'monitor', 'tasks', 'skills', 'settings']
    sizes = [(1280, 800), (1600, 1000), (2560, 1440)]
    report = {}
    for w, h in sizes:
        resize(w, h)
        for route in routes:
            c.js(f"location.hash = '#/{route}'")
            time.sleep(1.2)
            data = c.js(PROBE)
            c.shot(f'w-{route}-{w}.png')
            report[f'{route}@{w}'] = data
            flat = {k: (v['w'] if isinstance(v, dict) else v) for k, v in data.items() if k != 'vw'}
            print(f'{w:5d} {route:9s} vw={data["vw"]:<5}', flat)
    with open(os.path.join('docs', '.widths.json'), 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    c.ws.close()


if __name__ == '__main__':
    main()
