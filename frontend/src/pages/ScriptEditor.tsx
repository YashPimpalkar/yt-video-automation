import { useState } from "react";
import { useJobAction, useSaveScript } from "../api/hooks";
import type { Job, Scene, Script } from "../api/types";
import { useMe } from "../auth/context";
import { Button, Card, ErrorText, Field, StatusBadge, TextArea } from "../components/ui";
import { parseTags } from "../lib/forms";
import { can } from "../lib/permissions";

export function ScriptEditor({ job }: { job: Job }) {
  const me = useMe();
  const original = job.script as unknown as Script;
  const [script, setScript] = useState<Script>(original);
  const [tags, setTags] = useState(original.tags.join(", "));
  const save = useSaveScript();
  const render = useJobAction();
  const editable = job.status === "scripted" && can(me, "script.edit");
  const setScene = (i: number, patch: Partial<Scene>) =>
    setScript((s) => ({ ...s, scenes: s.scenes.map((sc, k) => (k === i ? { ...sc, ...patch } : sc)) }));
  const words = script.scenes.reduce((n, s) => n + s.narration.split(/\s+/).filter(Boolean).length, 0);

  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs text-slate-500">
          {job.format} · {script.scenes.length} scenes · ~{Math.round(words / 2.5)} s narration
        </p>
        <StatusBadge status={job.status} />
      </div>
      <fieldset disabled={!editable} className="space-y-3">
        <Field label="Title" maxLength={100} value={script.title} onChange={(e) => setScript({ ...script, title: e.target.value })} />
        <TextArea label="Description" value={script.description} onChange={(e) => setScript({ ...script, description: e.target.value })} />
        <Field label="Tags (comma separated)" value={tags} onChange={(e) => setTags(e.target.value)} />
        <ol className="space-y-3">
          {script.scenes.map((sc, i) => (
            <li key={i} className="space-y-2 rounded-lg border border-slate-200 p-3 dark:border-slate-800">
              <p className="text-xs font-medium text-slate-500">Scene {i + 1}</p>
              <TextArea label="Narration" value={sc.narration} onChange={(e) => setScene(i, { narration: e.target.value })} />
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                <Field label="Footage search" value={sc.search_query} onChange={(e) => setScene(i, { search_query: e.target.value })} />
                <Field label="On-screen text" value={sc.on_screen_text ?? ""} onChange={(e) => setScene(i, { on_screen_text: e.target.value })} />
              </div>
            </li>
          ))}
        </ol>
      </fieldset>
      <ErrorText error={save.error ?? render.error} />
      <div className="flex flex-wrap gap-2">
        {editable && (
          <Button variant="secondary" disabled={save.isPending} onClick={() => save.mutate({ id: job.id, script: { ...script, tags: parseTags(tags) } })}>
            {save.isPending ? "Saving…" : save.isSuccess ? "Saved" : "Save script"}
          </Button>
        )}
        {job.status === "scripted" && can(me, "video.render") && (
          <Button disabled={render.isPending} onClick={() => render.mutate({ id: job.id, action: "render" })}>
            Make the video
          </Button>
        )}
      </div>
    </Card>
  );
}
