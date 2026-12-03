// server-guard: legal abuse telemetry for the ESM Node host. Layer 4.
// Records only requests to this service: ip/time/ua/reason. No probing, no exfiltration.
import fs from 'node:fs';

const hits = new Map();
const WINDOW_MS = 60000;
const LIMIT = 120;
const LOG = 'abuse.log';

export function record(req, reason) {
  const ip = req.socket?.remoteAddress || 'unknown';
  const now = Date.now();
  const recent = (hits.get(ip) || []).filter(t => now - t < WINDOW_MS);
  recent.push(now);
  hits.set(ip, recent);
  const abusive = recent.length > LIMIT;
  if (abusive) {
    fs.appendFileSync(LOG, JSON.stringify({ t: now, ip, ua: req.headers?.['user-agent'] || '', reason }) + '\n');
  }
  return abusive;
}

export function expressTelemetry(reason) {
  return (req, res, next) => {
    req.abusive = record(req, reason);
    next();
  };
}

export default expressTelemetry;
