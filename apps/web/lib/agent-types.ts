export type AgentFamily = "intelligence" | "content" | "governance";
export type AgentState = "READY" | "REGISTERED" | "DISABLED" | "DEPRECATED";
export type AgentExecutionStatus =
  | "VALIDATING"
  | "QUEUED"
  | "RUNNING"
  | "SUCCEEDED"
  | "PARTIAL"
  | "FAILED"
  | "CANCELLED"
  | "BLOCKED";
export type SkillState =
  | "DISCOVERED"
  | "QUARANTINED"
  | "VALIDATING"
  | "REGISTERED"
  | "ACTIVE"
  | "DISABLED"
  | "DEPRECATED"
  | "REJECTED";

export interface AgentSkillRefs {
  required: string[];
  optional: string[];
  failure_policy: string;
}

export interface AgentSkillDetail {
  id: string;
  name: string;
  state: SkillState;
}

export interface ToolEntry {
  id: string;
  description: string;
  input_schema: Record<string, unknown>;
  output_schema: Record<string, unknown>;
  allowed_callers: string[];
  required_permission: string;
  data_scope: string;
  read_only: boolean;
  side_effects: string;
  idempotent: boolean;
  timeout_seconds: number;
  max_calls: number;
}

export interface AgentEntry {
  id: string;
  name: string;
  version: string;
  family: AgentFamily;
  status: string;
  state: AgentState;
  can_execute: boolean;
  maintainer: string;
  purpose: string;
  use_cases: string[];
  task_categories: string[];
  limitations: string[];
  expected_outputs: string[];
  model_requirements: {
    capability: string;
    min_context_tokens: number;
    temperature: number;
    max_output_tokens: number;
  };
  input_schema: Record<string, unknown>;
  output_schema: Record<string, unknown>;
  skills: AgentSkillRefs;
  tools: string[];
  context_permissions: {
    allowed_classifications: string[];
    max_evidence_items: number;
    max_context_chars: number;
    include_claims: boolean;
    allow_full_source_text: boolean;
  };
  limits: {
    max_steps: number;
    max_model_calls: number;
    max_total_tokens: number;
    max_wall_clock_s: number;
    max_tool_calls: number;
  };
  governance: {
    required_permissions: string[];
    project_access: string;
    sensitive_data: string;
    human_approval_required: boolean;
  };
  quality: {
    output_validation: string;
    require_citations: boolean;
    criteria: string[];
  };
  error_handling: Record<string, string>;
  tests: string[];
  evaluation: string[];
  integrity: string;
  skill_details?: AgentSkillDetail[];
  tool_details?: ToolEntry[];
}

export interface AgentSkillSuggestion {
  skill_id: string;
  name: string;
  version: string;
  reason: string;
  matched_keywords: string[];
  confidence: string;
  state: "suggested";
}

export interface SelectedSkill {
  id: string;
  version: string;
  activation: "EXPLICIT" | "MANUAL" | "AUTO" | "REQUIRED";
  reason: string;
  required_by?: string;
}

export interface AgentToolCall {
  tool_call_id: string;
  tool_id: string;
  agent_id: string;
  skill_id: string;
  arguments: Record<string, unknown>;
  result_count: number;
  status: string;
  read_only: boolean;
  idempotent: boolean;
}

export interface AgentModelCall {
  request_id: string;
  capability: string;
  skill_id: string;
  skill_version: string;
  attempt: number;
  prompt_sha256: string;
  prompt_chars: number;
  status: string;
  error_code?: string;
  model_id?: string;
  model_name?: string;
  runtime?: string;
  model_digest?: string;
  is_mock?: boolean;
  usage?: Record<string, number>;
  timing_ms?: number;
  duration_ms?: number;
}

export interface AgentExecution {
  id: string;
  execution_id: string;
  agent_id: string;
  agent_version: string;
  family: AgentFamily;
  project_id: string;
  task_id: string;
  request_id: string;
  status: AgentExecutionStatus;
  input: { instruction: string; focus?: string };
  output: Record<string, unknown> | null;
  output_sha256: string | null;
  skills: SelectedSkill[];
  tool_calls: AgentToolCall[];
  model_calls: AgentModelCall[];
  validation: {
    schema_valid?: boolean;
    citation_valid?: boolean;
    citations?: { evidence_id: string; source_id: string; latest?: string; classification?: string }[];
    error_code?: string;
    error?: string;
    output_schema?: string;
    model_capability?: string;
  };
  warnings: string[];
  context: {
    evidence_count?: number;
    claims_count?: number;
    withheld?: Record<string, number>;
    token_estimate?: number;
    security_findings?: { code: string; evidence_id?: string }[];
    suggestions?: AgentSkillSuggestion[];
    auto_added?: string[];
    suppressed_optional?: string[];
    unavailable_optional?: { skill_id: string; state: string }[];
  };
  suggestions: AgentSkillSuggestion[];
  auto_added: string[];
  suppressed_optional: string[];
  unavailable_optional: { skill_id: string; state: string }[];
  error_code: string | null;
  error_detail: string | null;
  is_mock: boolean;
  duration_ms: number;
  context_ms: number;
  tool_ms: number;
  skill_ms: number;
  model_ms: number;
  created_at: string | null;
  started_at: string | null;
  finished_at: string | null;
}

export interface SkillEntry {
  id: string;
  name: string;
  version: string;
  description: string;
  category: string;
  origin: string;
  maintainer: string;
  licence: string;
  implementation: string;
  status: SkillState;
  state_reason: string;
  enabled: boolean;
  purpose: string;
  operations: string[];
  capabilities: string[];
  compatible_agents: string[];
  aliases: string[];
  input_schema: Record<string, unknown>;
  output_schema: Record<string, unknown>;
  requires: { capabilities: string[]; tools: string[]; skills: string[] };
  permissions: Record<string, unknown>;
  limits: Record<string, number>;
  behaviour: string;
  failure_behaviour: string;
  activation: { auto_detect: boolean; keywords: string[] };
  skills_conflicts: string[];
  provenance: Record<string, string>;
  tests: string[];
  validation: {
    manifest: string;
    lifecycle: string;
    declared_tests: number;
    test_status: string;
    implementation_available: boolean;
  };
  usage: { executions: number; versions?: string[] };
  compatible_agent_details?: { id: string; name: string; state: string }[];
}
