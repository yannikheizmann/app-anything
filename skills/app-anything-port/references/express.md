# Porting an Express backend

Mirrors `examples/express-api`.

## Before

```js
// server.js
const express = require("express");
const app = express();

app.get("/api/notes", (req, res) => {
  res.json(readNotes());
});

app.listen(3000);                    // hardcoded port
```

## After

```js
const express = require("express");
const { parse } = require("cookie");
const fs = require("fs");
const http = require("http");
const app = express();

const TOKEN = process.env.APP_TOKEN || "";
const PORT = parseInt(process.env.PORT || "0", 10);   // host-chosen

app.get("/healthz", (_req, res) => res.type("text/plain").send("ok"));

app.use((req, res, next) => {
  const url = new URL(req.url, `http://${req.headers.host}`);
  if (url.searchParams.get("app_token") === TOKEN && TOKEN) {
    res.setHeader("Set-Cookie", `app_token=${TOKEN}; HttpOnly; SameSite=Strict; Path=/`);
    res.statusCode = 302;
    res.setHeader("Location", "/");
    res.end();
    return;
  }
  const cookie = parse(req.headers.cookie || "");
  if (!TOKEN || cookie.app_token !== TOKEN) {
    res.statusCode = 403;
    res.type("text/plain").send("no token");
    return;
  }
  next();
});

app.get("/api/notes", (_req, res) => res.json(readNotes()));

const server = http.createServer(app);
server.listen(PORT, "127.0.0.1", () => {
  process.stdout.write("");                          // never log to stdout
});

process.stdin.on("end", () => process.exit(0));       // AA205: exit on EOF
process.stdin.resume();
```

Notes:

- Declare `package-lock.json` as the `lock` file and commit it; the runtime
  provider installs from it, never from `npm install` ad-hoc.
- `entry` is `node server.js`; `sources` lists what the package must carry
  (`server.js`, `routes/`, `lib/` …). Everything else stays on the dev
  machine (AA102/A sources discipline).
- Use `console.log` nowhere: stdout is the protocol channel, and non-utf8
  bytes fail AA207.

Then: `check .` → `probe .` → `pack .` → `create <pkg> web web`.
