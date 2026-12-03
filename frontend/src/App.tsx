import { lazy, Suspense } from "react";
import { Route, Routes } from "react-router";
import { AuthGate, useSignOut } from "./auth/AuthGate";
import { RequirePerm } from "./auth/RequirePerm";
import { Shell } from "./components/layout/Shell";
import { LiveJobs } from "./realtime/LiveJobs";

const page = <K extends string>(load: () => Promise<Record<K, React.ComponentType>>, name: K) =>
  lazy(() => load().then((m) => ({ default: m[name] })));
const Overview = page(() => import("./pages/Overview"), "Overview");
const Topics = page(() => import("./pages/Topics"), "Topics");
const Scripts = page(() => import("./pages/Scripts"), "Scripts");
const Videos = page(() => import("./pages/Videos"), "Videos");
const Users = page(() => import("./pages/Users"), "Users");
const Settings = page(() => import("./pages/Settings"), "Settings");

function Routed() {
  const signOut = useSignOut();
  return (
    <LiveJobs>
      <Shell onSignOut={signOut}>
        <Suspense fallback={<p className="text-sm text-slate-500">Loading…</p>}>
        <Routes>
          <Route index element={<Overview />} />
          <Route path="topics" element={<RequirePerm perm="topics.view"><Topics /></RequirePerm>} />
          <Route path="scripts" element={<RequirePerm perm="script.generate"><Scripts /></RequirePerm>} />
          <Route path="videos" element={<Videos />} />
          <Route path="users" element={<RequirePerm perm="users.manage"><Users /></RequirePerm>} />
          <Route path="settings" element={<RequirePerm perm="settings.manage"><Settings /></RequirePerm>} />
          <Route path="*" element={<p className="text-sm text-slate-500">Page not found.</p>} />
        </Routes>
        </Suspense>
      </Shell>
    </LiveJobs>
  );
}

export function App() {
  return (
    <AuthGate>
      <Routed />
    </AuthGate>
  );
}
