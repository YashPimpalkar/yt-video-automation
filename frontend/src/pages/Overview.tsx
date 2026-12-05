import { Link } from "react-router";
import { useJobs, useRunNow, useStatus } from "../api/hooks";
import { Can } from "../auth/Can";
import { JobList } from "../components/jobs/JobList";
import { QuotaCard } from "../components/overview/Quotas";
import { Button, Card, ErrorText, PageHeader } from "../components/ui";
import { countBy } from "../lib/forms";
import { useLive } from "../realtime/LiveJobs";

const STATS: [string, string[]][] = [
  ["In progress", ["queued", "running", "upload_queued"]],
  ["Waiting for quota", ["waiting_quota"]],
  ["Needs you", ["scripted", "rendered", "awaiting_approval"]],
  ["Done", ["published", "in_drive"]],
  ["Failed", ["failed", "upload_failed"]],
];

function Health() {
  const status = useStatus();
  const checks = Object.entries(status.data?.checks ?? {}) as [string, { ok: boolean; detail: string }][];
  return (
    <Card>
      <h2 className="mb-3 font-medium">Services</h2>
      {checks.length === 0 ? (
        <p className="text-sm text-slate-500">No check yet — the pipeline records one at the start of every run.</p>
      ) : (
        <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          {checks.map(([name, c]) => (
            <li key={name} className="flex items-start gap-2 text-sm">
              <span className={`mt-1.5 size-2 shrink-0 rounded-full ${c.ok ? "bg-emerald-500" : "bg-red-500"}`} />
              <span className="min-w-0">
                <span className="font-medium">{name}</span>
                {!c.ok && <span className="block truncate text-xs text-slate-500">{c.detail}</span>}
              </span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

export function Overview() {
  const live = useLive();
  const jobs = useJobs(live);
  const run = useRunNow();
  const counts = countBy(jobs.data ?? [], (j) => j.status);
  return (
    <>
      <PageHeader
        title="Overview"
        subtitle={live ? "Live updates on" : "Refreshing every 10 s"}
        actions={
          <Can perm="run.trigger">
            <Button onClick={() => run.mutate()} disabled={run.isPending}>
              {run.isPending ? "Starting…" : run.data?.dispatched ? "Run started" : "Run pipeline now"}
            </Button>
          </Can>
        }
      />
      <ErrorText error={run.error ?? jobs.error} />
      <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
        {STATS.map(([label, statuses]) => (
          <Card key={label} className="p-3">
            <p className="text-xs text-slate-500">{label}</p>
            <p className="text-2xl font-semibold">{statuses.reduce((n, s) => n + (counts[s] ?? 0), 0)}</p>
          </Card>
        ))}
      </div>
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[1fr_20rem]">
        <div>
          <div className="mb-2 flex items-center justify-between">
            <h2 className="font-medium">Latest videos</h2>
            <Link to="/videos" className="text-sm text-red-600 hover:underline">
              All videos
            </Link>
          </div>
          <JobList jobs={(jobs.data ?? []).slice(0, 4)} loading={jobs.isPending} />
        </div>
        <div className="flex flex-col gap-4">
          <Health />
          <QuotaCard />
        </div>
      </div>
    </>
  );
}
