import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AppProvider } from "../context/AppContext";
import { TEAM_STORAGE_KEY } from "../lib/teams";
import { HomePage } from "./HomePage";

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe("saved teams page", () => {
  it("adds, persists, and removes a team", async () => {
    render(
      <AppProvider>
        <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <HomePage />
        </MemoryRouter>
      </AppProvider>
    );

    fireEvent.click(screen.getByRole("button", { name: "Add team" }));
    fireEvent.change(screen.getByLabelText("Team name"), { target: { value: "  Ajax  " } });
    fireEvent.click(screen.getByRole("button", { name: "Add to my teams" }));

    expect(screen.getByRole("button", { name: "Open Ajax" })).toBeInTheDocument();
    await waitFor(() => {
      expect(JSON.parse(localStorage.getItem(TEAM_STORAGE_KEY) || "[]")).toContain("Ajax");
    });

    fireEvent.click(screen.getByRole("button", { name: "Remove Ajax" }));
    expect(screen.queryByRole("button", { name: "Open Ajax" })).not.toBeInTheDocument();
    await waitFor(() => {
      expect(JSON.parse(localStorage.getItem(TEAM_STORAGE_KEY) || "[]")).not.toContain("Ajax");
    });
  });
});
