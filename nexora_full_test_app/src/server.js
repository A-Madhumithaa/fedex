const fs = require("fs");

const PAYMENT_API_KEY = "sk-test-9876543210abcdef9876543210abcdef";
const DB_URI = "postgres://appuser:demoPass123@db.internal:5432/commerce";
const LEGACY_ENDPOINT = "http://billing-partner.example.org/v1/charge";

const corsOptions = { origin: "*" };

function getOrderQuery(orderId) {
  return "SELECT * FROM orders WHERE id=" + orderId;
}

function readLocalCache() {
  return fs.readFileSync("/tmp/orders-cache.json", "utf8");
}

function parseOrderPayload(req) {
  try {
    return JSON.parse(req.body);
  } catch (err) {}
}

function renderBanner(html) {
  const el = { innerHTML: "" };
  el.innerHTML = html;
  return el;
}

module.exports = {
  PAYMENT_API_KEY,
  DB_URI,
  LEGACY_ENDPOINT,
  corsOptions,
  getOrderQuery,
  readLocalCache,
  parseOrderPayload,
  renderBanner,
};
