import { describe, expect, it } from "vitest";
import { jobSteps, type StepJob } from "./steps";

const scenes = Array.from({ length: 4 }, () => ({ narration: "x", search_query: "y" }));
const base: StepJob = {
  status: "running",
  stage: "footage",
  counts: { voice: 4, footage: 1 },
  script: { title: "t", description: "", tags: [], scenes },
  youtube_id: null,
  drive_url: null,
};

describe("jobSteps", () => {
  it("lists the 7 pipeline steps in order", () => {
    expect(jobSteps(base).map((s) => s.label)).toEqual([
      "Script",
      "Voice",
      "Pictures",
      "Captions",
      "Render",
      "Thumbnail",
      "Upload",
    ]);
  });

  it("marks steps before the stage done, the stage active, later ones pending", () => {
    const states = jobSteps(base).map((s) => s.state);
    expect(states).toEqual(["done", "done", "active", "pending", "pending", "pending", "pending"]);
  });

  it("shows scene counts as x/total", () => {
    const steps = jobSteps(base);
    expect(steps[0]?.detail).toBe("4 scenes");
    expect(steps[1]?.detail).toBe("4/4 scenes");
    expect(steps[2]?.detail).toBe("1/4 scenes");
  });

  it("marks the current step failed or waiting from the job status", () => {
    expect(jobSteps({ ...base, status: "failed" })[2]?.state).toBe("failed");
    expect(jobSteps({ ...base, status: "waiting_quota" })[2]?.state).toBe("waiting");
    expect(jobSteps({ ...base, status: "queued" })[2]?.state).toBe("pending");
  });

  it("marks every step done when the job is done and names the upload targets", () => {
    const steps = jobSteps({
      ...base,
      status: "awaiting_approval",
      stage: "done",
      counts: { voice: 4, footage: 4, subs: 1, video: 1, thumbnail: 1 },
      youtube_id: "abc",
      drive_url: "https://drive.google.com/x",
    });
    expect(steps.every((s) => s.state === "done")).toBe(true);
    expect(steps[6]?.detail).toBe("Drive, YouTube");
  });

  it("shows short labels for the dots", () => {
    expect(jobSteps(base).map((s) => s.short)).toEqual(["Script", "Voice", "Pics", "Subs", "Render", "Thumb", "Upload"]);
  });

  it("shows the full scene count for a done step with no counts", () => {
    const steps = jobSteps({ ...base, status: "awaiting_approval", stage: "done", counts: {} });
    expect(steps[1]?.detail).toBe("4/4 scenes");
    expect(steps[2]?.detail).toBe("4/4 scenes");
  });

  it("copes with no script and no counts", () => {
    const steps = jobSteps({ ...base, stage: "script", script: null, counts: {} });
    expect(steps[0]?.state).toBe("active");
    expect(steps[1]?.detail).toBe("");
  });
});
