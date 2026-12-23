// Zero-dependency live runtime server for NEXORA AI testing.
// Run with: node demo_presentation_app/run_live.js
// Serves real host & HTTP telemetry on http://127.0.0.1:4100/health

const http = require("http");
const os = require("os");
const fs = require("fs");
const path = require("path");

const PORT = Number(process.env.PORT || 4100);
const HOST = "127.0.0.1";
const startedAt = Date.now();

let totalRequests = 0;
let totalErrors = 0;
let totalBytes = 0;
let lastWindowTime = Date.now();
let lastWindowBytes = 0;
const recentLatencies = [];

function snapshotCpuTimes() {
  const cpus = os.cpus();
  let idle = 0;
  let total = 0;
  for (const cpu of cpus) {
    idle += cpu.times.idle;
    total +=
      cpu.times.user +
      cpu.times.nice +
      cpu.times.sys +
      cpu.times.idle +
      cpu.times.irq;
  }
  return { idle, total };
}

let prevCpu = snapshotCpuTimes();

function getCpuPercent() {
  const curr = snapshotCpuTimes();
  const totalDelta = curr.total - prevCpu.total;
  const idleDelta = curr.idle - prevCpu.idle;
  prevCpu = curr;
  if (totalDelta <= 0) return 0;
  return Number((((totalDelta - idleDelta) / totalDelta) * 100).toFixed(1));
}

function getMemoryPercent() {
  const total = os.totalmem();
  const free = os.freemem();
  if (!total) return 0;
  return Number((((total - free) / total) * 100).toFixed(1));
}

function getDiskPercent() {
  try {
    const root = path.parse(process.cwd()).root || "/";
    const stats = fs.statfsSync(root);
    const total = stats.blocks * stats.bsize;
    const free = stats.bfree * stats.bsize;
    if (!total) return null;
    return Number((((total - free) / total) * 100).toFixed(1));
  } catch {
    return null;
  }
}

function getNetworkMbps() {
  const now = Date.now();
  const elapsedSec = Math.max(0.5, (now - lastWindowTime) / 1000);
  const deltaBytes = totalBytes - lastWindowBytes;
  lastWindowTime = now;
  lastWindowBytes = totalBytes;
  const mbps = (deltaBytes * 8) / (elapsedSec * 1000 * 1000);
  return Number(mbps.toFixed(2));
}

function getAverageLatencyMs() {
  if (recentLatencies.length === 0) return 1.0;
  const sum = recentLatencies.reduce((acc, v) => acc + v, 0);
  return Number((sum / recentLatencies.length).toFixed(1));
}

function recordRequest(durationMs, statusCode, byteCount) {
  totalRequests += 1;
  totalBytes += byteCount;
  if (statusCode >= 400) totalErrors += 1;
  recentLatencies.push(durationMs);
  if (recentLatencies.length > 50) recentLatencies.shift();
}

function sendJson(res, statusCode, body, reqStart) {
  const payload = JSON.stringify(body, null, 2);
  const buf = Buffer.from(payload, "utf8");
  res.writeHead(statusCode, {
    "Content-Type": "application/json",
    "Content-Length": buf.length,
    "Access-Control-Allow-Origin": "*",
  });
  res.end(buf);
  recordRequest(Date.now() - reqStart, statusCode, buf.length);
}

const metricsHistory = [];
const MAX_HISTORY = 24;

const SOURCE_ROOT = __dirname;
const ALLOWED_EXTS = new Set([
  ".js", ".jsx", ".ts", ".tsx", ".json", ".py", ".yml", ".yaml", ".toml", ".md",
]);

function collectProjectSourceBundle() {
  const paths = [];
  const files = {};
  function walk(dir) {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      if (entry.name === "node_modules" || entry.name === ".git" || entry.name === "run_live.js") {
        continue;
      }
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) {
        walk(full);
      } else {
        const rel = path.relative(SOURCE_ROOT, full).replace(/\\/g, "/");
        paths.push(rel);
        const ext = path.extname(entry.name).toLowerCase();
        if (entry.name === "Dockerfile" || ALLOWED_EXTS.has(ext)) {
          try {
            const stat = fs.statSync(full);
            if (stat.size <= 150000) {
              files[rel] = fs.readFileSync(full, "utf8");
            }
          } catch {
            // ignore unreadable files
          }
        }
      }
    }
  }
  try {
    walk(SOURCE_ROOT);
  } catch {
    // ignore walk errors
  }
  return { app_name: "ShopEase Checkout Live", paths, files };
}

function buildRuntimeMetadata(bundle) {
  let pkg = {};
  try {
    pkg = JSON.parse(bundle.files["package.json"] || "{}");
  } catch {
    pkg = {};
  }
  const deps = { ...(pkg.dependencies || {}), ...(pkg.devDependencies || {}) };
  const hasReact = Boolean(deps.react);
  const hasExpress = Boolean(deps.express);
  const hasPg = Boolean(deps.pg || deps.postgres || deps.sequelize || deps.prisma);
  const dbs = hasPg ? ["PostgreSQL"] : [];
  const frameworks = [hasExpress ? "Express" : null, hasReact ? "React" : null].filter(Boolean);
  return {
    language: "JavaScript",
    framework: frameworks.length ? frameworks.join(", ") : "Node.js HTTP",
    frontend_tech: hasReact ? "React" : "Not detected",
    backend_tech: hasExpress ? `Express · Node.js ${process.version}` : `Node.js ${process.version}`,
    package_manager: bundle.files["package.json"] ? "npm" : "Not detected",
    database_integrations: dbs,
  };
}

const projectSourceBundle = collectProjectSourceBundle();
const runtimeMetadata = buildRuntimeMetadata(projectSourceBundle);

function buildCurrentMetrics() {
  const errorRate =
    totalRequests > 0
      ? Number(((totalErrors / totalRequests) * 100).toFixed(2))
      : 0.0;
  const availability = Number((100 - errorRate).toFixed(2));
  const diskPercent = getDiskPercent();
  return {
    timestamp: new Date().toISOString(),
    cpu_percent: getCpuPercent(),
    memory_percent: getMemoryPercent(),
    ...(diskPercent !== null ? { disk_percent: diskPercent } : {}),
    network_mbps: getNetworkMbps(),
    api_latency_ms: getAverageLatencyMs(),
    error_rate_percent: errorRate,
    availability_percent: availability,
  };
}

function sampleMetricsHistory() {
  const snap = buildCurrentMetrics();
  metricsHistory.push(snap);
  if (metricsHistory.length > MAX_HISTORY) metricsHistory.shift();
  return snap;
}

// Record an immediate real baseline sample and keep sampling every 5 seconds
sampleMetricsHistory();
setInterval(sampleMetricsHistory, 5000).unref();

const server = http.createServer((req, res) => {
  const reqStart = Date.now();
  const url = (req.url || "/").split("?")[0];

  if (url === "/health") {
    const snap = buildCurrentMetrics();
    const { timestamp, ...metrics } = snap;
    return sendJson(
      res,
      200,
      {
        status: "ok",
        service: "shopease-checkout-live",
        runtime: runtimeMetadata,
        uptime_seconds: Math.round((Date.now() - startedAt) / 1000),
        requests_total: totalRequests,
        errors_total: totalErrors,
        metrics,
        metrics_history: metricsHistory.slice(-MAX_HISTORY),
      },
      reqStart
    );
  }

  if (url === "/nexora-source") {
    return sendJson(res, 200, projectSourceBundle, reqStart);
  }

  if (url.startsWith("/api/orders/")) {
    const id = url.replace("/api/orders/", "") || "1001";
    return sendJson(
      res,
      200,
      {
        ok: true,
        order_id: id,
        status: "confirmed",
        total_usd: 149.99,
      },
      reqStart
    );
  }

  if (url === "/api/slow") {
    setTimeout(() => {
      sendJson(
        res,
        200,
        { ok: true, note: "Simulated slow database query completed (~650ms)." },
        reqStart
      );
    }, 650);
    return;
  }

  if (url === "/api/fail") {
    return sendJson(
      res,
      500,
      { ok: false, error: "Internal checkout error (test endpoint)." },
      reqStart
    );
  }

  if (url === "/") {
    const html = `<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><title>ShopEase Checkout Live</title></head>
<body style="font-family:system-ui;background:#0a0f14;color:#e6edf3;padding:32px;">
  <h1>ShopEase Checkout Live</h1>
  <p>Running locally on <code>http://${HOST}:${PORT}</code></p>
  <ul>
    <li><a style="color:#e5a36b" href="/health">/health</a> — Real CPU, Memory, Disk, Network, Latency, Error Rate &amp; Availability JSON</li>
    <li><a style="color:#e5a36b" href="/api/orders/1001">/api/orders/1001</a> — Sample order API</li>
    <li><a style="color:#e5a36b" href="/api/slow">/api/slow</a> — Slow endpoint (~650ms) to trigger latency anomalies</li>
    <li><a style="color:#e5a36b" href="/api/fail">/api/fail</a> — HTTP 500 endpoint to trigger error-rate anomalies</li>
  </ul>
</body>
</html>`;
    const buf = Buffer.from(html, "utf8");
    res.writeHead(200, {
      "Content-Type": "text/html; charset=utf-8",
      "Content-Length": buf.length,
    });
    res.end(buf);
    return recordRequest(Date.now() - reqStart, 200, buf.length);
  }

  return sendJson(res, 404, { ok: false, error: "Not found" }, reqStart);
});

server.listen(PORT, HOST, () => {
  process.stdout.write(
    `ShopEase Checkout Live running at http://${HOST}:${PORT}\n` +
      `Health & Telemetry endpoint: http://${HOST}:${PORT}/health\n`
  );
});
