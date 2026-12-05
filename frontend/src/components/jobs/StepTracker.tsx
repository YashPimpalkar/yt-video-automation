import { useId, useState } from "react";
import { jobSteps, type StepJob, type StepState } from "../../lib/steps";

const DOT: Record<StepState, string> = {
  done: "border-emerald-600 bg-emerald-600 text-white",
  active: "border-sky-600 bg-sky-600 text-white animate-pulse",
  waiting: "border-amber-500 bg-amber-500 text-white",
  failed: "border-red-600 bg-red-600 text-white",
  pending: "border-slate-300 bg-white text-slate-500 dark:border-slate-700 dark:bg-slate-900",
};
const TEXT: Record<StepState, string> = {
  done: "text-emerald-700 dark:text-emerald-400",
  active: "text-sky-700 dark:text-sky-400",
  waiting: "text-amber-700 dark:text-amber-300",
  failed: "text-red-600",
  pending: "text-slate-500",
};
const STATE_LABEL: Record<StepState, string> = {
  done: "Done",
  active: "Running",
  waiting: "Waiting for quota",
  failed: "Failed",
  pending: "Not started",
};

/** Horizontal 1–7 pipeline checkpoints; the toggle shows a table with each step's state and detail. */
export function StepTracker({ job }: { job: StepJob }) {
  const [open, setOpen] = useState(false);
  const tableId = useId();
  const steps = jobSteps(job);
  const next = steps.findIndex((s) => s.state !== "done");
  const summary = next === -1 ? `All ${steps.length} steps done` : `Step ${next + 1} of ${steps.length} · ${steps[next]?.label ?? ""}`;
  return (
    <div className="@container flex flex-col gap-2">
      <ol aria-label="Pipeline steps" className="flex items-start">
        {steps.map((s, i) => (
          <li key={s.key} className="relative flex min-w-0 flex-1 flex-col items-center gap-1">
            {i > 0 && (
              <span
                aria-hidden
                className={`absolute top-3 right-1/2 h-0.5 w-full -translate-y-1/2 ${
                  s.state === "done" ? "bg-emerald-600" : "bg-slate-200 dark:bg-slate-700"
                }`}
              />
            )}
            <span
              aria-hidden
              className={`relative flex size-6 items-center justify-center rounded-full border-2 text-[11px] font-semibold ${DOT[s.state]}`}
            >
              {s.state === "done" ? "✓" : i + 1}
            </span>
            <span aria-hidden className="hidden max-w-full truncate text-[10px] tracking-tight text-slate-500 @[18rem]:block">
              {s.short}
            </span>
            <span className="sr-only">
              {s.label}: {STATE_LABEL[s.state]}
            </span>
          </li>
        ))}
      </ol>
      <div className="flex items-center justify-between gap-2 text-xs text-slate-500">
        <span className="truncate">{summary}</span>
        <button
          type="button"
          aria-expanded={open}
          aria-controls={tableId}
          className="shrink-0 text-red-600 hover:underline"
          onClick={() => setOpen((o) => !o)}
        >
          {open ? "Hide steps" : "Show steps"}
        </button>
      </div>
      {open && (
        <table id={tableId} className="w-full text-left text-xs">
          <thead className="text-slate-500">
            <tr>
              <th className="py-1 pr-2 font-medium">#</th>
              <th className="py-1 pr-2 font-medium">Step</th>
              <th className="py-1 pr-2 font-medium">Status</th>
              <th className="py-1 font-medium">Detail</th>
            </tr>
          </thead>
          <tbody>
            {steps.map((s, i) => (
              <tr key={s.key} className="border-t border-slate-100 dark:border-slate-800">
                <td className="py-1 pr-2 text-slate-500">{i + 1}</td>
                <td className="py-1 pr-2">{s.label}</td>
                <td className={`py-1 pr-2 ${TEXT[s.state]}`}>{STATE_LABEL[s.state]}</td>
                <td className="py-1 text-slate-500">{s.detail || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
