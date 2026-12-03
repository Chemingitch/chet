# server-guard (Layer 3 + 4)

- `auth_middleware.py` / `auth_middleware.js`：把客户端的授权/付费判断搬到这里。
  运行前设置环境变量 `ANTIREVERSE_SECRET`。策略 fail-closed：校验失败一律拒绝。
- `abuse_telemetry.py` / `abuse_telemetry.js`：记录异常访问（IP/时间/UA/原因）到 abuse.log，
  用于限流封禁与取证。仅记录访问你服务的日志，合规；建议留存 180 天并在隐私声明中写明。
- 接入后删除客户端里的：硬编码密钥、本地授权判断、功能开关判断。

## 接入 Chgent 的 ESM Node host

`app/host/server/index.mjs` 是 `node:http`，不是 Express。用 `.mjs` 适配版：

```js
import { authorize } from '../../../server-guard/auth_middleware.mjs';
import { record } from '../../../server-guard/abuse_telemetry.mjs';

// 读到请求体后，在任何业务分支之前：
record(req, 'api');
if (!authorize(req, body)) { res.writeHead(403); res.end('fail-closed'); return; }
```

Express 服务直接用 `auth_middleware.js` / `abuse_telemetry.js`；ESM 服务用
`auth_middleware.mjs` / `abuse_telemetry.mjs` 的 `expressAuth` / `expressTelemetry`。
密钥只放服务端环境变量 `ANTIREVERSE_SECRET`，不要进前端包。
