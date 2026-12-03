"""Find real behavioural differences, ignoring the Strata->Chgent rebrand."""
import difflib, os, sys

ORIG = r'E:\C\CTools\AI Make\Work space\Strata\src'
NEW = r'E:\C\CTools\AI Make\Work space\Chgent\src'
ROOTS = ['app/host/src', 'app/host/server', 'app/desktop/src-tauri/src', 'app/host/index.html', 'app/host/package.json']


def files(base, root):
    p = os.path.join(base, root)
    if os.path.isfile(p):
        yield root
        return
    for dp, dn, fn in os.walk(p):
        dn[:] = [d for d in dn if d not in ('node_modules', 'dist', 'dist.prev', 'target')]
        for f in fn:
            if f.endswith(('.ts', '.tsx', '.css', '.mjs', '.js', '.json', '.rs', '.html')):
                yield os.path.relpath(os.path.join(dp, f), base).replace('\\', '/')


def unbrand(s):
    return s.replace('Chgent', 'Strata').replace('chgent', 'strata').replace('CHGENT', 'STRATA')


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else ''
    for root in ROOTS:
        for rel in sorted(files(NEW, root)):
            if only and only not in rel:
                continue
            a = os.path.join(ORIG, rel)
            b = os.path.join(NEW, rel)
            if not os.path.exists(a):
                print('NEW FILE:', rel)
                continue
            ta = open(a, encoding='utf-8', errors='replace').read().replace('\r\n', '\n')
            tb = unbrand(open(b, encoding='utf-8', errors='replace').read().replace('\r\n', '\n'))
            if ta == tb:
                continue
            d = list(difflib.unified_diff(ta.splitlines(), tb.splitlines(), n=1, lineterm=''))
            print('\n' + '=' * 90)
            print('CHANGED:', rel, '(', len(d), 'diff lines )')
            print('\n'.join(d[:160]))


if __name__ == '__main__':
    main()
