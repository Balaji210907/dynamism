"use client";

import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";

import { ApiError, api } from "@/lib/api";
import { formatBytes, formatCount } from "@/lib/format";
import type { Project, StoredFile, UploadLimits } from "@/lib/types";

import {
  AlertIcon,
  ArrowRightIcon,
  BarChartIcon,
  BoltIcon,
  CheckCircleIcon,
  ChevronIcon,
  FileIcon,
  FileTextIcon,
  GlobeIcon,
  LayersIcon,
  LinkIcon,
  PresentationIcon,
  SparklesIcon,
  UploadIcon,
} from "../icons";
import { useToast } from "../toast";

type Tab = "quick" | "files" | "urls" | "text";
type TextRole = "instruction" | "source";

interface UploadItem {
  key: string;
  file: File;
  progress: number;
  status: "queued" | "uploading" | "stored" | "error";
  stored?: StoredFile;
  error?: string;
  controller?: AbortController;
}

interface UrlItem {
  key: string;
  url: string;
  status: "checking" | "ok" | "error";
  detail?: string;
  host?: string;
}

const TABS: { id: Tab; label: string; icon: (props: { size?: number }) => React.ReactElement }[] = [
  { id: "quick", label: "Quick Input", icon: BoltIcon },
  { id: "files", label: "Files", icon: FileTextIcon },
  { id: "urls", label: "URLs", icon: GlobeIcon },
  { id: "text", label: "Text Prompt", icon: LayersIcon },
];

const AUDIENCES = ["General", "Executive", "Board", "Technical", "Academic", "Customers"];
const TONES = [
  ["professional", "Professional"],
  ["formal", "Formal"],
  ["neutral", "Neutral"],
  ["conversational", "Conversational"],
  ["persuasive", "Persuasive"],
] as const;
const LANGUAGES = [
  ["en", "English"],
  ["hi", "Hindi"],
  ["ta", "Tamil"],
  ["es", "Spanish"],
  ["fr", "French"],
  ["de", "German"],
] as const;

const POPULAR = [
  { label: "Summarise this PDF.", icon: FileTextIcon, prompt: "Summarise the attached PDF into a concise, evidence-based briefing." },
  { label: "Create a presentation.", icon: PresentationIcon, prompt: "Create a professional presentation that explains the key findings clearly." },
  { label: "Compare these sources.", icon: LayersIcon, prompt: "Compare these sources and highlight agreements, conflicts and gaps." },
  { label: "Generate a report.", icon: BarChartIcon, prompt: "Generate a structured report with an executive summary and next steps." },
];

function newKey(): string {
  return typeof crypto !== "undefined" && "randomUUID" in crypto ? crypto.randomUUID() : `${Date.now()}-${Math.random()}`;
}

export function ComposerCard() {
  const router = useRouter();
  const { notify } = useToast();
  const [tab, setTab] = useState<Tab>("quick");
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState("");
  const [prompt, setPrompt] = useState("");
  const [textRole, setTextRole] = useState<TextRole>("instruction");
  const [urls, setUrls] = useState<UrlItem[]>([]);
  const [urlDraft, setUrlDraft] = useState("");
  const [uploads, setUploads] = useState<UploadItem[]>([]);
  const [limits, setLimits] = useState<UploadLimits | null>(null);
  const [audience, setAudience] = useState("General");
  const [tone, setTone] = useState("professional");
  const [language, setLanguage] = useState("en");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const promptRef = useRef<HTMLTextAreaElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    let active = true;
    api
      .listProjects()
      .then((result) => {
        if (!active) return;
        setProjects(result.items);
        if (result.items[0]) setProjectId(result.items[0].id);
      })
      .catch(() => {
        if (active) setError("Cannot load projects. The API may be offline.");
      });
    api
      .uploadLimits()
      .then((result) => {
        if (active) setLimits(result);
      })
      .catch(() => {
        if (active) setLimits(null);
      });
    return () => {
      active = false;
    };
  }, []);

  const storedFiles = useMemo(
    () => uploads.filter((item) => item.status === "stored" && item.stored).map((item) => item.stored as StoredFile),
    [uploads],
  );
  const uploading = uploads.some((item) => item.status === "queued" || item.status === "uploading");
  const checkingUrls = urls.some((item) => item.status === "checking");
  const blockedUrls = urls.filter((item) => item.status === "error");
  const sourceCount = (prompt.trim() ? 1 : 0) + urls.length + uploads.length;

  const updateUpload = (key: string, patch: Partial<UploadItem>) => {
    setUploads((current) => current.map((item) => (item.key === key ? { ...item, ...patch } : item)));
  };

  const uploadOne = async (item: UploadItem) => {
    const controller = new AbortController();
    updateUpload(item.key, { status: "uploading", progress: 0, error: undefined, controller });
    try {
      const stored = await api.uploadFile(
        item.file,
        projectId || undefined,
        (percent) => updateUpload(item.key, { progress: percent }),
        controller.signal,
      );
      updateUpload(item.key, { status: "stored", progress: 100, stored, controller: undefined });
      notify(`${stored.filename} staged and signature-checked.`, "success");
    } catch (cause) {
      if (cause instanceof DOMException && cause.name === "AbortError") return;
      updateUpload(item.key, {
        status: "error",
        controller: undefined,
        error: cause instanceof ApiError ? cause.message : "Upload failed.",
      });
    }
  };

  const addFiles = async (list: FileList | File[] | null) => {
    if (!list) return;
    const incoming = Array.from(list);
    if (incoming.length === 0) return;
    const limit = limits?.max_files_per_task ?? 30;
    if (uploads.length + incoming.length > limit) {
      setError(`A task accepts at most ${limit} files.`);
      return;
    }
    setError(null);
    const items: UploadItem[] = incoming.map((file) => ({ key: newKey(), file, progress: 0, status: "queued" }));
    setUploads((current) => [...current, ...items]);
    for (const item of items) {
      await uploadOne(item);
    }
  };

  const removeUpload = (key: string) => {
    const target = uploads.find((item) => item.key === key);
    target?.controller?.abort();
    setUploads((current) => current.filter((item) => item.key !== key));
  };

  const retryUpload = (key: string) => {
    const target = uploads.find((item) => item.key === key);
    if (target) void uploadOne(target);
  };

  const addUrl = async () => {
    const value = urlDraft.trim();
    if (!value) return;
    if (!/^https?:\/\//i.test(value)) {
      setError("Only http:// and https:// URLs are accepted.");
      return;
    }
    const limit = limits?.max_urls_per_task ?? 20;
    if (urls.length >= limit) {
      setError(`A task accepts at most ${limit} URLs.`);
      return;
    }
    setError(null);
    const key = newKey();
    setUrls((current) => [...current, { key, url: value, status: "checking" }]);
    setUrlDraft("");
    try {
      const result = await api.checkUrl(value);
      setUrls((current) =>
        current.map((item) =>
          item.key === key
            ? {
                ...item,
                status: result.ok ? "ok" : "error",
                detail: result.ok ? result.note : result.detail,
                host: result.host,
              }
            : item,
        ),
      );
    } catch (cause) {
      setUrls((current) =>
        current.map((item) =>
          item.key === key
            ? { ...item, status: "error", detail: cause instanceof ApiError ? cause.message : "URL check failed." }
            : item,
        ),
      );
    }
  };

  const addProject = async () => {
    try {
      const project = await api.createProject("New project");
      setProjects((current) => [project, ...current]);
      setProjectId(project.id);
      notify("Project created.", "success");
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Could not create a project.");
    }
  };

  const template = (text: string) => {
    setTab("quick");
    setPrompt(text);
    window.setTimeout(() => promptRef.current?.focus(), 0);
  };

  const submit = async () => {
    setError(null);
    if (!projectId) {
      setError("Choose a project first. Use + New project to create one.");
      return;
    }
    if (uploading) {
      setError("Wait for every upload to finish, or remove the failed ones.");
      return;
    }
    if (checkingUrls) {
      setError("Wait for the URL checks to finish.");
      return;
    }
    if (blockedUrls.length > 0) {
      setError("Remove the blocked URLs before starting. Network access is limited by security policy.");
      return;
    }
    if (!prompt.trim() && uploads.length === 0 && urls.length === 0) {
      setError("Add at least one input: a prompt, a URL or a file.");
      return;
    }
    setBusy(true);
    try {
      const inputs: Parameters<typeof api.createTask>[0]["inputs"] = [];
      if (prompt.trim()) inputs.push({ kind: "prompt", text: prompt.trim(), text_role: textRole });
      for (const item of urls) inputs.push({ kind: "url", url: item.url });
      for (const file of storedFiles) {
        inputs.push({
          kind: "file",
          sha256: file.sha256,
          filename: file.filename,
          mime_type: file.mime_type,
          size_bytes: file.size_bytes,
        });
      }
      const titleSource =
        prompt.trim().split("\n")[0] || storedFiles[0]?.filename || urls[0]?.url || "Untitled task";
      const created = await api.createTask({
        project_id: projectId,
        title: titleSource.slice(0, 80),
        objective: "",
        audience,
        tone,
        language,
        detail_level: "standard",
        style: "neutral",
        output_format: "markdown",
        inputs,
      });
      notify("Task created. Starting ingestion.", "success");
      try {
        await api.startTask(created.id);
      } catch {
        // The task page can start it again if the worker is not ready.
      }
      router.push(`/tasks/${created.id}`);
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "The task could not be created.");
      setBusy(false);
    }
  };

  return (
    <section className="card min-w-0 p-4 sm:p-5" aria-labelledby="create-task-heading">
      <div className="flex items-start gap-3">
        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-[#2684ff] to-[#155eef] text-white shadow-brand">
          <BoltIcon size={21} />
        </span>
        <div className="min-w-0">
          <h2 id="create-task-heading" className="text-[21px] font-bold tracking-[-0.015em] text-primary">
            Create Your Task
          </h2>
          <p className="mt-0.5 text-[13.5px] text-secondary">
            Upload files, add URLs or paste text. Every source keeps its identity and provenance.
          </p>
        </div>
      </div>

      <div
        className="mt-4 flex w-fit max-w-full gap-1 overflow-x-auto rounded-xl bg-[var(--bg-canvas)] p-1 scrollbar-hide"
        role="tablist"
        aria-label="Input mode"
      >
        {TABS.map((item) => {
          const Icon = item.icon;
          const active = tab === item.id;
          return (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setTab(item.id)}
              className={`relative flex shrink-0 items-center gap-2 rounded-lg px-3.5 py-1.5 text-[12.5px] font-medium transition-colors ${
                active
                  ? "bg-surface text-[var(--accent)] shadow-[0_1px_3px_rgba(16,42,85,0.12)]"
                  : "text-secondary hover:text-primary"
              }`}
            >
              <Icon size={16} />
              {item.label}
              {active ? (
                <span className="absolute inset-x-2 bottom-0 h-[2px] rounded-full bg-[var(--accent)]" />
              ) : null}
            </button>
          );
        })}
      </div>

      <div className="mt-2.5 rounded-xl border border-line bg-surface px-4 py-3">
        {tab === "quick" || tab === "text" ? (
          <div className="flex gap-2.5">
            <SparklesIcon size={19} className="mt-0.5 shrink-0 text-[#2684ff]" />
            <div className="min-w-0 flex-1">
              <div className="relative">
                {!prompt ? (
                  <div aria-hidden className="pointer-events-none absolute inset-0 flex flex-col gap-1">
                    <span className="text-[13.5px] font-medium text-[var(--text-secondary)]">Try something like...</span>
                    <span className="text-[13px] text-[var(--text-tertiary)]">
                      &ldquo;Convert these research papers into a technical report and presentation&rdquo;
                    </span>
                  </div>
                ) : null}
                <textarea
                  ref={promptRef}
                  value={prompt}
                  onChange={(event) => setPrompt(event.target.value)}
                  aria-label="Task text"
                  className={`relative z-[1] block w-full resize-none bg-transparent text-[13.5px] leading-relaxed text-primary outline-none ${
                    tab === "text" ? "min-h-[132px]" : "min-h-[64px]"
                  }`}
                  maxLength={limits?.max_text_chars ?? 200000}
                />
              </div>
              <div className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-subtle pt-2">
                <div className="flex items-center gap-1.5" role="group" aria-label="Text role">
                  {(
                    [
                      ["instruction", "Instruction"],
                      ["source", "Source content"],
                    ] as const
                  ).map(([value, label]) => (
                    <button
                      key={value}
                      type="button"
                      aria-pressed={textRole === value}
                      onClick={() => setTextRole(value)}
                      className={`rounded-md px-2 py-0.5 text-[11px] font-medium ${
                        textRole === value
                          ? "bg-[var(--accent-subtle)] text-[var(--accent)]"
                          : "text-tertiary hover:text-primary"
                      }`}
                    >
                      {label}
                    </button>
                  ))}
                </div>
                <span className="text-[10.5px] text-tertiary">
                  {formatCount(prompt.length)} / {formatCount(limits?.max_text_chars ?? 200000)}
                </span>
              </div>
            </div>
          </div>
        ) : null}

        {tab === "files" ? (
          <div>
            <div
              onDragOver={(event) => {
                event.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={(event) => {
                event.preventDefault();
                setDragging(false);
                void addFiles(event.dataTransfer.files);
              }}
              className={`flex w-full flex-col items-center justify-center gap-2 rounded-lg border border-dashed px-4 py-6 text-center transition-colors ${
                dragging ? "border-[var(--accent)] bg-[var(--accent-subtle)]" : "border-[var(--border-strong)] bg-[var(--bg-canvas)]"
              }`}
            >
              <UploadIcon size={22} className="text-[#2684ff]" />
              <button type="button" onClick={() => fileRef.current?.click()} className="text-[13px] font-medium text-primary">
                {uploading ? "Uploading…" : "Drop files here, or choose files"}
              </button>
              <span className="text-[11px] text-tertiary">
                {limits
                  ? `Up to ${limits.max_file_mb} MB per file · ${limits.max_files_per_task} files per task`
                  : "PDF, DOCX, XLSX, PPTX, CSV, JSON, HTML, images, audio, video and ZIP"}
              </span>
            </div>
            <input
              ref={fileRef}
              type="file"
              multiple
              className="sr-only"
              onChange={(event) => {
                void addFiles(event.target.files);
                event.target.value = "";
              }}
              disabled={uploading}
            />
            {uploads.length > 0 ? (
              <ul className="mt-2 flex flex-col gap-1.5">
                {uploads.map((item) => {
                  const duplicate =
                    item.stored && uploads.filter((other) => other.stored?.sha256 === item.stored?.sha256).length > 1;
                  return (
                    <li key={item.key} className="rounded-lg bg-[var(--bg-canvas)] px-3 py-2 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="flex min-w-0 items-center gap-2">
                          <FileIcon size={14} className="shrink-0 text-[#2684ff]" />
                          <span className="truncate">{item.file.name}</span>
                          <span className="shrink-0 text-tertiary">{formatBytes(item.file.size)}</span>
                          {item.stored?.format_label ? (
                            <span className="chip border border-subtle text-tertiary">{item.stored.format_label}</span>
                          ) : null}
                          {duplicate ? <span className="chip bg-[var(--tile-lavender)] text-[var(--restricted)]">Duplicate</span> : null}
                        </span>
                        <span className="flex shrink-0 items-center gap-2">
                          {item.status === "error" ? (
                            <button type="button" onClick={() => retryUpload(item.key)} className="text-[var(--accent)]">
                              Retry
                            </button>
                          ) : null}
                          <button
                            type="button"
                            className="text-tertiary hover:text-[var(--danger)]"
                            onClick={() => removeUpload(item.key)}
                          >
                            Remove
                          </button>
                        </span>
                      </div>
                      {item.status === "uploading" || item.status === "queued" ? (
                        <div className="mt-1.5 h-1 w-full overflow-hidden rounded-full bg-[var(--border-subtle)]">
                          <div
                            className="h-full rounded-full bg-[var(--accent)] transition-[width]"
                            style={{ width: `${item.progress}%` }}
                          />
                        </div>
                      ) : null}
                      {item.error ? <p className="mt-1 text-[11px] text-[var(--danger)]">{item.error}</p> : null}
                      {item.status === "stored" ? (
                        <p className="mt-1 text-[10.5px] text-tertiary">
                          SHA-256 {item.stored?.sha256.slice(0, 12)}… · stored and signature-checked
                        </p>
                      ) : null}
                    </li>
                  );
                })}
              </ul>
            ) : null}
          </div>
        ) : null}

        {tab === "urls" ? (
          <div>
            <div className="flex gap-2">
              <div className="relative flex-1">
                <LinkIcon size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-tertiary" />
                <input
                  value={urlDraft}
                  onChange={(event) => setUrlDraft(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") {
                      event.preventDefault();
                      void addUrl();
                    }
                  }}
                  placeholder="https://example.com/report"
                  aria-label="URL to add"
                  className="h-10 w-full rounded-lg border border-line bg-surface pl-9 pr-3 text-[13px] text-primary outline-none placeholder:text-tertiary"
                />
              </div>
              <button type="button" onClick={() => void addUrl()} className="btn-secondary h-10">
                Add
              </button>
            </div>
            <p className="mt-2 text-[11px] text-tertiary">
              Each URL is checked against the SSRF policy before it is added. Content is fetched only when the task starts.
            </p>
            {urls.length > 0 ? (
              <ul className="mt-2 flex flex-col gap-1.5">
                {urls.map((item) => (
                  <li key={item.key} className="rounded-lg bg-[var(--bg-canvas)] px-3 py-2 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="flex min-w-0 items-center gap-2">
                        {item.status === "ok" ? (
                          <CheckCircleIcon size={14} className="shrink-0 text-[var(--success)]" />
                        ) : item.status === "error" ? (
                          <AlertIcon size={14} className="shrink-0 text-[var(--danger)]" />
                        ) : (
                          <GlobeIcon size={14} className="shrink-0 text-[var(--accent)]" />
                        )}
                        <span className="truncate font-mono">{item.url}</span>
                        <span className="shrink-0 text-tertiary">
                          {item.status === "checking" ? "Checking…" : item.status === "ok" ? "Public address OK" : "Blocked"}
                        </span>
                      </span>
                      <button
                        type="button"
                        className="shrink-0 text-tertiary hover:text-[var(--danger)]"
                        onClick={() => setUrls((current) => current.filter((entry) => entry.key !== item.key))}
                      >
                        Remove
                      </button>
                    </div>
                    {item.detail ? (
                      <p className={`mt-1 text-[10.5px] ${item.status === "error" ? "text-[var(--danger)]" : "text-tertiary"}`}>
                        {item.detail}
                      </p>
                    ) : null}
                  </li>
                ))}
              </ul>
            ) : null}
          </div>
        ) : null}
      </div>

      {sourceCount > 0 ? (
        <div className="mt-2 rounded-xl border border-subtle bg-[var(--bg-canvas)] px-3 py-2">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-tertiary">Sources in this task</p>
          <ul className="mt-1 flex flex-col gap-0.5 text-[11.5px] text-secondary">
            {prompt.trim() ? (
              <li className="flex items-center justify-between gap-2">
                <span className="truncate">
                  {textRole === "instruction" ? "Instruction" : "Source text"}: {prompt.trim().slice(0, 80)}
                </span>
                <span className="shrink-0 text-[var(--success)]">Ready</span>
              </li>
            ) : null}
            {urls.map((item) => (
              <li key={item.key} className="flex items-center justify-between gap-2">
                <span className="truncate font-mono">{item.url}</span>
                <span className={item.status === "error" ? "text-[var(--danger)]" : "text-[var(--accent)]"}>
                  {item.status === "checking" ? "Checking" : item.status === "ok" ? "URL" : "Blocked"}
                </span>
              </li>
            ))}
            {uploads.map((item) => (
              <li key={item.key} className="flex items-center justify-between gap-2">
                <span className="truncate">
                  File: {item.file.name} ({formatBytes(item.file.size)})
                </span>
                <span className={item.status === "error" ? "text-[var(--danger)]" : "text-[var(--accent)]"}>
                  {item.status === "stored" ? "Uploaded" : item.status === "error" ? "Failed" : "Uploading"}
                </span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      <div className="mt-3 grid min-w-0 grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="min-w-0">
          <label className="label" htmlFor="dash-project">
            Project
          </label>
          <div className="relative mt-1">
            <select
              id="dash-project"
              value={projectId}
              onChange={(event) => {
                if (event.target.value === "__new") {
                  void addProject();
                  return;
                }
                setProjectId(event.target.value);
              }}
              className="h-9 w-full appearance-none rounded-lg border border-line bg-surface pl-3 pr-8 text-[12.5px] font-medium text-primary outline-none"
            >
              <option value="">Select Project</option>
              <option value="__new">+ New project</option>
              {projects.map((project) => (
                <option key={project.id} value={project.id}>
                  {project.name}
                </option>
              ))}
            </select>
            <ChevronIcon size={14} className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 rotate-90 text-tertiary" />
          </div>
        </div>
        <div className="min-w-0">
          <label className="label" htmlFor="dash-audience">
            Audience
          </label>
          <div className="relative mt-1">
            <select
              id="dash-audience"
              value={audience}
              onChange={(event) => setAudience(event.target.value)}
              className="h-9 w-full appearance-none rounded-lg border border-line bg-surface pl-3 pr-8 text-[12.5px] font-medium text-primary outline-none"
            >
              {AUDIENCES.map((value) => (
                <option key={value} value={value}>
                  {value}
                </option>
              ))}
            </select>
            <ChevronIcon size={14} className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 rotate-90 text-tertiary" />
          </div>
        </div>
        <div className="min-w-0">
          <label className="label" htmlFor="dash-tone">
            Tone
          </label>
          <div className="relative mt-1">
            <select
              id="dash-tone"
              value={tone}
              onChange={(event) => setTone(event.target.value)}
              className="h-9 w-full appearance-none rounded-lg border border-line bg-surface pl-3 pr-8 text-[12.5px] font-medium text-primary outline-none"
            >
              {TONES.map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
            <ChevronIcon size={14} className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 rotate-90 text-tertiary" />
          </div>
        </div>
        <div className="min-w-0">
          <label className="label" htmlFor="dash-language">
            Language
          </label>
          <div className="relative mt-1">
            <select
              id="dash-language"
              value={language}
              onChange={(event) => setLanguage(event.target.value)}
              className="h-9 w-full appearance-none rounded-lg border border-line bg-surface pl-3 pr-8 text-[12.5px] font-medium text-primary outline-none"
            >
              {LANGUAGES.map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
            <ChevronIcon size={14} className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 rotate-90 text-tertiary" />
          </div>
        </div>
      </div>

      {error ? (
        <p role="alert" className="mt-3 text-[12px] text-[var(--danger)]">
          {error}
        </p>
      ) : null}

      <div className="mt-2.5 flex items-center justify-end gap-2">
        <button
          type="button"
          onClick={() => void submit()}
          disabled={busy || uploading || checkingUrls}
          className="flex h-10 items-center gap-2 rounded-xl bg-gradient-to-r from-[#2684ff] to-[#155eef] px-5 text-[13px] font-semibold text-white shadow-brand transition-transform hover:scale-[1.01] disabled:opacity-60"
        >
          {busy ? "Creating…" : uploading ? "Uploading…" : "Start Transformation"}
          <ArrowRightIcon size={17} />
        </button>
      </div>

      <div className="mt-3 flex items-center gap-3">
        <span className="h-px flex-1 bg-[var(--border-subtle)]" />
        <span className="text-[11px] text-tertiary">Or explore popular tasks</span>
        <span className="h-px flex-1 bg-[var(--border-subtle)]" />
      </div>

      <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-4">
        {POPULAR.map((item) => {
          const Icon = item.icon;
          return (
            <button
              key={item.label}
              type="button"
              onClick={() => template(item.prompt)}
              className="flex min-w-0 items-center gap-2 rounded-lg border border-[#dbe8ff] bg-[#eff5ff] px-2.5 py-1.5 text-left text-[11.5px] font-medium text-[var(--accent)] transition-colors hover:border-[#bcd3ff] hover:bg-[#e3eeff] dark:border-[var(--border-subtle)] dark:bg-[var(--accent-subtle)]"
            >
              <Icon size={14} className="shrink-0" />
              <span className="truncate">{item.label}</span>
            </button>
          );
        })}
      </div>
    </section>
  );
}
