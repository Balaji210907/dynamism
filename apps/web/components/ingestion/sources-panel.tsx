"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError, api, subscribeTaskEvents } from "@/lib/api";
import { formatBytes, formatCount, formatDateTime } from "@/lib/format";
import type { IngestionSource, IngestionSummary } from "@/lib/types";

import { AlertIcon, ArchiveIcon, FileIcon, GlobeIcon, LayersIcon } from "../icons";
import { StatusBadge } from "../status-badge";
import { useToast } from "../toast";

const ACTIVE = new Set(["PENDING", "VALIDATING", "SECURITY_CHECKING", "QUEUED", "EXTRACTING", "NORMALIZING"]);

function SourceIcon({ source }: { source: IngestionSource }) {
  if (source.source_type === "url") return <GlobeIcon size={16} className="text-[var(--accent)]" />;
  if (source.source_type === "text") return <LayersIcon size={16} className="text-[var(--accent)]" />;
  if (source.parent_source_id) return <ArchiveIcon size={16} className="text-tertiary" />;
  return <FileIcon size={16} className="text-[var(--accent)]" />;
}

export function SourcesPanel({ taskId }: { taskId: string }) {
  const { notify } = useToast();
  const [sources, setSources] = useState<IngestionSource[]>([]);
  const [summary, setSummary] = useState<IngestionSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [understanding, setUnderstanding] = useState(false);
  const sourceRef = useRef<EventSource | null>(null);

  const load = useCallback(async () => {
    try {
      const result = await api.listSources(taskId);
      setSources(result.items);
      setSummary(result.summary);
      setError(null);
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Could not load ingestion sources.");
    } finally {
      setLoading(false);
    }
  }, [taskId]);

  useEffect(() => {
    void load();
    const source = subscribeTaskEvents(taskId, (type) => {
      if (
        type.startsWith("source.") ||
        type.startsWith("ingestion.") ||
        type.startsWith("multimodal.") ||
        type === "task.partial" ||
        type === "task.planned"
      ) {
        void load();
      }
    });
    sourceRef.current = source;
    return () => {
      source.close();
      sourceRef.current = null;
    };
  }, [load, taskId]);

  useEffect(() => {
    if (!summary || summary.sources.pending === 0) return;
    const timer = window.setInterval(() => void load(), 2500);
    return () => window.clearInterval(timer);
  }, [load, summary]);

  const act = async (source: IngestionSource, action: "retry" | "cancel" | "delete") => {
    setBusyId(source.id);
    try {
      if (action === "retry") {
        await api.retrySource(source.id);
        notify("Source queued for another attempt.", "info");
      } else if (action === "cancel") {
        await api.cancelSource(source.id);
        notify("Source cancelled.", "info");
      } else {
        if (!window.confirm(`Delete "${source.source_name}" and its extracted content?`)) return;
        const result = await api.deleteSource(source.id);
        notify(`Source deleted. ${result.blobs_removed} stored file(s) removed.`, "success");
      }
      await load();
    } catch (cause) {
      notify(cause instanceof ApiError ? cause.message : "The action failed.", "danger");
    } finally {
      setBusyId(null);
    }
  };

  const runUnderstanding = async () => {
    setUnderstanding(true);
    try {
      const result = await api.understandTask(taskId);
      notify(
        result.queued
          ? `Understanding queued for ${result.queued} source${result.queued === 1 ? "" : "s"}.`
          : "No source needed a new understanding job.",
        result.queued ? "info" : "danger",
      );
      await load();
    } catch (cause) {
      notify(cause instanceof ApiError ? cause.message : "Could not start understanding.", "danger");
    } finally {
      setUnderstanding(false);
    }
  };

  const roots = sources.filter((item) => !item.parent_source_id);
  const childrenOf = (id: string) => sources.filter((item) => item.parent_source_id === id);

  const row = (source: IngestionSource, child = false) => {
    const progress = source.latest_job?.progress ?? 0;
    return (
      <li key={source.id} className={child ? "ml-5 border-l border-subtle pl-3" : ""}>
        <div className="flex flex-wrap items-start justify-between gap-2 rounded-control border border-subtle px-3 py-2">
          <div className="flex min-w-0 items-start gap-2">
            <span className="mt-0.5 shrink-0">
              <SourceIcon source={source} />
            </span>
            <div className="min-w-0">
              <Link href={`/sources/${source.id}`} className="block truncate text-[12.5px] font-medium text-primary hover:text-[var(--accent)]">
                {source.source_name}
              </Link>
              <p className="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[11px] text-tertiary">
                <span>{source.source_type}</span>
                {source.detected_format ? <span>{source.detected_format.toUpperCase()}</span> : null}
                {source.source_type === "file" ? <span>{formatBytes(source.file_size)}</span> : null}
                {source.extraction ? <span>{formatCount(source.extraction.char_count)} chars</span> : null}
                {source.retrieved_at ? <span>fetched {formatDateTime(source.retrieved_at)}</span> : null}
                {child ? <span>from archive</span> : null}
              </p>
              {source.error_code ? (
                <p className="mt-1 flex items-start gap-1 text-[11px] text-[var(--danger)]">
                  <AlertIcon size={12} className="mt-0.5 shrink-0" />
                  <span>
                    <strong>{source.error_code}</strong>
                    {source.error_detail ? ` — ${source.error_detail}` : null}
                  </span>
                </p>
              ) : null}
              {ACTIVE.has(source.ingestion_status) ? (
                <div className="mt-1 h-1 w-40 max-w-full overflow-hidden rounded-full bg-[var(--bg-canvas)]">
                  <div className="h-full rounded-full bg-[var(--accent)] transition-[width]" style={{ width: `${progress}%` }} />
                </div>
              ) : null}
            </div>
          </div>
          <div className="flex shrink-0 flex-wrap items-center gap-2">
            <StatusBadge status={source.ingestion_status} />
            {source.ingestion_status === "FAILED" ||
            source.ingestion_status === "CANCELLED" ||
            source.ingestion_status === "COMPLETED_WITH_WARNINGS" ? (
              <button
                type="button"
                className="text-[11px] font-medium text-[var(--accent)] disabled:opacity-50"
                disabled={busyId === source.id}
                onClick={() => void act(source, "retry")}
              >
                Retry
              </button>
            ) : null}
            {ACTIVE.has(source.ingestion_status) ? (
              <button
                type="button"
                className="text-[11px] text-tertiary hover:text-[var(--warning)] disabled:opacity-50"
                disabled={busyId === source.id}
                onClick={() => void act(source, "cancel")}
              >
                Cancel
              </button>
            ) : null}
            <button
              type="button"
              className="text-[11px] text-tertiary hover:text-[var(--danger)] disabled:opacity-50"
              disabled={busyId === source.id}
              onClick={() => void act(source, "delete")}
            >
              Delete
            </button>
          </div>
        </div>
        {childrenOf(source.id).length > 0 ? (
          <ul className="mt-1.5 flex flex-col gap-1.5">{childrenOf(source.id).map((childItem) => row(childItem, true))}</ul>
        ) : null}
      </li>
    );
  };

  return (
    <section className="card p-4" aria-labelledby="sources-heading">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 id="sources-heading" className="panel-title">
            Ingestion sources
          </h2>
          <p className="mt-0.5 text-[11.5px] text-secondary">
            Each source is processed independently. Failures never remove a successful source.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          {summary ? (
            <>
              <span className="chip border border-subtle text-tertiary">{summary.sources.total} total</span>
              <span className="chip bg-[color-mix(in_srgb,var(--success)_12%,transparent)] text-[var(--success)]">
                {summary.sources.completed} completed
              </span>
              {summary.sources.failed > 0 ? (
                <span className="chip bg-[color-mix(in_srgb,var(--danger)_12%,transparent)] text-[var(--danger)]">
                  {summary.sources.failed} failed
                </span>
              ) : null}
              {summary.sources.pending > 0 ? (
                <span className="chip bg-[color-mix(in_srgb,var(--info)_12%,transparent)] text-[var(--info)]">
                  {summary.sources.pending} active
                </span>
              ) : null}
              <span className="chip border border-subtle text-tertiary">{formatCount(summary.content_chars)} chars</span>
              {summary.ready_for_phase_04 ? (
                <span className="chip bg-[color-mix(in_srgb,var(--success)_12%,transparent)] text-[var(--success)]">
                  Understand sources
                </span>
              ) : null}
            </>
          ) : null}
          <button
            type="button"
            className="btn-secondary px-2 py-1 text-[11px]"
            disabled={understanding || !summary || summary.sources.completed === 0}
            onClick={() => void runUnderstanding()}
          >
            {understanding ? "Queueing…" : "Understand sources"}
          </button>
          <button type="button" className="btn-ghost px-2 py-1 text-[11px]" onClick={() => void load()}>
            Refresh
          </button>
        </div>
      </div>

      {loading ? <p className="mt-3 text-xs text-secondary">Loading sources…</p> : null}
      {error ? <p className="mt-3 text-xs text-[var(--danger)]">{error}</p> : null}
      {!loading && roots.length === 0 && !error ? (
        <p className="mt-3 text-xs text-tertiary">No sources are registered for this task yet. Start the task to ingest its inputs.</p>
      ) : null}
      {roots.length > 0 ? <ul className="mt-3 flex flex-col gap-2">{roots.map((source) => row(source))}</ul> : null}
    </section>
  );
}
