import assert from "node:assert/strict";
import { test } from "node:test";
import {
  formatInputNumber,
  numberInputError,
  parseBrazilianNumber,
} from "../src/lib/numberInput.js";

test("moeda e percentuais brasileiros preservam o valor numérico", () => {
  for (const [input, expected] of [
    ["1.000.000,00", 1000000],
    ["R$ 4.000,25", 4000.25],
    ["0,85%", 0.85],
    ["-1,25", -1.25],
    ["200", 200],
    ["", ""],
  ])
    assert.equal(parseBrazilianNumber(input), expected);
  assert.equal(formatInputNumber(1000000), "1.000.000,00");
  assert.equal(formatInputNumber(0.85), "0,85");
  assert.equal(formatInputNumber(""), "");
});

test("entrada inválida e limites não são convertidos silenciosamente em outro valor", () => {
  for (const text of ["1.2", "4abc", "1,2,3", "Infinity", "--1"])
    assert.ok(Number.isNaN(parseBrazilianNumber(text)));
  assert.ok(numberInputError(NaN, {}));
  assert.ok(numberInputError(-1, { min: 0 }));
  assert.ok(numberInputError(101, { max: 100 }));
  assert.equal(numberInputError(0, { min: 0, max: 100 }), "");
});
