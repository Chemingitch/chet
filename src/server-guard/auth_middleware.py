#!/usr/bin/env python3
# server-guard: authorization middleware (FastAPI). Layer 3 scaffold.
# Move license/feature checks HERE. Client must never hold secrets.
import hmac, hashlib, time, os
from fastapi import FastAPI, Header, HTTPException

SECRET = os.environ["ANTIREVERSE_SECRET"]  # set in server env, never in client
app = FastAPI()

def sign(payload: str) -> str:
    return hmac.new(SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()

@app.post("/api/verify")
def verify(license_key: str, x_signature: str = Header(default="")):
    if not hmac.compare_digest(sign(license_key + str(int(time.time()) // 300)), x_signature):
        raise HTTPException(status_code=403, detail="fail-closed: invalid signature")
    # TODO: check license_key against your DB; return feature flags
    return {"ok": True, "features": ["base"]}
