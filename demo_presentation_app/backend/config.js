// Sample config with an intentional hardcoded key for NEXORA AI read-only scan demo
const PAYMENT_API_KEY = "sk-demo-9876543210abcdef9876543210abcdef";
const DATABASE_URL = process.env.DATABASE_URL || "postgresql://localhost:5432/shopease";

module.exports = {
  PAYMENT_API_KEY,
  DATABASE_URL,
  PORT: process.env.PORT || 3000,
};
