import { can, type MeLike, type Permission } from "./permissions";

export type Tone = "green" | "amber" | "red" | "blue" | "slate";
export type JobAction = "render" | "upload" | "unlisted" | "approve" | "reject" | "retry";

const META: Record<string, { label: string; tone: Tone }> = {
  scripted: { label: "Script ready", tone: "blue" },
  queued: { label: "Queued", tone: "slate" },
  running: { label: "Running", tone: "blue" },
  waiting_quota: { label: "Waiting for quota", tone: "amber" },
  rendered: { label: "Rendered", tone: "blue" },
  upload_queued: { label: "Upload queued", tone: "slate" },
  awaiting_approval: { label: "Awaiting approval", tone: "amber" },
  published: { label: "Published", tone: "green" },
  in_drive: { label: "In Google Drive", tone: "green" },
  upload_failed: { label: "Upload failed", tone: "red" },
  failed: { label: "Failed", tone: "red" },
  rejected: { label: "Rejected", tone: "red" },
};

export const TONE_CLASSES: Record<Tone, string> = {
  green: "bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300",
  amber: "bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300",
  red: "bg-red-100 text-red-800 dark:bg-red-900/40 dark:text-red-300",
  blue: "bg-sky-100 text-sky-800 dark:bg-sky-900/40 dark:text-sky-300",
  slate: "bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300",
};

export function statusMeta(status: string): { label: string; tone: Tone } {
  return META[status] ?? { label: status.replaceAll("_", " "), tone: "slate" };
}

// status → actions possible in that state, each with the permission it needs (order = button order)
const ACTIONS: Record<string, [JobAction, Permission][]> = {
  scripted: [["render", "video.render"]],
  rendered: [
    ["upload", "video.upload"],
    ["unlisted", "video.upload"],
    ["reject", "video.approve"],
  ],
  awaiting_approval: [
    ["approve", "video.approve"],
    ["reject", "video.approve"],
  ],
  failed: [["retry", "video.render"]],
  upload_failed: [
    ["upload", "video.upload"],
    ["retry", "video.render"],
  ],
};

export function actionsFor(status: string, me: MeLike | null | undefined): JobAction[] {
  return (ACTIONS[status] ?? []).filter(([, perm]) => can(me, perm)).map(([action]) => action);
}

/** Statuses in which the rendered MP4 exists in storage. */
export const HAS_VIDEO = new Set(["rendered", "upload_queued", "awaiting_approval", "published", "in_drive", "upload_failed"]);
