"""Is there a white flash? Watch the real window pixels while the page switches route
and opens its dialog, and report any frame whose surface goes bright.

PrintWindow skips the compositor, so this reads the screen the way a person does.
"""
import ctypes, ctypes.wintypes as w, json, sys, threading, time

from PIL import Image

sys.path.insert(0, r'E:\C\CTools\AI Make\Work space\Chgent\tools')
import cdp, websocket

u = ctypes.windll.user32
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

CB = ctypes.WINFUNCTYPE(ctypes.c_bool, w.HWND, w.LPARAM)
found = []


def cb(h, l):
    if u.IsWindowVisible(h):
        n = u.GetWindowTextLengthW(h)
        if n:
            b = ctypes.create_unicode_buffer(n + 1)
            u.GetWindowTextW(h, b, n + 1)
            if b.value in ('Chet', 'Chgent'):
                found.append(h)
    return True


u.EnumWindows(CB(cb), 0)
if not found:
    raise SystemExit('no Chet window')
hwnd = found[0]
u.ShowWindow(hwnd, 9)
u.BringWindowToTop(hwnd)
time.sleep(0.9)
r = w.RECT()
u.GetWindowRect(hwnd, ctypes.byref(r))
X, Y, W, H = r.left, r.top, r.right - r.left, r.bottom - r.top
print('window', X, Y, W, H)

g = ctypes.windll.gdi32
screen = u.GetDC(0)
mem = g.CreateCompatibleDC(screen)
bmp = g.CreateCompatibleBitmap(screen, W, H)
g.SelectObject(mem, bmp)


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [('biSize', w.DWORD), ('biWidth', w.LONG), ('biHeight', w.LONG),
                ('biPlanes', w.WORD), ('biBitCount', w.WORD), ('biCompression', w.DWORD),
                ('biSizeImage', w.DWORD), ('biXPelsPerMeter', w.LONG), ('biYPelsPerMeter', w.LONG),
                ('biClrUsed', w.DWORD), ('biClrImportant', w.DWORD)]


info = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), W, -H, 1, 32, 0, 0, 0, 0, 0, 0)
buf = ctypes.create_string_buffer(W * H * 4)

frames = []
stop = threading.Event()


def grab():
    g.BitBlt(mem, 0, 0, W, H, screen, X, Y, 0x00CC0020)
    g.GetDIBits(mem, bmp, 0, H, buf, ctypes.byref(info), 0)
    return buf.raw


def watch():
    while not stop.is_set():
        img = Image.frombytes('RGBA', (W, H), grab())
        px = img.convert('RGB').resize((W // 4, H // 4))
        data = list(px.getdata())
        bright = sum(1 for r, gg, b in data if r > 200 and gg > 200 and b > 200)
        avg = sum(r + gg + b for r, gg, b in data) / (3 * len(data))
        frames.append((time.time(), bright / len(data), avg))
        time.sleep(0.03)


thread = threading.Thread(target=watch, daemon=True)
thread.start()

t = cdp.targets()[0]
ws = websocket.create_connection(t['webSocketDebuggerUrl'], timeout=25)
mid = [0]


def call(method, params=None):
    mid[0] += 1
    ws.send(json.dumps({'id': mid[0], 'method': method, 'params': params or {}}))
    while True:
        msg = json.loads(ws.recv())
        if msg.get('id') == mid[0]:
            return msg.get('result', {})


def ev(expr):
    return call('Runtime.evaluate', {'expression': expr, 'returnByValue': True, 'awaitPromise': True}).get('result', {}).get('value')


marks = []
for route in ('skills', 'settings', 'monitor', 'chat', 'chat'):
    marks.append((time.time(), f'-> {route}'))
    ev(f"location.hash='#/{route}'")
    time.sleep(1.1)

marks.append((time.time(), 'open dialog'))
ev("location.hash='#/settings'")
time.sleep(0.9)
ev("""(()=>{const b=[...document.querySelectorAll('button')].find(x=>/设置|Settings/.test(x.getAttribute('aria-label')||'')||x.textContent.trim()==='设置');
if(b)b.click();return !!b})()""")
time.sleep(1.5)
marks.append((time.time(), 'close dialog'))
for kind in ('keyDown', 'keyUp'):
    call('Input.dispatchKeyEvent', {'type': kind, 'key': 'Escape', 'code': 'Escape',
                                    'windowsVirtualKeyCode': 27, 'nativeVirtualKeyCode': 27})
time.sleep(1.0)
ev("location.hash='#/chat'")
time.sleep(1.0)

stop.set()
thread.join(timeout=2)
ws.close()

worst = max(frames, key=lambda f: f[1])
print(f'frames {len(frames)}  worst white share {worst[1]*100:.2f}%  at {worst[0]-frames[0][0]:.2f}s  avg luma {worst[2]:.0f}')
bright_frames = [f for f in frames if f[1] > 0.02]
print('frames over 2% white:', len(bright_frames))
for ts, share, avg in frames:
    label = ''
    for mt, name in marks:
        if 0 <= ts - mt < 0.25:
            label = name
    if label or share > 0.02:
        print(f'  {ts - frames[0][0]:5.2f}s white={share*100:5.2f}% luma={avg:5.0f} {label}')
print('EVIDENCE:', 'no flash' if worst[1] < 0.02 else 'bright frames found')
