import ctypes, ctypes.wintypes as w, sys, time
from PIL import Image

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
            title = b.value
            wanted = sys.argv[2] if len(sys.argv) > 2 else 'Chgent'
            if title == wanted:
                found.append(h)
    return True


u.EnumWindows(CB(cb), 0)
if not found:
    raise SystemExit('no Chgent window')
h = found[0]
u.ShowWindow(h, 9)
u.SetForegroundWindow(h)
u.BringWindowToTop(h)
time.sleep(0.8)
r = w.RECT()
u.GetWindowRect(h, ctypes.byref(r))
x, y, cw, ch = r.left, r.top, r.right - r.left, r.bottom - r.top
g = ctypes.windll.gdi32
dc = u.GetDC(0)
mem = g.CreateCompatibleDC(dc)
bmp = g.CreateCompatibleBitmap(dc, cw, ch)
g.SelectObject(mem, bmp)
g.BitBlt(mem, 0, 0, cw, ch, dc, x, y, 0x00CC0020)


class BI(ctypes.Structure):
    _fields_ = [('biSize', w.DWORD), ('biWidth', w.LONG), ('biHeight', w.LONG),
                ('biPlanes', w.WORD), ('biBitCount', w.WORD), ('biCompression', w.DWORD),
                ('biSizeImage', w.DWORD), ('biXPelsPerMeter', w.LONG), ('biYPelsPerMeter', w.LONG),
                ('biClrUsed', w.DWORD), ('biClrImportant', w.DWORD)]


bi = BI()
bi.biSize = ctypes.sizeof(BI)
bi.biWidth = cw
bi.biHeight = -ch
bi.biPlanes = 1
bi.biBitCount = 32
buf = ctypes.create_string_buffer(cw * ch * 4)
g.GetDIBits(mem, bmp, 0, ch, buf, ctypes.byref(bi), 0)
img = Image.frombuffer('RGB', (cw, ch), buf, 'raw', 'BGRX', 0, 1)
out = sys.argv[1] if len(sys.argv) > 1 else 'docs/.shots/chgent.png'
img.save(out)
print('saved', out, img.size, 'origin', (x, y))
g.DeleteObject(bmp)
g.DeleteDC(mem)
u.ReleaseDC(0, dc)
