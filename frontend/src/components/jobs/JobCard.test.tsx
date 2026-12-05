import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { Job } from "../../api/types";
import { MeContext } from "../../auth/context";
import { JobCard } from "./JobCard";

const job: Job = {
  id: "j1",
  topic: "Why the Moon drifts",
  format: "short",
  status: "awaiting_approval",
  stage: "done",
  progress: 100,
  created_by: "u",
  pinned: { llm: { provider: "gemini", model: "gemini-3.5-flash", voice: null } },
  script: { title: "Moon drift", description: "", tags: [], scenes: [] },
  resume_at: null,
  waiting_api: null,
  error: null,
  youtube_id: "abc123",
  counts: {},
  drive_url: null,
  created_at: "2026-12-03T10:00:00Z",
  updated_at: "2026-12-03T10:00:00Z",
};
const me = (permissions: string[]) => ({ id: "u", email: "u@x", role: "user", permissions, all_permissions: [] });

describe("<JobCard>", () => {
  it("shows status, pinned model, YouTube link and permitted actions", async () => {
    const onAction = vi.fn();
    render(
      <MeContext.Provider value={me(["video.approve"])}>
        <JobCard job={job} onAction={onAction} />
      </MeContext.Provider>,
    );
    expect(screen.getByText("Moon drift")).toBeInTheDocument();
    expect(screen.getByText("Awaiting approval")).toBeInTheDocument();
    expect(screen.getByText(/gemini-3.5-flash/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "YouTube" })).toHaveAttribute("href", "https://youtu.be/abc123");
    await userEvent.click(screen.getByRole("button", { name: "Approve" }));
    expect(onAction).toHaveBeenCalledWith("j1", "approve");
  });
  it("asks before rejecting and only acts on confirm", async () => {
    const onAction = vi.fn();
    const confirm = vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
    render(
      <MeContext.Provider value={me(["video.approve"])}>
        <JobCard job={job} onAction={onAction} />
      </MeContext.Provider>,
    );
    await userEvent.click(screen.getByRole("button", { name: "Reject" }));
    expect(onAction).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Reject" }));
    expect(onAction).toHaveBeenCalledWith("j1", "reject");
    confirm.mockRestore();
  });
  it("hides actions without permission and shows quota waits", () => {
    render(
      <MeContext.Provider value={me([])}>
        <JobCard
          job={{ ...job, status: "waiting_quota", waiting_api: "gemini:gemini-3.8-flash-tts", resume_at: "2099-01-01T00:00:00Z" }}
          onAction={() => {}}
        />
      </MeContext.Provider>,
    );
    expect(screen.queryByRole("button", { name: /Approve|Reject|Retry|Upload|Render/ })).toBeNull();
    expect(screen.getByText(/gemini:gemini-3.8-flash-tts/)).toBeInTheDocument();
  });
  it("offers a preview only once a video exists", async () => {
    const onOpen = vi.fn();
    const { rerender } = render(
      <MeContext.Provider value={me([])}>
        <JobCard job={job} onAction={() => {}} onOpen={onOpen} />
      </MeContext.Provider>,
    );
    await userEvent.click(screen.getByRole("button", { name: "Preview" }));
    expect(onOpen).toHaveBeenCalledWith("j1");
    rerender(
      <MeContext.Provider value={me([])}>
        <JobCard job={{ ...job, status: "scripted" }} onAction={() => {}} onOpen={onOpen} />
      </MeContext.Provider>,
    );
    expect(screen.queryByRole("button", { name: "Preview" })).toBeNull();
  });
  it("shows the 7 steps and expands to a detail table", async () => {
    const scenes = Array.from({ length: 4 }, () => ({ narration: "x", search_query: "y" }));
    render(
      <MeContext.Provider value={me([])}>
        <JobCard
          job={{
            ...job,
            status: "running",
            stage: "footage",
            counts: { voice: 4, footage: 2 },
            script: { title: "Moon drift", description: "", tags: [], scenes },
          }}
          onAction={() => {}}
        />
      </MeContext.Provider>,
    );
    const steps = screen.getByRole("list", { name: "Pipeline steps" });
    expect(steps.querySelectorAll("li")).toHaveLength(7);
    expect(screen.getByText("Step 3 of 7 · Pictures")).toBeInTheDocument();
    expect(screen.queryByRole("table")).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: /Show steps/ }));
    const table = screen.getByRole("table");
    expect(table).toHaveTextContent("Pictures");
    expect(table).toHaveTextContent("2/4 scenes");
    expect(table).toHaveTextContent("Running");
    await userEvent.click(screen.getByRole("button", { name: /Hide steps/ }));
    expect(screen.queryByRole("table")).toBeNull();
  });
});
