import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { JobAction } from "../lib/status";
import { api } from ".";
import type { AppUser, Health, Job, Quotas, Script, ScriptRequest, SettingsPatch, Topic, UserCreate, UserPatch } from "./types";

export const keys = {
  me: ["me"] as const,
  jobs: ["jobs"] as const,
  topics: (status: string) => ["topics", status] as const,
  users: ["users"] as const,
  settings: ["settings"] as const,
  status: ["status"] as const,
  quotas: ["quotas"] as const,
};

export function useJobs(live: boolean) {
  return useQuery({
    queryKey: keys.jobs,
    queryFn: () => api.get<Job[]>("/api/jobs"),
    refetchInterval: live ? 60_000 : 10_000,
  });
}

export function useStatus() {
  return useQuery({ queryKey: keys.status, queryFn: () => api.get<Health>("/api/status") });
}

export function useQuotas() {
  return useQuery({
    queryKey: keys.quotas,
    queryFn: () => api.get<Quotas>("/api/quotas"),
    refetchInterval: 5 * 60_000, // storage size lists the bucket: keep it infrequent
  });
}

export function useTopics(status: string) {
  const q = status ? `?status_filter=${encodeURIComponent(status)}` : "";
  return useQuery({ queryKey: keys.topics(status), queryFn: () => api.get<Topic[]>(`/api/topics${q}`) });
}

export function useUsers() {
  return useQuery({ queryKey: keys.users, queryFn: () => api.get<AppUser[]>("/api/users") });
}

export function useSettings() {
  return useQuery({ queryKey: keys.settings, queryFn: () => api.get<Record<string, unknown>>("/api/settings") });
}

function useInvalidate(...prefixes: string[]) {
  const qc = useQueryClient();
  return () => Promise.all(prefixes.map((p) => qc.invalidateQueries({ queryKey: [p] })));
}

export function useJobAction() {
  const done = useInvalidate("jobs");
  return useMutation({
    mutationFn: ({ id, action }: { id: string; action: JobAction }) => api.post<Job>(`/api/jobs/${id}/${action}`),
    onSuccess: done,
  });
}

export function useGenerateScript() {
  const done = useInvalidate("jobs", "topics");
  return useMutation({ mutationFn: (body: ScriptRequest) => api.post<Job>("/api/scripts", body), onSuccess: done });
}

export function useSaveScript() {
  const done = useInvalidate("jobs");
  return useMutation({
    mutationFn: ({ id, script }: { id: string; script: Script }) => api.put<Job>(`/api/jobs/${id}/script`, script),
    onSuccess: done,
  });
}

export function useAddTopic() {
  const done = useInvalidate("topics");
  return useMutation({
    mutationFn: (body: { title: string; angle: string; formats: string[] }) => api.post<Topic>("/api/topics", body),
    onSuccess: done,
  });
}

export function useSuggestTopics() {
  const done = useInvalidate("topics");
  return useMutation({
    mutationFn: (body: { niche: string; count: number }) => api.post<Topic[]>("/api/topics/suggest", body),
    onSuccess: done,
  });
}

export function useTopicDecision() {
  const done = useInvalidate("topics");
  return useMutation({
    mutationFn: ({ id, decision }: { id: string; decision: "accept" | "reject" }) =>
      api.post<Topic>(`/api/topics/${id}/${decision}`),
    onSuccess: done,
  });
}

export function useCreateUser() {
  const done = useInvalidate("users");
  return useMutation({ mutationFn: (body: UserCreate) => api.post<AppUser>("/api/users", body), onSuccess: done });
}

export function usePatchUser() {
  const done = useInvalidate("users");
  return useMutation({
    mutationFn: ({ id, patch }: { id: string; patch: UserPatch }) => api.patch<AppUser>(`/api/users/${id}`, patch),
    onSuccess: done,
  });
}

export function useSaveSettings() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (patch: SettingsPatch) => api.put<Record<string, unknown>>("/api/settings", patch),
    onSuccess: (data) => qc.setQueryData(keys.settings, data),
  });
}

export function useRunNow() {
  return useMutation({ mutationFn: () => api.post<{ dispatched: boolean }>("/api/run") });
}

export async function openVideo(id: string): Promise<void> {
  const { url } = await api.get<{ url: string }>(`/api/jobs/${id}/video-url`);
  window.open(url, "_blank", "noopener");
}
