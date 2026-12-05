import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Quotas } from "../../api/types";
import { formatBytes, QuotaPanel, timeLeft } from "./Quotas";

const NOW = new Date("2026-12-05T07:30:00Z");
const data: Quotas = {
  blocks: [{ key: "gemini:gemini-3.8-flash-tts", until: "2026-12-05T10:00:00Z" }],
  youtube: { uploads_today: 2, upload_limit: 6, resets_at: "2026-12-05T08:00:00Z" },
  storage: { used_bytes: 268435456, limit_bytes: 536870912 },
};

describe("quota helpers", () => {
  it("formats bytes", () => {
    expect(formatBytes(0)).toBe("0 B");
    expect(formatBytes(1536)).toBe("1.5 KB");
    expect(formatBytes(536870912)).toBe("512 MB");
  });
  it("says how long until a reset", () => {
    expect(timeLeft("2026-12-05T10:00:00Z", NOW)).toBe("2 h 30 min");
    expect(timeLeft("2026-12-05T07:45:00Z", NOW)).toBe("15 min");
    expect(timeLeft("2026-12-05T07:00:00Z", NOW)).toBe("now");
  });
});

describe("QuotaPanel", () => {
  it("shows blocked services, YouTube uploads and storage", () => {
    render(<QuotaPanel data={data} now={NOW} />);
    expect(screen.getByText("gemini · gemini-3.8-flash-tts")).toBeInTheDocument();
    expect(screen.getByText("resets in 2 h 30 min")).toBeInTheDocument();
    expect(screen.getByText("2 / 6 uploads today")).toBeInTheDocument();
    expect(screen.getByText("256 MB of 512 MB (50%)")).toBeInTheDocument();
  });
  it("says when nothing is blocked and storage is unknown", () => {
    render(<QuotaPanel data={{ ...data, blocks: [], storage: { used_bytes: null, limit_bytes: 1 } }} now={NOW} />);
    expect(screen.getByText("Nothing blocked: every service has quota left.")).toBeInTheDocument();
    expect(screen.getByText("Storage size unknown")).toBeInTheDocument();
  });
  it("shows only the size when no storage limit is set", () => {
    render(<QuotaPanel data={{ ...data, storage: { used_bytes: 1288490189, limit_bytes: null } }} now={NOW} />);
    expect(screen.getByText("1.2 GB used")).toBeInTheDocument();
  });
});
