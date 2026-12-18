import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { EmptyState } from "@/components/empty-state";
import { PlanPreview } from "@/components/plan-preview";
import { StatusBadge } from "@/components/status-badge";
import { ThemeProvider } from "@/components/theme-provider";
import { ThemeToggle } from "@/components/theme-toggle";
import { humanStatus, statusTone } from "@/lib/format";
import type { PlanStage } from "@/lib/types";

describe("StatusBadge", () => {
  it("shows lifecycle state in words, not only colour", () => {
    render(<StatusBadge status="PLANNED" />);
    expect(screen.getByText("Plan ready")).toBeInTheDocument();
  });

  it("marks failure as danger tone", () => {
    const { container } = render(<StatusBadge status="FAILED" />);
    expect(container.querySelector("[data-tone='danger']")).not.toBeNull();
  });
});

describe("status helpers", () => {
  it("maps statuses consistently", () => {
    expect(humanStatus("CANCELLED")).toBe("Cancelled");
    expect(statusTone("SUCCEEDED")).toBe("success");
    expect(statusTone("unavailable")).toBe("danger");
    expect(statusTone("unknown-value")).toBe("neutral");
  });
});

describe("PlanPreview", () => {
  it("labels planned stages honestly", () => {
    const stages: PlanStage[] = [
      { stage: "validate_inputs", label: "Validate inputs", phase: "02", status: "planned", available: true },
      { stage: "ingest", label: "Ingest", phase: "03", status: "planned", available: false },
    ];
    render(<PlanPreview stages={stages} />);
    expect(screen.getByText("Validate inputs")).toBeInTheDocument();
    expect(screen.getByText(/available now/)).toBeInTheDocument();
    expect(screen.getByText(/Phase 03 · planned/)).toBeInTheDocument();
  });

  it("shows an empty message without a plan", () => {
    render(<PlanPreview stages={[]} />);
    expect(screen.getByText(/No plan yet/)).toBeInTheDocument();
  });
});

describe("EmptyState", () => {
  it("renders a title and description", () => {
    render(<EmptyState title="Nothing here" description="This is honest." />);
    expect(screen.getByRole("heading", { name: "Nothing here" })).toBeInTheDocument();
    expect(screen.getByText("This is honest.")).toBeInTheDocument();
  });
});

describe("ThemeToggle", () => {
  it("switches the theme and persists it", () => {
    render(
      <ThemeProvider>
        <ThemeToggle />
      </ThemeProvider>,
    );
    const button = screen.getByRole("button", { name: /switch to dark theme/i });
    fireEvent.click(button);
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
    expect(window.localStorage.getItem("dynamism.theme")).toBe("dark");
    expect(screen.getByRole("button", { name: /switch to light theme/i })).toBeInTheDocument();
  });
});
