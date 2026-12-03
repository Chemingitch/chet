#!/usr/bin/env python3
"""Restore protocol/component identifiers that the blanket rebrand broke.

Chgent reuses the original Strata engine/shape components (via junction) and the
original Control python layer. Any identifier that crosses that boundary must stay
`strata-*` or the app reports "no engine" / "GPU unavailable". UI-visible copy and
Chgent's own additions (e.g. /api/chgent/sources) are untouched.
"""
import os, re, sys

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src')

# Functional identifiers that must match the reused Strata components/protocol.
# Longest first so `chgent-desktop` is not partially eaten by `chgent-`.
IDS = [
    # Component / directory ids (hyphenated).
    'chgent-engine', 'chgent-desktop', 'chgent-control', 'chgent-inkling', 'chgent-hy4',
    # MCP tool names cross the host->Python Control boundary. The reused Control
    # ships strata_status / strata_models / strata_install / strata_remove; calling
    # the chgent_* spelling silently falls back to empty hardware + no models.
    'chgent_status', 'chgent_models', 'chgent_install', 'chgent_remove',
]
# Directories / files that are part of the protocol layer, not UI copy.
SCAN_DIRS = [
    os.path.join(ROOT, 'app', 'host', 'server'),
    os.path.join(ROOT, 'app', 'desktop', 'src-tauri', 'src'),
]
EXTS = ('.mjs', '.js', '.ts', '.tsx', '.rs', '.json')

dry = '--dry' in sys.argv
changed = []

for base in SCAN_DIRS:
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if d not in ('node_modules', 'target', '.git')]
        for fn in filenames:
            if not fn.endswith(EXTS):
                continue
            p = os.path.join(dirpath, fn)
            try:
                with open(p, 'r', encoding='utf-8') as f:
                    txt = f.read()
            except (UnicodeDecodeError, OSError):
                continue
            new = txt
            for ident in IDS:
                fixed = ident.replace('chgent-', 'strata-', 1).replace('chgent_', 'strata_', 1)
                new = new.replace(ident, fixed)
            # native-control.mjs carries seven protocol spellings (config regexes,
            # chgent-vision, chgent-dsv41, startsWith('chgent-')). All of them must
            # be strata-* for the reused Control/engine; this file has no UI copy
            # with a hyphenated "Chgent-" brand, so a whole-file swap is safe.
            if p.endswith('native-control.mjs'):
                new = new.replace('chgent-', 'strata-')
            if new != txt:
                changed.append(p)
                if not dry:
                    with open(p, 'w', encoding='utf-8', newline='') as f:
                        f.write(new)

for p in changed:
    print(os.path.relpath(p, ROOT))
print(f'{"DRY " if dry else ""}changed {len(changed)} file(s)')
