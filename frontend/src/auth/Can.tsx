import type { ReactNode } from "react";
import { can, type Permission } from "../lib/permissions";
import { useMe } from "./context";

export function Can({ perm, children, fallback = null }: { perm: Permission; children: ReactNode; fallback?: ReactNode }) {
  return <>{can(useMe(), perm) ? children : fallback}</>;
}
