"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";

import { ApiError, api } from "@/lib/api";
import type { DeliverableEntry, DeliverableMeta } from "@/lib/deliverable-types";
import { formatBytes } from "@/lib/format";
import type { Health, ModelsResponse, Project, StoredFile, UrlCheck } from "@/lib/types";

import { EmptyState, LoadingState } from "../empty-state";
import { CheckCircleIcon, ChevronIcon, FileIcon, LinkIcon, PlusIcon, UploadIcon } from "../icons";
import { useToast } from "../toast";

const DRAFT_KEY = "dynamism.create.draft.v1";

type Step = 1 | 2 | 3;

interface DraftState {
  projectId: string;
  title: string;
  objective: string;
  prompt: string;
  sourceText: string;
  urls: string[];
  files: StoredFile[];
  selected: Record<string, string[]>;
  audience: string;
  tone: string;
  language: string;
  detailLevel: string;
  style: string;
  instructions: string;
  exclusions: string;
}

const EMPTY_DRAFT: DraftState = {
  projectId: "",
  title: "",
  objective: "",
  prompt: "",
  sourceText: "",
  urls: [],
  files: [],
  selected: {},
  audience: "MANAGEMENT",
  tone: "professional",
  language: "en",
  detailLevel: "standard",
  style: "neutral",
  instructions: "",
  exclusions: "",
};

// Older drafts may hold display labels; the API accepts the enum values only.
const AUDIENCE_ALIASES: Record<string, string> = {
  General: "GENERAL_PUBLIC",
  Executive: "EXECUTIVES",
  Board: "EXECUTIVES",
  Technical: "TECHNICAL",
  Academic: "RESEARCHERS",
  Customers: "GENERAL_PUBLIC",
};
const AUDIENCE_ENUM = ["GENERAL_PUBLIC", "STUDENTS", "TECHNICAL", "MANAGEMENT", "EXECUTIVES", "RESEARCHERS", "DOMAIN_EXPERTS"];

function normalizeAudience(value: string): string {
  if (AUDIENCE_ENUM.includes(value)) return value;
  return AUDIENCE_ALIASES[value] ?? "MANAGEMENT";
}

const FALLBACK_OPTIONS = {
  audiences: AUDIENCE_ENUM,
  tones: ["professional", "formal", "neutral", "conversational", "persuasive"],
  languages: ["en", "hi", "ta", "es", "fr", "de"],
  detail_levels: ["brief", "standard", "detailed"],
  objectives: ["inform", "persuade", "explain", "summarise", "compare"],
  styles: ["neutral", "analytical", "executive", "narrative", "instructional"],
};

const STEPS: { id: Step; label: string; hint: string }[] = [
  { id: 1, label: "Sources", hint: "Files, URLs or text" },
  { id: 2, label: "Goal and output", hint: "Deliverable and style" },
  { id: 3, label: "Review and start", hint: "Plan and readiness" },
];

function recommendMatching(goal: string, items: DeliverableEntry[]): DeliverableEntry[] {
  const text = goal.toLowerCase();
  const rules: { test: RegExp; match: RegExp }[] = [
    { test: /(presentation|slides?|deck|powerpoint|pptx)/, match: /(presentation|slide|deck)/ },
    { test: /(social|linkedin|twitter|publication|post)/, match: /(social|linkedin|post|campaign)/ },
    { test: /(executive|summary|brief|briefing)/, match: /(executive|brief|summary)/ },
    { test: /(compare|comparison|versus|vs\b)/, match: /(comparison|comparative|matrix)/ },
    { test: /(technical|report|whitepaper|documentation)/, match: /(technical|report)/ },
    { test: /(table|spreadsheet|data|csv|xlsx)/, match: /(table|dataset|spreadsheet|matrix)/ },
    { test: /(training|lesson|course|education)/, match: /(course|lesson|training|handout)/ },
  ];
  const selected = new Set<string>();
  for (const rule of rules) {
    if (!rule.test.test(text)) continue;
    items.forEach((item) => {
      if (selected.size >= 4) return;
      if (rule.match.test(`${item.id} ${item.name} ${item.purpose ?? ""}`.toLowerCase())) selected.add(item.id);
    });
  }
  if (selected.size === 0) {
    return items.slice(0, 4);
  }
  return items.filter((item) => selected.has(item.id)).slice(0, 6);
}

export function CreateWorkflow() {
  const router = useRouter();
  const params = useSearchParams();
  const { notify } = useToast();
  const mode = params.get("mode") === "convert" ? "convert" : "transform";
  const presetDeliverable = params.get("deliverable");

  const [step, setStep] = useState<Step>(1);
  const [draft, setDraft] = useState<DraftState>(EMPTY_DRAFT);
  const [hydrated, setHydrated] = useState(false);
  const [projects, setProjects] = useState<Project[]>([]);
  const [newProjectName, setNewProjectName] = useState("");
  const [meta, setMeta] = useState<DeliverableMeta | null>(null);
  const [deliverables, setDeliverables] = useState<DeliverableEntry[]>([]);
  const [family, setFamily] = useState("");
  const [search, setSearch] = useState("");
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [files, setFiles] = useState<StoredFile[]>([]);
  const [urlInput, setUrlInput] = useState("");
  const [urlChecks, setUrlChecks] = useState<Record<string, UrlCheck | "checking">>({});
  const [uploading, setUploading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [phase, setPhase] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [health, setHealth] = useState<Health | null>(null);
  const [models, setModels] = useState<ModelsResponse | null>(null);
  const [loadingData, setLoadingData] = useState(true);
  const fileInput = useRef<HTMLInputElement>(null);

  useEffect(() => {
    let active = true;
    try {
      const raw = window.localStorage.getItem(DRAFT_KEY);
      if (raw) {
        const parsed = JSON.parse(raw) as Partial<DraftState>;
        setFiles(Array.isArray(parsed.files) ? parsed.files : []);
        setDraft({
          ...EMPTY_DRAFT,
          ...parsed,
          urls: parsed.urls ?? [],
          selected: parsed.selected ?? {},
          audience: normalizeAudience(parsed.audience ?? EMPTY_DRAFT.audience),
        });
        setHydrated(true);
      } else {
        setHydrated(true);
      }
    } catch {
      setHydrated(true);
    }
    void Promise.allSettled([
      api.listProjects(),
      api.deliverableMeta(),
      api.listDeliverables({ selectable: true }),
      api.health(),
      api.listModels(),
    ]).then((results) => {
      if (!active) return;
      if (results[0].status === "fulfilled") {
        const items = results[0].value.items;
        setProjects(items);
        setDraft((current) => ({ ...current, projectId: current.projectId || items[0]?.id || "" }));
      }
      if (results[1].status === "fulfilled") setMeta(results[1].value);
      if (results[2].status === "fulfilled") setDeliverables(results[2].value.items);
      if (results[3].status === "fulfilled") setHealth(results[3].value);
      if (results[4].status === "fulfilled") setModels(results[4].value);
      setLoadingData(false);
    });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!presetDeliverable || deliverables.length === 0) return;
    const entry = deliverables.find((item) => item.id === presetDeliverable);
    if (!entry) return;
    setDraft((current) =>
      current.selected[presetDeliverable]
        ? current
        : { ...current, selected: { ...current.selected, [presetDeliverable]: [entry.default_format] } },
    );
  }, [presetDeliverable, deliverables]);

  useEffect(() => {
    if (!hydrated) return;
    try {
      window.localStorage.setItem(DRAFT_KEY, JSON.stringify({ ...draft, files }));
    } catch {
      // Draft persistence is best-effort.
    }
  }, [draft, files, hydrated]);

  const update = <K extends keyof DraftState>(key: K, value: DraftState[K]) => {
    setDraft((current) => ({ ...current, [key]: value }));
  };

  const sourceCount = (draft.sourceText.trim() ? 1 : 0) + (draft.prompt.trim() ? 1 : 0) + draft.urls.length + files.length;
  const selectedIds = Object.keys(draft.selected);
  const selectedEntries = useMemo(
    () => deliverables.filter((item) => draft.selected[item.id]),
    [deliverables, draft.selected],
  );
  const recommendations = useMemo(
    () => recommendMatching(`${draft.prompt} ${draft.objective} ${draft.title}`, deliverables),
    [draft.prompt, draft.objective, draft.title, deliverables],
  );
  const filtered = useMemo(() => {
    const term = search.trim().toLowerCase();
    return deliverables.filter((item) => {
      if (family && item.family !== family) return false;
      if (!term) return true;
      return `${item.id} ${item.name} ${item.purpose ?? ""} ${item.description ?? ""}`.toLowerCase().includes(term);
    });
  }, [deliverables, family, search]);

  const options = useMemo(
    () => ({
      audiences: meta?.options.audiences?.length ? meta.options.audiences : FALLBACK_OPTIONS.audiences,
      tones: meta?.options.tones?.length ? meta.options.tones : FALLBACK_OPTIONS.tones,
      languages: meta?.options.languages?.length
        ? meta.options.languages
        : FALLBACK_OPTIONS.languages.map((code) => ({ code, label: code.toUpperCase() })),
      detail_levels: meta?.options.detail_levels?.length ? meta.options.detail_levels : FALLBACK_OPTIONS.detail_levels,
      styles: meta?.options.styles?.length ? meta.options.styles : FALLBACK_OPTIONS.styles,
    }),
    [meta],
  );

  const createProject = async () => {
    if (!newProjectName.trim()) return;
    try {
      const project = await api.createProject(newProjectName.trim());
      setProjects((current) => [project, ...current]);
      update("projectId", project.id);
      setNewProjectName("");
      notify("Project created.", "success");
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Could not create the project.");
    }
  };

  const uploadFiles = async (list: FileList | null) => {
    if (!list || list.length === 0) return;
    setUploading(true);
    setError(null);
    try {
      for (const file of Array.from(list)) {
        const stored = await api.upload(file, draft.projectId || undefined);
        setFiles((current) =>
          current.some((item) => item.sha256 === stored.sha256) ? current : [...current, stored],
        );
      }
      notify("Files uploaded and hashed.", "success");
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const addUrl = async () => {
    const value = urlInput.trim();
    if (!value) return;
    if (!/^https?:\/\//i.test(value)) {
      setError("Only http:// and https:// URLs are accepted.");
      return;
    }
    if (draft.urls.includes(value)) return;
    setError(null);
    update("urls", [...draft.urls, value]);
    setUrlInput("");
    setUrlChecks((current) => ({ ...current, [value]: "checking" }));
    try {
      const result = await api.checkUrl(value);
      setUrlChecks((current) => ({ ...current, [value]: result }));
    } catch (cause) {
      setUrlChecks((current) => ({
        ...current,
        [value]: { ok: false, submitted_url: value, detail: cause instanceof ApiError ? cause.message : "URL check failed." },
      }));
    }
  };

  const toggleDeliverable = (entry: DeliverableEntry) => {
    setDraft((current) => {
      const next = { ...current.selected };
      if (next[entry.id]) {
        delete next[entry.id];
      } else {
        if (Object.keys(next).length >= 4) return current;
        next[entry.id] = [entry.default_format || entry.supported_formats[0] || "markdown"];
      }
      return { ...current, selected: next };
    });
  };

  const toggleFormat = (deliverableId: string, format: string) => {
    setDraft((current) => {
      const formats = current.selected[deliverableId] ?? [];
      const next = formats.includes(format) ? formats.filter((item) => item !== format) : [...formats, format];
      return { ...current, selected: { ...current.selected, [deliverableId]: next.length ? next : formats } };
    });
  };

  const canContinueStep1 = Boolean(draft.projectId) && sourceCount > 0;
  const canContinueStep2 = selectedIds.length > 0;
  const modelReady = Boolean(
    models?.models?.some((model) => model.enabled && ["AVAILABLE", "READY", "BUSY"].includes(model.state)),
  );

  const startTransformation = async () => {
    if (busy) return;
    if (!draft.projectId || sourceCount === 0 || selectedIds.length === 0) return;
    setBusy(true);
    setError(null);
    try {
      setPhase("Creating the task and registering sources…");
      const title = draft.title.trim() || draft.prompt.trim().slice(0, 80) || draft.objective.trim().slice(0, 80) || "New transformation";
      const inputs: Parameters<typeof api.createTask>[0]["inputs"] = [];
      if (draft.sourceText.trim()) inputs.push({ kind: "prompt", text: draft.sourceText.trim(), text_role: "source" });
      if (draft.prompt.trim()) inputs.push({ kind: "prompt", text: draft.prompt.trim(), text_role: "instruction" });
      for (const url of draft.urls) inputs.push({ kind: "url", url });
      for (const file of files) {
        inputs.push({
          kind: "file",
          sha256: file.sha256,
          filename: file.filename,
          mime_type: file.mime_type,
          size_bytes: file.size_bytes,
        });
      }
      const task = await api.createTask({
        project_id: draft.projectId,
        title,
        objective: draft.objective.trim() || draft.prompt.trim().slice(0, 500),
        audience: normalizeAudience(draft.audience),
        tone: draft.tone,
        language: draft.language,
        detail_level: draft.detailLevel,
        style: draft.style,
        output_format: selectedEntries[0]?.default_format ?? "markdown",
        inputs,
      });
      setPhase("Preparing sources. Extraction and understanding run locally…");
      try {
        await api.startTask(task.id);
      } catch (cause) {
        // A task can still be used when preparation is already complete.
        if (!(cause instanceof ApiError) || cause.status !== 409) throw cause;
      }
      // Wait for ingestion to finish so the transformation has real source content.
      const deadline = Date.now() + 45000;
      for (;;) {
        const sources = await api.listSources(task.id).catch(() => null);
        if (!sources) break;
        const pending = sources.summary.sources.pending;
        if (pending === 0 || Date.now() > deadline) break;
        await new Promise((resolve) => window.setTimeout(resolve, 1200));
      }
      setPhase("Starting the transformation pipeline…");
      const formats: Record<string, string[]> = {};
      for (const id of selectedIds) {
        if (draft.selected[id]?.length) formats[id] = draft.selected[id];
      }
      const created = await api.createTransformation({
        project_id: draft.projectId,
        task_id: task.id,
        request_text: draft.prompt.trim() || draft.objective.trim() || title,
        deliverable_ids: selectedIds,
        deliverable_formats: formats,
        audience: normalizeAudience(draft.audience),
        tone: draft.tone,
        language: draft.language,
        detail_level: draft.detailLevel,
        style: draft.style,
        objective: draft.objective.trim(),
        instructions: draft.instructions.trim(),
        exclusions: draft.exclusions.trim(),
      });
      try {
        window.localStorage.removeItem(DRAFT_KEY);
      } catch {
        // ignore
      }
      notify("Transformation started. Opening the workspace.", "success");
      router.push(`/transformations/${created.id}/workspace`);
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Could not start the transformation.");
      setBusy(false);
      setPhase("");
    }
  };

  if (mode === "convert") return null;

  if (loadingData && !hydrated) {
    return (
      <div className="page-shell">
        <LoadingState label="Preparing the creation workspace…" />
      </div>
    );
  }

  return (
    <div className="page-shell">
      <div className="flex flex-col gap-3 border-b border-subtle pb-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="eyebrow">CREATE</p>
          <h1 className="mt-0.5 text-[22px] font-semibold tracking-[-0.01em] text-primary">New transformation</h1>
          <p className="mt-1 max-w-2xl text-[13px] text-secondary">
            Add source material, choose the deliverable you need, then review the plan before it starts.
          </p>
        </div>
        <Link href="/transformations/new?mode=convert" className="btn-secondary text-xs">
          Convert a file format instead
        </Link>
      </div>

      <ol className="grid gap-2 sm:grid-cols-3" aria-label="Transformation steps">
        {STEPS.map((item) => {
          const active = step === item.id;
          const done = step > item.id;
          return (
            <li key={item.id}>
              <button
                type="button"
                onClick={() => {
                  if (item.id < step) setStep(item.id);
                }}
                disabled={item.id > step}
                className={`flex w-full items-center gap-3 rounded-xl border px-3.5 py-3 text-left transition-colors ${
                  active
                    ? "border-[#b8deff] bg-[#edf6ff]"
                    : done
                      ? "border-[#d9ecff] bg-white hover:bg-[#f5f9ff]"
                      : "border-subtle bg-white opacity-70"
                }`}
                aria-current={active ? "step" : undefined}
              >
                <span
                  className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-[12px] font-semibold ${
                    active || done ? "bg-[#92c3f2] text-[#1c3a58]" : "bg-[#edf6ff] text-secondary"
                  }`}
                >
                  {done ? <CheckCircleIcon size={15} /> : item.id}
                </span>
                <span>
                  <span className="block text-[13px] font-semibold text-primary">{item.label}</span>
                  <span className="block text-[11px] text-tertiary">{item.hint}</span>
                </span>
              </button>
            </li>
          );
        })}
      </ol>

      {error ? (
        <div role="alert" className="rounded-card border border-[#f3c9ce] bg-[#fff7f8] px-4 py-3 text-sm text-[#a8434e]">
          {error}
        </div>
      ) : null}

      {step === 1 ? (
        <div className="grid gap-5 xl:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
          <section className="panel">
            <h2 className="panel-title">1. Source material</h2>
            <p className="mt-1 text-[12.5px] text-secondary">
              Add at least one source: a file, a URL or text. You can mix all three.
            </p>

            <div className="mt-4">
              <label className="label" htmlFor="create-project">
                Project
              </label>
              <div className="mt-1 flex gap-2">
                <select
                  id="create-project"
                  className="field mt-0"
                  value={draft.projectId}
                  onChange={(event) => update("projectId", event.target.value)}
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
                  <PlusIcon size={15} /> Add
                </button>
              </div>
            </div>

            <div className="mt-5 grid gap-4">
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="label">Upload files</span>
                  <span className="text-[11px] text-tertiary">PDF, DOCX, PPTX, XLSX, MD, TXT, CSV, images</span>
                </div>
                <button
                  type="button"
                  onClick={() => fileInput.current?.click()}
                  onDragOver={(event) => event.preventDefault()}
                  onDrop={(event) => {
                    event.preventDefault();
                    void uploadFiles(event.dataTransfer.files);
                  }}
                  disabled={uploading}
                  className="mt-1 flex w-full items-center justify-between gap-3 rounded-xl border border-dashed border-[#b8deff] bg-[#f8fbff] px-4 py-3.5 text-left transition-colors hover:border-[#92c3f2] hover:bg-[#edf6ff]"
                >
                  <span className="flex items-center gap-2.5 text-[13px] text-[#2c5f94]">
                    <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-white text-[#5a9ad9]">
                      <UploadIcon size={16} />
                    </span>
                    {uploading ? "Uploading files…" : "Click to choose files, or drop them here"}
                  </span>
                  <ChevronIcon size={15} className="text-tertiary" />
                </button>
                <input
                  ref={fileInput}
                  type="file"
                  className="sr-only"
                  multiple
                  onChange={(event) => {
                    void uploadFiles(event.target.files);
                    event.target.value = "";
                  }}
                />
                {files.length > 0 ? (
                  <ul className="mt-2 space-y-1.5">
                    {files.map((file) => (
                      <li
                        key={file.sha256}
                        className="flex items-center justify-between gap-2 rounded-lg border border-subtle bg-[#fafcff] px-3 py-2 text-xs"
                      >
                        <span className="flex min-w-0 items-center gap-2">
                          <FileIcon size={14} className="shrink-0 text-[#5a9ad9]" />
                          <span className="truncate font-medium text-primary">{file.filename}</span>
                          <span className="shrink-0 text-tertiary">{formatBytes(file.size_bytes)}</span>
                        </span>
                        <button
                          type="button"
                          className="shrink-0 text-tertiary hover:text-[var(--danger)]"
                          onClick={() => setFiles((current) => current.filter((item) => item.sha256 !== file.sha256))}
                        >
                          Remove
                        </button>
                      </li>
                    ))}
                  </ul>
                ) : null}
              </div>

              <div>
                <label className="label" htmlFor="create-url">
                  Add URLs
                </label>
                <div className="mt-1 flex gap-2">
                  <input
                    id="create-url"
                    className="field mt-0"
                    placeholder="https://example.com/report"
                    value={urlInput}
                    onChange={(event) => setUrlInput(event.target.value)}
                    onKeyDown={(event) => {
                      if (event.key === "Enter") {
                        event.preventDefault();
                        void addUrl();
                      }
                    }}
                  />
                  <button type="button" className="btn-secondary shrink-0" onClick={() => void addUrl()}>
                    <LinkIcon size={15} /> Add
                  </button>
                </div>
                {draft.urls.length > 0 ? (
                  <ul className="mt-2 space-y-1.5">
                    {draft.urls.map((url) => {
                      const check = urlChecks[url];
                      const statusText =
                        !check || check === "checking"
                          ? "Checking URL policy…"
                          : check.ok
                            ? `Accepted${check.host ? ` · ${check.host}` : ""}`
                            : check.detail ?? "URL rejected by policy.";
                      const ok = check !== "checking" && check && typeof check === "object" && check.ok;
                      return (
                        <li key={url} className="rounded-lg border border-subtle bg-[#fafcff] px-3 py-2 text-xs">
                          <div className="flex items-center justify-between gap-2">
                            <span className="truncate font-mono text-primary">{url}</span>
                            <button
                              type="button"
                              className="shrink-0 text-tertiary hover:text-[var(--danger)]"
                              onClick={() => update("urls", draft.urls.filter((item) => item !== url))}
                            >
                              Remove
                            </button>
                          </div>
                          <p className={`mt-1 ${ok ? "text-[#2c9972]" : "text-[#9a6b24]"}`}>{statusText}</p>
                        </li>
                      );
                    })}
                  </ul>
                ) : (
                  <p className="mt-1 text-[11px] text-tertiary">
                    URLs are checked against the local network policy. Retrieval is a separate permissioned action.
                  </p>
                )}
              </div>

              <div>
                <label className="label" htmlFor="create-source-text">
                  Paste source text
                </label>
                <textarea
                  id="create-source-text"
                  className="field min-h-[100px] resize-y"
                  placeholder="Paste the material you want to transform, or leave empty if you uploaded a file."
                  value={draft.sourceText}
                  onChange={(event) => update("sourceText", event.target.value)}
                  maxLength={200000}
                />
                <p className="mt-1 text-right text-[11px] text-tertiary">{draft.sourceText.length} characters</p>
              </div>
            </div>
          </section>

          <aside className="flex flex-col gap-4">
            <section className="panel">
              <h2 className="panel-title">What do you want to achieve?</h2>
              <p className="mt-1 text-[12.5px] text-secondary">
                Describe the goal in your own words. DYNAMISM uses it to suggest deliverables and guide the output.
              </p>
              <label className="label mt-3" htmlFor="create-title">
                Title (optional)
              </label>
              <input
                id="create-title"
                className="field"
                placeholder="Quarterly board briefing"
                value={draft.title}
                onChange={(event) => update("title", event.target.value)}
                maxLength={200}
              />
              <label className="label mt-3" htmlFor="create-goal">
                Goal or prompt
              </label>
              <textarea
                id="create-goal"
                className="field min-h-[110px] resize-y"
                placeholder="Example: Create a technical report for engineers from the attached architecture document."
                value={draft.prompt}
                onChange={(event) => update("prompt", event.target.value)}
                maxLength={4000}
              />
              <label className="label mt-3" htmlFor="create-objective">
                Objective (optional)
              </label>
              <input
                id="create-objective"
                className="field"
                placeholder="Explain the main findings and next steps"
                value={draft.objective}
                onChange={(event) => update("objective", event.target.value)}
                maxLength={500}
              />
            </section>
            <section className="rounded-card border border-[#d9ecff] bg-[#f5f9ff] p-4">
              <p className="text-[12.5px] font-semibold text-[#24588f]">Ready so far</p>
              <ul className="mt-2 space-y-1 text-[12px] text-secondary">
                <li>{files.length} file{files.length === 1 ? "" : "s"} uploaded</li>
                <li>{draft.urls.length} URL{draft.urls.length === 1 ? "" : "s"} added</li>
                <li>{draft.sourceText.trim() ? "Source text provided" : "No pasted source text"}</li>
                <li>{draft.prompt.trim() ? "Goal provided" : "No goal yet"}</li>
              </ul>
            </section>
          </aside>
        </div>
      ) : null}

      {step === 2 ? (
        <div className="grid gap-5 xl:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
          <section className="panel">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="panel-title">2. Choose the output</h2>
                <p className="mt-1 text-[12.5px] text-secondary">
                  Pick one or more deliverables. {deliverables.length} production-ready definitions are available.
                </p>
              </div>
              <span className="chip border border-[#d9ecff] bg-[#edf6ff] text-[#2c5f94]">
                {selectedIds.length} selected
              </span>
            </div>

            {recommendations.length > 0 ? (
              <div className="mt-4">
                <p className="section-label">Recommended for your goal</p>
                <div className="mt-2 grid gap-2 sm:grid-cols-2">
                  {recommendations.map((entry) => {
                    const active = Boolean(draft.selected[entry.id]);
                    return (
                      <button
                        key={entry.id}
                        type="button"
                        onClick={() => toggleDeliverable(entry)}
                        className={`rounded-xl border p-3 text-left transition-colors ${
                          active ? "border-[#92c3f2] bg-[#edf6ff]" : "border-subtle bg-white hover:border-[#c9e3ff] hover:bg-[#f8fbff]"
                        }`}
                      >
                        <span className="flex items-start justify-between gap-2">
                          <span className="text-[13px] font-semibold text-primary">{entry.name}</span>
                          {active ? <CheckCircleIcon size={16} className="shrink-0 text-[#3f7fbf]" /> : null}
                        </span>
                        <span className="mt-1 block text-[11.5px] leading-snug text-secondary">{entry.purpose}</span>
                        <span className="mt-1.5 block text-[10.5px] text-tertiary">
                          {entry.family_label} · {entry.supported_formats.slice(0, 4).join(", ")}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>
            ) : null}

            <div className="mt-5">
              <div className="flex flex-col gap-2 sm:flex-row">
                <input
                  className="field mt-0 flex-1"
                  placeholder="Search deliverables by name or purpose…"
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  aria-label="Search deliverables"
                />
                <select className="field mt-0 sm:w-[220px]" value={family} onChange={(event) => setFamily(event.target.value)}>
                  <option value="">All families</option>
                  {Array.from(new Map(deliverables.map((item) => [item.family, item.family_label || item.family])).entries()).map(([id, label]) => (
                    <option key={id} value={id}>
                      {label}
                    </option>
                  ))}
                </select>
              </div>
              <div className="mt-3 max-h-[380px] overflow-y-auto pr-1">
                {filtered.length === 0 ? (
                  <EmptyState title="No deliverables match" description="Try another search term or family." />
                ) : (
                  <ul className="grid gap-2 sm:grid-cols-2">
                    {filtered.slice(0, 60).map((entry) => {
                      const active = Boolean(draft.selected[entry.id]);
                      return (
                        <li key={entry.id}>
                          <button
                            type="button"
                            onClick={() => toggleDeliverable(entry)}
                            className={`w-full rounded-xl border p-3 text-left transition-colors ${
                              active ? "border-[#92c3f2] bg-[#edf6ff]" : "border-subtle bg-white hover:border-[#c9e3ff] hover:bg-[#f8fbff]"
                            }`}
                          >
                            <span className="flex items-start justify-between gap-2">
                              <span className="text-[12.5px] font-semibold text-primary">{entry.name}</span>
                              {active ? <CheckCircleIcon size={15} className="shrink-0 text-[#3f7fbf]" /> : null}
                            </span>
                            <span className="mt-0.5 block text-[11px] text-tertiary">{entry.family_label}</span>
                            <span className="mt-1 block line-clamp-2 text-[11.5px] leading-snug text-secondary">{entry.purpose}</span>
                          </button>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>
            </div>
          </section>

          <aside className="flex flex-col gap-4">
            <section className="panel">
              <h2 className="panel-title">Selected deliverables</h2>
              {selectedEntries.length === 0 ? (
                <p className="mt-2 text-[12.5px] text-secondary">Select at least one deliverable to continue.</p>
              ) : (
                <ul className="mt-3 space-y-3">
                  {selectedEntries.map((entry) => (
                    <li key={entry.id} className="rounded-xl border border-[#d9ecff] bg-[#f8fbff] p-3">
                      <div className="flex items-start justify-between gap-2">
                        <p className="text-[12.5px] font-semibold text-primary">{entry.name}</p>
                        <button type="button" className="text-[11px] text-tertiary hover:text-[var(--danger)]" onClick={() => toggleDeliverable(entry)}>
                          Remove
                        </button>
                      </div>
                      <p className="mt-1 text-[11px] text-tertiary">Output formats</p>
                      <div className="mt-1.5 flex flex-wrap gap-1.5">
                        {entry.supported_formats.map((format) => {
                          const on = (draft.selected[entry.id] ?? []).includes(format);
                          return (
                            <button
                              key={format}
                              type="button"
                              onClick={() => toggleFormat(entry.id, format)}
                              className={`rounded-full border px-2.5 py-1 text-[11px] font-medium transition-colors ${
                                on ? "border-[#92c3f2] bg-[#d9ecff] text-[#1c3a58]" : "border-subtle bg-white text-secondary hover:bg-[#edf6ff]"
                              }`}
                            >
                              {format}
                            </button>
                          );
                        })}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="panel">
              <h2 className="panel-title">Audience and style</h2>
              <div className="mt-3 grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="label" htmlFor="create-audience">Audience</label>
                  <select id="create-audience" className="field" value={draft.audience} onChange={(event) => update("audience", event.target.value)}>
                    {options.audiences.map((value) => <option key={value} value={value}>{value}</option>)}
                  </select>
                </div>
                <div>
                  <label className="label" htmlFor="create-tone">Tone</label>
                  <select id="create-tone" className="field" value={draft.tone} onChange={(event) => update("tone", event.target.value)}>
                    {options.tones.map((value) => <option key={value} value={value}>{value}</option>)}
                  </select>
                </div>
                <div>
                  <label className="label" htmlFor="create-language">Language</label>
                  <select id="create-language" className="field" value={draft.language} onChange={(event) => update("language", event.target.value)}>
                    {options.languages.map((item) => <option key={item.code} value={item.code}>{item.label}</option>)}
                  </select>
                </div>
                <div>
                  <label className="label" htmlFor="create-detail">Detail level</label>
                  <select id="create-detail" className="field" value={draft.detailLevel} onChange={(event) => update("detailLevel", event.target.value)}>
                    {options.detail_levels.map((value) => <option key={value} value={value}>{value}</option>)}
                  </select>
                </div>
              </div>
              <button type="button" className="mt-3 text-[12px] font-medium text-[#3f7fbf] hover:underline" onClick={() => setShowAdvanced((value) => !value)}>
                {showAdvanced ? "Hide advanced options" : "Show advanced options"}
              </button>
              {showAdvanced ? (
                <div className="mt-3 grid gap-3">
                  <div>
                    <label className="label" htmlFor="create-style">Style</label>
                    <select id="create-style" className="field" value={draft.style} onChange={(event) => update("style", event.target.value)}>
                      {options.styles.map((value) => <option key={value} value={value}>{value}</option>)}
                    </select>
                  </div>
                  <div>
                    <label className="label" htmlFor="create-instructions">Extra instructions</label>
                    <textarea id="create-instructions" className="field min-h-[64px]" value={draft.instructions} onChange={(event) => update("instructions", event.target.value)} maxLength={4000} placeholder="Add specific requirements or emphasis." />
                  </div>
                  <div>
                    <label className="label" htmlFor="create-exclusions">Exclude</label>
                    <input id="create-exclusions" className="field" value={draft.exclusions} onChange={(event) => update("exclusions", event.target.value)} maxLength={1000} placeholder="Topics, claims or sections to leave out" />
                  </div>
                </div>
              ) : null}
            </section>
          </aside>
        </div>
      ) : null}

      {step === 3 ? (
        <div className="grid gap-5 xl:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
          <section className="panel">
            <h2 className="panel-title">3. Review the plan</h2>
            <p className="mt-1 text-[12.5px] text-secondary">Check what DYNAMISM will process and create before it starts.</p>
            <div className="mt-4 grid gap-4 md:grid-cols-2">
              <div className="rounded-xl border border-subtle bg-[#fafcff] p-4">
                <p className="section-label">Sources</p>
                <p className="mt-1.5 text-[13px] font-semibold text-primary">
                  {files.length + draft.urls.length + (draft.sourceText.trim() ? 1 : 0)} source item(s)
                </p>
                <ul className="mt-2 space-y-1 text-[12px] text-secondary">
                  {files.map((file) => <li key={file.sha256}>File · {file.filename}</li>)}
                  {draft.urls.map((url) => <li key={url} className="truncate">URL · {url}</li>)}
                  {draft.sourceText.trim() ? <li>Pasted text · {draft.sourceText.length} characters</li> : null}
                  {draft.prompt.trim() ? <li>Goal · {draft.prompt.slice(0, 120)}</li> : null}
                </ul>
                <p className="mt-2 text-[11px] text-tertiary">Project: {projects.find((item) => item.id === draft.projectId)?.name ?? "—"}</p>
              </div>
              <div className="rounded-xl border border-subtle bg-[#fafcff] p-4">
                <p className="section-label">Outputs</p>
                <ul className="mt-2 space-y-2 text-[12.5px]">
                  {selectedEntries.map((entry) => (
                    <li key={entry.id}>
                      <span className="font-semibold text-primary">{entry.name}</span>
                      <span className="mt-0.5 block text-[11.5px] text-secondary">
                        Formats: {(draft.selected[entry.id] ?? [entry.default_format]).join(", ")}
                      </span>
                    </li>
                  ))}
                </ul>
                <p className="mt-3 text-[11.5px] text-secondary">
                  Audience: {draft.audience} · Tone: {draft.tone} · Language: {draft.language} · Detail: {draft.detailLevel}
                </p>
              </div>
            </div>
            <div className="mt-4">
              <p className="section-label">Processing stages</p>
              <ol className="mt-2 grid gap-2 sm:grid-cols-3">
                {["Ingest and extract sources", "Understand and build evidence", "Generate deliverables and validate files"].map((stage, index) => (
                  <li key={stage} className="rounded-xl border border-subtle px-3 py-2.5 text-[12px] text-secondary">
                    <span className="mr-1.5 font-semibold text-[#3f7fbf]">{index + 1}</span>
                    {stage}
                  </li>
                ))}
              </ol>
              <p className="mt-2 text-[11.5px] text-tertiary">
                Generated content is not approved. It goes to human review, then approval and export.
              </p>
            </div>
            {busy ? (
              <div className="mt-4 rounded-xl border border-[#d9ecff] bg-[#f5f9ff] px-4 py-3">
                <p className="text-[12.5px] font-semibold text-[#24588f]">{phase || "Working…"}</p>
                <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-[#d9ecff]">
                  <div className="h-full w-1/3 animate-pulse rounded-full bg-[#7eb5ec]" />
                </div>
              </div>
            ) : null}
          </section>

          <aside className="flex flex-col gap-4">
            <section className="panel">
              <h2 className="panel-title">Execution readiness</h2>
              <ul className="mt-3 space-y-2 text-[12.5px]">
                <li className="flex items-center justify-between gap-2">
                  <span className="text-secondary">API</span>
                  <span className={health ? "font-medium text-[#2c9972]" : "font-medium text-[#c18a3d]"}>
                    {health ? `Available · ${health.status}` : "Not reachable"}
                  </span>
                </li>
                <li className="flex items-center justify-between gap-2">
                  <span className="text-secondary">Local model gateway</span>
                  <span className={modelReady ? "font-medium text-[#2c9972]" : "font-medium text-[#c18a3d]"}>
                    {modelReady ? "Model ready" : models?.gateway?.status === "ok" ? "No ready model" : "Unavailable"}
                  </span>
                </li>
                <li className="flex items-center justify-between gap-2">
                  <span className="text-secondary">Worker</span>
                  <span className={health?.components.worker.status === "ok" ? "font-medium text-[#2c9972]" : "font-medium text-[#c18a3d]"}>
                    {health?.components.worker.status ?? "unknown"}
                  </span>
                </li>
                <li className="flex items-center justify-between gap-2">
                  <span className="text-secondary">Project selected</span>
                  <span className={draft.projectId ? "font-medium text-[#2c9972]" : "font-medium text-[#d35c67]"}>
                    {draft.projectId ? "Yes" : "No"}
                  </span>
                </li>
                <li className="flex items-center justify-between gap-2">
                  <span className="text-secondary">Deliverable selected</span>
                  <span className={selectedIds.length > 0 ? "font-medium text-[#2c9972]" : "font-medium text-[#d35c67]"}>
                    {selectedIds.length}
                  </span>
                </li>
              </ul>
              {!modelReady ? (
                <p className="mt-3 rounded-lg bg-[#fffaf1] px-3 py-2 text-[11.5px] leading-relaxed text-[#8a6424]">
                  No ready local model was found. Ingestion still runs, but generation may fail until a model is enabled in AI Infrastructure.
                </p>
              ) : null}
              <button
                type="button"
                className="btn-primary mt-4 w-full !py-2.5"
                onClick={() => void startTransformation()}
                disabled={busy || !draft.projectId || sourceCount === 0 || selectedIds.length === 0}
              >
                {busy ? "Starting…" : "Start transformation"}
              </button>
              <p className="mt-2 text-center text-[11px] text-tertiary">
                You can edit, review and export in the transformation workspace.
              </p>
            </section>
          </aside>
        </div>
      ) : null}

      <div className="flex items-center justify-between border-t border-subtle pt-4">
        <button
          type="button"
          className="btn-secondary"
          onClick={() => setStep((current) => (current > 1 ? ((current - 1) as Step) : current))}
          disabled={step === 1 || busy}
        >
          Back
        </button>
        <div className="flex items-center gap-2">
          {step < 3 ? (
            <button
              type="button"
              className="btn-primary"
              onClick={() => setStep((current) => ((current + 1) as Step))}
              disabled={step === 1 ? !canContinueStep1 : !canContinueStep2}
            >
              Continue
            </button>
          ) : null}
          {step === 1 && !canContinueStep1 ? (
            <span className="hidden text-[11.5px] text-tertiary sm:inline">Add a project and at least one source to continue.</span>
          ) : null}
          {step === 2 && !canContinueStep2 ? (
            <span className="hidden text-[11.5px] text-tertiary sm:inline">Select at least one deliverable.</span>
          ) : null}
        </div>
      </div>
    </div>
  );
}
