import { createRealtimeClient, type SealedLiveQuery } from "@neon/realtime/client";
import { RealtimeProvider, useLiveQuery } from "@neon/realtime-react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, useContext, useEffect, type ReactNode } from "react";
import { keys } from "../api/hooks";
import { tokens } from "../api";

const REALTIME_URL = import.meta.env.VITE_NEON_REALTIME_URL as string | undefined;
const OPS_URL = (import.meta.env.VITE_OPS_URL as string | undefined)?.replace(/\/$/, "");
export const realtimeConfigured = Boolean(REALTIME_URL && OPS_URL);

type JobRow = { id: string; status: string; progress: number; updated_at: Date };

const LiveContext = createContext(false);
/** true while job updates arrive over Realtime (polling then slows down). */
export const useLive = () => useContext(LiveContext);

const client = realtimeConfigured ? createRealtimeClient({ url: REALTIME_URL as string }) : null;

async function fetchSealed(): Promise<SealedLiveQuery<JobRow>> {
  const token = await tokens.get();
  const res = await fetch(`${OPS_URL}/live/jobs`, { method: "POST", headers: { Authorization: `Bearer ${token}` } });
  if (!res.ok) throw new Error(`live query ${res.status}`);
  return (await res.json()) as SealedLiveQuery<JobRow>;
}

/** Live rows are only a change signal: on any change the full job list is refetched from the API. */
function Subscription({ sealed, children }: { sealed: SealedLiveQuery<JobRow>; children: ReactNode }) {
  const qc = useQueryClient();
  const { data, status } = useLiveQuery(sealed, { refreshQuery: fetchSealed });
  useEffect(() => {
    if (data) void qc.invalidateQueries({ queryKey: keys.jobs });
  }, [data, qc]);
  return <LiveContext.Provider value={status === "live"}>{children}</LiveContext.Provider>;
}

function Bridge({ children }: { children: ReactNode }) {
  const sealed = useQuery({ queryKey: ["live-jobs-seal"], queryFn: fetchSealed, staleTime: Infinity, retry: 2 });
  if (!sealed.data) return <LiveContext.Provider value={false}>{children}</LiveContext.Provider>;
  return <Subscription sealed={sealed.data}>{children}</Subscription>;
}

export function LiveJobs({ children }: { children: ReactNode }) {
  if (!client) return <LiveContext.Provider value={false}>{children}</LiveContext.Provider>;
  return (
    <RealtimeProvider client={client}>
      <Bridge>{children}</Bridge>
    </RealtimeProvider>
  );
}
