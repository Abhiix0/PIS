import { request } from "./client";

export interface Profile {
  user_id: string;
  display_name: string;
  institution: string | null;
  degree_field: string | null;
  branch: string | null;
  graduation_year: number | null;
  cgpa: number | null;
  direction_key: string | null;
  onboarding_completed_at: string | null;
  created_at: string;
  updated_at: string | null;
}
export type ProfileInput = Pick<
  Profile,
  "display_name" | "institution" | "degree_field" | "graduation_year" | "cgpa" | "direction_key"
>;
export interface Direction {
  key: string;
  label: string;
  description: string;
}
export interface Me {
  user_id: string;
  email: string | null;
  profile: Profile | null;
  onboarding_complete: boolean;
}
export interface Integration {
  id: string;
  provider: string;
  external_username: string;
  status: string;
  last_attempt_at: string | null;
  last_success_at: string | null;
}
export interface Skill {
  key: string;
  dimension_key: string;
  dimension_label: string;
  label: string;
  description: string;
}
export interface Evidence {
  id: string;
  source: string;
  evidence_type: string;
  strength_class: string;
  provenance: Record<string, unknown>;
  payload: Record<string, unknown>;
  availability: string;
  collected_at: string;
  fresh_until: string | null;
  skill_keys: string[];
}
export type DeclarationLevel = "none" | "beginner" | "intermediate" | "advanced";
export interface ProjectEvidence {
  id: string;
  title: string;
  description: string;
  reference: string | null;
  skill_keys: string[];
  contributions: string;
  source: "user_submission";
  verification_status: string;
  repository?: string | null;
  pinned_sha?: string | null;
  rubric_version?: string | null;
  owner_verified?: boolean;
  evaluated_at?: string | null;
  submitted_at: string;
  updated_at: string;
}

export interface AssessmentModule {
  key: string;
  label: string;
  item_count: number;
  available: boolean;
  in_progress_id: string | null;
  last_submitted_at: string | null;
  cooldown_until: string | null;
}
export interface AssessmentItem {
  id: string;
  position: number;
  skill_key: string;
  level: number;
  kind: "single" | "multi" | "exact";
  stem: string;
  options: { id: string; text: string }[] | null;
  response: string | string[] | null;
  is_correct?: boolean;
  explanation?: string;
}
export interface AssessmentAttempt {
  id: string;
  module_key: string;
  bank_version: string;
  status: "in_progress" | "submitted" | "abandoned";
  repeated_items: boolean;
  started_at: string;
  submitted_at?: string | null;
  items: AssessmentItem[];
  results?: {
    skill_key: string;
    l1_correct: number;
    l1_total: number;
    l1_answered: number;
    l2_correct: number;
    l2_total: number;
    l2_answered: number;
    level: number | null;
    result_status: string;
  }[];
}
export interface ProjectCriterion {
  key: string;
  skill_key: string;
  level: number;
  method: "D" | "H";
  needs_pointer: boolean;
  description: string;
  check: { type: string };
}
export interface ProjectCriterionClaim {
  id?: string;
  criterion_key: string;
  pointer_path: string | null;
  start_line: number | null;
  end_line: number | null;
}
export interface ProjectEvaluation {
  id: string;
  project_id: string;
  repository: string;
  pinned_sha: string;
  rubric_version: string;
  owner_verified: boolean;
  status: string;
  evaluated_at: string;
  results: {
    criterion_key: string;
    skill_key: string;
    level: number;
    method: "D" | "H";
    outcome: string;
    detail: Record<string, unknown>;
  }[];
  limitations: string[];
}

export const getMe = () => request<Me>("/api/v1/me");
export const putProfile = (p: ProfileInput) =>
  request<Profile>("/api/v1/me/profile", { method: "PUT", body: p });
export const getDirections = () => request<Direction[]>("/api/v1/directions");
export const completeOnboarding = () =>
  request<{ onboarding_complete: boolean; profile: Profile }>("/api/v1/me/onboarding/complete", {
    method: "POST",
  });
export const getIntegrations = () => request<{ items: Integration[] }>("/api/v1/integrations");
export const getSkills = () => request<Skill[]>("/api/v1/taxonomy/skills");
export const getGitHubEvidence = () => request<Evidence[]>("/api/v1/evidence?source=github&limit=100");
export const getDeclarations = () => request<Evidence[]>("/api/v1/me/declarations");
export const putDeclarations = (items: { skill_key: string; level: DeclarationLevel }[]) =>
  request<Evidence[]>("/api/v1/me/declarations", { method: "PUT", body: { items } });
export const getProjects = () => request<ProjectEvidence[]>("/api/v1/projects");
export const createProject = (
  payload: Omit<ProjectEvidence, "id" | "source" | "verification_status" | "submitted_at" | "updated_at">,
) => request<ProjectEvidence>("/api/v1/projects", { method: "POST", body: payload });
export const updateProject = (
  id: string,
  payload: Omit<ProjectEvidence, "id" | "source" | "verification_status" | "submitted_at" | "updated_at">,
) => request<ProjectEvidence>(`/api/v1/projects/${id}`, { method: "PUT", body: payload });
export const deleteProject = (id: string) => request<void>(`/api/v1/projects/${id}`, { method: "DELETE" });
export const getProjectRubric = () =>
  request<{ version: string; criteria: ProjectCriterion[] }>("/api/v1/rubrics/project");
export const getProjectClaims = (id: string) =>
  request<ProjectCriterionClaim[]>(`/api/v1/projects/${id}/claims`);
export const putProjectClaims = (id: string, items: ProjectCriterionClaim[]) =>
  request<ProjectCriterionClaim[]>(`/api/v1/projects/${id}/claims`, { method: "PUT", body: { items } });
export const evaluateProject = (id: string) =>
  request<ProjectEvaluation>(`/api/v1/projects/${id}/evaluate`, { method: "POST" });
export const getProjectEvaluation = (id: string) =>
  request<ProjectEvaluation>(`/api/v1/projects/${id}/verification/latest`);
export const getAssessmentModules = () => request<AssessmentModule[]>("/api/v1/assessment-modules");
export const getAssessmentAttempts = () => request<{ items: AssessmentAttempt[] }>("/api/v1/attempts");
export const getAssessmentAttempt = (id: string) => request<AssessmentAttempt>(`/api/v1/attempts/${id}`);
export const startAssessmentAttempt = (module: string) =>
  request<AssessmentAttempt>(`/api/v1/assessment-modules/${module}/attempts`, { method: "POST" });
export const saveAssessmentResponse = (attemptId: string, itemId: string, response: string | string[]) =>
  request<AssessmentAttempt>(`/api/v1/attempts/${attemptId}/responses/${itemId}`, {
    method: "PUT",
    body: { response },
  });
export const submitAssessmentAttempt = (id: string) =>
  request<AssessmentAttempt>(`/api/v1/attempts/${id}/submit`, { method: "POST" });
export const logoutServer = (token?: string) => request<void>("/auth/logout", { method: "POST", token });

export interface SkillFinding {
  skill_key: string;
  skill_label: string;
  category:
    | "evidence_supported"
    | "declared_unverified"
    | "contextual_signal"
    | "insufficient_evidence"
    | "requires_validation"
    | "demonstrated_gap";
  capability: string;
  evidence_status: string;
  confidence: "low" | "medium" | "high";
  gap_status: "met" | "gap" | "unknown" | "unreliable";
  gap_size: number | null;
  target_level: number;
  criticality: string;
  ceiling: number;
  declaration_status: "declared" | "missing";
  target_exceeds_ceiling: boolean;
  declared_level: number | null;
  observed_signal_count: number;
  stale_evidence_count: number;
  assessment_repeated: boolean;
  explanation: string;
  evidence_refs: {
    id: string;
    source: string;
    evidence_type: string;
    strength_class: string;
    availability: string;
    collected_at: string;
    freshness: string;
    provenance: string;
  }[];
  limitations: string[];
  rule_ids: string[];
}
export interface Snapshot {
  id: string;
  direction_key: string | null;
  assessment_status: "ready" | "insufficient_profile";
  taxonomy_version: string;
  ruleset_version: string;
  engine_version: string;
  inputs_digest: string;
  generated_at: string;
  findings: SkillFinding[];
  limitations: string[];
}
export interface SnapshotPage {
  items: Snapshot[];
  next_cursor: string | null;
}
export const createSnapshot = () => request<Snapshot>("/api/v1/snapshots", { method: "POST" });
export const getLatestSnapshot = () => request<Snapshot>("/api/v1/snapshots/latest");
export const getSnapshot = (id: string) => request<Snapshot>(`/api/v1/snapshots/${id}`);
export const listSnapshots = (limit = 20, cursor?: string) =>
  request<SnapshotPage>(`/api/v1/snapshots?limit=${limit}${cursor ? `&cursor=${cursor}` : ""}`);

export interface RecommendationProgressEvent {
  id: string;
  event: "started" | "marked_done" | "dismissed" | "reopened" | "auto_verified";
  note: string | null;
  created_at: string;
}
export interface CareerRecommendation {
  id: string;
  snapshot_id: string;
  type: "assess_first" | "close_gap" | "reverify" | "resolve_conflict" | "corroborate";
  skill_key: string;
  priority: number;
  active: boolean;
  status: "pending" | "started" | "marked_done" | "dismissed" | "auto_verified";
  problem: string;
  evidence_refs: {
    id: string;
    source: string;
    evidence_type: string;
    strength_class: string;
    availability: string;
    freshness: string;
  }[];
  prioritization_reason: string;
  action: string;
  expected_outcome: string;
  completion_rule: Record<string, unknown>;
  template_version: string;
  progress: RecommendationProgressEvent[];
}
export interface RecommendationList {
  snapshot_id: string;
  items: CareerRecommendation[];
}
export const getRecommendations = (snapshot?: string) =>
  request<RecommendationList>(
    `/api/v1/recommendations${snapshot ? `?snapshot=${encodeURIComponent(snapshot)}` : ""}`,
  );
export const recordRecommendationProgress = (
  id: string,
  event: "started" | "marked_done" | "dismissed" | "reopened",
) =>
  request<CareerRecommendation>(`/api/v1/recommendations/${id}/progress`, {
    method: "POST",
    body: { event },
  });

export interface SnapshotComparison {
  from_snapshot_id: string;
  to_snapshot_id: string;
  comparable: boolean;
  disclosures: string[];
  skills: {
    skill_key: string;
    skill_label: string;
    label: string;
    from_capability: string | null;
    to_capability: string | null;
    from_status: string | null;
    to_status: string | null;
    new_evidence_by_class: Record<string, number>;
    reason: string;
  }[];
  completed_recommendations: {
    recommendation_id: string;
    skill_key: string;
    type: string;
    completion: "marked_done" | "auto_verified";
    created_at: string;
  }[];
}
export const compareSnapshots = (from: string, to: string) =>
  request<SnapshotComparison>(
    `/api/v1/snapshots/compare?from=${encodeURIComponent(from)}&to=${encodeURIComponent(to)}`,
  );

export interface SyncRun {
  id: string;
  provider: string;
  status: "running" | "succeeded" | "partial" | "failed";
  completed_at: string | null;
  records_created: number | null;
  records_rejected: number | null;
  safe_error_code: string | null;
}
export type EvidenceState = "no_evidence" | "stale" | "partial" | "sufficient" | "source_failed";
export interface DimensionValue {
  name: string;
  value: number | string | null;
  provenance: string;
  value_state: string;
  event_at_precision: string | null;
  collected_at: string | null;
  synced_at: string | null;
  sync_run_id: string | null;
}
export interface Dimension {
  dimension: string;
  title: string;
  evidence_state: EvidenceState;
  values: DimensionValue[];
  rule: { id: string; text: string };
  coverage: string;
  caveats: string[];
  last_sync?: { status: string; error_code: string | null };
}
export interface Recommendation {
  id: string;
  rule_id: string;
  priority: number;
  dimension: string;
  action: string;
  reason: string;
  evidence_refs: { dimension: string; name: string | null; sync_run_id: string | null }[];
  limitation: string;
}
export interface AssessmentResult {
  assessment_version: string;
  evidence_version: string;
  generated_at: string;
  stale_after_days: number;
  dimensions: Dimension[];
  recommendations: Recommendation[];
  limitations: string;
}
export interface Assessment {
  id: string;
  assessment_type: string;
  readiness_score: number | null;
  category: string | null;
  reason: string | null;
  model_version: string | null;
  result: AssessmentResult | null; // null for snapshots made before rules-v1
  created_at: string;
}
export interface Comparison {
  from: { id: string; created_at: string };
  to: { id: string; created_at: string };
  comparable: boolean;
  disclosures: string[];
  dimensions: {
    dimension: string;
    from_state?: EvidenceState;
    to_state?: EvidenceState;
    only_in?: "from" | "to";
    deltas: {
      name: string;
      from: number | string | null;
      to: number | string | null;
      delta: number | null;
    }[];
  }[];
}

export const connectProvider = (provider: string, username: string) =>
  request<Integration>(`/api/v1/integrations/${provider}`, { method: "PUT", body: { username } });
export const disconnectProvider = (provider: string, deleteData = false) =>
  request<void>(`/api/v1/integrations/${provider}${deleteData ? "?delete_data=true" : ""}`, {
    method: "DELETE",
  });
export const exportMyData = () => request<unknown>("/api/v1/me/export");
export const deleteAccount = () =>
  request<unknown>("/api/v1/me/data-requests/deletion?confirm=true", {
    method: "POST",
    body: { confirmation: "DELETE" },
  });
export const getPrivacy = () => request<{ research_consent: boolean }>("/api/v1/me/privacy");
export const putPrivacy = (research: boolean) =>
  request<{ research_consent: boolean }>("/api/v1/me/privacy", { method: "PUT", body: { research } });
export const startSync = (provider: string) =>
  request<{ id: string }>(`/api/v1/integrations/${provider}/sync`, { method: "POST" });
export const getSyncRun = (id: string) => request<SyncRun>(`/api/v1/sync-runs/${id}`);
export const listSyncRuns = (provider: string) =>
  request<{ items: SyncRun[] }>(`/api/v1/sync-runs?provider=${provider}&limit=20`);
export const getDataQuality = () =>
  request<{ items: { provider: string; rejected_by_rule: Record<string, number> }[] }>(
    "/api/v1/me/data-quality",
  );
export const createAssessment = () => request<Assessment>("/api/v1/assessments", { method: "POST" });
export const listAssessments = (limit = 20) =>
  request<{ items: Assessment[] }>(`/api/v1/assessments?limit=${limit}`);
export const compareAssessments = (earlier: string, later: string) =>
  request<Comparison>(`/api/v1/assessments/${earlier}/compare/${later}`);
