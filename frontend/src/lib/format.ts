const UNITS: [number, string][] = [
  [86_400, "d"],
  [3_600, "h"],
  [60, "min"],
];

export function relativeTime(value: string | Date | null | undefined, now: Date = new Date()): string {
  if (!value) return "—";
  const seconds = Math.round((new Date(value).getTime() - now.getTime()) / 1000);
  const abs = Math.abs(seconds);
  const unit = UNITS.find(([size]) => abs >= size);
  if (!unit) return "just now";
  const text = `${Math.floor(abs / unit[0])} ${unit[1]}`;
  return seconds > 0 ? `in ${text}` : `${text} ago`;
}

interface PinLike {
  provider: string;
  model?: string | null;
  voice?: string | null;
}

export function pinnedLabel(pinned: Record<string, unknown> | null | undefined): string {
  const parts = Object.entries(pinned ?? {}).map(([role, raw]) => {
    const p = raw as PinLike;
    const model = p.model ? `${p.provider}/${p.model}` : p.provider;
    return `${role} ${model}${p.voice ? ` (${p.voice})` : ""}`;
  });
  return parts.length ? parts.join(" · ") : "not started";
}
