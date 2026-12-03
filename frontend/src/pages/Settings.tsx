import { useState, type FormEvent } from "react";
import { useSaveSettings, useSettings } from "../api/hooks";
import type { SettingsPatch } from "../api/types";
import { Checkbox } from "../components/ui/Checkbox";
import { Button, Card, ErrorText, Field, PageHeader, Select } from "../components/ui";
import { changedFields } from "../lib/forms";

type Values = Record<string, string | number | boolean>;

const TEXT: [keyof SettingsPatch, string, string][] = [
  ["llm_providers", "Script models", "provider:model, in priority order"],
  ["tts_providers", "Voices", "provider:model:voice"],
  ["captions_providers", "Captions", "provider:model"],
  ["upload_targets", "Upload targets", "youtube,drive"],
  ["formats", "Formats (auto mode)", "short,long"],
  ["niche", "Niche (auto topic ideas)", "empty = only your topics"],
  ["language", "Language", "e.g. en, hi"],
];

function SettingsForm({ initial }: { initial: Values }) {
  const save = useSaveSettings();
  const [values, setValues] = useState<Values>(initial);
  const set = (k: string, v: string | number | boolean) => setValues((s) => ({ ...s, [k]: v }));
  const patch = changedFields(initial, values) as SettingsPatch;
  function submit(e: FormEvent) {
    e.preventDefault();
    save.mutate(patch);
  }
  return (
    <form onSubmit={submit} className="space-y-4">
      <Card className="grid grid-cols-1 gap-3 md:grid-cols-2">
        <h2 className="font-medium md:col-span-2">Publishing</h2>
        <Select label="Publish mode" options={["review", "auto"]} value={String(values.publish_mode)} onChange={(e) => set("publish_mode", e.target.value)} />
        <Select label="Drive backup" options={["fallback", "always"]} value={String(values.drive_backup)} onChange={(e) => set("drive_backup", e.target.value)} />
        <Field label="Videos per day" type="number" min={0} max={20} value={Number(values.videos_per_day)} onChange={(e) => set("videos_per_day", Number(e.target.value))} />
        <Select label="Footage" options={["pixabay", "pexels", "veo"]} value={String(values.footage_provider)} onChange={(e) => set("footage_provider", e.target.value)} />
        <Field label="Music volume" type="number" step={0.01} min={0} max={1} value={Number(values.music_volume)} onChange={(e) => set("music_volume", Number(e.target.value))} />
        <div className="flex flex-col justify-end gap-2">
          <Checkbox label="Wait for an upload request" checked={Boolean(values.require_upload_request)} onChange={(v) => set("require_upload_request", v)} />
          <Checkbox label="Mark as AI-generated (synthetic media)" checked={Boolean(values.synthetic_media)} onChange={(v) => set("synthetic_media", v)} />
        </div>
      </Card>
      <Card className="grid grid-cols-1 gap-3 md:grid-cols-2">
        <h2 className="font-medium md:col-span-2">Models and content</h2>
        {TEXT.map(([key, label, hint]) => (
          <Field key={key} label={label} hint={hint} value={String(values[key] ?? "")} onChange={(e) => set(key, e.target.value)} />
        ))}
      </Card>
      <ErrorText error={save.error} />
      <Button type="submit" disabled={save.isPending || Object.keys(patch).length === 0}>
        {save.isPending ? "Saving…" : "Save settings"}
      </Button>
    </form>
  );
}

export function Settings() {
  const settings = useSettings();
  return (
    <>
      <PageHeader title="Settings" subtitle="Stored in the database; they override the environment defaults." />
      <ErrorText error={settings.error} />
      {settings.data && <SettingsForm key={JSON.stringify(settings.data)} initial={settings.data as Values} />}
    </>
  );
}
