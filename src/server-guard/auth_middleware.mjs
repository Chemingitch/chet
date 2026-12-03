// server-guard: authorization scaffold for the ESM Node host. Layer 3.
// Fail-closed: no secret, bad signature or missing key => denied.
import crypto from 'node:crypto';

const SECRET = process.env.ANTIREVERSE_SECRET || '';
const WINDOW_MS = 300000;

export function signature(payload, window = Math.floor(Date.now() / WINDOW_MS)) {
  return crypto.createHmac('sha256', SECRET).update(String(payload) + window).digest('hex');
}

export function authorize(req, body = {}) {
  if (!SECRET) return false;
  const sig = String(req.headers?.['x-signature'] || '');
  const expect = signature(String(body.licenseKey || ''));
  if (sig.length !== expect.length) return false;
  return crypto.timingSafeEqual(Buffer.from(sig), Buffer.from(expect));
}

export function expressAuth(req, res, next) {
  if (!authorize(req, req.body || {})) {
    return res.status(403).json({ error: 'fail-closed' });
  }
  next();
}

export default expressAuth;
