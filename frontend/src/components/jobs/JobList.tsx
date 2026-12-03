import { useJobAction } from "../../api/hooks";
import type { Job } from "../../api/types";
import { Empty, ErrorText } from "../ui";
import { JobCard } from "./JobCard";

export function JobList({ jobs, loading, onOpen }: { jobs: Job[]; loading?: boolean; onOpen?: (id: string) => void }) {
  const action = useJobAction();
  if (loading) return <p className="text-sm text-slate-500">Loading…</p>;
  if (jobs.length === 0) return <Empty>No videos yet.</Empty>;
  return (
    <div className="space-y-3">
      <ErrorText error={action.error} />
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {jobs.map((j) => (
          <JobCard
            key={j.id}
            job={j}
            onOpen={onOpen}
            busy={action.isPending && action.variables?.id === j.id}
            onAction={(id, a) => action.mutate({ id, action: a })}
          />
        ))}
      </div>
    </div>
  );
}
