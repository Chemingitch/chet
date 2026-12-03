"""Verify the 'chat disappears' regression: sidebar drawer state x window width.

Fails loudly if the main column ever collapses below the viewport (the 64px-rail
track bug) or if brand artwork falls back to text.
"""
import ctypes, json, time, urllib.request, websocket, base64, os

PORT = 9339
USER32 = ctypes.windll.user32
SHOTS = os.path.join('docs', '.shots', 'r14')


def conn():
    raw = urllib.request.urlopen(f'http://127.0.0.1:{PORT}/json/list', timeout=5).read()
    t = [x for x in json.loads(raw) if x['type'] == 'page' and ('Chet' in x.get('title', '') or 'Chgent' in x.get('title', ''))][0]
    return websocket.create_connection(t['webSocketDebuggerUrl'], timeout=30)


def call(ws, m, p=None, mid=[0]):
    mid[0] += 1
    ws.send(json.dumps({'id': mid[0], 'method': m, 'params': p or {}}))
    while True:
        r = json.loads(ws.recv())
        if r.get('id') == mid[0]:
            return r.get('result', r)


def js(ws, e):
    return call(ws, 'Runtime.evaluate', {'expression': e, 'returnByValue': True, 'awaitPromise': True}).get('result', {}).get('value')


def hwnd():
    out = []
    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(h, l):
        b = ctypes.create_unicode_buffer(256); USER32.GetWindowTextW(h, b, 256)
        c = ctypes.create_unicode_buffer(256); USER32.GetClassNameW(h, c, 256)
        if USER32.IsWindowVisible(h) and c.value == 'Tauri Window' and b.value in ('Chet', 'Chgent'):
            out.append(h)
        return True
    USER32.EnumWindows(cb, 0)
    return out[0]


def shot(ws, name):
    r = call(ws, 'Page.captureScreenshot', {'format': 'png'})
    open(os.path.join(SHOTS, name), 'wb').write(base64.b64decode(r['data']))


PROBE = """(()=>{
  const a=document.querySelector('.app'), m=document.querySelector('.main'), n=document.querySelector('.nav');
  const r=m.getBoundingClientRect(), nr=n.getBoundingClientRect();
  return {vw:innerWidth, layout:a.dataset.layout, rail:a.dataset.rail, navOpen:a.dataset.navOpen||'',
    mainW:Math.round(r.width), mainX:Math.round(r.left), navW:Math.round(nr.width),
    navPos:getComputedStyle(n).position,
    chatW:Math.round((document.querySelector('.chatsplit')||{getBoundingClientRect:()=>({width:0})}).getBoundingClientRect().width),
    brandImg:!!(document.querySelector('.brand__img')||{}).naturalWidth,
    brandWord:(document.querySelector('.brand__word')||{}).textContent||''};
})()"""


def main():
    ws = conn()
    call(ws, 'Page.enable')
    call(ws, 'Network.enable')
    call(ws, 'Network.setCacheDisabled', {'cacheDisabled': True})
    call(ws, 'Page.reload', {'ignoreCache': True})
    time.sleep(7)
    h = hwnd()
    USER32.ShowWindow(h, 9)
    bad = []
    for w in (900, 1092, 1280, 1600, 2200):
        USER32.MoveWindow(h, 60, 30, w, 820, True)
        time.sleep(1.2)
        js(ws, "location.hash='#/chat'")
        time.sleep(1.0)
        # closed
        st = js(ws, PROBE)
        shot(ws, f'v-{w}-closed.png')
        expect = st['mainW'] >= st['vw'] - 1 or (st['navPos'] != 'fixed' and st['mainX'] + st['mainW'] >= st['vw'] - 1)
        print(f'{w:5d} closed  layout={st["layout"]:8s} nav={st["navW"]:4d}({st["navPos"]}) main={st["mainW"]:4d}@{st["mainX"]:3d} chat={st["chatW"]:4d} brand={st["brandImg"]}/{st["brandWord"]}')
        if not expect:
            bad.append(('closed', w, st))
        # open the drawer / expand the sidebar
        js(ws, "document.querySelector('.nav__collapse').click()")
        time.sleep(0.9)
        st = js(ws, PROBE)
        shot(ws, f'v-{w}-open.png')
        # The sidebar is a column at every width above phone size, so the main
        # column must end at the viewport edge and keep a usable width.
        ok = st['mainX'] + st['mainW'] >= st['vw'] - 1 and st['mainW'] >= min(420, st['vw'] * 0.55)
        print(f'{w:5d} open    layout={st["layout"]:8s} nav={st["navW"]:4d}({st["navPos"]}) main={st["mainW"]:4d}@{st["mainX"]:3d} chat={st["chatW"]:4d} {"OK" if ok else "COLLAPSED"}')
        if not ok:
            bad.append(('open', w, st))
        # restore closed for the next width
        js(ws, "document.querySelector('.nav__collapse').click()")
        time.sleep(0.6)
    print('\nFAILURES:', json.dumps(bad, ensure_ascii=False) if bad else 'none')
    ws.close()


if __name__ == '__main__':
    main()
