import { describe, expect, it } from "vitest";
import { VIDEO_FORMATS, formatHint } from "./videoFormats";

describe("video formats", () => {
  it("offers short, long and story", () => {
    expect(VIDEO_FORMATS).toEqual(["short", "long", "story"]);
  });
  it("explains each one", () => {
    expect(formatHint("short")).toMatch(/45 s/);
    expect(formatHint("long")).toMatch(/7 min/);
    expect(formatHint("story")).toMatch(/5–10 min.*AI pictures/);
  });
});
