import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const { apiMock } = vi.hoisted(() => ({
  apiMock: {
    getReview: vi.fn(),
    editReview: vi.fn(),
    approveReview: vi.fn(),
    rejectReview: vi.fn(),
    addReviewComment: vi.fn(),
    resolveReviewComment: vi.fn(),
    regenerateReview: vi.fn(),
    revalidateReview: vi.fn(),
    compareVersions: vi.fn(),
    listExports: vi.fn(),
    createExport: vi.fn(),
    downloadExportFile: vi.fn(),
    reviewQueue: vi.fn(),
    reviewActivity: vi.fn(),
    listProjects: vi.fn(),
  },
}));

vi.mock("@/lib/api", () => ({
  API_BASE: "/api/v1",
  ApiError: class ApiError extends Error {
    code = "ERROR";
  },
  api: apiMock,
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
}));

import { ToastProvider } from "@/components/toast";
import { ReviewQueue } from "@/components/review/review-queue";
import { ReviewWorkspace } from "@/components/review/review-workspace";
import { reviewStatusLabel } from "@/lib/review-types";

function makeWorkspace(overrides: Record<string, unknown> = {}) {
  const base = {
    version: {
      id: "ver-2",
      version_id: "ver-2",
      version_number: 2,
      status: "AWAITING_HUMAN_REVIEW",
      raw_status: "AWAITING_HUMAN_REVIEW",
      deliverable_record_id: "rec-1",
      deliverable_id: "executive_summary",
      title: "Executive summary",
      project_id: "proj-1",
      task_id: "task-1",
      content: {
        title: "Executive summary",
        subtitle: "Quarterly review",
        sections: [{ id: "s1", title: "Findings", blocks: [{ type: "paragraph", text: "Revenue grew twelve percent." }] }],
      },
      metadata: {},
      citations: [],
      gaps: [],
      sha256: "abcdef0123456789",
      content_hash: "abcdef0123456789",
      created_by: "local",
      created_at: "2026-01-01T00:00:00Z",
      parent_version_id: "ver-1",
      change_summary: "Manual edit",
      is_latest: true,
      is_approved_for_this_hash: false,
    },
    deliverable: { id: "rec-1", title: "Executive summary", deliverable_type: "executive_summary", status: "GENERATED", project_id: "proj-1", task_id: "task-1" },
    project: { id: "proj-1", name: "Q1 Review" },
    task: { id: "task-1", title: "Quarterly transformation", status: "COMPLETED" },
    transformation: null,
    output: null,
    artifacts: [
      {
        id: "art-1",
        artifact_id: "art-1",
        project_id: "proj-1",
        task_id: "task-1",
        transformation_id: "tr-1",
        output_id: "out-1",
        deliverable_id: "executive_summary",
        deliverable_version: "1.0",
        format: "pdf",
        filename: "executive_summary.pdf",
        mime_type: "application/pdf",
        content_sha256: "abc",
        size_bytes: 1024,
        renderer_id: "pdf",
        renderer_version: "1",
        template_id: "default",
        version: 1,
        content_version_id: "ver-2",
        status: "RENDERED",
        is_mock: false,
        security_status: "PASS",
        security: { outcome: "PASS", release_blocked: false, blocking_reasons: [] },
        validation: { valid: true },
        created_at: "2026-01-01T00:00:00Z",
      },
    ],
    versions: [
      {
        id: "ver-2",
        version_id: "ver-2",
        version_number: 2,
        status: "AWAITING_HUMAN_REVIEW",
        raw_status: "AWAITING_HUMAN_REVIEW",
        created_by: "local",
        created_at: "2026-01-01T00:00:00Z",
        parent_version_id: "ver-1",
        superseded_by: null,
        change_summary: "Manual edit",
        content_hash: "abcdef0123456789",
        sha256: "abcdef0123456789",
        is_latest: true,
        approval_id: null,
        approved: false,
      },
    ],
    evidence: { cited_evidence_ids: [], items: [], claims: [], contradictions: [] },
    verification: { status: "complete" },
    security: {
      classification: "INTERNAL",
      audience: "INTERNAL",
      gate_outcome: "NEEDS_REVIEW",
      release_blocked: false,
      blocking_reasons: [],
      review_reasons: [],
      disclosure_action: "ALLOW_WITH_DISCLOSURE",
      policy_version: "1",
      gate_ids: ["gate-1"],
      checks: [],
      artifacts: [],
      findings: [],
      verification: {},
      finding_ids: [],
    },
    comments: [],
    approvals: [],
    current_approval: null,
    eligibility: { can_approve: true, blocking_reasons: [], review_reasons: [], classification: "INTERNAL", is_latest: true },
    export_eligibility: { can_export: false, blocking_reasons: ["No valid approval matches this version's content hash."] },
    permissions: { approve: true, reject: true, edit: true, comment: true, regenerate: true, revalidate: true, export: true },
    lifecycle: [],
  };
  return { ...base, ...overrides } as any;
}

describe("review status labels", () => {
  it("uses readable lifecycle labels", () => {
    expect(reviewStatusLabel("AWAITING_HUMAN_REVIEW")).toBe("Awaiting human review");
    expect(reviewStatusLabel("APPROVAL_REVOKED")).toBe("Approval revoked");
  });
});

describe("ReviewWorkspace", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    apiMock.listExports.mockResolvedValue({ items: [], count: 0 });
  });

  it("renders content preview, blocks export before approval, and approves the version", async () => {
    const pending = makeWorkspace();
    const approved = makeWorkspace({
      version: { ...(pending as { version: Record<string, unknown> }).version, status: "APPROVED" },
      current_approval: { id: "apr-1", actor: "local", approver_role: "REVIEWER", approver_clearance: "RESTRICTED", content_hash_at_approval: "abcdef", created_at: "2026-01-02T00:00:00Z", reason: "checked" },
      export_eligibility: { can_export: true, blocking_reasons: [] },
    });
    apiMock.getReview.mockResolvedValue(pending);
    apiMock.approveReview.mockResolvedValue(approved);

    render(
      <ToastProvider>
        <ReviewWorkspace versionId="ver-2" />
      </ToastProvider>,
    );

    expect(await screen.findByText("Revenue grew twelve percent.")).toBeInTheDocument();
    const approveButton = screen.getByRole("button", { name: /Approve version 2/i });
    expect(approveButton).toBeEnabled();

    fireEvent.click(screen.getByRole("tab", { name: /Export/i }));
    expect(screen.getByText(/Export is not available for this version/i)).toBeInTheDocument();

    fireEvent.click(approveButton);
    await waitFor(() => expect(apiMock.approveReview).toHaveBeenCalledWith("ver-2", ""));
    fireEvent.click(screen.getByRole("tab", { name: /Export/i }));
    expect(screen.getByRole("button", { name: /Create export package/i })).toBeInTheDocument();
  });

  it("disables approval when security blocks release and hides edit for read-only roles", async () => {
    apiMock.getReview.mockResolvedValue(
      makeWorkspace({
        eligibility: { can_approve: false, blocking_reasons: ["Mandatory security check failed."], review_reasons: [], classification: "INTERNAL", is_latest: true },
        permissions: { approve: false, reject: false, edit: false, comment: false, regenerate: false, revalidate: false, export: false },
      }),
    );

    render(
      <ToastProvider>
        <ReviewWorkspace versionId="ver-2" />
      </ToastProvider>,
    );

    expect(await screen.findByText("Revenue grew twelve percent.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Approve version 2/i })).toBeDisabled();
    expect(screen.getByText(/Your role cannot edit content/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Edit content/i })).toBeNull();
  });

  it("requires a rejection reason before calling the backend", async () => {
    const pending = makeWorkspace();
    apiMock.getReview.mockResolvedValue(pending);
    render(
      <ToastProvider>
        <ReviewWorkspace versionId="ver-2" />
      </ToastProvider>,
    );
    expect(await screen.findByText("Revenue grew twelve percent.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Reject version 2/i })).toBeDisabled();
    fireEvent.change(screen.getByLabelText(/Rejection reason/i), { target: { value: "Missing source for the key figure." } });
    expect(screen.getByRole("button", { name: /Reject version 2/i })).toBeEnabled();
  });

  it("revalidates the security gate through the backend and shows the refreshed result", async () => {
    const stale = makeWorkspace({
      permissions: { approve: false, reject: false, edit: false, comment: false, regenerate: false, revalidate: true, export: false },
      export_eligibility: { can_export: false, blocking_reasons: ["pdf: the security decision is stale; revalidate before export."] },
      security: {
        classification: "INTERNAL",
        audience: "INTERNAL",
        gate_outcome: "STALE",
        release_blocked: false,
        blocking_reasons: [],
        review_reasons: [],
        disclosure_action: "ALLOW",
        policy_version: "1",
        gate_ids: [],
        checks: [],
        artifacts: [],
        findings: [],
        verification: {},
        finding_ids: [],
      },
    });
    const revalidated = makeWorkspace({
      security: {
        classification: "INTERNAL",
        audience: "INTERNAL",
        gate_outcome: "PASS",
        release_blocked: false,
        blocking_reasons: [],
        review_reasons: [],
        disclosure_action: "ALLOW",
        policy_version: "2",
        gate_ids: ["gate-2"],
        checks: [],
        artifacts: [],
        findings: [],
        verification: {},
        finding_ids: [],
      },
    });
    apiMock.getReview.mockResolvedValue(stale);
    apiMock.revalidateReview.mockResolvedValue({ ...revalidated, revalidated: ["pdf"], revalidated_note: "Re-checked with current policy." });
    render(
      <ToastProvider>
        <ReviewWorkspace versionId="ver-2" />
      </ToastProvider>,
    );
    expect(await screen.findByText("Revenue grew twelve percent.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: /Security/i }));
    fireEvent.click(screen.getByRole("button", { name: /Revalidate security/i }));
    await waitFor(() => expect(apiMock.revalidateReview).toHaveBeenCalledWith("ver-2"));
    expect(await screen.findByText("Re-checked with current policy.")).toBeInTheDocument();
  });

  it("disables blocked formats and downloads export files through the API helper", async () => {
    const baseArtifact = (makeWorkspace() as unknown as { artifacts: Record<string, unknown>[] }).artifacts[0];
    const approved = makeWorkspace({
      current_approval: { id: "apr-1", actor: "local", approver_role: "REVIEWER", approver_clearance: "RESTRICTED", content_hash_at_approval: "abcdef", created_at: "2026-01-02T00:00:00Z", reason: "checked" },
      export_eligibility: { can_export: true, blocking_reasons: [] },
      artifacts: [
        {
          ...baseArtifact,
          id: "art-1",
          artifact_id: "art-1",
          format: "pdf",
          filename: "executive_summary.pdf",
          security_status: "PASS",
        },
        {
          ...baseArtifact,
          id: "art-2",
          artifact_id: "art-2",
          format: "md",
          filename: "executive_summary.md",
          security_status: "PASS",
        },
      ],
      security: {
        classification: "INTERNAL",
        audience: "INTERNAL",
        gate_outcome: "PASS",
        release_blocked: false,
        blocking_reasons: [],
        review_reasons: [],
        disclosure_action: "ALLOW",
        policy_version: "1",
        gate_ids: [],
        checks: [],
        artifacts: [
          { artifact_id: "art-1", format: "pdf", filename: "executive_summary.pdf", security_status: "PASS", outcome: "PASS", release_blocked: true, release_reason: "blocked", classification: "INTERNAL", audience: "INTERNAL", inspection_status: "COMPLETE", verification_status: "PASS", disclosure_action: "ALLOW", blocking_reasons: [], review_reasons: [], checks: [], gate_id: "g1", policy_version: "1", content_sha256: "abc" },
          { artifact_id: "art-2", format: "md", filename: "executive_summary.md", security_status: "PASS", outcome: "PASS", release_blocked: false, release_reason: null, classification: "INTERNAL", audience: "INTERNAL", inspection_status: "COMPLETE", verification_status: "PASS", disclosure_action: "ALLOW", blocking_reasons: [], review_reasons: [], checks: [], gate_id: "g1", policy_version: "1", content_sha256: "abc" },
        ],
        findings: [],
        verification: {},
        finding_ids: [],
      },
    });
    apiMock.getReview.mockResolvedValue(approved);
    apiMock.createExport.mockResolvedValue({
      id: "exp-1",
      export_id: "exp-1",
      project_id: "proj-1",
      requested_by: "local",
      status: "READY",
      formats: ["md"],
      version_ids: ["ver-2"],
      artifact_ids: ["art-2"],
      entries: [
        { artifact_id: "art-2", filename: "executive_summary.md", format: "md", mime_type: "text/markdown", bytes: 10, sha256: "abc", deliverable_id: "executive_summary", deliverable_title: "Executive summary", version_id: "ver-2", version_number: 2, content_hash: "abcdef", approval_id: "apr-1", approval_actor: "local", approval_role: "REVIEWER", approved_at: "2026-01-02T00:00:00Z", gate_outcome: "PASS", classification: "INTERNAL", audience: "INTERNAL", folder: "outputs", project_id: "proj-1", download_url: "/api/v1/exports/exp-1/files/art-2" },
      ],
      zip_url: "/api/v1/exports/exp-1/download",
      created_at: "2026-01-02T00:00:00Z",
      finished_at: "2026-01-02T00:00:00Z",
      error_code: null,
      error_detail: null,
      downloads: [],
    });
    apiMock.downloadExportFile.mockResolvedValue("executive_summary.md");
    render(
      <ToastProvider>
        <ReviewWorkspace versionId="ver-2" />
      </ToastProvider>,
    );
    expect(await screen.findByText("Revenue grew twelve percent.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: /Export/i }));
    const checkboxes = screen.getAllByRole("checkbox") as HTMLInputElement[];
    expect(checkboxes[0]).toBeDisabled();
    expect(checkboxes[1]).toBeEnabled();
    fireEvent.click(screen.getByRole("button", { name: /Create export package/i }));
    await waitFor(() => expect(apiMock.createExport).toHaveBeenCalledWith(["ver-2"], ["md"]));
    fireEvent.click(await screen.findByRole("button", { name: /^Download$/ }));
    await waitFor(() => expect(apiMock.downloadExportFile).toHaveBeenCalledWith("/api/v1/exports/exp-1/files/art-2"));
  });
});

describe("ReviewQueue", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    apiMock.listProjects.mockResolvedValue({ items: [], count: 0 });
    apiMock.reviewActivity.mockResolvedValue({ items: [], count: 0 });
  });

  it("shows empty state and real activity list", async () => {
    apiMock.reviewQueue.mockResolvedValue({ items: [], count: 0 });
    apiMock.reviewActivity.mockResolvedValue({
      items: [{ event_id: "ev-1", type: "REVIEW_APPROVED", task_id: "t1", payload: {}, created_at: "2026-01-01T00:00:00Z" }],
      count: 1,
    });
    render(<ReviewQueue />);
    expect(await screen.findByText(/No versions to review/i)).toBeInTheDocument();
    expect(await screen.findByText("REVIEW_APPROVED")).toBeInTheDocument();
  });
});
