import json, sys, urllib.request, websocket

PORT = 9339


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


def main():
    ts = targets()
    if not ts:
        raise SystemExit('no Chgent page')
    ws = websocket.create_connection(ts[0]['webSocketDebuggerUrl'], timeout=8)
    expr = sys.argv[1] if len(sys.argv) > 1 else 'document.title'
    val = eval_js(ws, expr)
    print(json.dumps(val, ensure_ascii=False, indent=1)[:12000])
    ws.close()


if __name__ == '__main__':
    main()
