// server-guard: authorization middleware (Express). Layer 3 scaffold.
const crypto = require("crypto");
const SECRET = process.env.ANTIREVERSE_SECRET; // server env only, never in client
module.exports = function auth(req, res, next) {
  const sig = req.get("x-signature") || "";
  const window = Math.floor(Date.now() / 300000);
  const expect = crypto.createHmac("sha256", SECRET).update((req.body.licenseKey || "") + window).digest("hex");
  if (sig.length !== expect.length || !crypto.timingSafeEqual(Buffer.from(sig), Buffer.from(expect))) {
    return res.status(403).json({ error: "fail-closed" });
  }
  // TODO: validate req.body.licenseKey against DB, attach feature flags
  next();
};
