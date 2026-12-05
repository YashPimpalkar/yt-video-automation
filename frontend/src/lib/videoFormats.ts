export const VIDEO_FORMATS = ["short", "long", "story"] as const;
export type VideoFormat = (typeof VIDEO_FORMATS)[number];

const HINTS: Record<VideoFormat, string> = {
  short: "Vertical Short, about 45 s, stock footage.",
  long: "Landscape video, about 7 min, stock footage.",
  story: "Narrated story, 5–10 min, landscape, AI pictures of the same characters in every scene.",
};

export function formatHint(format: VideoFormat): string {
  return HINTS[format];
}
