import type { ReactNode } from "react";

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center gap-2.5 rounded-card border border-dashed border-[#c9e3ff] bg-[#fafcff] px-6 py-12 text-center">
      <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#edf6ff]">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#5a9ad9" strokeWidth="1.5" aria-hidden>
          <path d="M4 7a2 2 0 0 1 2-2h4l2 2h6a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2Z" strokeLinejoin="round" />
        </svg>
      </span>
      <h3 className="text-[15px] font-semibold text-primary">{title}</h3>
      <p className="max-w-md text-[13px] text-secondary">{description}</p>
      {action}
    </div>
  );
}

export function PageHeader({
  title,
  description,
  actions,
  eyebrow,
}: {
  title: string;
  description?: string;
  actions?: ReactNode;
  eyebrow?: string;
}) {
  return (
    <div className="flex flex-col gap-3 border-b border-subtle pb-4 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        {eyebrow ? (
          <p className="text-[10.5px] font-semibold uppercase tracking-[0.12em] text-[#3f7fbf]">{eyebrow}</p>
        ) : null}
        <h1 className="mt-0.5 text-[22px] font-semibold tracking-[-0.01em] text-primary">{title}</h1>
        {description ? <p className="mt-1 max-w-2xl text-[13px] leading-relaxed text-secondary">{description}</p> : null}
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
    </div>
  );
}

export function LoadingState({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="flex flex-col gap-3" role="status" aria-live="polite">
      <div className="skeleton h-5 w-48" />
      <div className="skeleton h-24 w-full" />
      <p className="text-xs text-tertiary">{label}</p>
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="rounded-card border border-[#f3c9ce] bg-[#fff7f8] px-4 py-3 text-sm text-[#a8434e]">
      <p>{message}</p>
      {onRetry ? (
        <button type="button" className="btn-secondary mt-2 !py-1.5 text-xs" onClick={onRetry}>
          Try again
        </button>
      ) : null}
    </div>
  );
}

export function GapNotice({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="rounded-card border border-[#f0dcb8] bg-[#fffaf1] px-4 py-3">
      <p className="text-[13px] font-semibold text-[#8a6424]">{title}</p>
      <div className="mt-1 text-[12.5px] leading-relaxed text-[#7b653f]">{children}</div>
    </div>
  );
}
