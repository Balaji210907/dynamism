"use client";

import { useCallback, useEffect, useState } from "react";

import { ApiError, api } from "@/lib/api";
import type { EvidenceClass, SourceObservations, UnderstandingObservation } from "@/lib/types";

import { EmptyState } from "../empty-state";
import { useToast } from "../toast";

const EVIDENCE_ORDER: EvidenceClass[] = ["extracted", "deterministic", "heuristic", "estimated", "model", "unavailable"];

const EVIDENCE_STYLE: Record<EvidenceClass, string> = {
  extracted: "border-subtle bg-[var(--bg-canvas)] text-secondary",
  deterministic: "border-subtle bg-[var(--bg-canvas)] text-secondary",
  heuristic: "border-[color-mix(in_srgb,var(--warning)_35%,transparent)] text-[var(--warning)]",
  estimated: "border-[color-mix(in_srgb,var(--warning)_35%,transparent)] text-[var(--warning)]",
  model: "border-[color-mix(in_srgb,var(--accent)_35%,transparent)] text-[var(--accent)]",
  unavailable: "border-[color-mix(in_srgb,var(--danger)_30%,transparent)] text-[var(--danger)]",
};

const RUNNING = new Set(["QUEUED", "RUNNING"]);

function locatorText(observation: UnderstandingObservation): string {
  const loc = observation.locator ?? {};
  const parts: string[] = [];
  const value = (key: string) => (typeof loc[key] === "number" || typeof loc[key] === "string" ? loc[key] : null);
  if (value("page_number")) parts.push(`page ${value("page_number")}`);
  if (value("slide_number")) parts.push(`slide ${value("slide_number")}`);
  if (value("sheet_name")) parts.push(`sheet ${value("sheet_name")}`);
  if (value("row_number")) parts.push(`row ${value("row_number")}`);
  if (value("cell_reference")) parts.push(String(value("cell_reference")));
  if (value("section_path")) parts.push(String(value("section_path")));
  if (value("speaker")) parts.push(String(value("speaker")).replace("_", " "));
  if (value("timestamp_ms") !== null) parts.push(`${Number(value("timestamp_ms")) / 1000}s`);
  if (value("start_ms") !== null) parts.push(`${Number(value("start_ms")) / 1000}s–${Number(value("end_ms") ?? 0) / 1000}s`);
  if (Array.isArray(loc.bbox)) parts.push(`box ${(loc.bbox as number[]).join(", ")}`);
  if (typeof loc.coordinate_space === "string") parts.push(String(loc.coordinate_space));
  if (parts.length === 0 && typeof loc.scope === "string") parts.push(String(loc.scope));
  return parts.join(" · ");
}

function ObservationRow({ observation }: { observation: UnderstandingObservation }) {
  const location = locatorText(observation);
  return (
    <li className="rounded-control border border-subtle px-2.5 py-2">
      <div className="flex flex-wrap items-center gap-1.5">
        <span className={`chip border px-1.5 py-0 text-[9.5px] uppercase tracking-wide ${EVIDENCE_STYLE[observation.evidence_class] ?? EVIDENCE_STYLE.extracted}`}>
          {observation.evidence_class}
        </span>
        <span className="font-mono text-[10px] text-tertiary">{observation.observation_type}</span>
        {observation.confidence !== null ? (
          <span className="text-[10px] text-tertiary">
            confidence {Math.round(observation.confidence * 100)}% · {observation.confidence_basis.replaceAll("_", " ")}
          </span>
        ) : null}
        {observation.validation_status === "candidate" ? <span className="text-[10px] text-[var(--warning)]">candidate</span> : null}
      </div>
      <p className="mt-0.5 break-words text-[12px] font-medium text-primary">{observation.label}</p>
      {location ? <p className="text-[10px] font-mono text-tertiary">{location}</p> : null}
      {observation.text ? (
        <p className="mt-1 whitespace-pre-wrap break-words text-[11.5px] leading-relaxed text-secondary">{observation.text}</p>
      ) : null}
      {observation.uncertainty ? (
        <p className="mt-1 text-[10.5px] text-[var(--warning)]">{observation.uncertainty}</p>
      ) : null}
      <details className="mt-1">
        <summary className="cursor-pointer text-[10.5px] font-medium text-[var(--accent)]">Structured result</summary>
        <pre className="mt-1 max-h-64 overflow-auto rounded-control bg-[var(--bg-canvas)] p-2 font-mono text-[10px] text-secondary">
          {JSON.stringify(observation.structured, null, 2)}
        </pre>
      </details>
      <p className="mt-1 text-[9.5px] text-tertiary">
        {observation.adapter_id} {observation.adapter_version} · {observation.extraction_method}
        {observation.model_id ? ` · ${observation.model_id}` : ""}
      </p>
    </li>
  );
}

export function UnderstandingPanel({
  sourceId,
  ingestionStatus,
  textRole,
}: {
  sourceId: string;
  ingestionStatus: string;
  textRole: string | null;
}) {
  const { notify } = useToast();
  const [data, setData] = useState<SourceObservations | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      setData(await api.getSourceObservations(sourceId));
      setError(null);
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Could not load understanding results.");
    } finally {
      setLoading(false);
    }
  }, [sourceId]);

  useEffect(() => {
    void load();
  }, [load]);

  const job = data?.latest_job ?? null;
  useEffect(() => {
    if (!job || !RUNNING.has(job.status)) return;
    const timer = window.setInterval(() => void load(), 2500);
    return () => window.clearInterval(timer);
  }, [job, load]);

  if (textRole === "instruction") return null;

  const run = async (force: boolean) => {
    setBusy(true);
    try {
      const result = await api.understandSource(sourceId, force);
      notify(
        result.queued ? "Understanding queued. This source is processed in the background." : "No new understanding job was queued.",
        result.queued ? "info" : "danger",
      );
      await load();
    } catch (cause) {
      notify(cause instanceof ApiError ? cause.message : "Could not start understanding.", "danger");
    } finally {
      setBusy(false);
    }
  };

  const ready = ingestionStatus === "COMPLETED" || ingestionStatus === "COMPLETED_WITH_WARNINGS";
  const running = Boolean(job && RUNNING.has(job.status));
  const observations = data?.items ?? [];
  const grouped = EVIDENCE_ORDER.map((evidence) => ({
    evidence,
    items: observations.filter((item) => item.evidence_class === evidence),
  })).filter((group) => group.items.length > 0);
  const speech = data?.adapters.capabilities.speech;

  return (
    <section className="card p-4" aria-labelledby="understanding-heading">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 id="understanding-heading" className="panel-title">
            Understanding
          </h2>
          <p className="mt-0.5 text-[11.5px] text-secondary">
            Traceable observations from this source. Extracted, deterministic, heuristic and unavailable results are kept separate.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          {data ? (
            <span className="chip border border-subtle text-tertiary">
              {data.count} observation{data.count === 1 ? "" : "s"}
            </span>
          ) : null}
          {job ? (
            <span className={`chip border text-[10px] ${job.status === "FAILED" ? "border-[var(--danger)] text-[var(--danger)]" : "border-subtle text-tertiary"}`}>
              {job.status.toLowerCase()}
              {RUNNING.has(job.status) ? ` ${job.progress}%` : ""}
            </span>
          ) : null}
          <button
            type="button"
            className="btn-secondary px-2 py-1 text-[11px]"
            disabled={!ready || busy || running}
            onClick={() => void run(observations.length > 0)}
          >
            {running ? "Processing…" : observations.length > 0 ? "Reprocess" : "Run understanding"}
          </button>
        </div>
      </div>

      {!ready ? (
        <p className="mt-2 text-[11.5px] text-tertiary">
          Understanding needs a completed ingestion source. Current status: {ingestionStatus}.
        </p>
      ) : null}
      {job?.status === "FAILED" ? (
        <p className="mt-2 text-[11.5px] text-[var(--danger)]">
          <strong>{job.error_code}</strong>
          {job.error_detail ? ` — ${job.error_detail}` : null}
        </p>
      ) : null}
      {error ? <p className="mt-2 text-[11.5px] text-[var(--danger)]">{error}</p> : null}
      {loading ? <p className="mt-3 text-xs text-secondary">Loading understanding…</p> : null}

      {data ? (
        <div className="mt-2 flex flex-wrap gap-1.5 text-[10px] text-tertiary">
          <span className="chip border border-subtle">OCR {data.adapters.capabilities.ocr.available ? "available" : "unavailable"}</span>
          <span className="chip border border-subtle">Video frames {data.adapters.capabilities.video.available ? "available" : "unavailable"}</span>
          <span className="chip border border-subtle">Speech {speech?.available ? speech.model ?? "runtime present" : "unavailable"}</span>
          <span className="chip border border-subtle">Speakers {data.adapters.capabilities.diarization.available ? "available" : "unavailable"}</span>
          <span className="chip border border-subtle">
            Visual semantics {data.adapters.capabilities.visual_semantics.available ? data.adapters.capabilities.visual_semantics.model ?? "available" : "unavailable"}
          </span>
        </div>
      ) : null}

      {!loading && data && observations.length === 0 && ready && !running ? (
        <div className="mt-3">
          <EmptyState
            title="No understanding results yet"
            description="Run understanding to extract document structure, entities, dataset profiles, OCR text and media metadata. Missing local capabilities are reported, not simulated."
          />
        </div>
      ) : null}

      {grouped.length > 0 ? (
        <div className="mt-3 flex flex-col gap-2">
          {grouped.map((group) => (
            <details key={group.evidence} open={group.evidence === "extracted" || group.evidence === "deterministic"}>
              <summary className="cursor-pointer text-[11px] font-semibold uppercase tracking-wide text-tertiary">
                {group.evidence} ({group.items.length})
              </summary>
              <ul className="mt-1.5 flex flex-col gap-1.5">
                {group.items.map((observation) => (
                  <ObservationRow key={observation.id} observation={observation} />
                ))}
              </ul>
            </details>
          ))}
        </div>
      ) : null}

      {data && observations.length > 0 ? (
        <p className="mt-2 text-[10px] text-tertiary">
          Observations are candidates, not verified facts. Phase 05 owns canonical evidence and contradiction resolution.
        </p>
      ) : null}
    </section>
  );
}
