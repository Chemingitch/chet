"""Put the original screen and this build's screen of the same route side by side.

python tools/compare-shots.py [routes]

Reads docs/.shots/orig/<route>-<w>.png and docs/.shots/mine/<route>-<w>.png, writes
docs/.shots/cmp/<route>.png (original on top, this build below) and prints how much
of the frame actually differs, so a fixed list of deviations comes from pixels.
"""
import os
import sys

from PIL import Image, ImageChops, ImageDraw

W = 1280
ROUTES = ['chat', 'models', 'serving', 'monitor', 'tasks', 'skills', 'settings']


def load(kind, route):
    p = os.path.join('docs', '.shots', kind, f'{route}-{W}.png')
    if not os.path.exists(p):
        return None
    return Image.open(p).convert('RGB')


def main():
    routes = sys.argv[1].split(',') if len(sys.argv) > 1 else ROUTES
    os.makedirs(os.path.join('docs', '.shots', 'cmp'), exist_ok=True)
    rows = []
    for r in routes:
        a, b = load('orig', r), load('mine', r)
        if not a or not b:
            print(f'{r:9s} missing screenshot')
            continue
        if a.size != b.size:
            b = b.resize(a.size, Image.LANCZOS)
        diff = ImageChops.difference(a, b).convert('L')
        # a pixel counts as changed when it moved by more than a colour step or two
        changed = sum(1 for v in diff.getdata() if v > 24)
        pct = 100 * changed / (a.size[0] * a.size[1])
        rows.append((r, pct))
        pad, label = 26, 22
        canvas = Image.new('RGB', (a.size[0], a.size[1] * 2 + pad + label * 2), (18, 18, 20))
        d = ImageDraw.Draw(canvas)
        d.text((10, 6), f'original Strata — {r}', fill=(230, 230, 230))
        canvas.paste(a, (0, label))
        d.text((10, a.size[1] + label + 6), f'Chet — {r}  (diff {pct:.1f}% of pixels)', fill=(230, 230, 230))
        canvas.paste(b, (0, a.size[1] + label * 2 + pad))
        out = os.path.join('docs', '.shots', 'cmp', f'{r}.png')
        canvas.save(out)
        print(f'{r:9s} diff={pct:5.1f}%  -> {out}')
    print('\nworst first:', ', '.join(f'{r} {p:.1f}%' for r, p in sorted(rows, key=lambda x: -x[1])))


if __name__ == '__main__':
    main()
