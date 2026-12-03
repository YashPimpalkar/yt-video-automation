/** Mirrors backend/app/auth/permissions.py — the backend is the source of truth; this only hides UI. */
export const PERMISSIONS = [
  "topics.view",
  "topics.suggest",
  "topics.manage",
  "script.generate",
  "script.edit",
  "video.render",
  "video.upload",
  "video.approve",
  "jobs.view_all",
  "run.trigger",
  "users.manage",
  "settings.manage",
] as const;
export type Permission = (typeof PERMISSIONS)[number];

export interface MeLike {
  role: string;
  permissions: string[];
}

export function can(me: MeLike | null | undefined, perm: Permission): boolean {
  if (!me) return false;
  return me.role === "admin" || me.permissions.includes(perm);
}

export interface NavItem {
  to: string;
  label: string;
  perm?: Permission;
}

export const NAV: readonly NavItem[] = [
  { to: "/", label: "Overview" },
  { to: "/topics", label: "Topics", perm: "topics.view" },
  { to: "/scripts", label: "Scripts", perm: "script.generate" },
  { to: "/videos", label: "Videos" },
  { to: "/users", label: "Users", perm: "users.manage" },
  { to: "/settings", label: "Settings", perm: "settings.manage" },
];

export function navFor(me: MeLike | null | undefined): NavItem[] {
  return NAV.filter((n) => !n.perm || can(me, n.perm));
}
