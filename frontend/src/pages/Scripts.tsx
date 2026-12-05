import { useState, type FormEvent } from "react";
import { useSearchParams } from "react-router";
import { useGenerateScript, useJobs } from "../api/hooks";
import { Button, Card, Empty, ErrorText, Field, PageHeader, Select, StatusBadge } from "../components/ui";
import { useLive } from "../realtime/LiveJobs";
import { ScriptEditor } from "./ScriptEditor";
import { VIDEO_FORMATS, formatHint, type VideoFormat } from "../lib/videoFormats";

export function Scripts() {
  const [params, setParams] = useSearchParams();
  const selected = params.get("job");
  const jobs = useJobs(useLive());
  const generate = useGenerateScript();
  const [topic, setTopic] = useState("");
  const [format, setFormat] = useState<VideoFormat>("short");
  const withScript = (jobs.data ?? []).filter((j) => j.script);
  const job = withScript.find((j) => j.id === selected);

  async function submit(e: FormEvent) {
    e.preventDefault();
    const created = await generate.mutateAsync({ topic, format });
    setTopic("");
    setParams({ job: created.id });
  }

  return (
    <>
      <PageHeader title="Scripts" subtitle="Write a script with AI, edit it, then make the video." />
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[20rem_1fr]">
        <div className="space-y-4">
          <Card>
            <form onSubmit={submit} className="space-y-3">
              <Field label="Topic" required minLength={3} value={topic} onChange={(e) => setTopic(e.target.value)} />
              <Select label="Format" options={VIDEO_FORMATS} value={format} onChange={(e) => setFormat(e.target.value as VideoFormat)} />
              <p className="text-xs text-slate-500">{formatHint(format)}</p>
              <ErrorText error={generate.error} />
              <Button type="submit" className="w-full" disabled={generate.isPending}>
                {generate.isPending ? "Writing… (up to a minute)" : "Write script"}
              </Button>
            </form>
          </Card>
          <nav className="space-y-1">
            {withScript.map((j) => (
              <button
                key={j.id}
                type="button"
                onClick={() => setParams({ job: j.id })}
                className={`flex w-full items-center justify-between gap-2 rounded-lg px-3 py-2 text-left text-sm ${
                  j.id === selected ? "bg-white shadow-sm dark:bg-slate-900" : "hover:bg-slate-100 dark:hover:bg-slate-900"
                }`}
              >
                <span className="truncate">{(j.script as { title?: string }).title ?? j.topic}</span>
                <StatusBadge status={j.status} />
              </button>
            ))}
          </nav>
        </div>
        <div className="min-w-0">{job ? <ScriptEditor key={job.id} job={job} /> : <Empty>Pick a script or write a new one.</Empty>}</div>
      </div>
    </>
  );
}
