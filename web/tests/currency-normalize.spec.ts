import { describe, expect, it } from "vitest";
import { normalizeMathMarkup } from "@/lib/latex-normalize";

describe("dollar amounts stay dollar amounts", () => {
  it("does not read two prices in a formula as maths", () => {
    const text = "Subtract inventory: $90,000 − $30,000 = $60,000, then $60,000 ÷ $40,000 = 1.5";
    const out = normalizeMathMarkup(text);
    expect(out).not.toMatch(/(^|[^\\])\$[^$]*\$/);   // no unescaped $...$ pair is left to be typeset
    expect(out.replace(/\\\$/g, "$")).toBe(text);     // and the words are untouched apart from the escapes
  });

  it("handles amounts written without spaces around the operator", () => {
    const out = normalizeMathMarkup("Quick assets = $90,000\u2212$30,000 = $60,000");
    expect(out).not.toMatch(/(^|[^\\])\$[^$]*\$/);
  });

  it("keeps prices with cents and a sentence of prices as prices", () => {
    const out = normalizeMathMarkup("Each unit sells for $12.50 and costs $7.25 to make, a margin of $5.25 per unit.");
    expect(out).not.toMatch(/(^|[^\\])\$[^$]*\$/);
  });

  it("still typesets real formulas that happen to sit near prices", () => {
    expect(normalizeMathMarkup("The rate is $r = 0.05$ on $5,000.")).toContain("$r = 0.05$");
    expect(normalizeMathMarkup("so $f(x)$ at $x=2$ is $5$")).toBe("so $f(x)$ at $x=2$ is $5$");
  });
});
