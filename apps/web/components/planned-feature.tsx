import Link from "next/link";

import { EmptyState, PageHeader } from "./empty-state";

export function PlannedFeature({
  title,
  eyebrow,
  phase,
  summary,
  now,
  later,
}: {
  title: string;
  eyebrow: string;
  phase: string;
  summary: string;
  now: string[];
  later: string[];
}) {
  return (
    <div className="mx-auto flex max-w-reading flex-col gap-6">
      <PageHeader
        eyebrow={eyebrow}
        title={title}
        description={summary}
        actions={<span className="chip border border-subtle text-tertiary">Planned · Phase {phase}</span>}
      />
      <section className="card p-5">
        <h2 className="panel-title">What exists today</h2>
        <ul className="mt-2 flex flex-col gap-2 text-sm text-secondary">
          {now.map((item) => (
            <li key={item} className="flex gap-2">
              <span aria-hidden className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-[var(--success)]" />
              {item}
            </li>
          ))}
        </ul>
      </section>
      <section className="card p-5">
        <h2 className="panel-title">What this page will do in Phase {phase}</h2>
        <ul className="mt-2 flex flex-col gap-2 text-sm text-secondary">
          {later.map((item) => (
            <li key={item} className="flex gap-2">
              <span aria-hidden className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-[var(--border-strong)]" />
              {item}
            </li>
          ))}
        </ul>
      </section>
      <EmptyState
        title="This feature is not built yet"
        description="DYNAMISM does not show fake content. This page stays honest until the feature behind it exists and passes its acceptance tests."
        action={
          <Link href="/tasks/new" className="btn-primary">
            Go to the task composer
          </Link>
        }
      />
    </div>
  );
}
