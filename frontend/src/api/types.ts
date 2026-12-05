import type { components } from "./schema";

type S = components["schemas"];
export type Me = S["Me"];
export type Job = S["JobOut"];
export type Topic = S["TopicOut"];
export type AppUser = S["UserOut"];
export type Health = S["Health"];
export type Quotas = S["Quotas"];
export type UserCreate = S["UserCreate"];
export type UserPatch = S["UserPatch"];
export type SettingsPatch = S["SettingsPatch"];
export type ScriptRequest = S["ScriptRequest"];

export interface Scene {
  narration: string;
  search_query: string;
  on_screen_text?: string;
}
export interface Script {
  title: string;
  description: string;
  tags: string[];
  hook?: string;
  scenes: Scene[];
}
