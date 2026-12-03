import { useState } from "react";
import { openVideo, useJobs } from "../api/hooks";
import { JobList } from "../components/jobs/JobList";
import { Button, ErrorText, PageHeader } from "../components/ui";
import { useLive } from "../realtime/LiveJobs";

const GROUPS: Record<string, string[]> = {
  All: [],
  Active: ["queued", "running", "upload_queued", "waiting_quota"],
  "Needs you": ["scripted", "rendered", "awaiting_approval"],
  Done: ["published", "in_drive"],
  Failed: ["failed", "upload_failed", "rejected"],
};

export function Videos() {
  const live = useLive();
  const jobs = useJobs(live);
  const [group, setGroup] = useState("All");
  const [error, setError] = useState<unknown>(null);
  const wanted = new Set(GROUPS[group]);
  const shown = (jobs.data ?? []).filter((j) => wanted.size === 0 || wanted.has(j.status));
  return (
    <>
      <PageHeader title="Videos" subtitle={live ? "Live" : "Refreshing every 10 s"} />
      <div className="mb-3 flex gap-1 overflow-x-auto" role="tablist">
        {Object.keys(GROUPS).map((g) => (
          <Button key={g} role="tab" aria-selected={g === group} variant={g === group ? "secondary" : "ghost"} onClick={() => setGroup(g)}>
            {g}
          </Button>
        ))}
      </div>
      <ErrorText error={jobs.error ?? error} />
      <JobList jobs={shown} loading={jobs.isPending} onOpen={(id) => openVideo(id).catch(setError)} />
    </>
  );
}
