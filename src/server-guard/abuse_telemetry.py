#!/usr/bin/env python3
# server-guard: abuse telemetry (legal). Layer 4.
# Only logs requests TO YOUR OWN SERVICE (ip/time/ua/reason) to a local file.
# No device probing, no third-party data, no email exfiltration.
import json, time, threading
from collections import defaultdict

LOCK = threading.Lock()
WINDOW = 60
HITS = defaultdict(list)
LOG = "abuse.log"

def record(ip, ua, reason):
    with LOCK:
        now = time.time()
        HITS[ip] = [t for t in HITS[ip] if now - t < WINDOW]
        HITS[ip].append(now)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": now, "ip": ip, "ua": ua, "reason": reason}) + "\n")
        return len(HITS[ip])

def is_abusive(ip, limit=120):
    with LOCK:
        return len(HITS.get(ip, [])) > limit
