"""Adaptive audit: walk every route at several window widths and report overflow.

Reports layout defects (element boxes leaving the viewport, text running past its
container) so fixes can be judged by evidence instead of code reading.
"""
import ctypes, json, os, sys, time, urllib.request
import websocket

PORT = 9339
USER32 = ctypes.windll.user32
SHOTS = os.path.join('docs', '.shots', 'r16')

MEASURE = r"""
(() => {
  const de = document.documentElement;
  const vw = de.clientWidth, vh = de.clientHeight;
  const vis = (el) => {
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || Number(cs.opacity) === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width > 1 && r.height > 1;
  };
  const scrollable = (el) => {
    for (let p = el.parentElement; p && p !== de; p = p.parentElement) {
      const ox = getComputedStyle(p).overflowX;
      if (ox === 'auto' || ox === 'scroll') return true;
    }
    return false;
  };
  const name = (el) => {
    let s = el.tagName.toLowerCase();
    if (el.id) s += '#' + el.id;
    const c = (el.className || '').toString().trim().split(/\s+/).filter(Boolean).slice(0, 3);
    if (c.length) s += '.' + c.join('.');
    return s;
  };
  const path = (el) => {
    const up = [];
    let p = el.parentElement, n = 0;
    while (p && n < 3) { up.unshift(name(p)); p = p.parentElement; n++; }
    return up.join(' > ') + ' > ' + name(el);
  };
  const out = [];
  const push = (kind, el, extra) => {
    const r = el.getBoundingClientRect();
    out.push({ kind, path: path(el), x: Math.round(r.left), y: Math.round(r.top),
      w: Math.round(r.width), h: Math.round(r.height),
      text: (el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 48), ...extra });
  };
  for (const el of de.querySelectorAll('body *')) {
    if (!vis(el)) continue;
    const cs = getComputedStyle(el);
    if (cs.position === 'fixed') continue;
    const r = el.getBoundingClientRect();
    if (r.right > vw + 1.5 || r.left < -1.5) {
      if (!scrollable(el)) push('out-of-viewport', el, { right: Math.round(r.right) });
      continue;
    }
    // text running past its own box (clipped or spilling)
    const hasText = el.children.length === 0 && (el.textContent || '').trim().length > 1;
    if (hasText && el.scrollWidth > el.clientWidth + 2 && el.clientWidth > 0) {
      push('text-clipped', el, { scrollW: el.scrollWidth, clientW: el.clientWidth });
    }
  }
  return { route: location.hash, vw, vh, rootScroll: de.scrollWidth - de.clientWidth, issues: out };
})()
"""


def targets():
    raw = urllib.request.urlopen(f'http://127.0.0.1:{PORT}/json/list', timeout=5).read()
    return [t for t in json.loads(raw) if t['type'] == 'page' and ('Chet' in t.get('title', '') or 'Chgent' in t.get('title', ''))]


def call(ws, method, params=None, mid=[0]):
    mid[0] += 1
    ws.send(json.dumps({'id': mid[0], 'method': method, 'params': params or {}}))
    while True:
        msg = json.loads(ws.recv())
        if msg.get('id') == mid[0]:
            return msg.get('result', msg)


def eval_js(ws, expr):
    r = call(ws, 'Runtime.evaluate', {'expression': expr, 'returnByValue': True, 'awaitPromise': True})
    return r.get('result', {}).get('value')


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
    USER32.MoveWindow(h_, 80, 40, w, h, True)
    time.sleep(1.1)


def goto(ws, route):
    eval_js(ws, f"location.hash = '#/{route}'")
    time.sleep(1.3)


def shot(ws, name):
    r = call(ws, 'Page.captureScreenshot', {'format': 'png'})
    import base64
    os.makedirs(SHOTS, exist_ok=True)
    with open(os.path.join(SHOTS, name), 'wb') as f:
        f.write(base64.b64decode(r['data']))


def main():
    ts = targets()
    if not ts:
        raise SystemExit('no Chet page')
    ws = websocket.create_connection(ts[0]['webSocketDebuggerUrl'], timeout=20)
    call(ws, 'Page.enable')
    routes = sys.argv[1].split(',') if len(sys.argv) > 1 else [
        'chat', 'models', 'serving', 'monitor', 'tasks', 'skills', 'settings']
    sizes = [(900, 700), (1024, 720), (1280, 800), (1600, 1000), (2560, 1440)]
    report = []
    for (w, h) in sizes:
        resize(w, h)
        for route in routes:
            goto(ws, route)
            data = eval_js(ws, MEASURE)
            tag = f"{route}-{w}"
            shot(ws, tag + '.png')
            data['shot'] = tag + '.png'
            report.append(data)
            print(f"[{w}x{h}] {route:9s} vw={data['vw']:<5} root={data['rootScroll']:<4} issues={len(data['issues'])}")
            for it in data['issues'][:12]:
                print('   ', it['kind'], '|', it['path'], '|', it.get('right') or it.get('clientW'), '|', it['text'])
    with open(os.path.join('docs', '.audit-r16.json'), 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    ws.close()


if __name__ == '__main__':
    main()
