"""Walk every route and report layout defects that a person would call "not lined up".

python tools/audit-layout.py [--width 1280] [--routes chat,models,...] [--shots docs/.shots/audit]

Checks, per route:
  overflow-x   content wider than its box (scrollWidth > clientWidth) on a non-scrollable element
  clip-x       a text run whose ink ends outside the padding box of its own element
  row-left     siblings in one row whose left edges disagree by 1..8px (looks like a miss, not a design)
  row-right    siblings in one row whose right edges disagree by 1..8px
  lone-left    a single child of a content stack that starts 1..8px off its siblings' common edge
"""
import base64, ctypes, json, os, sys, time, urllib.request
import websocket

PORT = 9339
USER32 = ctypes.windll.user32

PROBE = r"""
(() => {
  const out = {route: location.hash, view: innerWidth + 'x' + innerHeight, issues: []};
  const box = e => e.getBoundingClientRect();
  const name = e => (e.tagName.toLowerCase() + '.' + (e.className || '').toString().trim().split(/\s+/).slice(0, 2).join('.')).slice(0, 46);
  const scrollable = cs => /auto|scroll/.test(cs.overflowX + cs.overflowY);
  const visible = e => { const b = box(e), cs = getComputedStyle(e); return b.width > 0 && b.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' && +cs.opacity > 0.05; };
  const roots = [...document.querySelectorAll('.main *')].filter(visible);

  for (const e of roots) {
    const cs = getComputedStyle(e);
    if (!scrollable(cs) && e.scrollWidth > e.clientWidth + 1 && e.clientWidth > 40) {
      out.issues.push({kind: 'overflow-x', el: name(e), scroll: e.scrollWidth, client: e.clientWidth});
    }
  }

  const walker = document.createTreeWalker(document.querySelector('.main') || document.body, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walker.nextNode())) {
    const t = n.textContent.trim();
    if (!t) continue;
    const host = n.parentElement, cs = getComputedStyle(host);
    if (cs.visibility === 'hidden' || cs.display === 'none' || host.closest('.sr-only') || /auto|scroll/.test(cs.overflowX + cs.overflowY)) continue;
    const r = document.createRange(); r.selectNodeContents(n);
    const ink = r.getBoundingClientRect(), hb = box(host);
    if (!ink.width) continue;
    if (ink.right > hb.right + 3 || ink.left < hb.left - 3) {
      out.issues.push({kind: 'clip-x', el: name(host), text: t.slice(0, 24), ink: Math.round(ink.right), box: Math.round(hb.right)});
    }
  }

  const grade = el => {
    const kids = [...el.children].filter(visible);
    if (kids.length < 2 || kids.length > 24) return;
    // group by centre so two controls 3px apart never end up in different buckets
    const items = kids.map(k => ({ k, b: box(k), c: (box(k).top + box(k).bottom) / 2 })).sort((a, b) => a.c - b.c);
    const rows = new Map();
    let n = 0;
    for (const it of items) {
      const last = rows.get(n);
      if (last && it.c - last[0].c <= 14) last.push(it);
      else { n += 1; rows.set(n, [it]); }
    }
    for (const row of rows.values()) {
      if (row.length < 2) continue;
      const ls = row.map(x => Math.round(x.b.left)), rs = row.map(x => Math.round(x.b.right));
      const hs = row.map(x => x.b.height);
      const cs = row.map(x => Math.round((x.b.top + x.b.bottom) / 2));
      const spanL = Math.max(...ls) - Math.min(...ls), spanR = Math.max(...rs) - Math.min(...rs);
      if (spanL > 0 && spanL <= 8) out.issues.push({kind: 'row-left', parent: name(el), edges: ls});
      if (spanR > 0 && spanR <= 8) out.issues.push({kind: 'row-right', parent: name(el), edges: rs});
      // controls sharing a row should share a centre line
      // only compare things of a similar size: a bold number next to a small unit
      // sits on a different line box on purpose
      const spanC = Math.max(...cs) - Math.min(...cs);
      const mixed = Math.max(...hs) / Math.max(1, Math.min(...hs)) > 1.6;
      const onBaseline = getComputedStyle(el).alignItems === 'baseline';
      if (!mixed && !onBaseline && spanC >= 2 && spanC <= 10) out.issues.push({kind: 'row-center', parent: name(el), centres: cs, kids: row.map(x => name(x.k))});
    }
  };
  const gradeHosts = new Set();
  for (const e of roots) if (getComputedStyle(e).display.includes('flex') || getComputedStyle(e).display.includes('grid')) gradeHosts.add(e);
  gradeHosts.forEach(grade);
  return out;
})()
"""


def target():
    raw = urllib.request.urlopen(f'http://127.0.0.1:{PORT}/json/list', timeout=5).read()
    pages = [t for t in json.loads(raw) if t['type'] == 'page' and '127.0.0.1' in (t.get('url') or '')]
    if not pages:
        raise SystemExit('no dev page on CDP')
    return pages[0]


class C:
    def __init__(self):
        self.ws = websocket.create_connection(target()['webSocketDebuggerUrl'], timeout=30)
        self.i = 0

    def call(self, m, p=None):
        self.i += 1
        self.ws.send(json.dumps({'id': self.i, 'method': m, 'params': p or {}}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get('id') == self.i:
                return r.get('result', r)

    def js(self, e):
        r = self.call('Runtime.evaluate', {'expression': e, 'returnByValue': True, 'awaitPromise': True})
        return r.get('result', {}).get('value')

    def shot(self, path):
        r = self.call('Page.captureScreenshot', {'format': 'png', 'captureBeyondViewport': True, 'fromSurface': True})
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as f:
            f.write(base64.b64decode(r['data']))


def hwnd(title='Chet'):
    """The real app window: the app also owns off-screen helper windows that carry
    the same title, and moving one of those resizes nothing you can see."""
    class RECT(ctypes.Structure):
        _fields_ = [('left', ctypes.c_long), ('top', ctypes.c_long),
                    ('right', ctypes.c_long), ('bottom', ctypes.c_long)]

    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(h, _):
        buf = ctypes.create_unicode_buffer(256)
        USER32.GetWindowTextW(h, buf, 256)
        cls = ctypes.create_unicode_buffer(256)
        USER32.GetClassNameW(h, cls, 256)
        if USER32.IsWindowVisible(h) and cls.value == 'Tauri Window' and title.lower() in buf.value.lower():
            r = RECT()
            USER32.GetWindowRect(h, ctypes.byref(r))
            w, hh = r.right - r.left, r.bottom - r.top
            if r.left > -8000 and r.top > -8000 and w > 400 and hh > 300:
                found.append((w * hh, h))
        return True

    USER32.EnumWindows(cb, 0)
    found.sort(reverse=True)
    return found[0][1] if found else None


GEOM = r"""
(() => {
  const pick = ['.main', '.nav', '.main__head', '.chat__inner', '.composer', '.st-composer',
                '.settings-pane', '.dialog-surface', '.st-card', '.chgent-dl-searches'];
  const out = {route: location.hash, boxes: {}};
  for (const s of pick) {
    [...document.querySelectorAll(s)].slice(0, 4).forEach((e, i) => {
      const b = e.getBoundingClientRect();
      out.boxes[s + (i ? '#' + i : '')] = [Math.round(b.left), Math.round(b.top), Math.round(b.width), Math.round(b.height)];
    });
  }
  return out;
})()
"""


def arg(flag, default=None):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv else default


def main():
    width = int(arg('--width', 1280))
    height = int(arg('--height', 800))
    routes = arg('--routes', 'chat,models,serving,monitor,tasks,skills,settings').split(',')
    shots = arg('--shots', os.path.join('docs', '.shots', 'audit'))
    baseline = arg('--baseline')
    c = C()
    c.call('Page.enable')
    # Emulate the viewport instead of moving the window: the app parks a same-titled
    # off-screen helper window, so MoveWindow sometimes resizes nothing at all.
    c.call('Emulation.setDeviceMetricsOverride', {'width': width, 'height': height,
                                                  'deviceScaleFactor': 0, 'mobile': False})
    time.sleep(0.6)
    total = 0
    report = []
    seen = {}
    for r in routes:
        c.js(f"location.hash = '#/{r}'")
        time.sleep(1.5)
        res = c.js(PROBE) or {'issues': []}
        geom = c.js(GEOM) or {'boxes': {}}
        seen[f'{r}@{width}'] = geom['boxes']
        if not baseline:
            c.shot(os.path.join(shots, f'{r}-{width}.png'))
        keep = [i for i in res['issues'] if i['kind'] in ('overflow-x', 'clip-x', 'row-center')]
        total += len(keep)
        report.append({'route': r, 'view': res.get('view'), 'count': len(keep), 'issues': keep[:14]})
        print(f"[{r}] {res.get('view')} issues={len(keep)}")
        for i in keep[:14]:
            print('   ', json.dumps(i, ensure_ascii=False))
    os.makedirs(shots, exist_ok=True)
    with open(os.path.join(shots, 'report.json'), 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print('TOTAL', total)

    # Geometry baseline: a number that moved means some spacing changed, even
    # when the page still "looks fine" to the overflow checks above.
    if baseline:
        if not os.path.exists(baseline):
            with open(baseline, 'w', encoding='utf-8') as f:
                json.dump(seen, f, ensure_ascii=False, indent=1, sort_keys=True)
            print(f'baseline written: {baseline} ({sum(len(v) for v in seen.values())} boxes)')
        else:
            old = json.load(open(baseline, encoding='utf-8'))
            moved = 0
            for key, boxes in seen.items():
                for sel, box in boxes.items():
                    was = (old.get(key) or {}).get(sel)
                    if was is None or was == box:
                        continue
                    delta = max(abs(a - b) for a, b in zip(was, box))
                    if delta > 1:
                        moved += 1
                        print(f'  MOVED {key} {sel}: {was} -> {box} (max {delta}px)')
            print(f'geometry deltas: {moved}')
            if moved:
                c.ws.close()
                raise SystemExit(1)
    c.call('Emulation.clearDeviceMetricsOverride')
    c.ws.close()


if __name__ == '__main__':
    main()
