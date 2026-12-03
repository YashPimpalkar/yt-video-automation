import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Can } from "./Can";
import { MeContext } from "./context";

const me = { id: "u", email: "u@x", role: "user", permissions: ["topics.view"], all_permissions: [] };

describe("<Can>", () => {
  it("renders children when allowed", () => {
    render(
      <MeContext.Provider value={me}>
        <Can perm="topics.view">visible</Can>
      </MeContext.Provider>,
    );
    expect(screen.getByText("visible")).toBeInTheDocument();
  });
  it("renders the fallback when not allowed", () => {
    render(
      <MeContext.Provider value={me}>
        <Can perm="users.manage" fallback={<span>nope</span>}>
          secret
        </Can>
      </MeContext.Provider>,
    );
    expect(screen.queryByText("secret")).toBeNull();
    expect(screen.getByText("nope")).toBeInTheDocument();
  });
});
