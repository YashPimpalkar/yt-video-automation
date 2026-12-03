import { describe, expect, it } from "vitest";
import { pinnedLabel, relativeTime } from "./format";

const now = new Date("2026-12-03T12:00:00Z");

describe("relativeTime", () => {
  it("formats past and future", () => {
    expect(relativeTime("2026-12-03T11:55:00Z", now)).toBe("5 min ago");
    expect(relativeTime("2026-12-03T15:00:00Z", now)).toBe("in 3 h");
    expect(relativeTime("2026-12-01T12:00:00Z", now)).toBe("2 d ago");
    expect(relativeTime("2026-12-03T11:59:50Z", now)).toBe("just now");
  });
  it("handles missing values", () => {
    expect(relativeTime(null, now)).toBe("—");
  });
});

describe("pinnedLabel", () => {
  it("lists the pinned model per role", () => {
    expect(
      pinnedLabel({
        llm: { provider: "gemini", model: "gemini-3.5-flash", voice: null },
        tts: { provider: "gemini", model: "gemini-3.8-flash-tts", voice: "Kore" },
      }),
    ).toBe("llm gemini/gemini-3.5-flash · tts gemini/gemini-3.8-flash-tts (Kore)");
    expect(pinnedLabel({})).toBe("not started");
  });
});
