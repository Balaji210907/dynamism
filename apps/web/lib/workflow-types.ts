export type WorkflowStatus =
  | "CREATED"
  | "PLANNING"
  | "VALIDATING"
  | "AWAITING_APPROVAL"
  | "READY"
  | "RUNNING"
  | "PAUSED"
  | "CANCELLING"
  | "SUCCEEDED"
  | "PARTIALLY_SUCCEEDED"
  | "FAILED"
  | "BLOCKED"
  | "CANCELLED";

export const WORKFLOW_TERMINAL: string[] = [
  "SUCCEEDED",
  "PARTIALLY_SUCCEEDED",
  "FAILED",
  "BLOCKED",
  "CANCELLED",
];

export interface WorkflowPlanTask {
  key: string;
  ordinal: number;
  title: string;
  purpose: string;
  agent_id: string;
  agent_version: string;
  required: boolean;
  skills: string[];
  optional_skills: string[];
  tools: string[];
  depends_on: string[];
  condition: Record<string, unknown>;
  input_refs: string[];
  on_dependency_failure: string;
  input: Record<string, unknown>;
  output_contract: Record<string, unknown>;
  timeout_seconds: number | null;
  retry_policy: { max_attempts?: number; retry_on?: string[] };
}

export interface WorkflowPlan {
  version: number;
  objective: string;
  focus: string;
  planner_mode: string;
  planner_is_mock: boolean;
  tasks: WorkflowPlanTask[];
  graph: {
    nodes: { key: string; agent_id: string; required: boolean }[];
    edges: { from: string; to: string }[];
    parallel_groups: string[][];
    topological_order: string[];
    has_parallel_group: boolean;
  };
  validation: {
    valid: boolean;
    errors: { code: string; task_key: string; field: string; detail: string }[];
    warnings: string[];
    checks: Record<string, string>;
    limits: Record<string, number>;
  };
  approval: { required: boolean; reason: string; model_tasks: number };
  limitations: string[];
  unsupported_operations: { operation: string; matched: string }[];
  constraints: Record<string, number | string>;
}

export interface WorkflowTask {
  id: string;
  task_key: string;
  ordinal: number;
  title: string;
  purpose: string;
  agent_id: string;
  agent_version: string;
  required: boolean;
  skills: string[];
  depends_on: string[];
  condition: Record<string, unknown>;
  input_refs: string[];
  on_dependency_failure: string;
  input: Record<string, unknown>;
  output_contract: Record<string, unknown>;
  timeout_seconds: number;
  retry_policy: { max_attempts?: number; retry_on?: string[] };
  status: string;
  attempt: number;
  execution_id: string | null;
  executions: {
    execution_id: string;
    status: string;
    error_code: string | null;
    attempt: number;
    finished_at: string | null;
  }[];
  output_sha256: string | null;
  validation: Record<string, unknown>;
  warnings: string[];
  error_code: string | null;
  error_detail: string | null;
  blocked_by: string[];
  queued_at: string | null;
  started_at: string | null;
  finished_at: string | null;
  duration_ms: number;
  queue_ms: number;
}

export interface Workflow {
  id: string;
  workflow_id: string;
  project_id: string;
  task_id: string;
  conversation_id: string | null;
  objective: string;
  focus: string;
  constraints: Record<string, unknown>;
  status: WorkflowStatus | string;
  planner_mode: string;
  planner_is_mock: boolean;
  planner_warnings: string[];
  plan_version: number;
  approval_required: boolean;
  approval_state: string;
  approval_reason: string;
  approved_by: string | null;
  approved_at: string | null;
  max_parallelism: number;
  pause_requested: boolean;
  cancel_requested: boolean;
  run_count: number;
  recovery_warnings: string[];
  error_code: string | null;
  error_detail: string | null;
  result_available: boolean;
  task_counts: Record<string, number>;
  plan: WorkflowPlan | null;
  created_at: string | null;
  updated_at: string | null;
  started_at: string | null;
  finished_at: string | null;
  tasks?: WorkflowTask[];
}

export interface WorkflowFinding {
  task_key: string;
  agent_id: string;
  agent_version: string;
  execution_id: string;
  source_kind: string;
  statement: string;
  kind: string;
  support: string;
  evidence_ids: string[];
  citations: {
    evidence_id: string;
    source_id: string;
    location: unknown;
    text_hash: string;
    classification: string;
  }[];
  also_from?: { task_key: string; agent_id: string; execution_id: string }[];
  code?: string;
  severity?: string;
}

export interface WorkflowConflict {
  type: string;
  reason: string;
  resolution: string;
  task_keys: string[];
  execution_ids: string[];
  evidence_ids: string[];
  findings: WorkflowFinding[];
  note: string;
}

export interface WorkflowResult {
  result_kind: string;
  note: string;
  workflow_id: string;
  project_id: string;
  task_id: string;
  workflow_status: string;
  reason: string;
  plan_version: number;
  completeness: {
    mandatory_total: number;
    mandatory_succeeded: number;
    mandatory_with_warnings: number;
    mandatory_failed: number;
    mandatory_blocked: number;
    mandatory_skipped: number;
    mandatory_cancelled: number;
    optional_total: number;
    optional_succeeded: number;
    optional_with_warnings: number;
    optional_failed: number;
    optional_blocked: number;
    optional_skipped: number;
    optional_cancelled: number;
    all_mandatory_complete: boolean;
  };
  tasks: {
    task_key: string;
    title: string;
    agent_id: string;
    agent_version: string;
    required: boolean;
    status: string;
    attempts: number;
    execution_id: string | null;
    execution_ref: string | null;
    output_sha256: string | null;
    citations_count: number;
    duration_ms: number;
    queue_ms: number;
    warnings: string[];
    error_code: string | null;
    blocked_by: string[];
  }[];
  summaries: { task_key: string; agent_id: string; execution_id: string; kind: string; text: string }[];
  findings: WorkflowFinding[];
  conflicts: WorkflowConflict[];
  unresolved_conflicts: number;
  limitations: string[];
  warnings: string[];
  blockers: { task_key: string; required: boolean; status: string; error_code: string | null; blocked_by: string[] }[];
  provenance: {
    execution_ids: string[];
    agent_versions: Record<string, string[]>;
    evidence_policy: string;
  };
  counts: Record<string, number>;
  planner?: { mode: string; is_mock: boolean; warnings: string[] };
  recovery_warnings?: string[];
  timing?: { started_at: string | null; finished_at: string | null; duration_ms: number; max_parallelism: number; run_count: number };
}

export interface WorkflowCheckpoint {
  id: string;
  workflow_id: string;
  version: number;
  reason: string;
  state: {
    status?: string;
    plan_version?: number;
    tasks?: { key: string; status: string; attempt: number }[];
  } | null;
  corrupt: boolean;
  created_at: string | null;
}
