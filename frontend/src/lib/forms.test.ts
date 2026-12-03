import { describe, expect, it } from "vitest";
import { changedFields, countBy, parseTags, toggle } from "./forms";

describe("changedFields", () => {
  it("returns only fields that changed", () => {
    expect(changedFields({ a: 1, b: "x", c: true }, { a: 1, b: "y", c: false })).toEqual({ b: "y", c: false });
    expect(changedFields({ a: 1 }, { a: 1 })).toEqual({});
  });
});

describe("parseTags", () => {
  it("splits, trims, drops empties and duplicates", () => {
    expect(parseTags(" space, moon,,Moon , tides ")).toEqual(["space", "moon", "tides"]);
  });
});

describe("toggle", () => {
  it("adds or removes a value", () => {
    expect(toggle(["a"], "b")).toEqual(["a", "b"]);
    expect(toggle(["a", "b"], "a")).toEqual(["b"]);
  });
});

describe("countBy", () => {
  it("counts items per key in one pass", () => {
    expect(countBy([{ s: "a" }, { s: "b" }, { s: "a" }], (x) => x.s)).toEqual({ a: 2, b: 1 });
  });
});
