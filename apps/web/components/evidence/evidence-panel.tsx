"use client";

import { useCallback, useEffect, useState } from "react";

import { ApiError, api } from "@/lib/api";
import type {
  CesClaim,
  CesClaimDetail,
  CesClaimStatus,
  CesContradiction,
  CesEvidenceLocation,
  CesSummary,
} from "@/lib/ces-types";

import { EmptyState } from "../empty-state";
import { useToast } from "../toast";

const STATUS_STYLE: Record<CesClaimStatus, string> = {
  supported: "border-[color-mix(in_srgb,var(--success)_40%,transparent)] text-[var(--success)]",
  partially_supported: "border-[color-mix(in_srgb,var(--warning)_40%,transparent)] text-[var(--warning)]",
  awaiting_review: "border-subtle text-secondary",
  unverified: "border-subtle text-tertiary",
  contradicted: "border-[color-mix(in_srgb,var(--danger)_40%,transparent)] text-[var(--danger)]",
  insufficient_evidence: "border-[color-mix(in_srgb,var(--warning)_35%,transparent)] text-[var(--warning)]",
  rejected: "border-[color-mix(in_srgb,var(--danger)_30%,transparent)] text-[var(--danger)]",
  superseded: "border-subtle text-tertiary line-through",
  withdrawn: "border-subtle text-tertiary line-through",
};

const ORIGIN_LABEL: Record<string, string> = {
  source_derived: "from source",
  user_provided: "user stated",
  ai_extracted: "AI extracted",
  ai_inferred: "AI inferred",
};

function locationText(location: CesEvidenceLocation): string {
  const parts: string[] = [];
  if (location.section_path) parts.push(location.section_path);
  if (location.page_number) parts.push(`p. ${location.page_number}`);
  if (location.slide_number) parts.push(`slide ${location.slide_number}`);
  if (location.sheet_name) parts.push(`sheet ${location.sheet_name}`);
  if (location.cell_reference) parts.push(location.cell_reference);
  if (location.timestamp_start_ms !== null) parts.push(`${(location.timestamp_start_ms / 1000).toFixed(1)}s`);
  if (location.bbox.length === 4) parts.push(`box ${location.bbox.join(", ")}`);
  return parts.join(" · ") || location.location_type;
}

export function EvidencePanel({ taskId }: { taskId: string }) {
  const { notify } = useToast();
  const [summary, setSummary] = useState<CesSummary | null>(null);
  const [claims, setClaims] = useState<CesClaim[]>([]);
  const [contradictions, setContradictions] = useState<CesContradiction[]>([]);
  const [detail, setDetail] = useState<CesClaimDetail | null>(null);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    try {
      const [summaryResult, claimsResult, contradictionResult] = await Promise.all([
        api.getCesSummary(taskId),
        api.listClaims(taskId, { limit: 100 }),
        api.listContradictions(taskId),
      ]);
      setSummary(summaryResult);
      setClaims(claimsResult.items);
      setContradictions(contradictionResult.items);
      setError(null);
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Could not load the evidence state.");
    } finally {
      setLoading(false);
    }
  }, [taskId]);

  useEffect(() => {
    void load();
  }, [load]);

  const open = async (claimId: string) => {
    try {
      setDetail(await api.getClaim(claimId));
    } catch (cause) {
      notify(cause instanceof ApiError ? cause.message : "Could not load this claim.", "danger");
    }
  };

  const build = async () => {
    setBusy(true);
    try {
      const result = await api.buildCes(taskId);
      notify(
        `${result.evidence_created} evidence record(s) and ${result.claims_created} claim(s) added.`,
        "info",
      );
      await load();
    } catch (cause) {
      notify(cause instanceof ApiError ? cause.message : "Could not build the evidence state.", "danger");
    } finally {
      setBusy(false);
    }
  };

  const review = async (claimId: string, status: CesClaimStatus) => {
    if (reason.trim().length < 3) {
      notify("Write a short reason before reviewing a claim.", "danger");
      return;
    }
    setBusy(true);
    try {
      await api.verifyClaim(claimId, status, reason.trim());
      setReason("");
      await load();
      await open(claimId);
    } catch (cause) {
      notify(cause instanceof ApiError ? cause.message : "Could not record the review.", "danger");
    } finally {
      setBusy(false);
    }
  };

  const removeLink = async (claimId: string, linkId: string) => {
    if (reason.trim().length < 3) {
      notify("Write a short reason before correcting an association.", "danger");
      return;
    }
    setBusy(true);
    try {
      await api.unlinkEvidence(claimId, linkId, reason.trim());
      setReason("");
      await load();
      await open(claimId);
    } catch (cause) {
      notify(cause instanceof ApiError ? cause.message : "Could not remove the link.", "danger");
    } finally {
      setBusy(false);
    }
  };

  const resolve = async (contradictionId: string) => {
    if (reason.trim().length < 3) {
      notify("Write a short rationale before confirming a contradiction.", "danger");
      return;
    }
    setBusy(true);
    try {
      await api.resolveContradiction(contradictionId, "confirmed", reason.trim());
      setReason("");
      await load();
    } catch (cause) {
      notify(cause instanceof ApiError ? cause.message : "Could not record the decision.", "danger");
    } finally {
      setBusy(false);
    }
  };

  const reviewed = claims.filter((claim) => claim.human_review_status === "confirmed").length;
  const unverified = claims.filter(
    (claim) => claim.verification_status === "unverified" || claim.verification_status === "awaiting_review",
  ).length;

  return (
    <section className="card p-4" aria-labelledby="ces-heading">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 id="ces-heading" className="panel-title">
            Canonical evidence
          </h2>
          <p className="mt-0.5 text-[11.5px] text-secondary">
            Claims with their source spans. AI-derived and unverified statements stay marked until a reviewer decides.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          {summary ? (
            <>
              <span className="chip border border-subtle text-tertiary">{summary.evidence.total} evidence</span>
              <span className="chip border border-subtle text-tertiary">{summary.claims.total} claims</span>
              <span className="chip border border-subtle text-tertiary">{reviewed} reviewed</span>
              <span className="chip border border-subtle text-tertiary">{unverified} open</span>
              <span className="chip border border-subtle text-tertiary">{summary.contradictions.total} conflicts</span>
            </>
          ) : null}
          <button type="button" className="btn-secondary px-2 py-1 text-[11px]" disabled={busy} onClick={() => void build()}>
            {busy ? "Working…" : summary && summary.evidence.total > 0 ? "Rebuild" : "Build evidence state"}
          </button>
        </div>
      </div>

      {error ? <p className="mt-2 text-[11.5px] text-[var(--danger)]">{error}</p> : null}
      {loading ? <p className="mt-3 text-xs text-secondary">Loading evidence…</p> : null}

      {!loading && summary && summary.evidence.total === 0 ? (
        <div className="mt-3">
          <EmptyState
            title="No canonical evidence yet"
            description="Run understanding first, then build the evidence state. Only located spans become evidence; nothing is invented."
          />
        </div>
      ) : null}

      {claims.length > 0 ? (
        <ul className="mt-3 flex flex-col gap-1.5">
          {claims.slice(0, 25).map((claim) => (
            <li key={claim.id} className="rounded-control border border-subtle px-2.5 py-2">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className={`chip border px-1.5 py-0 text-[9.5px] uppercase tracking-wide ${STATUS_STYLE[claim.verification_status]}`}>
                  {claim.verification_status.replaceAll("_", " ")}
                </span>
                <span className="chip border border-subtle px-1.5 py-0 text-[9.5px] text-tertiary">
                  {ORIGIN_LABEL[claim.origin] ?? claim.origin}
                </span>
                <span className="font-mono text-[9.5px] text-tertiary">{claim.classification}</span>
                {claim.human_review_status === "confirmed" ? (
                  <span className="text-[9.5px] text-[var(--success)]">human reviewed</span>
                ) : null}
                {claim.human_review_status === "reverification_required" ? (
                  <span className="text-[9.5px] text-[var(--warning)]">needs reverification</span>
                ) : null}
                <button
                  type="button"
                  className="ml-auto text-[10.5px] font-medium text-[var(--accent)]"
                  onClick={() => void (detail?.claim.id === claim.id ? setDetail(null) : open(claim.id))}
                >
                  {detail?.claim.id === claim.id ? "Hide" : "Evidence"}
                </button>
              </div>
              <p className="mt-0.5 break-words text-[12px] font-medium text-primary">{claim.text}</p>
              {claim.uncertainty ? <p className="text-[10.5px] text-[var(--warning)]">{claim.uncertainty}</p> : null}

              {detail?.claim.id === claim.id ? (
                <div className="mt-2 border-t border-subtle pt-2">
                  <ul className="flex flex-col gap-1.5">
                    {detail.links.map((link) => (
                      <li key={link.id} className={link.status === "removed" ? "opacity-60" : ""}>
                        <div className="flex flex-wrap items-center gap-1.5 text-[9.5px] text-tertiary">
                          <span className="chip border border-subtle px-1.5 py-0">{link.role.toLowerCase()}</span>
                          <span>{link.relationship_type}</span>
                          <span>{link.status}</span>
                          {link.evidence ? <span className="font-mono">{locationText(link.evidence.location)}</span> : null}
                        </div>
                        {link.evidence ? (
                          <p className="mt-0.5 whitespace-pre-wrap break-words text-[11px] text-secondary">
                            {link.evidence.text}
                          </p>
                        ) : null}
                        {link.evidence ? (
                          <p className="text-[9.5px] text-tertiary">
                            {link.evidence.provenance.extractor_id}
                            {link.evidence.provenance.model_id ? ` · ${link.evidence.provenance.model_id}` : ""}
                            {` · ${link.evidence.evidence_class}`}
                            {` · ${link.evidence.modality}`}
                            {link.evidence.extraction_confidence !== null
                              ? ` · extraction ${Math.round(link.evidence.extraction_confidence * 100)}%`
                              : ""}
                          </p>
                        ) : null}
                        <p className="text-[9.5px] text-tertiary">{link.rationale}</p>
                        {link.status === "active" ? (
                          <button
                            type="button"
                            className="mt-0.5 text-[10px] font-medium text-[var(--danger)]"
                            disabled={busy}
                            onClick={() => void removeLink(claim.id, link.id)}
                          >
                            Remove this association
                          </button>
                        ) : null}
                      </li>
                    ))}
                  </ul>

                  {detail.quantities.length > 0 ? (
                    <p className="mt-1.5 text-[10px] text-tertiary">
                      Numbers:{" "}
                      {detail.quantities
                        .map((item) =>
                          item.normalised_unit
                            ? `${item.raw_text} (${item.normalised_value} ${item.normalised_unit})`
                            : item.raw_text,
                        )
                        .join(" · ")}
                    </p>
                  ) : null}
                  {detail.temporals.length > 0 ? (
                    <p className="mt-0.5 text-[10px] text-tertiary">
                      Dates:{" "}
                      {detail.temporals
                        .map((item) => `${item.raw_text} → ${item.normalised ?? "unparsed"} (${item.certainty})`)
                        .join(" · ")}
                    </p>
                  ) : null}

                  <div className="mt-2 flex flex-wrap items-center gap-1.5">
                    <input
                      className="min-w-[180px] flex-1 rounded-control border border-subtle bg-[var(--bg-canvas)] px-2 py-1 text-[11px] text-primary"
                      placeholder="Reason for your decision"
                      value={reason}
                      maxLength={400}
                      onChange={(event) => setReason(event.target.value)}
                    />
                    <button
                      type="button"
                      className="btn-secondary px-2 py-1 text-[10.5px]"
                      disabled={busy}
                      onClick={() => void review(claim.id, "supported")}
                    >
                      Confirm support
                    </button>
                    <button
                      type="button"
                      className="btn-secondary px-2 py-1 text-[10.5px]"
                      disabled={busy}
                      onClick={() => void review(claim.id, "rejected")}
                    >
                      Reject
                    </button>
                  </div>

                  <details className="mt-1.5">
                    <summary className="cursor-pointer text-[10.5px] font-medium text-[var(--accent)]">
                      Change history ({detail.history.length})
                    </summary>
                    <ul className="mt-1 flex flex-col gap-0.5">
                      {detail.history.map((item) => (
                        <li key={item.id} className="text-[10px] text-tertiary">
                          {item.change_type} · v{item.version} · {item.actor}
                          {item.reason ? ` · ${item.reason}` : ""}
                        </li>
                      ))}
                    </ul>
                  </details>
                </div>
              ) : null}
            </li>
          ))}
        </ul>
      ) : null}

      {contradictions.length > 0 ? (
        <div className="mt-3">
          <h3 className="text-[11px] font-semibold uppercase tracking-wide text-tertiary">
            Contradictions ({contradictions.length})
          </h3>
          <ul className="mt-1 flex flex-col gap-1.5">
            {contradictions.slice(0, 10).map((item) => (
              <li key={item.id} className="rounded-control border border-subtle px-2.5 py-2">
                <div className="flex flex-wrap items-center gap-1.5 text-[9.5px] text-tertiary">
                  <span className="chip border border-subtle px-1.5 py-0">{item.kind.toLowerCase()}</span>
                  <span>{item.subject}</span>
                  <span className="uppercase">{item.status}</span>
                </div>
                <p className="mt-0.5 text-[11px] text-primary">
                  Left: {item.left_value} — {item.left_claim?.text ?? item.left_claim_id}
                </p>
                <p className="text-[11px] text-primary">
                  Right: {item.right_value} — {item.right_claim?.text ?? item.right_claim_id}
                </p>
                {item.status === "potential" ? (
                  <button
                    type="button"
                    className="mt-1 text-[10px] font-medium text-[var(--accent)]"
                    disabled={busy}
                    onClick={() => void resolve(item.id)}
                  >
                    Confirm contradiction (uses the reason field)
                  </button>
                ) : (
                  <p className="mt-0.5 text-[10px] text-tertiary">
                    {item.resolution.replaceAll("_", " ")}
                    {item.resolved_by ? ` · ${item.resolved_by}` : ""}
                  </p>
                )}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {summary && summary.evidence.total > 0 ? (
        <p className="mt-2 text-[10px] text-tertiary">
          Snapshot v{summary.latest_snapshot?.version ?? 1} · evidence ceiling {summary.classification_ceiling} ·{" "}
          {summary.relationships.total} relationships · {summary.timeline_events} timeline events. {summary.note}
        </p>
      ) : null}
    </section>
  );
}
