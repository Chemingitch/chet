"""Capture the same navigation pages from a Strata/Chgent window for 1:1 review."""
import ctypes, ctypes.wintypes as w, os, sys, time
from PIL import Image

u = ctypes.windll.user32
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

CB = ctypes.WINFUNCTYPE(ctypes.c_bool, w.HWND, w.LPARAM)

PAGES = {
    'chat': (130, 170),
    'tasks': (50, 235),
    'board': (95, 265),
    'skills': (70, 1210),
    'monitor': (70, 1255),
    'models': (85, 1300),
    'more': (75, 1350),
}


def find_window(title):
    found = []

    def cb(h, l):
        if u.IsWindowVisible(h):
            n = u.GetWindowTextLengthW(h)
            if n:
                b = ctypes.create_unicode_buffer(n + 1)
                u.GetWindowTextW(h, b, n + 1)
                if b.value == title:
                    found.append(h)
        return True

    u.EnumWindows(CB(cb), 0)
    if not found:
        raise SystemExit('window not found: ' + title)
    return found[0]


def window_rect(h):
    r = w.RECT()
    u.GetWindowRect(h, ctypes.byref(r))
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def bring(h):
    u.ShowWindow(h, 9)
    u.SetForegroundWindow(h)
    u.BringWindowToTop(h)
    time.sleep(0.7)


def click(x, y):
    u.SetCursorPos(x, y)
    u.mouse_event(0x0002, 0, 0, 0, 0)
    u.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(1.0)


def capture(h, out):
    x, y, cw, ch = window_rect(h)  # re-read after any state change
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
    img.save(out)
    g.DeleteObject(bmp)
    g.DeleteDC(mem)
    u.ReleaseDC(0, dc)
    print('saved', out, img.size)


def main():
    title = sys.argv[1]
    outdir = sys.argv[2]
    names = sys.argv[3].split(',') if len(sys.argv) > 3 else list(PAGES)
    os.makedirs(outdir, exist_ok=True)
    h = find_window(title)
    bring(h)
    for name in names:
        rx, ry = PAGES[name]
        x, y, _, _ = window_rect(h)
        click(x + rx, y + ry)
        capture(h, os.path.join(outdir, f'{name}.png'))


if __name__ == '__main__':
    main()
