import { useState, type ReactNode } from "react";
import { NavLink } from "react-router";
import { useMe } from "../../auth/context";
import { navFor } from "../../lib/permissions";

const link = ({ isActive }: { isActive: boolean }) =>
  `block rounded-lg px-3 py-2 text-sm font-medium transition ${
    isActive
      ? "bg-red-600 text-white"
      : "text-slate-600 hover:bg-slate-200 dark:text-slate-300 dark:hover:bg-slate-800"
  }`;

export function Shell({ children, onSignOut }: { children: ReactNode; onSignOut: () => void }) {
  const me = useMe();
  const [open, setOpen] = useState(false);
  const items = navFor(me);
  return (
    <div className="min-h-dvh md:grid md:grid-cols-[14rem_1fr]">
      <header className="sticky top-0 z-20 flex items-center justify-between border-b border-slate-200 bg-white/90 px-4 py-3 backdrop-blur md:hidden dark:border-slate-800 dark:bg-slate-900/90">
        <span className="font-semibold">YTGen</span>
        <button
          type="button"
          aria-label="Menu"
          aria-expanded={open}
          onClick={() => setOpen((o) => !o)}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm dark:border-slate-700"
        >
          {open ? "Close" : "Menu"}
        </button>
      </header>
      <aside
        className={`${open ? "block" : "hidden"} border-b border-slate-200 bg-white p-3 md:sticky md:top-0 md:block md:h-dvh md:border-r md:border-b-0 dark:border-slate-800 dark:bg-slate-900`}
      >
        <div className="mb-4 hidden items-center gap-2 px-3 pt-2 md:flex">
          <span className="grid size-7 place-items-center rounded-md bg-red-600 text-xs font-bold text-white">▶</span>
          <span className="font-semibold">YTGen</span>
        </div>
        <nav className="flex flex-col gap-1" onClick={() => setOpen(false)}>
          {items.map((n) => (
            <NavLink key={n.to} to={n.to} end={n.to === "/"} className={link}>
              {n.label}
            </NavLink>
          ))}
        </nav>
        <div className="mt-4 border-t border-slate-200 px-3 pt-3 text-xs text-slate-500 dark:border-slate-800">
          <p className="truncate">{me?.email}</p>
          <p className="mb-2 capitalize">{me?.role}</p>
          <button type="button" onClick={onSignOut} className="text-red-600 hover:underline">
            Sign out
          </button>
        </div>
      </aside>
      <main className="mx-auto w-full max-w-6xl min-w-0 p-4 sm:p-6">{children}</main>
    </div>
  );
}
