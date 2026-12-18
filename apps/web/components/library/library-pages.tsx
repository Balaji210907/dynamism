"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";

import { ApiError, api } from "@/lib/api";
import type { ArtifactEntry, ArtifactPreview, DeliverableEntry, DeliverableMeta, DeliverableTemplate } from "@/lib/deliverable-types";
import { formatBytes, formatDateTime } from "@/lib/format";
import type { IngestionSource, Project, SourceContent, Task } from "@/lib/types";

import { EmptyState, ErrorState, LoadingState, PageHeader } from "../empty-state";
import { ArrowRightIcon, DownloadIcon, FileIcon, PlusIcon } from "../icons";
import { StatusBadge } from "../status-badge";
import { useToast } from "../toast";
import { UnderstandingPanel } from "../understanding/understanding-panel";

interface SourceWithContext extends IngestionSource {
  project_name?: string;
  task_title?: string;
}

export function DocumentsLibrary() {
  const [sources, setSources] = useState<SourceWithContext[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [projectFilter, setProjectFilter] = useState("");
  const [projects, setProjects] = useState<Project[]>([]);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const [projectResult, taskResult] = await Promise.all([api.listProjects(), api.listTasks()]);
        if (!active) return;
        setProjects(projectResult.items);
        const projectNames = Object.fromEntries(projectResult.items.map((item) => [item.id, item.name]));
        const collections = await Promise.all(
          taskResult.items.slice(0, 60).map(async (task) => {
            const result = await api.listSources(task.id).catch(() => null);
            return (result?.items ?? []).map((source) => ({
              ...source,
              project_name: projectNames[source.project_id],
              task_title: task.title,
            }));
          }),
        );
        if (active) {
          setSources(collections.flat());
          setError(null);
        }
      } catch (cause) {
        if (active) setError(cause instanceof ApiError ? cause.message : "Cannot load documents.");
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const filtered = useMemo(() => {
    const term = search.trim().toLowerCase();
    return sources.filter((source) => {
      if (typeFilter && source.source_type !== typeFilter) return false;
      if (projectFilter && source.project_id !== projectFilter) return false;
      if (!term) return true;
      return `${source.source_name} ${source.detected_format ?? ""} ${source.task_title ?? ""}`.toLowerCase().includes(term);
    });
  }, [sources, search, typeFilter, projectFilter]);

  return (
    <div className="page-shell">
      <PageHeader
        eyebrow="LIBRARY"
        title="Documents"
        description="All source documents collected from task inputs: files, URLs and pasted text."
        actions={<Link href="/transformations/new" className="btn-primary"><PlusIcon size={15} /> Add a document</Link>}
      />
      <div className="flex flex-col gap-2 rounded-card border border-subtle bg-white p-3 sm:flex-row">
        <input className="field mt-0 flex-1" placeholder="Search documents…" value={search} onChange={(event) => setSearch(event.target.value)} aria-label="Search documents" />
        <select className="field mt-0 sm:w-[150px]" value={typeFilter} onChange={(event) => setTypeFilter(event.target.value)} aria-label="Filter by source type">
          <option value="">All types</option>
          <option value="file">Files</option>
          <option value="url">URLs</option>
          <option value="text">Text</option>
        </select>
        <select className="field mt-0 sm:w-[190px]" value={projectFilter} onChange={(event) => setProjectFilter(event.target.value)} aria-label="Filter by project">
          <option value="">All projects</option>
          {projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}
        </select>
      </div>
      {error ? <ErrorState message={error} /> : null}
      {loading ? <LoadingState label="Loading documents…" /> : null}
      {!loading && filtered.length === 0 ? (
        <EmptyState title="No documents found" description="Upload a file, add a URL or paste text in Create. Sources appear here after they are registered." />
      ) : null}
      {!loading && filtered.length > 0 ? (
        <ul className="grid gap-2.5 sm:grid-cols-2 xl:grid-cols-3">
          {filtered.map((source) => (
            <li key={source.id}>
              <Link href={`/documents/${source.id}`} className="panel block !p-4 transition-colors hover:border-[#c9e3ff]">
                <div className="flex items-start justify-between gap-2">
                  <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#edf6ff] text-[#3f7fbf]"><FileIcon size={15} /></span>
                  <StatusBadge status={source.ingestion_status} />
                </div>
                <p className="mt-2.5 truncate text-[13px] font-semibold text-primary">{source.source_name}</p>
                <p className="mt-0.5 text-[11px] text-tertiary">
                  {source.source_type} · {source.detected_format ?? "unknown"} · {source.file_size ? formatBytes(source.file_size) : "no size"}
                </p>
                <p className="mt-1.5 truncate text-[11px] text-secondary">
                  {source.project_name ?? source.project_id} / {source.task_title ?? source.task_id}
                </p>
              </Link>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

export function DocumentDetail({ id }: { id: string }) {
  const [source, setSource] = useState<IngestionSource | null>(null);
  const [content, setContent] = useState<SourceContent | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const result = await api.getSource(id);
      setSource(result);
      setError(null);
      const contentResult = await api.getSourceContent(id).catch(() => null);
      if (contentResult) setContent(contentResult);
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Could not load this document.");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    void load();
  }, [load]);

  if (loading && !source) return <div className="page-shell"><LoadingState label="Loading document…" /></div>;
  if (error || !source) return <div className="page-shell"><ErrorState message={error ?? "Document not found."} /><Link href="/documents" className="btn-secondary w-fit">Back to documents</Link></div>;

  return (
    <div className="page-shell">
      <PageHeader
        eyebrow="DOCUMENT"
        title={source.source_name}
        description={`${source.source_type} source in task ${source.task_id}`}
        actions={
          <>
            <Link href={`/tasks/${source.task_id}`} className="btn-secondary text-xs">Open task</Link>
            <Link href="/transformations/new" className="btn-primary text-xs">Use in a transformation</Link>
          </>
        }
      />
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <div className="flex flex-col gap-5">
          <section className="panel">
            <h2 className="panel-title">Extracted content</h2>
            {content?.text ? (
              <>
                <p className="mt-1 text-[11.5px] text-tertiary">
                  {content.word_count} words · {content.char_count} characters · method {content.extraction_method}
                </p>
                <pre className="mt-3 max-h-[400px] overflow-auto whitespace-pre-wrap break-words rounded-xl border border-subtle bg-[#fafcff] p-4 font-sans text-[13px] leading-relaxed text-primary">
                  {content.text}
                </pre>
                {content.segments.length > 0 ? (
                  <>
                    <h3 className="mt-4 text-[13px] font-semibold text-primary">Segments ({content.segment_total})</h3>
                    <ul className="mt-2 space-y-1.5">
                      {content.segments.slice(0, 20).map((segment) => (
                        <li key={segment.id} className="rounded-lg border border-subtle bg-white px-3 py-2 text-[12px]">
                          <span className="font-medium text-secondary">
                            {segment.page_number != null ? `Page ${segment.page_number}` : segment.slide_number != null ? `Slide ${segment.slide_number}` : segment.location_type}
                          </span>
                          <p className="mt-0.5 line-clamp-2 text-secondary">{segment.text}</p>
                        </li>
                      ))}
                    </ul>
                  </>
                ) : null}
              </>
            ) : (
              <p className="mt-2 text-[13px] text-secondary">
                No extracted text is stored yet. The source may still be processing or be a metadata-only format.
              </p>
            )}
          </section>
          <section className="panel">
            <h2 className="panel-title">Understanding</h2>
            <p className="mt-1 text-[12.5px] text-secondary">Observations produced by local understanding adapters for this source.</p>
            <div className="mt-3">
              <UnderstandingPanel sourceId={source.id} ingestionStatus={source.ingestion_status} textRole={source.text_role} />
            </div>
          </section>
        </div>
        <aside className="flex flex-col gap-5">
          <section className="panel">
            <h2 className="panel-title">Source details</h2>
            <dl className="mt-3 grid gap-2 text-[12.5px]">
              {[
                ["Status", <StatusBadge key="status" status={source.ingestion_status} />],
                ["Type", source.source_type],
                ["Format", source.detected_format ?? "unknown"],
                ["Media type", source.media_type ?? "—"],
                ["Size", source.file_size ? formatBytes(source.file_size) : "—"],
                ["Hash", source.content_hash ? `${source.content_hash.slice(0, 16)}…` : "—"],
                ["Submitted", formatDateTime(source.submitted_at)],
                ["Security", source.security_status],
              ].map(([label, value]) => (
                <div key={String(label)} className="flex justify-between gap-3">
                  <dt className="text-secondary">{label}</dt>
                  <dd className="text-right text-primary">{value as React.ReactNode}</dd>
                </div>
              ))}
            </dl>
            {source.error_detail ? <p className="mt-3 rounded-lg bg-[#fff1f2] px-3 py-2 text-[12px] text-[#a8434e]">{source.error_detail}</p> : null}
            {source.submitted_url ? (
              <p className="mt-3 break-all rounded-lg bg-[#f5f9ff] px-3 py-2 font-mono text-[11px] text-secondary">{source.submitted_url}</p>
            ) : null}
          </section>
          <section className="panel">
            <h2 className="panel-title">Traceability</h2>
            <p className="mt-2 text-[12.5px] leading-relaxed text-secondary">
              This source is linked to task <span className="font-mono text-[11px]">{source.task_id}</span>. Claims and evidence that cite
              this source appear in the task evidence and detail pages.
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              <Link href={`/tasks/${source.task_id}`} className="btn-soft !py-1.5 text-xs">Open task</Link>
              <Link href="/evidence" className="btn-secondary !py-1.5 text-xs">Evidence center</Link>
            </div>
          </section>
        </aside>
      </div>
    </div>
  );
}

export function DeliverableDetail({ id }: { id: string }) {
  const [entry, setEntry] = useState<DeliverableEntry | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    api
      .getDeliverable(id)
      .then((result) => { if (active) setEntry(result); })
      .catch((cause) => { if (active) setError(cause instanceof ApiError ? cause.message : "Could not load this deliverable."); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [id]);

  if (loading) return <div className="page-shell"><LoadingState label="Loading deliverable…" /></div>;
  if (error || !entry) return <div className="page-shell"><ErrorState message={error ?? "Deliverable not found."} /><Link href="/deliverables" className="btn-secondary w-fit">Back to catalogue</Link></div>;

  return (
    <div className="page-shell">
      <PageHeader
        eyebrow={`${entry.family_label} · ${entry.id}`}
        title={entry.name}
        description={entry.description || entry.purpose}
        actions={
          entry.selectable ? (
            <Link href={`/transformations/new?deliverable=${encodeURIComponent(entry.id)}`} className="btn-primary">Use this deliverable</Link>
          ) : (
            <span className="chip bg-[#fffaf1] text-[#8a6424]">Not selectable: {entry.blocked_reason || "unavailable"}</span>
          )
        }
      />
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <div className="flex flex-col gap-5">
          <section className="panel">
            <h2 className="panel-title">Purpose</h2>
            <p className="mt-2 text-[13px] leading-relaxed text-secondary">{entry.purpose}</p>
            <p className="mt-2 text-[12.5px] leading-relaxed text-secondary">{entry.description}</p>
            {entry.warnings.length > 0 ? (
              <ul className="mt-3 list-disc space-y-1 pl-4 text-[12px] text-[#8a6424]">
                {entry.warnings.map((warning) => <li key={warning}>{warning}</li>)}
              </ul>
            ) : null}
          </section>
          <section className="panel">
            <h2 className="panel-title">Required content sections</h2>
            {entry.sections.length === 0 ? (
              <p className="mt-2 text-[12.5px] text-secondary">No section list is defined.</p>
            ) : (
              <ol className="mt-3 space-y-2">
                {entry.sections.map((section, index) => (
                  <li key={section.id} className="flex items-start gap-2.5 rounded-xl border border-subtle bg-[#fafcff] px-3 py-2.5">
                    <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-[#edf6ff] text-[10.5px] font-semibold text-[#3f7fbf]">{index + 1}</span>
                    <span>
                      <span className="block text-[12.5px] font-semibold text-primary">{section.title}</span>
                      <span className="mt-0.5 block text-[11px] text-tertiary">
                        {section.id} · {section.required === false ? "optional" : "required"}
                        {section.visual ? " · visual" : ""}{section.tabular ? " · tabular" : ""}
                      </span>
                    </span>
                  </li>
                ))}
              </ol>
            )}
          </section>
        </div>
        <aside className="flex flex-col gap-5">
          <section className="panel">
            <h2 className="panel-title">Format and capability</h2>
            <dl className="mt-3 grid gap-2 text-[12.5px]">
              <div className="flex justify-between gap-2"><dt className="text-secondary">Status</dt><dd className="text-primary">{entry.status}</dd></div>
              <div className="flex justify-between gap-2"><dt className="text-secondary">Version</dt><dd className="text-primary">{entry.version}</dd></div>
              <div className="flex justify-between gap-2"><dt className="text-secondary">Capability</dt><dd className="text-primary">{entry.capability_state}</dd></div>
              <div className="flex justify-between gap-2"><dt className="text-secondary">Default format</dt><dd className="text-primary">{entry.default_format}</dd></div>
              <div className="flex justify-between gap-2"><dt className="text-secondary">Classification</dt><dd className="text-primary">{entry.default_classification}</dd></div>
            </dl>
            <p className="mt-3 text-[11px] text-tertiary">Supported formats</p>
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              {entry.supported_formats.map((format) => (
                <span key={format} className="rounded-full border border-[#d9ecff] bg-[#edf6ff] px-2.5 py-0.5 text-[11px] font-medium text-[#2c5f94]">{format}</span>
              ))}
            </div>
            <p className="mt-3 text-[11px] text-tertiary">Audience</p>
            <p className="mt-1 text-[12px] text-secondary">{entry.audiences.join(", ") || "—"}</p>
          </section>
          <section className="panel">
            <h2 className="panel-title">Related</h2>
            <div className="mt-3 flex flex-wrap gap-2">
              <Link href="/deliverables" className="btn-secondary !py-1.5 text-xs">All deliverables</Link>
              <Link href="/templates" className="btn-ghost !py-1.5 text-xs">Templates</Link>
              <Link href="/transformations/new" className="btn-soft !py-1.5 text-xs">Create transformation</Link>
            </div>
          </section>
        </aside>
      </div>
    </div>
  );
}

export function TemplatesCatalogView() {
  const [meta, setMeta] = useState<DeliverableMeta | null>(null);
  const [list, setList] = useState<DeliverableEntry[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([api.deliverableMeta(), api.listDeliverables()])
      .then(([metaResult, listResult]) => {
        if (!active) return;
        setMeta(metaResult);
        setList(listResult.items);
      })
      .catch((cause) => { if (active) setError(cause instanceof ApiError ? cause.message : "Cannot load templates."); });
    return () => { active = false; };
  }, []);

  return (
    <div className="page-shell">
      <PageHeader eyebrow="LIBRARY" title="Templates" description="Versioned layout templates bound to deliverable definitions. Templates style layout only; they never preset facts." />
      {error ? <ErrorState message={error} /> : null}
      {!meta ? <LoadingState label="Loading templates…" /> : (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {meta.templates.map((template) => {
            const bound = list.filter((item) => String(item.workflow?.template ?? "") === template.id);
            return (
              <Link key={template.id} href={`/templates/${encodeURIComponent(template.id)}`} className="panel !p-4 transition-colors hover:border-[#c9e3ff] hover:bg-[#fafcff]">
                <div className="flex items-start justify-between gap-2">
                  <p className="text-[13.5px] font-semibold text-primary">{template.id}</p>
                  <span className="rounded-full border border-subtle px-2 py-0.5 text-[10.5px] font-medium text-secondary">v{template.version}</span>
                </div>
                <p className="mt-1 text-[12px] leading-relaxed text-secondary">{template.description}</p>
                <p className="mt-2.5 text-[11px] text-tertiary">
                  {bound.length} bound deliverable(s) · preferred format {template.preferred_format} · citations {template.include_citations ? "included" : "optional"}
                </p>
              </Link>
            );
          })}
        </div>
      )}
    </div>
  );
}

export function TemplateDetail({ id }: { id: string }) {
  const [meta, setMeta] = useState<DeliverableMeta | null>(null);
  const [list, setList] = useState<DeliverableEntry[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([api.deliverableMeta(), api.listDeliverables()])
      .then(([metaResult, listResult]) => {
        if (!active) return;
        setMeta(metaResult);
        setList(listResult.items);
      })
      .catch((cause) => { if (active) setError(cause instanceof ApiError ? cause.message : "Cannot load template."); });
    return () => { active = false; };
  }, []);

  const template: DeliverableTemplate | undefined = meta?.templates.find((item) => item.id === id);
  if (error) return <div className="page-shell"><ErrorState message={error} /><Link href="/templates" className="btn-secondary w-fit">Back to templates</Link></div>;
  if (!meta) return <div className="page-shell"><LoadingState label="Loading template…" /></div>;
  if (!template) return <div className="page-shell"><ErrorState message="Template not found." /><Link href="/templates" className="btn-secondary w-fit">Back to templates</Link></div>;
  const bound = list.filter((item) => String(item.workflow?.template ?? "") === template.id);

  return (
    <div className="page-shell">
      <PageHeader
        eyebrow="TEMPLATE"
        title={template.id}
        description={template.description}
        actions={<Link href="/templates" className="btn-secondary text-xs">All templates</Link>}
      />
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
        <section className="panel">
          <h2 className="panel-title">Bound deliverables ({bound.length})</h2>
          {bound.length === 0 ? <p className="mt-2 text-[12.5px] text-secondary">No deliverables are bound to this template.</p> : (
            <ul className="mt-3 grid gap-2 sm:grid-cols-2">
              {bound.slice(0, 40).map((item) => (
                <li key={item.id}>
                  <Link href={`/deliverables/${encodeURIComponent(item.id)}`} className="block rounded-xl border border-subtle bg-[#fafcff] px-3 py-2.5 hover:border-[#c9e3ff]">
                    <span className="block text-[12.5px] font-semibold text-primary">{item.name}</span>
                    <span className="mt-0.5 block text-[11px] text-tertiary">{item.family_label} · {item.selectable ? "selectable" : "not selectable"}</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
        <aside className="panel">
          <h2 className="panel-title">Template settings</h2>
          <dl className="mt-3 grid gap-2 text-[12.5px]">
            <div className="flex justify-between"><dt className="text-secondary">Version</dt><dd className="text-primary">{template.version}</dd></div>
            <div className="flex justify-between"><dt className="text-secondary">Preferred format</dt><dd className="text-primary">{template.preferred_format}</dd></div>
            <div className="flex justify-between"><dt className="text-secondary">Citations</dt><dd className="text-primary">{template.include_citations ? "Included" : "Optional"}</dd></div>
            <div className="flex justify-between"><dt className="text-secondary">Speaker notes</dt><dd className="text-primary">{template.include_notes ? "Included" : "Not included"}</dd></div>
          </dl>
          <p className="mt-3 text-[11.5px] leading-relaxed text-tertiary">
            The template is read-only in this local release. Layout templates are versioned assets of the backend catalogue.
          </p>
        </aside>
      </div>
    </div>
  );
}

export function OutputDetail({ id }: { id: string }) {
  const { notify } = useToast();
  const [artifact, setArtifact] = useState<ArtifactEntry | null>(null);
  const [preview, setPreview] = useState<ArtifactPreview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const result = await api.getArtifact(id);
      setArtifact(result);
      setError(null);
      const previewResult = await api.previewArtifact(id).catch(() => null);
      if (previewResult) setPreview(previewResult);
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Could not load this output.");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => { void load(); }, [load]);

  const download = async () => {
    try {
      await api.downloadExportFile(`/api/v1/artifacts/${id}/download`);
      notify("Downloaded a review copy.", "success");
    } catch (cause) {
      notify(cause instanceof ApiError ? cause.message : "Download failed.", "danger");
    }
  };

  if (loading && !artifact) return <div className="page-shell"><LoadingState label="Loading output…" /></div>;
  if (error || !artifact) return <div className="page-shell"><ErrorState message={error ?? "Output not found."} /><Link href="/outputs" className="btn-secondary w-fit">Back to outputs</Link></div>;

  return (
    <div className="page-shell">
      <PageHeader
        eyebrow={`OUTPUT · ${artifact.format.toUpperCase()}`}
        title={artifact.filename}
        description={`${artifact.deliverable_id} · version ${artifact.version} · generation is not approval`}
        actions={
          <>
            <button type="button" className="btn-secondary text-xs" onClick={() => void download()}><DownloadIcon size={14} /> Download review copy</button>
            {artifact.content_version_id ? (
              <Link href={`/review/${artifact.content_version_id}`} className="btn-primary text-xs">Review and approve</Link>
            ) : null}
          </>
        }
      />
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <section className="panel">
          <h2 className="panel-title">Preview</h2>
          {preview ? (
            preview.preview_available ? (
              <pre className="mt-3 max-h-[520px] overflow-auto whitespace-pre-wrap break-words rounded-xl border border-subtle bg-[#fafcff] p-4 font-sans text-[13px] leading-relaxed text-primary">
                {preview.preview_text}
              </pre>
            ) : (
              <p className="mt-2 text-[12.5px] text-secondary">{preview.note || "A text preview is not available for this format."}</p>
            )
          ) : (
            <p className="mt-2 text-[12.5px] text-secondary">Preview is loading or unavailable.</p>
          )}
        </section>
        <div className="flex flex-col gap-5">
          <section className="panel">
            <h2 className="panel-title">Metadata</h2>
            <dl className="mt-3 grid gap-2 text-[12.5px]">
              <div className="flex justify-between gap-2"><dt className="text-secondary">Project</dt><dd><Link href={`/projects/${artifact.project_id}`} className="link">{artifact.project_id}</Link></dd></div>
              <div className="flex justify-between gap-2"><dt className="text-secondary">Task</dt><dd><Link href={`/tasks/${artifact.task_id}`} className="link">{artifact.task_id}</Link></dd></div>
              <div className="flex justify-between gap-2"><dt className="text-secondary">Transformation</dt><dd><Link href={`/transformations/${artifact.transformation_id}/workspace`} className="link">{artifact.transformation_id}</Link></dd></div>
              <div className="flex justify-between gap-2"><dt className="text-secondary">Size</dt><dd className="text-primary">{formatBytes(artifact.size_bytes)}</dd></div>
              <div className="flex justify-between gap-2"><dt className="text-secondary">MIME type</dt><dd className="text-primary">{artifact.mime_type}</dd></div>
              <div className="flex justify-between gap-2"><dt className="text-secondary">Created</dt><dd className="text-primary">{formatDateTime(artifact.created_at)}</dd></div>
              <div className="flex justify-between gap-2"><dt className="text-secondary">Renderer</dt><dd className="text-primary">{artifact.renderer_id} v{artifact.renderer_version}</dd></div>
            </dl>
          </section>
          <section className="panel">
            <h2 className="panel-title">Validation and security</h2>
            <div className="mt-3 flex flex-wrap gap-2">
              <span className={`chip ${artifact.validation?.valid === false ? "bg-[#fff1f2] text-[#a8434e]" : "bg-[#eaf7f1] text-[#2c9972]"}`}>
                {artifact.validation?.valid === false ? "Validation failed" : "Validation passed"}
              </span>
              <span className="chip bg-[#edf6ff] text-[#2c5f94]">Security: {artifact.security?.outcome ?? artifact.security_status ?? "pending"}</span>
              {artifact.security?.release_blocked ? <span className="chip bg-[#fff1f2] text-[#a8434e]">Release blocked</span> : null}
            </div>
            {Array.isArray(artifact.validation?.errors) && artifact.validation.errors.length > 0 ? (
              <ul className="mt-2 list-disc space-y-1 pl-4 text-[11.5px] text-[#a8434e]">
                {(artifact.validation.errors as unknown[]).map((item, index) => <li key={index}>{typeof item === "string" ? item : JSON.stringify(item)}</li>)}
              </ul>
            ) : null}
            <p className="mt-3 text-[11.5px] leading-relaxed text-tertiary">
              Approved exports come from the review workspace. A review copy does not mean the output is approved.
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              <Link href={`/transformations/${artifact.transformation_id}/workspace`} className="btn-soft !py-1.5 text-xs">Open transformation</Link>
              <Link href="/outputs" className="btn-ghost !py-1.5 text-xs">All outputs</Link>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
