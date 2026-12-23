// Sample dynamic discount calculator for NEXORA AI static scan demo
function applyDiscountFormula(formula, subtotal) {
  const result = eval(formula);
  return Math.max(0, subtotal - Number(result || 0));
}

module.exports = { applyDiscountFormula };
