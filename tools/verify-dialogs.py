"""Dialog dismissal check: every way out of the folder picker must actually close it.

A picker that will not close reads as a frozen window, so each exit is tried with
real mouse/key events and the result is asserted from the DOM, not eyeballed.
"""
import json, sys, time, urllib.request
import websocket

PORT = 9339

PICKER = "(() => { const d=document.querySelector('.folderbrowser'); if(!d) return {open:false}; const r=d.getBoundingClientRect(); return {open:true, w:Math.round(r.width), h:Math.round(r.height)}; })()"

CLICK = """(() => {
  const want = %s;
  const root = document.querySelector('.folderbrowser') || document;
  const el = [...root.querySelectorAll('button')].find(b => (b.textContent||'').trim() === want && b.offsetParent);
  if (!el) return null;
  el.scrollIntoView({ block: 'center' });
  const r = el.getBoundingClientRect();
  return { x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2) };
})()"""

CLOSE_X = """(() => { const d=document.querySelector('.folderbrowser'); if(!d) return null;
  const b=[...d.querySelectorAll('button')].find(x=>/关闭|close/i.test(x.getAttribute('aria-label')||''));
  if(!b) return null; const r=b.getBoundingClientRect();
  return {x:Math.round(r.left+r.width/2), y:Math.round(r.top+r.height/2)}; })()"""


def target():
    raw = urllib.request.urlopen(f'http://127.0.0.1:{PORT}/json/list', timeout=5).read()
    xs = [t for t in json.loads(raw) if t['type'] == 'page' and ('Chet' in t.get('title', '') or 'Chgent' in t.get('title', ''))]
    if not xs:
        raise SystemExit('no Chet page')
    return xs[0]


class C:
    def __init__(self):
        self.ws = websocket.create_connection(target()['webSocketDebuggerUrl'], timeout=25)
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

    def click_at(self, p):
        for kind in ('mousePressed', 'mouseReleased'):
            self.call('Input.dispatchMouseEvent', {'type': kind, 'x': p['x'], 'y': p['y'], 'button': 'left', 'clickCount': 1})
        time.sleep(0.55)

    def press(self, key, code, vk):
        for kind in ('keyDown', 'keyUp'):
            self.call('Input.dispatchKeyEvent', {'type': kind, 'key': key, 'code': code,
                                                 'windowsVirtualKeyCode': vk, 'nativeVirtualKeyCode': vk})
        time.sleep(0.45)

    def click_text(self, label, expr=CLICK):
        p = self.js(expr % json.dumps(label))
        if p:
            self.click_at(p)
        return bool(p)


def main():
    c = C()
    c.call('Page.enable')
    fails = []

    def open_picker():
        c.js("location.hash='#/skills'")
        time.sleep(1.0)
        if not c.click_text('添加技能'):
            fails.append('skills toolbar has no 添加技能 button')
            return False
        time.sleep(1.3)
        st = c.js(PICKER)
        if not st.get('open'):
            fails.append('picker did not open')
        return st.get('open', False)

    if open_picker():
        print('picker:', c.js(PICKER))
        c.press('Escape', 'Escape', 27)
        st = c.js(PICKER)
        print('escape  -> open =', st.get('open'))
        if st.get('open'):
            fails.append('Escape leaves the picker open')

    if open_picker():
        if c.click_text('取消'):
            st = c.js(PICKER)
            print('取消    -> open =', st.get('open'))
            if st.get('open'):
                fails.append('取消 leaves the picker open')
        else:
            fails.append('picker footer has no 取消 button')

    if open_picker():
        p = c.js(CLOSE_X)
        if p:
            c.click_at(p)
            st = c.js(PICKER)
            print('close X -> open =', st.get('open'))
            if st.get('open'):
                fails.append('close X leaves the picker open')
        else:
            fails.append('picker header has no close button')

    print('FAILURES:', fails or 'none')
    c.ws.close()
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
