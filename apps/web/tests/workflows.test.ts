import { describe, expect, it } from "vitest";

import { humanStatus, statusTone } from "@/lib/format";
import { WORKFLOW_TERMINAL } from "@/lib/workflow-types";

describe("workflow status presentation", () => {
  it("gives every workflow lifecycle state a readable label", () => {
    expect(humanStatus("AWAITING_APPROVAL")).toBe("Awaiting approval");
    expect(humanStatus("READY")).toBe("Ready");
    expect(humanStatus("RUNNING")).toBe("Running");
    expect(humanStatus("PAUSED")).toBe("Paused");
    expect(humanStatus("PARTIALLY_SUCCEEDED")).toBe("Partially succeeded");
    expect(humanStatus("BLOCKED")).toBe("Blocked");
    expect(humanStatus("CANCELLED")).toBe("Cancelled");
  });

  it("maps workflow tones honestly", () => {
    expect(statusTone("SUCCEEDED")).toBe("success");
    expect(statusTone("PARTIALLY_SUCCEEDED")).toBe("warning");
    expect(statusTone("AWAITING_APPROVAL")).toBe("warning");
    expect(statusTone("FAILED")).toBe("danger");
    expect(statusTone("BLOCKED")).toBe("danger");
    expect(statusTone("RUNNING")).toBe("info");
  });

  it("treats only final states as terminal", () => {
    expect(WORKFLOW_TERMINAL).toEqual([
      "SUCCEEDED",
      "PARTIALLY_SUCCEEDED",
      "FAILED",
      "BLOCKED",
      "CANCELLED",
    ]);
    for (const state of ["CREATED", "PLANNING", "VALIDATING", "AWAITING_APPROVAL", "READY", "RUNNING", "PAUSED", "CANCELLING"]) {
      expect(WORKFLOW_TERMINAL).not.toContain(state);
    }
  });
});
