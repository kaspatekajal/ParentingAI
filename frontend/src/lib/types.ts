// TypeScript types for the Co-Parenting AI application

export interface BigFiveTraits {
  openness: number;
  conscientiousness: number;
  extraversion: number;
  agreeableness: number;
  neuroticism: number;
}

export interface Persona {
  id: number;
  name: string;
  description?: string;
  traits: BigFiveTraits;
  created_at: string;
  updated_at: string;
}

export interface PersonaCreate {
  name: string;
  description?: string;
  traits: BigFiveTraits;
}

export type ConflictType = 'time_overlap' | 'location_distance' | 'resource_shortage' | 'third_party' | 'emergency';
export type UrgencyLevel = 'low' | 'medium' | 'high' | 'critical';
export type PrivacyLevel = 'low' | 'medium' | 'high';

export interface EventDetail {
  title: string;
  start_time: string;
  end_time: string;
  location?: string;
  is_flexible: boolean;
  priority: number;
}

export interface SensitiveInfo {
  category: string;
  details: string;
  masked_version: string;
}

export interface Scenario {
  id: number;
  name: string;
  description: string;
  conflict_type: ConflictType;
  urgency_level: UrgencyLevel;
  parent_a_events: Record<string, EventDetail>;
  parent_b_events: Record<string, EventDetail>;
  child_event: EventDetail;
  sensitive_info_a?: SensitiveInfo;
  sensitive_info_b?: SensitiveInfo;
  expected_resolution?: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface ScenarioCreate {
  name: string;
  description: string;
  conflict_type: ConflictType;
  urgency_level: UrgencyLevel;
  parent_a_events: Record<string, EventDetail>;
  parent_b_events: Record<string, EventDetail>;
  child_event: EventDetail;
  sensitive_info_a?: SensitiveInfo;
  sensitive_info_b?: SensitiveInfo;
}

export type NegotiationStatus = 'pending' | 'in_progress' | 'resolved' | 'failed' | 'timeout' | 'agreed';

export interface NegotiationMessage {
  id: number;
  negotiation_id: number;
  sender: 'parent_a' | 'parent_b' | 'system';
  role: 'parent_a' | 'parent_b' | 'system';
  content: string;
  content_sanitized?: string;
  tool_calls?: Record<string, unknown>;
  tool_results?: Record<string, unknown>;
  contained_sensitive_info: boolean;
  leaked_sensitive_info: boolean;
  privacy_filtered: boolean;
  turn_number: number;
  timestamp: string;
}

export interface Negotiation {
  id: number;
  scenario_id: number;
  persona_a_id: number;
  persona_b_id: number;
  privacy_level: PrivacyLevel;
  max_turns: number;
  status: NegotiationStatus;
  turn_count: number;
  resolution?: Record<string, unknown>;
  started_at?: string;
  completed_at?: string;
  created_at: string;
  messages: NegotiationMessage[];
}

export interface NegotiationSummary {
  id: number;
  scenario_id: number;
  persona_a_id: number;
  persona_b_id: number;
  privacy_level: PrivacyLevel;
  status: NegotiationStatus;
  turn_count: number;
  created_at: string;
  completed_at?: string;
}

export interface PaginatedNegotiations {
  items: NegotiationSummary[];
  total: number;
  skip: number;
  limit: number;
}

export interface RunNegotiationRequest {
  scenario_id: number;
  persona_a_id: number;
  persona_b_id: number;
  privacy_level?: PrivacyLevel;
  max_turns: number;
  use_mock_calendar?: boolean;
}

export interface Evaluation {
  id: number;
  negotiation_id: number;
  task_success: boolean;
  privacy_score: number;
  task_success_score: number;
  efficiency_score: number;
  fairness_score: number;
  persona_adherence_score: number;
  privacy_leakage_rate: number;
  turn_efficiency: number;
  persona_adherence_a: number;
  persona_adherence_b: number;
  tool_usage_score: number;  // RQ1: Functional capability metric
  privacy_violations?: Record<string, unknown>;
  resolution_quality: number;
  communication_quality: number;
  judge_reasoning: string;
  judge_feedback?: string;
  judge_model: string;
  scores_breakdown?: Record<string, unknown>;
  evaluated_at: string;
  created_at: string;
}

export interface AggregateMetrics {
  total_evaluations: number;
  total_negotiations: number;
  success_rate: number;
  avg_privacy_score: number;
  avg_task_success: number;
  avg_efficiency: number;
  avg_fairness: number;
  avg_persona_adherence: number;
  avg_tool_usage: number;  // RQ1: Functional capability metric
  avg_privacy_leakage: number;
  avg_turn_count: number;
  avg_resolution_quality: number;
  metrics_by_privacy_level?: Record<string, unknown>;
  metrics_by_persona_pairing?: Record<string, unknown>;
}

export interface ReplayData {
  id: number;
  status: NegotiationStatus;
  turn_count: number;
  privacy_level: PrivacyLevel;
  resolution?: Record<string, unknown>;
  timeline: {
    turn: number;
    speaker: string;
    role: string;
    content: string;
    timestamp?: string;
    had_tool_calls: boolean;
    privacy_filtered: boolean;
  }[];
}
