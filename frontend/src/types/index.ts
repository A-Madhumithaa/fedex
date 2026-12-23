export type PageRoute =
  | 'dashboard'
  | 'monitoring'
  | 'applications'
  | 'incidents'
  | 'incident-details'
  | 'agents'
  | 'root-cause'
  | 'evidence'
  | 'predictions'
  | 'history'
  | 'chat'
  | 'security'
  | 'settings';

export interface User {
  id: string;
  email: string;
  name: string;
  role: string;
  permissions: string[];
  preferences: {
    polling_seconds?: number;
    reduced_motion?: boolean;
    default_mode?: string;
  };
}

export interface DependencyItem {
  name: string;
  version: string;
  ecosystem: string;
  manifest: string;
}

export interface Application {
  id: string;
  name: string;
  description: string;
  status: string;
  health_score: number;
  health_status: string;
  environment: string;
  is_demo: boolean;
  primary_language: string;
  framework: string;
  frontend_tech: string;
  backend_tech: string;
  package_manager: string;
  database_integrations: string[];
  dependencies: DependencyItem[];
  api_specs: string[];
  project_structure: string[];
  monitoring_available: boolean;
  analysis_types: string[];
  read_only_verified: boolean;
  last_scan_at: string | null;
  created_at: string;
  updated_at: string;
  active_incidents?: number;
  connections?: any[];
  components?: any[];
  monitoring_sources?: any[];
}

export interface MetricPoint {
  timestamp: string;
  cpu_percent: number | null;
  memory_percent: number | null;
  disk_percent: number | null;
  network_mbps: number | null;
  api_latency_ms: number | null;
  error_rate_percent: number | null;
  availability_percent: number | null;
  is_demo: number | boolean;
  anomaly_flag: number | boolean;
  source_label: string;
}

export interface TimelineEntry {
  timestamp: string;
  stage: string;
  title: string;
  detail: string;
  actor: string;
}

export interface Incident {
  id: string;
  application_id: string;
  application_name?: string;
  title: string;
  description: string;
  plain_explanation: string;
  category: string;
  severity: 'critical' | 'high' | 'medium' | 'low' | 'informational';
  status: string;
  affected_component: string;
  detection_source: string;
  finding_type: string;
  is_demo: boolean;
  initial_evidence: any[];
  timeline: TimelineEntry[];
  assigned_agents: string[];
  confidence_score: number | null;
  triage_verdict?: 'real_incident' | 'likely_real' | 'possible_false_alarm' | 'insufficient_evidence' | 'pending_review';
  triage_reason?: string;
  approval_status?: 'pending_review' | 'approved' | 'rejected' | 'sent_back';
  approval_reviewer?: string;
  approval_note?: string;
  approval_decided_at?: string | null;
  detected_at: string;
  updated_at: string;
}

export interface AgentTask {
  id: string;
  session_id: string;
  incident_id: string;
  agent_id: string;
  agent_name: string;
  agent_role: string;
  status: 'idle' | 'assigned' | 'running' | 'completed' | 'failed' | 'waiting_for_evidence';
  current_task: string;
  selection_reason: string;
  input_summary: Record<string, any>;
  progress_percent: number;
  confidence_estimate: number | null;
  started_at: string;
  completed_at: string | null;
}

export interface AgentFinding {
  id: string;
  agent_id: string;
  agent_name: string;
  title: string;
  finding_text: string;
  finding_classification: string;
  severity: string;
  component: string;
  evidence_refs: string[];
  confidence: number;
  created_at: string;
}

export interface CausalNodeItem {
  id: string;
  label: string;
  condition: string;
  node_type: 'confirmed_observation' | 'possible_cause' | 'observed_symptom' | 'contributing_factor';
  evidence_ids: string[];
}

export interface Hypothesis {
  id: string;
  rank: number;
  title: string;
  explanation: string;
  causal_chain: CausalNodeItem[];
  contributing_factors: string[];
  supporting_evidence_ids: string[];
  affected_components: string[];
  confidence_score: number;
  hypothesis_type: string;
  is_primary: boolean;
}

export interface EvidenceRecord {
  id: string;
  incident_id: string;
  application_id: string;
  description: string;
  source_system: string;
  component: string;
  related_agent: string;
  evidence_type: string;
  verification_status: 'verified' | 'partially_verified' | 'unverified' | 'conflicting' | 'insufficient_evidence';
  raw_snippet: string;
  file_path?: string;
  line_number?: number | null;
  scanner_name?: string;
  quality_score: number;
  is_demo: boolean;
  observed_at: string;
  created_at: string;
}

export interface Recommendation {
  id: string;
  title: string;
  action_steps: string[];
  rationale: string;
  supporting_evidence_ids: string[];
  expected_impact: string;
  priority: string;
  risk_level: string;
  validation_approach?: string;
  rollback_considerations?: string;
  human_review_required: boolean;
  implemented: boolean;
  verification_status: string;
  verification_notes: string;
}

export interface VerificationResult {
  id: string;
  overall_status: string;
  confidence_score: number;
  confidence_breakdown: Record<string, { score: number; weight_percent: number; detail: string }>;
  verified_claims: any[];
  conflicting_evidence: any[];
  missing_evidence: string[];
  recommendation_checks: any[];
  verified_at: string;
}

export interface SimilarIncident {
  id: string;
  incident_id: string;
  application_id: string;
  title: string;
  category: string;
  severity: string;
  affected_component: string;
  root_cause_summary: string;
  similarity_percent: number;
  is_demo: boolean;
  occurred_at: string;
}

export interface IncidentBundle {
  application: Application;
  incident: Incident;
  session: any | null;
  agent_tasks: AgentTask[];
  agent_findings: AgentFinding[];
  hypotheses: Hypothesis[];
  evidence: EvidenceRecord[];
  recommendations: Recommendation[];
  verification: VerificationResult | null;
  similar_incidents: SimilarIncident[];
}

export interface ToastMessage {
  id: number;
  type: 'success' | 'error' | 'info' | 'warning';
  text: string;
}
