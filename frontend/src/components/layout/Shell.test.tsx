import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import { MeContext } from "../../auth/context";
import { Shell } from "./Shell";

const user = { id: "u", email: "u@x", role: "user", permissions: ["topics.view"], all_permissions: [] };

describe("<Shell>", () => {
  it("shows only the pages the user may open", () => {
    render(
      <MeContext.Provider value={user}>
        <MemoryRouter>
          <Shell onSignOut={() => {}}>page</Shell>
        </MemoryRouter>
      </MeContext.Provider>,
    );
    const labels = screen.getAllByRole("link").map((a) => a.textContent);
    expect(labels).toContain("Topics");
    expect(labels).not.toContain("Users");
    expect(labels).not.toContain("Settings");
    expect(screen.getByText("u@x")).toBeInTheDocument();
  });
});
