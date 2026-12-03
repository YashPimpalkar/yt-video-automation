import { useState, type FormEvent } from "react";
import { useCreateUser, usePatchUser, useUsers } from "../api/hooks";
import type { AppUser } from "../api/types";
import { useMe } from "../auth/context";
import { Checkbox } from "../components/ui/Checkbox";
import { Button, Card, ErrorText, Field, PageHeader, Select } from "../components/ui";
import { toggle } from "../lib/forms";
import { PERMISSIONS } from "../lib/permissions";

const DEFAULTS = ["topics.view", "topics.suggest", "script.generate", "video.upload"];

function PermissionGrid({ value, onChange, disabled }: { value: string[]; onChange: (v: string[]) => void; disabled?: boolean }) {
  return (
    <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2 lg:grid-cols-3">
      {PERMISSIONS.map((p) => (
        <Checkbox key={p} label={p} disabled={disabled} checked={value.includes(p)} onChange={() => onChange(toggle(value, p))} />
      ))}
    </div>
  );
}

function CreateUser() {
  const create = useCreateUser();
  const [form, setForm] = useState({ email: "", name: "", password: "", role: "user" as "user" | "admin" });
  const [perms, setPerms] = useState<string[]>(DEFAULTS);
  async function submit(e: FormEvent) {
    e.preventDefault();
    await create.mutateAsync({ ...form, permissions: perms });
    setForm({ email: "", name: "", password: "", role: "user" });
    setPerms(DEFAULTS);
  }
  return (
    <Card>
      <form onSubmit={submit} className="space-y-3">
        <h2 className="font-medium">Add user</h2>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <Field label="Email" type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          <Field label="Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <Field
            label="Password"
            type="password"
            autoComplete="new-password"
            required
            minLength={8}
            hint="At least 8 characters; share it privately."
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
          />
          <Select label="Role" options={["user", "admin"]} value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as "user" | "admin" })} />
        </div>
        {form.role === "user" && <PermissionGrid value={perms} onChange={setPerms} />}
        <ErrorText error={create.error} />
        <Button type="submit" disabled={create.isPending}>
          Create user
        </Button>
      </form>
    </Card>
  );
}

function UserRow({ user, self }: { user: AppUser; self: boolean }) {
  const patch = usePatchUser();
  const [role, setRole] = useState(user.role as "user" | "admin");
  const [perms, setPerms] = useState<string[]>(user.permissions);
  const dirty = role !== user.role || perms.join() !== user.permissions.join();
  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="truncate font-medium">{user.name || user.email}</p>
          <p className="truncate text-xs text-slate-500">{user.email}</p>
        </div>
        <div className="flex items-center gap-2">
          {user.disabled && <span className="rounded-full bg-red-100 px-2 py-0.5 text-xs text-red-700">disabled</span>}
          <select
            aria-label="Role"
            disabled={self}
            value={role}
            onChange={(e) => setRole(e.target.value as "user" | "admin")}
            className="rounded-lg border border-slate-300 bg-white px-2 py-1 text-sm dark:border-slate-700 dark:bg-slate-950"
          >
            <option value="user">user</option>
            <option value="admin">admin</option>
          </select>
        </div>
      </div>
      {role === "user" ? <PermissionGrid value={perms} onChange={setPerms} /> : <p className="text-xs text-slate-500">Admins have every permission.</p>}
      <ErrorText error={patch.error} />
      <div className="flex flex-wrap gap-2">
        <Button disabled={!dirty || patch.isPending} onClick={() => patch.mutate({ id: user.id, patch: { role, permissions: perms } })}>
          Save
        </Button>
        {!self && (
          <Button variant="secondary" disabled={patch.isPending} onClick={() => patch.mutate({ id: user.id, patch: { disabled: !user.disabled } })}>
            {user.disabled ? "Enable" : "Disable"}
          </Button>
        )}
      </div>
    </Card>
  );
}

export function Users() {
  const me = useMe();
  const users = useUsers();
  return (
    <>
      <PageHeader title="Users" subtitle="Admins see everything; users only get the permissions ticked here." />
      <div className="space-y-4">
        <CreateUser />
        <ErrorText error={users.error} />
        <div className="grid grid-cols-1 gap-3 xl:grid-cols-2">
          {(users.data ?? []).map((u) => (
            <UserRow key={`${u.id}:${u.role}:${u.permissions.join()}:${u.disabled}`} user={u} self={u.id === me?.id} />
          ))}
        </div>
      </div>
    </>
  );
}
