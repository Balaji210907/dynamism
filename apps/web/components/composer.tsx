"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { ApiError, api } from "@/lib/api";
import { formatBytes } from "@/lib/format";
import type { Project, StoredFile, Task } from "@/lib/types";

import { FileIcon, LinkIcon, PlusIcon, UploadIcon } from "./icons";
import { PlanPreview } from "./plan-preview";
import { StatusBadge } from "./status-badge";
import { TaskProgress } from "./task-progress";
import { useToast } from "./toast";

const MAX_PROMPT = 200000;

const TONES = ["professional", "formal", "neutral", "conversational", "persuasive"];
const LANGUAGES = [
  ["en", "English"],
  ["hi", "Hindi"],
  ["ta", "Tamil"],
  ["es", "Spanish"],
  ["fr", "French"],
  ["de", "German"],
] as const;
const DETAIL_LEVELS = ["brief", "standard", "detailed"];
const STYLES = ["neutral", "analytical", "executive", "narrative", "instructional"];
const FORMATS = ["markdown", "docx", "pdf", "pptx", "xlsx", "html", "json"];

export function Composer({ initialTask }: { initialTask?: Task } = {}) {
  const { notify } = useToast();
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState<string>(initialTask?.project_id ?? "");
  const [newProjectName, setNewProjectName] = useState("");
  const [title, setTitle] = useState(initialTask?.title ?? "");
  const [objective, setObjective] = useState(initialTask?.objective ?? "");
  const [prompt, setPrompt] = useState(
    initialTask?.inputs.find((item) => item.kind === "prompt")?.text ?? "",
  );
  const [urls, setUrls] = useState<string[]>([]);
  const [urlDraft, setUrlDraft] = useState("");
  const [files, setFiles] = useState<StoredFile[]>([]);
  const [audience, setAudience] = useState(initialTask?.audience ?? "");
  const [tone, setTone] = useState(initialTask?.tone ?? "professional");
  const [language, setLanguage] = useState(initialTask?.language ?? "en");
  const [detailLevel, setDetailLevel] = useState(initialTask?.detail_level ?? "standard");
  const [style, setStyle] = useState(initialTask?.style ?? "neutral");
  const [outputFormat, setOutputFormat] = useState(initialTask?.output_format ?? "markdown");
  const [busy, setBusy] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [task, setTask] = useState<Task | null>(initialTask ?? null);

  useEffect(() => {
    let active = true;
    api
      .listProjects()
      .then((result) => {
        if (!active) return;
        setProjects(result.items);
        if (!projectId && result.items.length > 0) setProjectId(result.items[0].id);
      })
      .catch(() => {
        if (active) setError("Cannot load projects. The API may be offline.");
      });
    return () => {
      active = false;
    };
    // Intentionally load once on mount.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const inputCount = (prompt.trim() ? 1 : 0) + urls.length + files.length;

  const effectiveTitle = useMemo(() => {
    if (title.trim()) return title.trim();
    const firstLine = prompt.trim().split("\n")[0] ?? "";
    return firstLine.slice(0, 80) || "Untitled task";
  }, [title, prompt]);

  const addUrl = () => {
    const value = urlDraft.trim();
    if (!value) return;
    if (!/^https?:\/\//i.test(value)) {
      setFieldErrors((current) => ({ ...current, urls: "Only http:// and https:// URLs are accepted." }));
      return;
    }
    setFieldErrors((current) => ({ ...current, urls: "" }));
    setUrls((current) => [...current, value]);
    setUrlDraft("");
  };

  const upload = async (fileList: FileList | null) => {
    if (!fileList || fileList.length === 0) return;
    setUploading(true);
    setError(null);
    try {
      for (const file of Array.from(fileList)) {
        const stored = await api.upload(file, projectId || undefined);
        setFiles((current) => [...current, stored]);
        notify(`${stored.filename} staged and hashed.`, "success");
      }
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const createProject = async () => {
    if (!newProjectName.trim()) return;
    try {
      const project = await api.createProject(newProjectName.trim());
      setProjects((current) => [project, ...current]);
      setProjectId(project.id);
      setNewProjectName("");
      notify("Project created.", "success");
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Could not create the project.");
    }
  };

  const submit = async () => {
    setError(null);
    setFieldErrors({});
    if (!projectId) {
      setError("Choose a project, or create one first.");
      return;
    }
    if (inputCount === 0) {
      setError("Add at least one input: a prompt, a URL or a file.");
      return;
    }
    setBusy(true);
    try {
      const inputs: Parameters<typeof api.createTask>[0]["inputs"] = [];
      if (prompt.trim()) inputs.push({ kind: "prompt", text: prompt.trim() });
      for (const url of urls) inputs.push({ kind: "url", url });
      for (const file of files) {
        inputs.push({
          kind: "file",
          sha256: file.sha256,
          filename: file.filename,
          mime_type: file.mime_type,
          size_bytes: file.size_bytes,
        });
      }
      const created = await api.createTask({
        project_id: projectId,
        title: effectiveTitle,
        objective,
        audience,
        tone,
        language,
        detail_level: detailLevel,
        style,
        output_format: outputFormat,
        inputs,
      });
      setTask(created);
      notify("Task created. Review the plan, then start preparation.", "success");
    } catch (cause) {
      if (cause instanceof ApiError) {
        setError(cause.message);
        setFieldErrors(Object.fromEntries(cause.fields.map((item) => [item.field, item.reason])));
      } else {
        setError("The task could not be created.");
      }
    } finally {
      setBusy(false);
    }
  };

  const start = async () => {
    if (!task) return;
    setBusy(true);
    try {
      await api.startTask(task.id);
      const fresh = await api.getTask(task.id);
      setTask(fresh);
      notify("Preparation queued. A worker must be running to execute it.", "info");
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "The task could not be started.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_360px]">
      <section className="card p-5" aria-labelledby="composer-heading">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 id="composer-heading" className="panel-title">
              Task inputs
            </h2>
            <p className="text-xs text-secondary">
              Mix prompts, URLs and files. Each source is ingested, extracted and traceable.
            </p>
          </div>
          <span className="chip border border-subtle text-tertiary">{inputCount} input(s)</span>
        </div>

        <div className="mt-4 grid gap-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="label" htmlFor="project">
                Project
              </label>
              <div className="mt-1 flex gap-2">
                <select
                  id="project"
                  className="field mt-0"
                  value={projectId}
                  onChange={(event) => setProjectId(event.target.value)}
                >
                  <option value="">Select a project…</option>
                  {projects.map((project) => (
                    <option key={project.id} value={project.id}>
                      {project.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="mt-2 flex gap-2">
                <input
                  className="field mt-0"
                  placeholder="New project name"
                  value={newProjectName}
                  onChange={(event) => setNewProjectName(event.target.value)}
                  aria-label="New project name"
                />
                <button type="button" className="btn-secondary shrink-0" onClick={createProject}>
                  <PlusIcon size={16} />
                  Add
                </button>
              </div>
            </div>
            <div>
              <label className="label" htmlFor="title">
                Task title
              </label>
              <input
                id="title"
                className="field"
                value={title}
                placeholder="Quarterly board summary"
                onChange={(event) => setTitle(event.target.value)}
                maxLength={200}
              />
              <label className="label mt-3" htmlFor="objective">
                Objective
              </label>
              <input
                id="objective"
                className="field"
                value={objective}
                placeholder="What must this task achieve?"
                onChange={(event) => setObjective(event.target.value)}
                maxLength={8000}
              />
            </div>
          </div>

          <div>
            <label className="label" htmlFor="prompt">
              Prompt
            </label>
            <textarea
              id="prompt"
              className="field min-h-[120px] resize-y"
              value={prompt}
              placeholder="Describe the material and what you need. You can also attach files or URLs."
              onChange={(event) => setPrompt(event.target.value)}
              maxLength={MAX_PROMPT}
              aria-describedby="prompt-count"
            />
            <div className="mt-1 flex justify-between text-xs text-tertiary" id="prompt-count">
              <span>Saved exactly as you submit it.</span>
              <span>
                {prompt.length} / {MAX_PROMPT}
              </span>
            </div>
          </div>

          <div>
            <span className="label">URLs</span>
            <div className="mt-1 flex gap-2">
              <input
                className="field mt-0"
                placeholder="https://example.com/report"
                value={urlDraft}
                onChange={(event) => setUrlDraft(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter") {
                    event.preventDefault();
                    addUrl();
                  }
                }}
                aria-label="URL to add"
              />
              <button type="button" className="btn-secondary shrink-0" onClick={addUrl}>
                <LinkIcon size={16} />
                Add
              </button>
            </div>
            {fieldErrors.urls ? <p className="mt-1 text-xs text-[var(--danger)]">{fieldErrors.urls}</p> : null}
            {urls.length > 0 ? (
              <ul className="mt-2 flex flex-col gap-1">
                {urls.map((url) => (
                  <li key={url} className="flex items-center justify-between gap-2 rounded-control border border-subtle px-2 py-1 text-xs">
                    <span className="truncate font-mono">{url}</span>
                    <button
                      type="button"
                      className="text-tertiary hover:text-[var(--danger)]"
                      onClick={() => setUrls((current) => current.filter((item) => item !== url))}
                      aria-label={`Remove ${url}`}
                    >
                      Remove
                    </button>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-1 text-xs text-tertiary">
                URLs are checked against the SSRF policy and fetched securely when the task starts.
              </p>
            )}
          </div>

          <div>
            <span className="label">Files</span>
            <label className="mt-1 flex cursor-pointer items-center justify-between gap-3 rounded-control border border-dashed border-strong px-3 py-3 text-sm hover:bg-[var(--bg-canvas)]">
              <span className="flex items-center gap-2 text-secondary">
                <UploadIcon size={18} />
                {uploading ? "Uploading…" : "Choose files to stage"}
              </span>
              <span className="text-xs text-tertiary">PDF, DOCX, PPTX, XLSX, MD, TXT, CSV, images</span>
              <input
                type="file"
                className="sr-only"
                multiple
                onChange={(event) => {
                  void upload(event.target.files);
                  event.target.value = "";
                }}
                disabled={uploading}
              />
            </label>
            {files.length > 0 ? (
              <ul className="mt-2 flex flex-col gap-1">
                {files.map((file) => (
                  <li
                    key={file.sha256}
                    className="flex items-center justify-between gap-2 rounded-control border border-subtle px-2 py-1 text-xs"
                  >
                    <span className="flex min-w-0 items-center gap-2">
                      <FileIcon size={14} />
                      <span className="truncate">{file.filename}</span>
                      <span className="text-tertiary">{formatBytes(file.size_bytes)}</span>
                      <span className="font-mono text-tertiary">{file.sha256.slice(0, 10)}…</span>
                    </span>
                    <button
                      type="button"
                      className="text-tertiary hover:text-[var(--danger)]"
                      onClick={() => setFiles((current) => current.filter((item) => item.sha256 !== file.sha256))}
                      aria-label={`Remove ${file.filename}`}
                    >
                      Remove
                    </button>
                  </li>
                ))}
              </ul>
            ) : null}
          </div>

          <fieldset className="grid gap-3 sm:grid-cols-2">
            <legend className="label mb-1">Audience and style</legend>
            <div>
              <label className="label" htmlFor="audience">
                Audience
              </label>
              <input
                id="audience"
                className="field"
                value={audience}
                placeholder="Board of directors"
                onChange={(event) => setAudience(event.target.value)}
                maxLength={120}
              />
            </div>
            <div>
              <label className="label" htmlFor="tone">
                Tone
              </label>
              <select id="tone" className="field" value={tone} onChange={(event) => setTone(event.target.value)}>
                {TONES.map((value) => (
                  <option key={value} value={value}>
                    {value}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="label" htmlFor="language">
                Language
              </label>
              <select
                id="language"
                className="field"
                value={language}
                onChange={(event) => setLanguage(event.target.value)}
              >
                {LANGUAGES.map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="label" htmlFor="detail">
                Detail
              </label>
              <select
                id="detail"
                className="field"
                value={detailLevel}
                onChange={(event) => setDetailLevel(event.target.value)}
              >
                {DETAIL_LEVELS.map((value) => (
                  <option key={value} value={value}>
                    {value}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="label" htmlFor="style">
                Style
              </label>
              <select id="style" className="field" value={style} onChange={(event) => setStyle(event.target.value)}>
                {STYLES.map((value) => (
                  <option key={value} value={value}>
                    {value}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="label" htmlFor="format">
                Output format
              </label>
              <select
                id="format"
                className="field"
                value={outputFormat}
                onChange={(event) => setOutputFormat(event.target.value)}
              >
                {FORMATS.map((value) => (
                  <option key={value} value={value}>
                    {value}
                  </option>
                ))}
              </select>
            </div>
          </fieldset>

          {error ? (
            <div role="alert" className="rounded-control border border-[var(--danger)] px-3 py-2 text-sm text-[var(--danger)]">
              {error}
            </div>
          ) : null}

          <div className="flex flex-wrap items-center gap-2">
            <button type="button" className="btn-primary" onClick={submit} disabled={busy || uploading}>
              {task ? "Create another task" : "Create task"}
            </button>
            {task ? (
              <>
                <button type="button" className="btn-secondary" onClick={start} disabled={busy}>
                  Start preparation
                </button>
                <Link href={`/tasks/${task.id}`} className="btn-ghost">
                  Open task
                </Link>
              </>
            ) : null}
            <span className="ml-auto text-xs text-tertiary">Ingestion prepares sources; generation comes in a later phase.</span>
          </div>
        </div>
      </section>

      <aside className="flex flex-col gap-4">
        <section className="card p-4" aria-labelledby="plan-heading">
          <div className="flex items-center justify-between">
            <h2 id="plan-heading" className="panel-title">
              Plan preview
            </h2>
            {task ? <StatusBadge status={task.status} /> : null}
          </div>
          <p className="mb-3 mt-1 text-xs text-secondary">
            The plan is deterministic. Stages marked planned do not run yet.
          </p>
          {task ? (
            <PlanPreview stages={task.plan} />
          ) : (
            <p className="text-sm text-tertiary">Create the task to see its execution plan.</p>
          )}
        </section>

        <section className="card p-4" aria-labelledby="progress-heading">
          <h2 id="progress-heading" className="panel-title">
            Execution progress
          </h2>
          <p className="mb-3 mt-1 text-xs text-secondary">
            Live events over Server-Sent Events. A worker must be running.
          </p>
          {task ? (
            <TaskProgress task={task} onTaskUpdate={setTask} />
          ) : (
            <p className="text-sm text-tertiary">No task yet.</p>
          )}
        </section>

        <section className="card p-4" aria-labelledby="output-heading">
          <h2 id="output-heading" className="panel-title">
            Output preview
          </h2>
          <div className="mt-2 rounded-control border border-dashed border-strong px-3 py-6 text-center">
            <p className="text-sm font-medium text-primary">No output exists</p>
            <p className="mt-1 text-xs text-secondary">
              Deliverable generation starts in Phase 09. This panel will never show placeholder results.
            </p>
          </div>
        </section>
      </aside>
    </div>
  );
}
