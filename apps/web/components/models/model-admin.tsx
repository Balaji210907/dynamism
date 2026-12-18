"use client";

import { useCallback, useEffect, useState } from "react";

import { ApiError, api } from "@/lib/api";
import type { ModelEntry, ModelsResponse, RouterMetrics, RouterRequestEntry } from "@/lib/types";

import { useToast } from "../toast";

const STATE_STYLE: Record<string, string> = {
  AVAILABLE: "border-[color-mix(in_srgb,var(--success)_40%,transparent)] text-[var(--success)]",
  BUSY: "border-[color-mix(in_srgb,var(--success)_40%,transparent)] text-[var(--success)]",
  READY: "border-[color-mix(in_srgb,var(--success)_40%,transparent)] text-[var(--success)]",
  DISABLED: "border-subtle text-tertiary",
  UNAVAILABLE: "border-[color-mix(in_srgb,var(--warning)_40%,transparent)] text-[var(--warning)]",
  DEGRADED: "border-[color-mix(in_srgb,var(--warning)_40%,transparent)] text-[var(--warning)]",
  FAILED: "border-[color-mix(in_srgb,var(--danger)_40%,transparent)] text-[var(--danger)]",
};

function gigabytes(mb: number | undefined): string {
  if (!mb) return "—";
  return `${(mb / 1024).toFixed(1)} GB`;
}

export function ModelAdmin() {
  const { notify } = useToast();
  const [page, setPage] = useState<ModelsResponse | null>(null);
  const [metrics, setMetrics] = useState<RouterMetrics | null>(null);
  const [requests, setRequests] = useState<RouterRequestEntry[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    try {
      const [pageResult, metricsResult, requestResult] = await Promise.all([
        api.listModels(),
        api.modelMetrics().catch(() => null),
        api.modelRequests(10).catch(() => ({ items: [], note: "" })),
      ]);
      setPage(pageResult);
      setMetrics(metricsResult);
      setRequests(requestResult.items);
      setError(null);
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Could not reach the Model Router.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const toggle = async (model: ModelEntry) => {
    setBusy(model.id);
    try {
      await api.setModelEnabled(model.id, !model.enabled);
      notify(model.enabled ? `${model.name} disabled` : `${model.name} enabled`);
      await load();
    } catch (cause) {
      notify(cause instanceof ApiError ? cause.message : "The change was refused.", "danger");
    } finally {
      setBusy(null);
    }
  };

  const unload = async (model: ModelEntry) => {
    setBusy(model.id);
    try {
      const result = await api.unloadModel(model.id);
      notify(result.unloaded ? `${model.name} unloaded` : `${model.name} was not loaded`);
      await load();
    } catch (cause) {
      notify(cause instanceof ApiError ? cause.message : "The model could not be unloaded.", "danger");
    } finally {
      setBusy(null);
    }
  };

  const refresh = async () => {
    setBusy("refresh");
    try {
      const result = await api.refreshModels();
      notify(`Registry refreshed: ${result.models} model(s)`);
      await load();
    } catch (cause) {
      notify(cause instanceof ApiError ? cause.message : "The registry could not be refreshed.", "danger");
    } finally {
      setBusy(null);
    }
  };

  if (loading) {
    return <p className="text-sm text-secondary">Reading the registry and runtime health…</p>;
  }

  return (
    <div className="space-y-4">
      <section className="card p-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="panel-title">Model Router</h2>
            <p className="text-xs text-secondary">
              {page?.gateway.status === "ok"
                ? "Local runtime ready. Inference stays on this machine."
                : "No usable local model. Inference is refused, not simulated."}
            </p>
            <p className="mt-1 text-xs text-tertiary">{page?.gateway.detail}</p>
          </div>
          <button type="button" className="btn-ghost" onClick={refresh} disabled={busy !== null}>
            Refresh registry
          </button>
        </div>
        {page?.gateway.runtimes ? (
          <div className="mt-3 flex flex-wrap gap-2">
            {Object.entries(page.gateway.runtimes).map(([name, health]) => (
              <span
                key={name}
                className={`chip border ${health.status === "ok" ? "text-[var(--success)]" : "text-[var(--warning)]"}`}
              >
                {name}: {health.status}
              </span>
            ))}
          </div>
        ) : null}
        {page?.resources ? (
          <dl className="mt-3 grid grid-cols-2 gap-2 text-xs sm:grid-cols-4">
            <div>
              <dt className="text-tertiary">RAM free</dt>
              <dd className="font-medium">{gigabytes(page.resources.ram_available_mb)}</dd>
            </div>
            <div>
              <dt className="text-tertiary">GPU VRAM free</dt>
              <dd className="font-medium">
                {page.resources.gpu ? gigabytes(page.resources.gpu.free_mb) : "No GPU"}
              </dd>
            </div>
            <div>
              <dt className="text-tertiary">Queue</dt>
              <dd className="font-medium">
                {page.queue ? `${page.queue.active} active / ${page.queue.waiting} waiting` : "—"}
              </dd>
            </div>
            <div>
              <dt className="text-tertiary">Disk free</dt>
              <dd className="font-medium">
                {page.resources.disk_free_gb !== null ? `${page.resources.disk_free_gb} GB` : "—"}
              </dd>
            </div>
          </dl>
        ) : null}
        {error ? <p className="mt-2 text-xs text-[var(--danger)]">{error}</p> : null}
      </section>

      <section className="card p-4">
        <h2 className="panel-title">Registered models</h2>
        <p className="text-xs text-secondary">
          A model must be enabled, licence-reviewed and installed before the router can use it.
        </p>
        {page?.models.length === 0 ? (
          <p className="mt-3 text-sm text-tertiary">No model is registered.</p>
        ) : null}
        <ul className="mt-3 space-y-3">
          {page?.models.map((model) => (
            <li key={model.id} className="rounded-card border border-subtle p-3">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <p className="font-medium">{model.name}</p>
                  <p className="text-[11px] text-tertiary">
                    {model.id} · {model.runtime} · {model.quantization ?? "unquantised"} ·{" "}
                    {model.context_window.toLocaleString()} ctx
                  </p>
                </div>
                <span className={`chip border ${STATE_STYLE[model.state] ?? "border-subtle text-tertiary"}`}>
                  {model.state}
                </span>
              </div>
              <div className="mt-2 flex flex-wrap gap-1">
                {model.capabilities.map((capability) => (
                  <span key={capability} className="chip border border-subtle text-tertiary">
                    {capability}
                  </span>
                ))}
              </div>
              <dl className="mt-2 grid grid-cols-2 gap-2 text-[11px] text-tertiary sm:grid-cols-4">
                <div>
                  <dt>Licence</dt>
                  <dd className="text-secondary">
                    {model.licence} ({model.licence_review})
                  </dd>
                </div>
                <div>
                  <dt>VRAM estimate</dt>
                  <dd className="text-secondary">{model.resources.vram_gb_est ?? "—"} GB</dd>
                </div>
                <div>
                  <dt>Active requests</dt>
                  <dd className="text-secondary">{model.active_requests}</dd>
                </div>
                <div>
                  <dt>Runtime</dt>
                  <dd className="text-secondary">{model.runtime_health}</dd>
                </div>
              </dl>
              {model.notes ? <p className="mt-2 text-xs text-secondary">{model.notes}</p> : null}
              <div className="mt-2 flex flex-wrap gap-2">
                <button
                  type="button"
                  className="btn-ghost"
                  onClick={() => void toggle(model)}
                  disabled={busy === model.id}
                >
                  {model.enabled ? "Disable" : "Enable"}
                </button>
                <button
                  type="button"
                  className="btn-ghost"
                  onClick={() => void unload(model)}
                  disabled={busy === model.id}
                >
                  Unload
                </button>
              </div>
            </li>
          ))}
        </ul>
      </section>

      <section className="card p-4">
        <h2 className="panel-title">Inference metrics</h2>
        <p className="text-xs text-secondary">
          p50 and p95 appear after five requests. No prompt or output text is stored.
        </p>
        {metrics && metrics.models.length > 0 ? (
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="text-tertiary">
                <tr>
                  <th className="py-1">Model</th>
                  <th className="py-1">Requests</th>
                  <th className="py-1">Success</th>
                  <th className="py-1">p50</th>
                  <th className="py-1">p95</th>
                </tr>
              </thead>
              <tbody>
                {metrics.models.map((row) => (
                  <tr key={row.model_id} className="border-t border-subtle">
                    <td className="py-1">{row.model_id}</td>
                    <td className="py-1">{row.requests}</td>
                    <td className="py-1">{Math.round(row.success_rate * 100)}%</td>
                    <td className="py-1">{row.p50_ms === null ? "—" : `${row.p50_ms} ms`}</td>
                    <td className="py-1">{row.p95_ms === null ? "—" : `${row.p95_ms} ms`}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="mt-3 text-sm text-tertiary">No inference request has been recorded yet.</p>
        )}
      </section>

      <section className="card p-4">
        <h2 className="panel-title">Recent requests</h2>
        {requests.length === 0 ? (
          <p className="mt-3 text-sm text-tertiary">No request yet.</p>
        ) : (
          <ul className="mt-3 space-y-2 text-xs">
            {requests.map((entry) => (
              <li key={entry.request_id} className="flex flex-wrap items-center justify-between gap-2 border-b border-subtle pb-2">
                <span className="font-mono text-tertiary">{entry.request_id}</span>
                <span>
                  {entry.capability} · {entry.model_id ?? "none"} · {entry.status}
                  {entry.error_code ? ` (${entry.error_code})` : ""}
                </span>
                <span className="text-tertiary">
                  {entry.total_ms.toFixed(0)} ms · {entry.prompt_chars} chars in
                  {entry.is_mock ? " · mock" : ""}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
