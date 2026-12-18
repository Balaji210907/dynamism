import type { PlanStage } from "@/lib/types";

export function PlanPreview({ stages }: { stages: PlanStage[] }) {
  if (stages.length === 0) {
    return <p className="text-sm text-secondary">No plan yet. Create the task to generate one.</p>;
  }
  return (
    <ol className="flex flex-col gap-0" aria-label="Execution plan">
      {stages.map((stage, index) => (
        <li key={stage.stage} className="flex gap-3">
          <div className="flex flex-col items-center">
            <span
              className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full border text-[11px] font-medium ${
                stage.available
                  ? "border-[var(--accent)] text-[var(--accent)]"
                  : "border-subtle text-tertiary"
              }`}
              aria-hidden
            >
              {index + 1}
            </span>
            {index < stages.length - 1 ? <span className="my-1 w-px flex-1 bg-[var(--border-subtle)]" /> : null}
          </div>
          <div className="pb-4">
            <p className="text-sm font-medium text-primary">{stage.label}</p>
            <p className="text-xs text-tertiary">
              Phase {stage.phase}
              {stage.available ? " · available now" : " · planned"}
            </p>
          </div>
        </li>
      ))}
    </ol>
  );
}
