export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  // API timestamps are UTC without a suffix; parse them as UTC, not local time.
  const normalized = /(Z|[+-]\d{2}:?\d{2})$/.test(value) ? value : `${value}Z`;
  const date = new Date(normalized);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

export function formatCount(value: number): string {
  // A fixed locale keeps server and client markup identical (no hydration mismatch).
  return new Intl.NumberFormat("en-US").format(value);
}

export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const index = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  return `${(bytes / 1024 ** index).toFixed(index === 0 ? 0 : 1)} ${units[index]}`;
}

export function relativeTime(value: string | null | undefined): string {
  if (!value) return "—";
  // API timestamps are UTC without a suffix; parse them as UTC, not local time.
  const normalized = /(Z|[+-]\d{2}:?\d{2})$/.test(value) ? value : `${value}Z`;
  const date = new Date(normalized);
  if (Number.isNaN(date.getTime())) return "—";
  const seconds = Math.round((date.getTime() - Date.now()) / 1000);
  const abs = Math.abs(seconds);
  const formatter = new Intl.RelativeTimeFormat(undefined, { numeric: "auto" });
  if (abs < 60) return formatter.format(seconds, "second");
  if (abs < 3600) return formatter.format(Math.round(seconds / 60), "minute");
  if (abs < 86400) return formatter.format(Math.round(seconds / 3600), "hour");
  return formatter.format(Math.round(seconds / 86400), "day");
}

export function statusTone(status: string): "info" | "success" | "warning" | "danger" | "neutral" {
  switch (status) {
    case "SUCCEEDED":
    case "PLANNED":
    case "COMPLETED":
    case "GENERATED":
    case "ok":
    case "available":
      return "success";
    case "RUNNING":
    case "QUEUED":
    case "VALIDATING":
    case "SECURITY_CHECKING":
    case "EXTRACTING":
    case "NORMALIZING":
    case "CREATED":
    case "PLANNING":
    case "READY":
    case "PAUSED":
    case "CANCELLING":
    case "RETRYING":
    case "degraded":
      return "info";
    case "PARTIAL":
    case "GENERATED_WITH_WARNINGS":
    case "PARTIALLY_GENERATED":
    case "COMPLETED_WITH_WARNINGS":
    case "AWAITING_APPROVAL":
    case "AWAITING_HUMAN_REVIEW":
    case "REGENERATION_REQUESTED":
    case "PARTIALLY_SUCCEEDED":
    case "SUCCEEDED_WITH_WARNINGS":
    case "NEEDS_REVIEW":
    case "INCOMPLETE":
      return "warning";
    case "APPROVED":
    case "EXPORT_READY":
    case "DOWNLOADED":
    case "PASS":
      return "success";
    case "REJECTED":
    case "APPROVAL_REVOKED":
    case "SECURITY_QUARANTINED":
      return "danger";
    case "EDITED":
      return "info";
    case "FAILED":
    case "BLOCKED":
    case "UNAVAILABLE":
    case "unavailable":
      return "danger";
    case "CANCELLED":
      return "warning";
    default:
      return "neutral";
  }
}

export function humanStatus(status: string): string {
  const map: Record<string, string> = {
    DRAFT: "Draft",
    QUEUED: "Queued",
    RUNNING: "Running",
    PLANNED: "Plan ready",
    PARTIAL: "Partial success",
    PENDING: "Waiting",
    VALIDATING: "Validating",
    SECURITY_CHECKING: "Security checking",
    EXTRACTING: "Extracting",
    NORMALIZING: "Normalizing",
    COMPLETED: "Completed",
    COMPLETED_WITH_WARNINGS: "Completed with warnings",
    SKIPPED: "Skipped",
    SUCCEEDED: "Succeeded",
    SUCCEEDED_WITH_WARNINGS: "Succeeded with warnings",
    FAILED: "Failed",
    CANCELLED: "Cancelled",
    CREATED: "Created",
    PLANNING: "Planning",
    AWAITING_APPROVAL: "Awaiting approval",
    AWAITING_HUMAN_REVIEW: "Awaiting human review",
    EDITED: "Edited",
    REGENERATION_REQUESTED: "Regeneration requested",
    APPROVED: "Approved",
    REJECTED: "Rejected",
    EXPORT_READY: "Export ready",
    DOWNLOADED: "Downloaded",
    APPROVAL_REVOKED: "Approval revoked",
    SECURITY_QUARANTINED: "Security quarantined",
    PASS: "Pass",
    NEEDS_REVIEW: "Needs review",
    INCOMPLETE: "Incomplete",
    READY: "Ready",
    PAUSED: "Paused",
    CANCELLING: "Cancelling",
    PARTIALLY_SUCCEEDED: "Partially succeeded",
    GENERATED: "Generated",
    GENERATED_WITH_WARNINGS: "Generated with warnings",
    PARTIALLY_GENERATED: "Partially generated",
    SOURCE_RESOLUTION: "Resolving sources",
    SOURCE_PREPARATION: "Preparing sources",
    UNDERSTANDING: "Understanding sources",
    EVIDENCE: "Building evidence",
    GENERATION: "Generating outputs",
    VALIDATION: "Validating outputs",
    SECURITY_CHECK: "Security check",
    REVIEW: "Awaiting review",
    BLOCKED: "Blocked",
    RETRYING: "Retrying",
    ok: "Available",
    degraded: "Degraded",
    unavailable: "Unavailable",
  };
  if (map[status]) return map[status];
  return status
    .toLowerCase()
    .split(/[_\s]+/)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}
