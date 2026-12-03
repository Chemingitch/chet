"""Rebrand the Strata source tree to Chgent.

Rules:
  Strata -> Chgent   (display brand, 6:6 so bundle strings stay stable)
  strata -> chgent   (paths, commands, crate/package names)
  STRATA -> CHGENT   (env vars, registry keys, identifiers) -- handled separately
Preserve upstream URLs and pinned artifact/hostnames that are protocol contracts.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
DRY = "--dry" in sys.argv

EXTS = {".rs", ".ts", ".tsx", ".js", ".mjs", ".cjs", ".json", ".html",
        ".css", ".py", ".toml", ".md", ".txt", ".yml", ".yaml", ".iss",
        ".ps1", ".cmd", ".bat", ".svg", ".manifest", ".cfg", ".ini"}

KEEP_SUBSTRINGS = [
    "github.com/Niko1221/Strata",
    "github.com/Niko1221",
    "api.github.com/repos/Niko1221/Strata",
    "huggingface.co/Qwen/Qwen3.8-Flash-Next",
    "strata-gguf-py",
    "strata_control",
    "strata_cli",
    "strata_mcp",
    "strata_bench",
    "strata_gguf",
    "strata_inspect",
    "strata_pack",
    "strata_quants",
    "strata_tokenizer",
    "strata_quant_tables",
    "strata.cmd",
    "strata.py",
    "STRATA_",
]


def keep_mask(text):
    """Return a bytearray marking indices that must not be rewritten."""
    mask = bytearray(len(text))
    for keep in KEEP_SUBSTRINGS:
        start = 0
        while True:
            i = text.find(keep, start)
            if i < 0:
                break
            for j in range(i, i + len(keep)):
                mask[j] = 1
            start = i + len(keep)
    return mask


def rewrite(text):
    mask = keep_mask(text)
    out = []
    i = 0
    n = len(text)
    while i < n:
        if mask[i]:
            out.append(text[i])
            i += 1
            continue
        if text.startswith("Strata", i):
            out.append("Chgent")
            i += 6
        elif text.startswith("strata", i):
            out.append("chgent")
            i += 6
        elif text.startswith("STRATA", i):
            out.append("CHGENT")
            i += 6
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def main():
    changed = []
    for base, dirs, files in os.walk(SRC):
        dirs[:] = [d for d in dirs if d not in (".git", "target", "node_modules", "__pycache__")]
        for f in files:
            ext = os.path.splitext(f)[1]
            if ext not in EXTS and f not in ("Dockerfile", "Makefile"):
                continue
            p = os.path.join(base, f)
            try:
                with open(p, "r", encoding="utf-8") as fh:
                    text = fh.read()
            except (UnicodeDecodeError, PermissionError):
                continue
            if "Strata" not in text and "strata" not in text:
                continue
            new = rewrite(text)
            if new == text:
                continue
            rel = os.path.relpath(p, SRC)
            changed.append(rel)
            if not DRY:
                with open(p, "w", encoding="utf-8", newline="") as fh:
                    fh.write(new)
    print(f"{'DRY ' if DRY else ''}changed {len(changed)} files")
    for rel in changed[:40]:
        print(" ", rel)
    if len(changed) > 40:
        print("  ... and", len(changed) - 40, "more")


if __name__ == "__main__":
    main()
