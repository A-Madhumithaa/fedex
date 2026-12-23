const express = require("express");
const cors = require("cors");
const ordersRouter = require("./routes/orders");
const { PORT } = require("./config");

const app = express();
app.use(cors());
app.use(express.json());
app.use("/api", ordersRouter);

app.get("/health", (_req, res) => {
  res.json({ status: "ok", service: "shopease-checkout-api" });
});

app.listen(PORT, () => {
  console.log(`ShopEase Checkout API listening on port ${PORT}`);
});
