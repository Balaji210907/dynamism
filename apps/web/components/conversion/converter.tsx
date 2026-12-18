"use client";

import { useCallback, useEffect, useState } from "react";

import { ApiError, api } from "@/lib/api";
import type { ConversionRecord, Project } from "@/lib/types";

import { useToast } from "../toast";

interface Capabilities {
  sources: { format: string; label: string; category: string; targets: string[] }[];
  targets: string[];
  pairs: number;
  uses_model: boolean;
  limitations: string[];
  note: string;
}

export function Converter() {
  const { notify } = useToast();
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState("");
  const [capabilities, setCapabilities] = useState<Capabilities | null>(null);
  const [mode, setMode] = useState<"file" | "text">("file");
  const [file, setFile] = useState<File | null>(null);
  const [text, setText] = useState("");
  const [title, setTitle] = useState("");
  const [targets, setTargets] = useState<string[]>(["pdf"]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [results, setResults] = useState<ConversionRecord[]>([]);

  const load = useCallback(async () => {
    try {
      const [projectsResult, caps, history] = await Promise.all([
        api.listProjects(),
        api.conversionCapabilities(),
        api.listConversions(),
      ]);
      setProjects(projectsResult.items);
      setCapabilities(caps);
      setResults(history.items.filter((item) => item.status === "CONVERTED"));
      setProjectId((current) => current || projectsResult.items[0]?.id || "");
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Could not load conversion capabilities.");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const toggleTarget = (format: string) => {
    setTargets((current) =>
      current.includes(format) ? current.filter((item) => item !== format) : [...current, format],
    );
  };

  const convert = async () => {
    if (!projectId) {
      notify("Select a project first.", "danger");
      return;
    }
    if (targets.length === 0) {
      notify("Choose at least one output format.", "danger");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      if (mode === "file") {
        if (!file) {
          notify("Choose a file to convert.", "danger");
          return;
        }
        const uploaded = await api.uploadFile(file, projectId, undefined, undefined);
        const result = await api.createConversion({
          project_id: projectId,
          sha256: uploaded.sha256,
          filename: file.name,
          title: title || undefined,
          targets,
        });
        setResults((current) => [...result.items, ...current]);
        notify(`Converted into ${result.items.filter((item) => item.status === "CONVERTED").length} file(s).`);
      } else {
        const result = await api.createConversion({
          project_id: projectId,
          text,
          filename: "text.txt",
          title: title || undefined,
          targets,
        });
        setResults((current) => [...result.items, ...current]);
        notify(`Converted text into ${result.items.filter((item) => item.status === "CONVERTED").length} file(s).`);
      }
    } catch (cause) {
      const message = cause instanceof ApiError ? cause.message : "The conversion failed.";
      setError(message);
      notify(message, "danger");
    } finally {
      setBusy(false);
    }
  };

  const download = async (record: ConversionRecord) => {
    try {
      await api.downloadConversion(record.id);
    } catch (cause) {
      notify(cause instanceof ApiError ? cause.message : "Download failed.", "danger");
    }
  };

  const targetsForSource = (sourceFormat: string) =>
    capabilities?.sources.find((item) => item.format === sourceFormat)?.targets ?? capabilities?.targets ?? [];

  return (
    <div className="grid gap-4 lg:grid-cols-[1.1fr_0.9fr]">
      <section className="card space-y-4 p-5">
        <div>
          <h2 className="panel-title">Deterministic file conversion</h2>
          <p className="mt-1 text-xs text-secondary">
            Convert a document, spreadsheet, presentation or text into another real file format. No AI model is used.
            Every output is reopened and validated before download.
          </p>
        </div>
        {error ? <p className="rounded-lg border border-[color-mix(in_srgb,var(--danger)_40%,transparent)] p-3 text-xs text-[var(--danger)]">{error}</p> : null}
        <label className="block text-xs font-semibold text-secondary">
          Project
          <select className="input mt-1 w-full" value={projectId} onChange={(event) => setProjectId(event.target.value)}>
            {projects.map((project) => (
              <option key={project.id} value={project.id}>
                {project.name}
              </option>
            ))}
          </select>
        </label>
        <div className="flex gap-2">
          <button type="button" className={mode === "file" ? "btn-primary" : "btn-ghost"} onClick={() => setMode("file")}>
            Upload file
          </button>
          <button type="button" className={mode === "text" ? "btn-primary" : "btn-ghost"} onClick={() => setMode("text")}>
            Enter text
          </button>
        </div>
        {mode === "file" ? (
          <label className="block text-xs font-semibold text-secondary">
            Source file
            <input
              type="file"
              className="mt-1 block w-full text-xs"
              onChange={(event) => setFile(event.target.files?.[0] ?? null)}
            />
          </label>
        ) : (
          <label className="block text-xs font-semibold text-secondary">
            Source text
            <textarea
              className="input mt-1 h-32 w-full"
              value={text}
              onChange={(event) => setText(event.target.value)}
              placeholder="Paste or type the text to convert."
            />
          </label>
        )}
        <label className="block text-xs font-semibold text-secondary">
          Document title (optional)
          <input className="input mt-1 w-full" value={title} onChange={(event) => setTitle(event.target.value)} />
        </label>
        <div>
          <p className="text-xs font-semibold text-secondary">Output formats</p>
          <div className="mt-2 flex flex-wrap gap-2">
            {(capabilities?.targets ?? []).map((format) => (
              <button
                key={format}
                type="button"
                onClick={() => toggleTarget(format)}
                className={targets.includes(format) ? "btn-primary !px-3 !py-1 text-xs" : "btn-ghost !px-3 !py-1 text-xs"}
                aria-pressed={targets.includes(format)}
              >
                {format.toUpperCase()}
              </button>
            ))}
          </div>
        </div>
        <button type="button" className="btn-primary" onClick={convert} disabled={busy}>
          {busy ? "Converting…" : "Convert and validate"}
        </button>
        {capabilities ? (
          <div className="rounded-lg border border-subtle p-3 text-[11px] text-secondary">
            <p className="font-semibold text-primary">{capabilities.pairs} supported source → output pairs</p>
            <ul className="mt-1 list-disc pl-4">
              {capabilities.limitations.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
        ) : null}
      </section>
      <section className="card space-y-3 p-5">
        <h2 className="panel-title">Converted files</h2>
        {results.length === 0 ? (
          <p className="text-xs text-secondary">No conversions yet. Converted files appear here with validation and download.</p>
        ) : (
          results.map((record) => (
            <article key={record.id} className="rounded-xl border border-subtle p-3 text-xs">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="font-semibold text-primary">{record.filename}</p>
                  <p className="text-secondary">
                    {record.source_format.toUpperCase()} → {record.target_format.toUpperCase()} ·{" "}
                    {record.size_bytes.toLocaleString()} bytes · {record.status}
                  </p>
                </div>
                {record.download_url ? (
                  <button type="button" className="btn-ghost !px-3 !py-1 text-xs" onClick={() => download(record)}>
                    Download
                  </button>
                ) : null}
              </div>
              <p className="mt-1 text-[11px] text-tertiary">
                Validation: {record.validation.valid ? "passed" : "failed"} — {record.validation.method ?? "renderer check"}
              </p>
            </article>
          ))
        )}
      </section>
    </div>
  );
}
