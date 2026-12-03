// server-guard: abuse telemetry (legal). Layer 4.
// Logs requests to your own service only. No probing, no exfiltration.
const fs = require("fs");
const hits = new Map();
const WINDOW = 60000, LIMIT = 120;
module.exports = function telemetry(reason) {
  return (req, res, next) => {
    const ip = req.ip, now = Date.now();
    const arr = (hits.get(ip) || []).filter(t => now - t < WINDOW);
    arr.push(now);
    hits.set(ip, arr);
    if (arr.length > LIMIT) fs.appendFileSync("abuse.log",
      JSON.stringify({ t: now, ip, ua: req.get("user-agent"), reason }) + "\n");
    req.abusive = arr.length > LIMIT;
    next();
  };
};
