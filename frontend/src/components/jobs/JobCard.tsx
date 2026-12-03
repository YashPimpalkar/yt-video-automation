import type { Job, Script } from "../../api/types";
import { useMe } from "../../auth/context";
import { pinnedLabel, relativeTime } from "../../lib/format";
import { actionsFor, HAS_VIDEO, type JobAction } from "../../lib/status";
import { Button, StatusBadge } from "../ui";

const linkClass = "text-sm text-red-600 hover:underline";

function JobLinks({ job }: { job: Job }) {
  return (
    <>
      {job.youtube_id && (
        <a className={linkClass} href={`https://youtu.be/${job.youtube_id}`} target="_blank" rel="noreferrer">
          YouTube
        </a>
      )}
      {job.drive_url && (
        <a className={linkClass} href={job.drive_url} target="_blank" rel="noreferrer">
          Drive
        </a>
      )}
    </>
  );
}

const LABELS: Record<JobAction, string> = {
  render: "Render",
  upload: "Upload",
  unlisted: "Upload unlisted",
  approve: "Approve",
  reject: "Reject",
  retry: "Retry",
};

const CONFIRM: Partial<Record<JobAction, string>> = {
  reject: "Reject this video? A private YouTube upload is deleted; this can't be undone.",
};

export function JobCard({
  job,
  onAction,
  busy = false,
  onOpen,
}: {
  job: Job;
  onAction: (id: string, action: JobAction) => void;
  busy?: boolean;
  onOpen?: (id: string) => void;
}) {
  const me = useMe();
  const title = (job.script as Script | null)?.title ?? job.topic;
  const actions = actionsFor(job.status, me);
  return (
    <article className="flex min-w-0 flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="truncate font-medium" title={title}>
            {title}
          </h3>
          <p className="text-xs text-slate-500">
            {job.format} · {job.stage} · {relativeTime(job.created_at)}
          </p>
        </div>
        <StatusBadge status={job.status} />
      </div>
      {job.status === "running" && (
        <div className="h-1.5 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
          <div className="h-full bg-red-600 transition-all" style={{ width: `${job.progress}%` }} />
        </div>
      )}
      {job.waiting_api && (
        <p className="text-xs text-amber-700 dark:text-amber-300">
          Waiting for {job.waiting_api} · resumes {relativeTime(job.resume_at)}
        </p>
      )}
      {job.error && <p className="line-clamp-2 text-xs text-red-600">{job.error}</p>}
      <p className="truncate text-xs text-slate-500" title={pinnedLabel(job.pinned)}>
        {pinnedLabel(job.pinned)}
      </p>
      <div className="flex flex-wrap items-center gap-2">
        <JobLinks job={job} />
        <span className="flex-1" />
        {onOpen && HAS_VIDEO.has(job.status) && (
          <Button variant="ghost" onClick={() => onOpen(job.id)}>
            Preview
          </Button>
        )}
        {actions.map((a) => (
          <Button
            key={a}
            variant={a === "upload" || a === "approve" || a === "render" ? "primary" : "secondary"}
            disabled={busy}
            onClick={() => (!CONFIRM[a] || window.confirm(CONFIRM[a])) && onAction(job.id, a)}
          >
            {LABELS[a]}
          </Button>
        ))}
      </div>
    </article>
  );
}
