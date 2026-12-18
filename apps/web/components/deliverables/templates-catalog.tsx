"use client";

import { useEffect, useState } from "react";

import { ApiError, api } from "@/lib/api";
import type { DeliverableListResponse, DeliverableMeta } from "@/lib/deliverable-types";

export function TemplatesCatalog() {
  const [meta, setMeta] = useState<DeliverableMeta | null>(null);
  const [listing, setListing] = useState<DeliverableListResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    Promise.all([api.deliverableMeta(), api.listDeliverables()])
      .then(([metaResult, listResult]) => {
        if (!mounted) return;
        setMeta(metaResult);
        setListing(listResult);
      })
      .catch((cause) => {
        if (mounted) setError(cause instanceof ApiError ? cause.message : "Cannot load templates.");
      });
    return () => {
      mounted = false;
    };
  }, []);

  if (error) return <p className="text-sm text-[var(--danger)]">{error}</p>;
  if (!meta) return <p className="text-sm text-tertiary">Loading templates…</p>;

  return (
    <div className="space-y-3">
      <p className="text-xs text-secondary">
        Templates preset layout and styling only. They never preset facts. A template is bound to a deliverable
        definition and cannot change its required sections.
      </p>
      {meta.templates.map((template) => {
        const bound = (listing?.items ?? []).filter((item) => String(item.workflow?.template ?? "") === template.id);
        const active = bound.filter((item) => item.selectable).length;
        return (
          <section key={template.id} className="card p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="panel-title">{template.id}</h2>
                <p className="text-xs text-secondary">{template.description}</p>
              </div>
              <span className="rounded-full border border-line px-2 py-0.5 text-[10.5px] font-semibold text-secondary">
                v{template.version} · {template.preferred_format}
              </span>
            </div>
            <p className="mt-2 text-[11px] text-tertiary">
              {bound.length} deliverable definition(s) · {active} production ready · citations{" "}
              {template.include_citations ? "included" : "optional"} · speaker notes{" "}
              {template.include_notes ? "included" : "not included"}
            </p>
            {bound.length > 0 ? (
              <p className="mt-1 text-[11px] text-secondary">
                Examples: {bound.filter((item) => item.selectable).slice(0, 4).map((item) => item.name).join(", ") || "none selectable yet"}
              </p>
            ) : null}
          </section>
        );
      })}
    </div>
  );
}
