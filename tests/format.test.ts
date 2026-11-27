import { describe, expect, it } from "vitest";
import { count, delta, engine, ms, percent } from "../components/ui";

describe("measurement presentation", () => {
  it("distinguishes zero from missing evidence", () => {
    expect(percent(0)).toBe("0.0%");
    expect(percent()).toBe("—");
    expect(ms(null)).toBe("—");
    expect(count(0)).toBe("0");
  });

  it("displays effect in percentage points and preserves its sign", () => {
    expect(delta(.125)).toBe("+12.5 pp");
    expect(delta(-.125)).toBe("-12.5 pp");
    expect(engine("hybrid_v2")).toBe("Hybrid V2");
  });
});
