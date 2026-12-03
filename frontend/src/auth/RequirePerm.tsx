import type { ReactNode } from "react";
import { Card } from "../components/ui";
import { can, type Permission } from "../lib/permissions";
import { useMe } from "./context";

export function RequirePerm({ perm, children }: { perm: Permission; children: ReactNode }) {
  if (can(useMe(), perm)) return <>{children}</>;
  return (
    <Card>
      <h1 className="font-semibold">No access</h1>
      <p className="mt-1 text-sm text-slate-500">
        You need the <code>{perm}</code> permission. Ask an admin to grant it.
      </p>
    </Card>
  );
}
