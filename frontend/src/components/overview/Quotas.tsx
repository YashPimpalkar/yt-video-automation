import { useQuotas } from "../../api/hooks";
import type { Quotas } from "../../api/types";
import { Card, ErrorText } from "../ui";

const UNITS = ["B", "KB", "MB", "GB"];

export function formatBytes(n: number): string {
  let i = 0;
  while (n >= 1024 && i < UNITS.length - 1) {
    n /= 1024;
    i++;
  }
  return `${Number.isInteger(n) ? n : n.toFixed(1)} ${UNITS[i]}`;
}

export function timeLeft(until: string, now: Date): string {
  const mins = Math.ceil((new Date(until).getTime() - now.getTime()) / 60_000);
  if (mins <= 0) return "now";
  const h = Math.floor(mins / 60);
  return h ? `${h} h ${mins % 60} min` : `${mins} min`;
}

function Bar({ used, limit }: { used: number; limit: number }) {
  const pct = Math.min(100, Math.round((used / limit) * 100));
  const color = pct >= 90 ? "bg-red-500" : pct >= 70 ? "bg-amber-500" : "bg-emerald-500";
  return (
    <div className="mt-1 h-2 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
      <div className={`h-full ${color}`} style={{ width: `${pct}%` }} />
    </div>
  );
}

export function QuotaPanel({ data, now }: { data: Quotas; now: Date }) {
  const { blocks, youtube, storage } = data;
  const used = storage.used_bytes;
  return (
    <div className="flex flex-col gap-4 text-sm">
      <section>
        <h3 className="mb-1 text-xs font-medium uppercase text-slate-500">Blocked now</h3>
        {blocks.length === 0 ? (
          <p className="text-slate-600 dark:text-slate-400">Nothing blocked: every service has quota left.</p>
        ) : (
          <ul className="flex flex-col gap-1">
            {blocks.map((b) => (
              <li key={b.key} className="flex flex-wrap items-baseline justify-between gap-x-2">
                <span className="min-w-0 break-all font-medium">{b.key.replace(":", " · ")}</span>
                <span className="text-xs text-slate-500">resets in {timeLeft(b.until, now)}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
      <section>
        <h3 className="mb-1 text-xs font-medium uppercase text-slate-500">YouTube</h3>
        <p>
          {youtube.uploads_today} / {youtube.upload_limit} uploads today
        </p>
        <Bar used={youtube.uploads_today} limit={youtube.upload_limit} />
        <p className="mt-1 text-xs text-slate-500">resets in {timeLeft(youtube.resets_at, now)}</p>
      </section>
      <section>
        <h3 className="mb-1 text-xs font-medium uppercase text-slate-500">Storage</h3>
        {used === null ? (
          <p className="text-slate-600 dark:text-slate-400">Storage size unknown</p>
        ) : !storage.limit_bytes ? (
          <p>{formatBytes(used)} used</p>
        ) : (
          <>
            <p>
              {formatBytes(used)} of {formatBytes(storage.limit_bytes)} ({Math.round((used / storage.limit_bytes) * 100)}%)
            </p>
            <Bar used={used} limit={storage.limit_bytes} />
          </>
        )}
      </section>
    </div>
  );
}

export function QuotaCard() {
  const q = useQuotas();
  return (
    <Card>
      <h2 className="mb-3 font-medium">Quotas</h2>
      <ErrorText error={q.error} />
      {q.data ? <QuotaPanel data={q.data} now={new Date()} /> : !q.error && <p className="text-sm text-slate-500">Loading…</p>}
    </Card>
  );
}
