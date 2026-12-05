import type { Job, Script } from "../api/types";

export type StepState = "done" | "active" | "waiting" | "failed" | "pending";
export interface Step {
  key: string;
  label: string;
  short: string;
  state: StepState;
  detail: string;
}
export type StepJob = Pick<Job, "status" | "stage" | "counts" | "youtube_id" | "drive_url"> & {
  script: Script | Job["script"];
};

type Detail = (job: StepJob, scenes: number, done: boolean) => string;
const sceneCount =
  (key: string): Detail =>
  (job, scenes, done) =>
    scenes ? `${job.counts?.[key] ?? (done ? scenes : 0)}/${scenes} scenes` : "";
// output file that marks a step finished (JobOut.counts has 1 per file)
const fileReady =
  (name: string): Detail =>
  (job) =>
    job.counts?.[name] ? "File ready" : "";

// backend Stage order (ytgen/core/models.py); "done" is past the last step
const STEPS: [key: string, label: string, short: string, detail: Detail][] = [
  ["script", "Script", "Script", (_, scenes) => (scenes ? `${scenes} scenes` : "")],
  ["voice", "Voice", "Voice", sceneCount("voice")],
  ["footage", "Pictures", "Pics", sceneCount("footage")],
  ["captions", "Captions", "Subs", fileReady("subs")],
  ["render", "Render", "Render", fileReady("video")],
  ["thumbnail", "Thumbnail", "Thumb", fileReady("thumbnail")],
  ["upload", "Upload", "Upload", (job) => [job.drive_url && "Drive", job.youtube_id && "YouTube"].filter(Boolean).join(", ")],
];
const INDEX = new Map(STEPS.map(([key], i) => [key, i]));

function currentState(status: string): StepState {
  if (status === "running") return "active";
  if (status === "waiting_quota") return "waiting";
  if (status === "failed" || status === "upload_failed") return "failed";
  return "pending";
}

/** Job → the 7 pipeline steps with their state and a short detail (scene counts, files, upload targets). */
export function jobSteps(job: StepJob): Step[] {
  const scenes = (job.script as Script | null)?.scenes?.length ?? 0;
  const current = INDEX.get(job.stage) ?? STEPS.length;
  return STEPS.map(([key, label, short, detail], i) => ({
    key,
    label,
    short,
    state: i < current ? "done" : i === current ? currentState(job.status) : "pending",
    detail: detail(job, scenes, i < current),
  }));
}
