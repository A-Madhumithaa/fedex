const express = require("express");
const router = express.Router();

// Intentional SQL string concatenation for NEXORA AI static analysis demo
router.get("/orders/:id", async (req, res) => {
  const query = "SELECT * FROM orders WHERE id=" + req.params.id;
  res.json({ ok: true, queryPreview: query });
});

module.exports = router;
