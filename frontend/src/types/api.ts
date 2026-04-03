/**
 * TypeScript types for API responses
 */

// Tasks
export interface Task {
  id: number;
  task_statement: string;
  domain_source: string;
  time_horizon: string | null;
  soc_code: string | null;
  occupation_title: string | null;
  sector: string;
  relevance_score: number | null;
  importance_score: number | null;
  clarity_score: number | null;
  novelty_score: number | null;
  overall_score: number | null;
  validated: boolean;
  cluster_id: number | null;
  clustered_skill_name: string | null;
  created_at: string;
}

export interface TaskListResponse {
  tasks: Task[];
  total: number;
  page: number;
  per_page: number;
  has_more: boolean;
}

export interface TaskCreate {
  soc_code: string;
  task_statement: string;
  domain_source: string;
  time_horizon?: string;
  industry_naics?: string;
  trend_name?: string;
  relevance_score?: number;
  importance_score?: number;
  clarity_score?: number;
  novelty_score?: number;
  overall_score?: number;
  validated?: boolean;
}

export interface TaskPushResponse {
  inserted_count: number;
  status: 'computing' | 'ready';
  message: string;
  computation_run_id: number | null;
}

// Reference data
export interface Occupation {
  id: number;
  soc_code: string;
  title: string;
  sector: string;
  description: string | null;
  task_count?: number;
}

export interface Industry {
  id: number;
  naics_code: string;
  name: string;
  sector: string;
  description: string | null;
}

export interface TechnologyTrend {
  id: number;
  name: string;
  category: string;
  description: string | null;
  task_count?: number;
}

export interface Certification {
  id: number;
  name: string;
  provider: string | null;
  sector: string;
  skills_covered: string[] | null;
  url: string | null;
  cost_estimate: number | null;
  duration_hours: number | null;
  cost_label: string | null;
  duration_label: string | null;
  fast_track: string | null;
  description: string | null;
}

export interface WorkforceTransition {
  id: number;
  archetype: string;
  from_soc_code: string;
  from_title: string;
  to_soc_code: string;
  to_title: string;
  fit_pct: number | null;
  certs_needed: number | null;
  certs_held: string[] | null;
  certs_required: string[] | null;
  skills_to_learn: string[] | null;
  skills_to_unlearn: string[] | null;
  time_months: number | null;
  timeline_label: string | null;
  cost_estimate: number | null;
  cost_label: string | null;
  fast_track: string | null;
  difficulty: string | null;
}

// Analysis results
export interface SkillGrowthItem {
  skill_name: string;
  ca_scaled_growth_pct: number;
  lq: number | null;
  direction: 'growth' | 'decline' | 'flat';
  sector: string;
  contributing_occupations?: string[];
}

export interface SkillGrowthResponse {
  skills: SkillGrowthItem[];
  computed_at: string;
  is_stale: boolean;
  task_count: number;
}

export interface PolicyCaveatItem {
  skill_name: string;
  ca_growth_pct: number;
  ca_direction: string;
  fr_contribution_pct: number | null;
  fr_direction: string | null;
  caveat_flag: string;
  macro_skill: string | null;
  sector: string;
}

export interface PolicyCaveatResponse {
  skills: PolicyCaveatItem[];
  computed_at: string;
  is_stale: boolean;
  summary: Record<string, number>;
}

export interface MacroDecompItem {
  subsector: string;
  scale_effect: number;
  mix_effect: number;
  total_change: number;
  contribution_pct: number | null;
  growth_index?: number;
  transition_index?: number;
}

export interface MacroDecompResponse {
  sector: string;
  rows: MacroDecompItem[];
  computed_at: string;
  is_stale: boolean;
  signal_balance_pct: number | null;
}

export interface DCIItem {
  sector: string;
  positive_signal_mass: number;
  negative_signal_mass: number;
  dci: number;
  interpretation: string;
}

export interface DCIResponse {
  sectors: DCIItem[];
  computed_at: string;
  is_stale: boolean;
}

export interface TaskBridgeItem {
  task_id: number;
  task_statement: string;
  soc_code: string;
  occupation_title: string;
  domain_source: string;
  cluster_id: number;
  clustered_skill_name: string;
  source_kind: 'current' | 'etd' | 'hybrid';
  source_label: string | null;
}

export interface ClusterSummary {
  cluster_id: number;
  skill_name: string;
  task_count: number;
  top_keywords: string[];
  source_kind: 'current' | 'etd' | 'hybrid';
  source_label: string | null;
  current_task_count: number;
  etd_task_count: number;
}

export interface TaskBridgeResponse {
  sector: string;
  bridges: TaskBridgeItem[];
  cluster_summary: ClusterSummary[];
  computed_at: string;
  is_stale: boolean;
}

export interface EmergingSkillSummaryItem {
  sector: string;
  skill_name: string;
  task_count: number;
  top_keywords: string[];
  source_kind: 'current' | 'etd' | 'hybrid';
  source_label: string | null;
  current_task_count: number;
  etd_task_count: number;
}

export interface EmergingSkillSummaryResponse {
  skills: EmergingSkillSummaryItem[];
  total_skills: number;
  sector_counts: Record<string, number>;
  computed_at: string;
  is_stale: boolean;
}

export interface ComputationStatus {
  status: 'pending' | 'running' | 'completed' | 'failed' | 'never_run';
  last_computed: string | null;
  task_count: number;
  progress: number | null;
  current_step: string | null;
  error_message: string | null;
  triggered_by: string | null;
}

// ETD Generation
export interface ETDGenerateRequest {
  industry_naics: string;
  trend_name: string;
  count: number;
}

export interface ETDTaskCandidate {
  sector: 'construction' | 'energy' | 'transport';
  industry_naics: string;
  trend_name: string;
  task_statement: string;
  domain_source: string;
  time_horizon?: string | null;
  relevance_score?: number | null;
  importance_score?: number | null;
  clarity_score?: number | null;
  novelty_score?: number | null;
  overall_score?: number | null;
  validated?: boolean;
}

export interface ETDGenerateResponse {
  tasks: ETDTaskCandidate[];
  generation_time_ms: number;
}

export interface ETDSkillEvidence {
  task_fingerprint: string;
  task_statement: string;
  domain_source: string;
  time_horizon: string | null;
  overall_score: number;
  feedback: string | null;
}

export interface ETDGeneratedSkill {
  cluster_id: number;
  skill_name: string;
  raw_skill_name?: string | null;
  task_count: number;
  top_keywords: string[];
  average_score: number;
  evidence: ETDSkillEvidence[];
  unmapped: boolean;
}

export interface ETDValidationResult {
  task_fingerprint: string;
  task: ETDTaskCandidate;
  scores: Record<string, number>;
  overall_score: number;
  passed: boolean;
  feedback: string | null;
}

export interface ETDValidateResponse {
  results: ETDValidationResult[];
  passed_count: number;
  failed_count: number;
  skills: ETDGeneratedSkill[];
}

export interface ETDAcceptTask {
  task_fingerprint: string;
  task: ETDTaskCandidate;
  scores: Record<string, number>;
  overall_score: number;
  feedback: string | null;
}

export interface ETDAcceptSkill {
  cluster_id: number;
  skill_name: string;
  raw_skill_name?: string | null;
  top_keywords: string[];
  average_score: number;
  evidence_fingerprints: string[];
}

export interface ETDAcceptRequest {
  tasks: ETDAcceptTask[];
  skills: ETDAcceptSkill[];
}

export interface ETDAcceptResponse {
  inserted_count: number;
  accepted_skill_count: number;
  status: 'computing' | 'ready';
  message: string;
  computation_run_id: number | null;
}
