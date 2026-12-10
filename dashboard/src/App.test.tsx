import { fireEvent, render, screen } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";

// The committed export (tad export), so the dashboard is tested against the real data shape.
const results = JSON.parse(readFileSync("public/data/results.json", "utf8"));

function serve(body: unknown, status = 200) {
  vi.stubGlobal("fetch", vi.fn(async (url: string) =>
    url.endsWith("results.json") && body !== null ? new Response(JSON.stringify(body), { status }) : new Response("", { status: 404 })));
}

afterEach(() => vi.unstubAllGlobals());

describe("dashboard", () => {
  it("opens on one question with three lanes and switches questions", async () => {
    serve(results);
    render(<App />);
    expect(await screen.findByText("One questionnaire cell, three answers")).toBeTruthy();
    expect(screen.getByRole("region", { name: "What shipped" })).toBeTruthy();
    expect(screen.getAllByText(results.examples[0].question).length).toBeGreaterThan(0);
    const picks = screen.getAllByRole("button", { pressed: false }).filter((b) => b.className === "pick");
    fireEvent.click(picks[picks.length - 1]!);
    expect((await screen.findAllByText(results.examples[results.examples.length - 1].question)).length).toBeGreaterThan(0);
  });

  it("shows designs, evals, turnaround and claims", async () => {
    serve(results);
    render(<App />);
    await screen.findByText("One questionnaire cell, three answers");
    fireEvent.click(screen.getByRole("button", { name: "Designs compared" }));
    expect(await screen.findByRole("table", { name: "Designs compared" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Evals" }));
    expect(await screen.findByRole("table", { name: "Eval categories" })).toBeTruthy();
    expect(screen.getByText(/release gate passes/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Turnaround" }));
    expect(await screen.findByRole("table", { name: "Quarters" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Claims" }));
    expect(await screen.findByRole("list", { name: "Pre-registered claims" })).toBeTruthy();
  });

  it("has empty and error states with retry", async () => {
    serve(null);
    const { unmount } = render(<App />);
    expect(await screen.findByText("No results yet")).toBeTruthy();
    unmount();
    serve(results, 500);
    render(<App />);
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
  });
});
