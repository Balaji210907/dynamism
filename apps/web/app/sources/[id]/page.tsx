"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { ApiError, api } from "@/lib/api";
import { formatBytes, formatCount, formatDateTime } from "@/lib/format";
import type { IngestionSource, SourceContent } from "@/lib/types";

import { EmptyState } from "@/components/empty-state";
import { StatusBadge } from "@/components/status-badge";
import { useToast } from "@/components/toast";
import { UnderstandingPanel } from "@/components/understanding/understanding-panel";

function field(label: string, value: string | number | null | undefined) {
  return (
    <div>
      <dt className="text-[10.5px] font-semibold uppercase tracking-wide text-tertiary">{label}</dt>
      <dd className="mt-0.5 break-words text-[12px] text-primary">{value === null || value === undefined || value === "" ? "—" : value}</dd>
    </div>
  );
}

function location(segment: SourceContent["segments"][number]): string {
  const parts: string[] = [];
  if (segment.page_number) parts.push(`page ${segment.page_number}`);
  if (segment.slide_number) parts.push(`slide ${segment.slide_number}`);
  if (segment.sheet_name) parts.push(`sheet ${segment.sheet_name}`);
  if (segment.row_number) parts.push(`row ${segment.row_number}`);
  if (segment.cell_reference) parts.push(segment.cell_reference);
  if (segment.section_path) parts.push(segment.section_path);
  if (segment.timestamp_start_ms !== null) parts.push(`${(segment.timestamp_start_ms / 1000).toFixed(1)} s`);
  return parts.length > 0 ? parts.join(" · ") : segment.location_type;
}

export default function SourceDetailPage() {
  const params = useParams<{ id: string }>();
  const id = params.id;
  const router = useRouter();
  const { notify } = useToast();
  const [source, setSource] = useState<IngestionSource | null>(null);
  const [content, setContent] = useState<SourceContent | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const fresh = await api.getSource(id);
      setSource(fresh);
      if (fresh.extraction) {
        try {
          setContent(await api.getSourceContent(id));
        } catch {
          setContent(null);
        }
      } else {
        setContent(null);
      }
      setError(null);
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Could not load this source.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  const act = async (action: "retry" | "cancel" | "delete") => {
    if (!source) return;
    setBusy(true);
    try {
      if (action === "retry") {
        await api.retrySource(source.id);
        notify("Source queued for another attempt.", "info");
        await load();
      } else if (action === "cancel") {
        await api.cancelSource(source.id);
        await load();
      } else {
        if (!window.confirm(`Delete "${source.source_name}" and its extracted content?`)) return;
        const result = await api.deleteSource(source.id);
        notify(`Source deleted. ${result.blobs_removed} stored file(s) removed.`, "success");
        router.push(`/tasks/${result.task_id}`);
      }
    } catch (cause) {
      notify(cause instanceof ApiError ? cause.message : "The action failed.", "danger");
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <p className="text-sm text-secondary">Loading source…</p>;
  if (error || !source) {
    return (
      <div className="mx-auto max-w-reading">
        <EmptyState title="Source not found" description={error ?? "This source does not exist."} />
      </div>
    );
  }

  const metadata = source.metadata ?? {};
  const warnings = content?.warnings ?? [];

  return (
    <div className="mx-auto flex max-w-reading flex-col gap-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <Link href={`/tasks/${source.task_id}`} className="text-[11px] font-semibold uppercase tracking-wide text-[var(--accent)]">
            Back to task
          </Link>
          <h1 className="mt-1 break-words text-[22px] font-bold tracking-[-0.015em] text-primary">{source.source_name}</h1>
          <p className="mt-1 text-[12px] text-secondary">
            {source.source_type} source · {source.detected_format?.toUpperCase() ?? "format pending"} ·{" "}
            {source.file_size ? formatBytes(source.file_size) : "size pending"}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge status={source.ingestion_status} />
          {source.ingestion_status === "FAILED" ||
          source.ingestion_status === "CANCELLED" ||
          source.ingestion_status === "COMPLETED_WITH_WARNINGS" ? (
            <button type="button" className="btn-secondary" disabled={busy} onClick={() => void act("retry")}>
              Retry
            </button>
          ) : null}
          <button type="button" className="btn-ghost" disabled={busy} onClick={() => void act("delete")}>
            Delete
          </button>
        </div>
      </div>

      {source.error_code ? (
        <div role="alert" className="rounded-control border border-[var(--danger)] px-3 py-2 text-sm text-[var(--danger)]">
          <strong>{source.error_code}</strong>
          {source.error_detail ? <span className="ml-1">{source.error_detail}</span> : null}
        </div>
      ) : null}

      <section className="card p-4" aria-labelledby="provenance-heading">
        <h2 id="provenance-heading" className="panel-title">
          Provenance
        </h2>
        <dl className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-3">
          {field("Source id", source.id)}
          {field("Type", source.source_type)}
          {field("Text role", source.text_role)}
          {field("Submitted", formatDateTime(source.submitted_at))}
          {field("Retrieved", formatDateTime(source.retrieved_at))}
          {field("Media type", source.media_type)}
          {field("Original filename", source.original_filename)}
          {field("Normalized filename", source.normalized_filename)}
          {field("Detected format", source.detected_format)}
          {field("Security status", source.security_status)}
          {field("Extraction status", source.extraction_status)}
          {field("HTTP status", source.http_status)}
          {field("Submitted URL", source.submitted_url)}
          {field("Resolved URL", source.resolved_url)}
          {field("Canonical URL", source.canonical_url)}
          {field("Content hash (SHA-256)", source.content_hash)}
          {field("Storage reference", source.storage_reference)}
          {field("Schema version", source.schema_version)}
        </dl>
        {source.redirects.length > 0 ? (
          <div className="mt-3">
            <p className="text-[10.5px] font-semibold uppercase tracking-wide text-tertiary">Redirect chain</p>
            <ol className="mt-1 flex flex-col gap-0.5 font-mono text-[11px] text-secondary">
              {source.redirects.map((hop, index) => (
                <li key={`${hop.url}-${index}`}>
                  {hop.status} → {hop.location}
                </li>
              ))}
            </ol>
          </div>
        ) : null}
        {Object.keys(metadata).length > 0 ? (
          <details className="mt-3">
            <summary className="cursor-pointer text-[11.5px] font-medium text-[var(--accent)]">Source metadata</summary>
            <pre className="mt-2 max-h-72 overflow-auto rounded-control bg-[var(--bg-canvas)] p-3 font-mono text-[10.5px] text-secondary">
              {JSON.stringify(metadata, null, 2)}
            </pre>
          </details>
        ) : null}
      </section>

      <section className="card p-4" aria-labelledby="content-heading">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 id="content-heading" className="panel-title">
            Extracted content
          </h2>
          {content ? (
            <span className="text-[11px] text-tertiary">
              {formatCount(content.char_count)} chars · {formatCount(content.word_count)} words · {content.segments.length} segment(s)
            </span>
          ) : null}
        </div>
        {!content ? (
          <p className="mt-2 text-xs text-tertiary">
            {source.ingestion_status === "FAILED"
              ? "No extracted content exists because this source failed. The original input is still recorded above."
              : "Extraction has not produced content yet."}
          </p>
        ) : (
          <>
            <p className="mt-1 text-[11px] text-tertiary">
              Method: {content.extraction_method} {content.extraction_version} · text hash {content.content_hash.slice(0, 16)}…
            </p>
            {warnings.length > 0 ? (
              <ul className="mt-2 flex flex-col gap-1 text-[11.5px] text-[var(--warning)]">
                {warnings.map((warning, index) => (
                  <li key={index}>• {warning}</li>
                ))}
              </ul>
            ) : null}
            {content.text ? (
              <pre className="mt-3 max-h-[420px] overflow-auto whitespace-pre-wrap rounded-control bg-[var(--bg-canvas)] p-3 font-sans text-[12px] leading-relaxed text-primary">
                {content.text}
              </pre>
            ) : (
              <p className="mt-2 text-xs text-tertiary">The extraction produced no text. This is recorded, not hidden.</p>
            )}
            <details className="mt-3">
              <summary className="cursor-pointer text-[11.5px] font-medium text-[var(--accent)]">
                Source locations ({content.segments.length})
              </summary>
              <ul className="mt-2 flex max-h-96 flex-col gap-1 overflow-auto">
                {content.segments.map((segment) => (
                  <li key={segment.id} className="rounded-control border border-subtle px-2 py-1.5">
                    <p className="text-[10px] font-mono text-tertiary">
                      #{segment.ordinal + 1} · {location(segment)}
                    </p>
                    <p className="mt-0.5 line-clamp-3 whitespace-pre-wrap text-[11.5px] text-secondary">{segment.text}</p>
                  </li>
                ))}
              </ul>
            </details>
            <details className="mt-3">
              <summary className="cursor-pointer text-[11.5px] font-medium text-[var(--accent)]">Structural metadata</summary>
              <pre className="mt-2 max-h-72 overflow-auto rounded-control bg-[var(--bg-canvas)] p-3 font-mono text-[10.5px] text-secondary">
                {JSON.stringify(content.structural, null, 2)}
              </pre>
            </details>
          </>
        )}
      </section>

      <UnderstandingPanel sourceId={source.id} ingestionStatus={source.ingestion_status} textRole={source.text_role} />
    </div>
  );
}
