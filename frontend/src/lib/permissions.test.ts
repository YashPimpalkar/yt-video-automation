import { describe, expect, it } from "vitest";
import { can, navFor } from "./permissions";

const admin = { role: "admin", permissions: [] };
const user = { role: "user", permissions: ["topics.view", "script.generate"] };

describe("can", () => {
  it("gives admin every permission", () => {
    expect(can(admin, "users.manage")).toBe(true);
    expect(can(admin, "settings.manage")).toBe(true);
  });
  it("gives a user only what was granted", () => {
    expect(can(user, "topics.view")).toBe(true);
    expect(can(user, "users.manage")).toBe(false);
  });
  it("denies when signed out", () => {
    expect(can(null, "topics.view")).toBe(false);
  });
});

describe("navFor", () => {
  it("shows admin every page", () => {
    expect(navFor(admin).map((n) => n.to)).toEqual(["/", "/topics", "/scripts", "/videos", "/users", "/settings"]);
  });
  it("hides pages the user has no permission for", () => {
    expect(navFor(user).map((n) => n.to)).toEqual(["/", "/topics", "/scripts", "/videos"]);
  });
});
