import { describe, expect, it } from "vitest";
import { actionsFor, statusMeta } from "./status";

const user = (perms: string[]) => ({ role: "user", permissions: perms });

describe("statusMeta", () => {
  it("labels known statuses with a tone", () => {
    expect(statusMeta("waiting_quota")).toEqual({ label: "Waiting for quota", tone: "amber" });
    expect(statusMeta("published").tone).toBe("green");
    expect(statusMeta("failed").tone).toBe("red");
  });
  it("falls back for unknown statuses", () => {
    expect(statusMeta("something_new")).toEqual({ label: "something new", tone: "slate" });
  });
});

describe("actionsFor", () => {
  it("offers render on a scripted job only with video.render", () => {
    expect(actionsFor("scripted", user(["video.render"]))).toEqual(["render"]);
    expect(actionsFor("scripted", user([]))).toEqual([]);
  });
  it("offers upload on rendered, approve on awaiting_approval", () => {
    expect(actionsFor("rendered", user(["video.upload"]))).toEqual(["upload", "unlisted"]);
    expect(actionsFor("awaiting_approval", user(["video.approve"]))).toEqual(["approve", "reject"]);
  });
  it("offers reject on rendered videos and labels rejected jobs", () => {
    expect(actionsFor("rendered", user(["video.upload", "video.approve"]))).toEqual(["upload", "unlisted", "reject"]);
    expect(statusMeta("rejected")).toEqual({ label: "Rejected", tone: "red" });
  });
  it("offers retry on failures", () => {
    expect(actionsFor("failed", user(["video.render"]))).toEqual(["retry"]);
    expect(actionsFor("upload_failed", { role: "admin", permissions: [] })).toEqual(["upload", "retry"]);
  });
  it("offers nothing while running", () => {
    expect(actionsFor("running", { role: "admin", permissions: [] })).toEqual([]);
  });
});
