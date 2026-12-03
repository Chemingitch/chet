"""Check that the download settings render in the chosen language, from the DOM and a screenshot.

The tab strip keeps its order in every language, so the models tab is the second
`settingsindex__item`; nothing here depends on translated text.
"""
import base64
import json
import os
import sys
import time
import urllib.request

import websocket

PORT = 9339
OUT = os.path.join('docs', '.shots', 'r18')
LANGS = sys.argv[1:] or ['zh', 'en', 'ja', 'de']


def page():
    raw = urllib.request.urlopen(f'http://127.0.0.1:{PORT}/json/list', timeout=5).read()
    for t in json.loads(raw):
        if t['type'] == 'page' and 'Chet' in (t.get('title') or ''):
            return t
    raise SystemExit('no Chet page')


ws = websocket.create_connection(page()['webSocketDebuggerUrl'], timeout=30)
ident = 0


def call(method, params=None):
    global ident
    ident += 1
    ws.send(json.dumps({'id': ident, 'method': method, 'params': params or {}}))
    while True:
        msg = json.loads(ws.recv())
        if msg.get('id') == ident:
            return msg.get('result', msg)


def js(expr):
    return call('Runtime.evaluate', {'expression': expr, 'returnByValue': True, 'awaitPromise': True})['result'].get('value')


def click_at(point):
    for kind in ('mousePressed', 'mouseReleased'):
        call('Input.dispatchMouseEvent', {'type': kind, 'x': point['x'], 'y': point['y'], 'button': 'left', 'clickCount': 1})


def set_language(lang):
    js(f"""(()=>{{const k='chgent.prefs.v2';const p=JSON.parse(localStorage.getItem(k)||'{{}}');p.language='{lang}';localStorage.setItem(k,JSON.stringify(p));return true}})()""")
    call('Page.reload', {'ignoreCache': True})
    time.sleep(6)


def open_models_tab():
    js("location.hash='#/settings'")
    time.sleep(1.8)
    point = js("""(()=>{const t=document.querySelectorAll('.settings-dialog .settingsindex__item')[1];
      if(!t)return null;t.scrollIntoView({block:'center'});const r=t.getBoundingClientRect();
      return {x:Math.round(r.left+r.width/2),y:Math.round(r.top+r.height/2)}})()""")
    if not point:
        raise SystemExit('no settings tab strip')
    click_at(point)
    time.sleep(1.4)


def section_text():
    return js("""(()=>{const d=document.querySelector('.settings-dialog');if(!d)return null;
      const heads=[...d.querySelectorAll('.h3')].map(e=>e.textContent.trim());
      const src=[...d.querySelectorAll('.chgent-dl-searches > .st-btn, .chgent-src-actions .st-btn')].map(b=>b.textContent.trim());
      const placeholder=[...d.querySelectorAll('.chgent-dl-searches > input')].map(i=>i.placeholder);
      return {heads, buttons: src, placeholder}})()""")


CJK = lambda s: any('\u3040' <= ch <= '\u9fff' or '\uac00' <= ch <= '\ud7af' for ch in s)

os.makedirs(OUT, exist_ok=True)
original = js("JSON.parse(localStorage.getItem('chgent.prefs.v2')||'{}').language")
fails = []
for lang in LANGS:
    set_language(lang)
    open_models_tab()
    data = section_text()
    shot = call('Page.captureScreenshot', {'format': 'png'})
    path = os.path.join(OUT, f'models-{lang}.png')
    open(path, 'wb').write(base64.b64decode(shot['data']))
    heads = ' | '.join(data['heads'])
    print(f'{lang:3} heads=[{heads}]')
    print(f'    buttons={data["buttons"]} placeholder={data["placeholder"]}')
    latin = lang in ('en', 'de', 'fr', 'es', 'pt', 'ru')
    if latin and any(CJK(h) for h in data['heads']):
        fails.append(f'{lang}: a Chinese heading is still shown')
    if lang == 'en' and any(CJK(p or '') for p in data['placeholder']):
        fails.append('en: a Chinese placeholder is still shown')

set_language(original or 'zh')
print('FAILURES:', 'none' if not fails else fails)
