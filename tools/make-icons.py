"""Generate the Chet icon set from the supplied logo."""
import os
import sys
from PIL import Image, ImageDraw

# 图标源图不写死本机路径（仓库要公开）：命令行参数优先，其次环境变量。
LOGO = (sys.argv[1] if len(sys.argv) > 1 else "") or os.environ.get("CHET_LOGO", "")
if not LOGO or not os.path.isfile(LOGO):
    sys.exit("用法：python tools/make-icons.py <logo.png>（或设环境变量 CHET_LOGO）")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "src", "app", "desktop", "src-tauri", "icons")
DIST = os.path.join(ROOT, "dist", "Chet", "host", "dist")


def rounded(src, size):
    im = src.convert("RGBA").resize((size, size), Image.LANCZOS)
    return im


def write_ico(path, frames):
    import io
    import struct
    blobs = []
    for im in frames:
        buf = io.BytesIO()
        im.save(buf, format='PNG', optimize=True)
        blobs.append(buf.getvalue())
    header = struct.pack('<HHH', 0, 1, len(blobs))
    offset = 6 + 16 * len(blobs)
    entries = b''
    for im, blob in zip(frames, blobs):
        w = 0 if im.width >= 256 else im.width
        h = 0 if im.height >= 256 else im.height
        entries += struct.pack('<BBBBHHII', w, h, 0, 0, 1, 32, len(blob), offset)
        offset += len(blob)
    with open(path, 'wb') as f:
        f.write(header + entries + b''.join(blobs))


def main():
    if not os.path.isfile(LOGO):
        sys.exit("logo not found: " + LOGO)
    logo = Image.open(LOGO).convert("RGBA")
    os.makedirs(OUT, exist_ok=True)
    sizes = {
        "32x32.png": 32, "64x64.png": 64, "128x128.png": 128,
        "128x128@2x.png": 256, "Square30x30Logo.png": 30,
        "Square44x44Logo.png": 44, "Square71x71Logo.png": 71,
        "Square89x89Logo.png": 89, "Square107x107Logo.png": 107,
        "Square142x142Logo.png": 142, "Square150x150Logo.png": 150,
        "Square284x284Logo.png": 284, "Square310x310Logo.png": 310,
        "StoreLogo.png": 50, "icon.png": 512,
    }
    for name, px in sizes.items():
        rounded(logo, px).save(os.path.join(OUT, name))

    ico_sizes = [16, 24, 32, 48, 64, 128, 256]
    frames = [rounded(logo, s) for s in ico_sizes]
    write_ico(os.path.join(OUT, "icon.ico"), frames)

    if os.path.isdir(DIST):
        for name in ("icon-192.png", "icon-512.png", "apple-touch-icon.png"):
            rounded(logo, 512 if "512" in name else 192).save(os.path.join(DIST, name))
        for s in (16, 32, 48):
            rounded(logo, s).save(os.path.join(DIST, f"favicon-{s}.png"))
            rounded(logo, s).save(os.path.join(DIST, f"favicon-dark-{s}.png"))
    print("icons written to", OUT)


if __name__ == "__main__":
    main()
