import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router";
import { useAddTopic, useGenerateScript, useSuggestTopics, useTopicDecision, useTopics } from "../api/hooks";
import type { Topic } from "../api/types";
import { Can } from "../auth/Can";
import { Button, Card, Empty, ErrorText, Field, PageHeader, StatusBadge } from "../components/ui";

const FILTERS = ["", "suggested", "queued", "rejected"] as const;

function AddTopic() {
  const add = useAddTopic();
  const [title, setTitle] = useState("");
  const [angle, setAngle] = useState("");
  async function submit(e: FormEvent) {
    e.preventDefault();
    await add.mutateAsync({ title, angle, formats: ["short", "long"] });
    setTitle("");
    setAngle("");
  }
  return (
    <form onSubmit={submit} className="space-y-3">
      <h2 className="font-medium">Add a topic</h2>
      <Field label="Title" required minLength={3} value={title} onChange={(e) => setTitle(e.target.value)} />
      <Field label="Angle (optional)" value={angle} onChange={(e) => setAngle(e.target.value)} />
      <ErrorText error={add.error} />
      <Button type="submit" disabled={add.isPending}>
        Add
      </Button>
    </form>
  );
}

function Suggest() {
  const suggest = useSuggestTopics();
  const [niche, setNiche] = useState("");
  const [count, setCount] = useState(8);
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        suggest.mutate({ niche, count });
      }}
      className="space-y-3"
    >
      <h2 className="font-medium">Ask the AI for ideas</h2>
      <Field label="Niche" placeholder="e.g. space facts" value={niche} onChange={(e) => setNiche(e.target.value)} />
      <Field label="How many" type="number" min={1} max={30} value={count} onChange={(e) => setCount(Number(e.target.value))} />
      <ErrorText error={suggest.error} />
      {suggest.data && <p className="text-sm text-emerald-600">Added {suggest.data.length} new ideas.</p>}
      <Button type="submit" disabled={suggest.isPending}>
        {suggest.isPending ? "Thinking…" : "Suggest"}
      </Button>
    </form>
  );
}

function TopicCard({ topic }: { topic: Topic }) {
  const decide = useTopicDecision();
  const generate = useGenerateScript();
  const navigate = useNavigate();
  const fmt = topic.formats.includes("short") ? "short" : "long";
  async function script() {
    const job = await generate.mutateAsync({ topic_id: topic.id, format: fmt });
    navigate(`/scripts?job=${job.id}`);
  }
  return (
    <Card className="flex flex-col gap-2">
      <div className="flex items-start justify-between gap-2">
        <h3 className="font-medium">{topic.title}</h3>
        <StatusBadge status={topic.status} />
      </div>
      {topic.angle && <p className="text-sm text-slate-600 dark:text-slate-400">{topic.angle}</p>}
      <p className="text-xs text-slate-500">
        {topic.formats.join(" + ")} · score {topic.score} · {topic.source}
      </p>
      <ErrorText error={decide.error ?? generate.error} />
      <div className="mt-auto flex flex-wrap gap-2 pt-1">
        <Can perm="script.generate">
          <Button onClick={script} disabled={generate.isPending}>
            {generate.isPending ? "Writing…" : "Write script"}
          </Button>
        </Can>
        <Can perm="topics.manage">
          {topic.status !== "queued" && (
            <Button variant="secondary" onClick={() => decide.mutate({ id: topic.id, decision: "accept" })}>
              Queue
            </Button>
          )}
          {topic.status !== "rejected" && (
            <Button variant="ghost" onClick={() => decide.mutate({ id: topic.id, decision: "reject" })}>
              Reject
            </Button>
          )}
        </Can>
      </div>
    </Card>
  );
}

export function Topics() {
  const [filter, setFilter] = useState<string>("");
  const topics = useTopics(filter);
  return (
    <>
      <PageHeader title="Topics" subtitle="Queued topics become videos automatically in auto mode." />
      <Can perm="topics.suggest">
        <div className="mb-5 grid gap-4 md:grid-cols-2">
          <Card>
            <AddTopic />
          </Card>
          <Card>
            <Suggest />
          </Card>
        </div>
      </Can>
      <div className="mb-3 flex gap-1 overflow-x-auto" role="tablist">
        {FILTERS.map((f) => (
          <Button key={f || "all"} role="tab" aria-selected={filter === f} variant={filter === f ? "secondary" : "ghost"} onClick={() => setFilter(f)}>
            {f || "all"}
          </Button>
        ))}
      </div>
      <ErrorText error={topics.error} />
      {topics.isPending ? (
        <p className="text-sm text-slate-500">Loading…</p>
      ) : topics.data?.length ? (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {topics.data.map((t) => (
            <TopicCard key={t.id} topic={t} />
          ))}
        </div>
      ) : (
        <Empty>No topics here yet.</Empty>
      )}
    </>
  );
}
