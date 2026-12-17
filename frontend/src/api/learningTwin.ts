import { apiClient, getStoredTokens } from './client';

export interface TopicLearningStateData {
  topic_id: number;
  subject_id: number;
  subject_code?: string | null;
  subject_name?: string | null;
  unit_id?: number | null;
  unit_title?: string | null;
  topic_title: string;
  difficulty: string;
  is_completed: boolean;

  learning_evidence_count: number;
  completed_study_minutes: number;
  assessment_attempts_count: number;
  distinct_questions_count: number;
  objective_accuracy_percent?: number | null;
  subjective_viva_score_percent?: number | null;
  flashcard_reviews_count: number;
  flashcard_recall_rate_percent?: number | null;
  revisions_completed_count: number;
  student_confidence_rating?: number | null;
  last_reviewed_at?: string | null;
  last_activity_at?: string | null;

  estimated_mastery_percent?: number | null;
  learning_state_category: string;
  evidence_confidence_level: string;
  evidence_confidence_reason: string;
  strength_gap_label: string;
  strength_gap_explanation: string;

  estimated_retention?: number | null;
  memory_stability_days?: number | null;
  recommended_next_revision?: string | null;
  source_references: Array<{ type: string; id: string | number; label: string }>;
  algorithm_version: string;
}

export interface UnitLearningProfileData {
  unit_id: number;
  unit_number: number;
  unit_title: string;
  total_topics: number;
  completed_topics: number;
  topics: TopicLearningStateData[];
}

export interface SubjectLearningProfileData {
  subject_id: number;
  subject_code: string;
  subject_name: string;
  color: string;
  total_units: number;
  total_topics: number;
  completed_topics: number;
  pending_topics: number;
  recorded_study_minutes: number;
  assessment_attempts: number;
  objective_accuracy_percent?: number | null;
  estimated_learning_state: string;
  pending_revisions_count: number;
  upcoming_exam_title?: string | null;
  upcoming_exam_date?: string | null;
  days_to_exam?: number | null;
  evidence_confidence_level: string;
  units: UnitLearningProfileData[];
}

export interface LearningRecommendationData {
  id: number;
  subject_id?: number | null;
  topic_id?: number | null;
  title: string;
  recommendation_type: string;
  supporting_evidence: string;
  recommended_action: string;
  action_target: string;
  priority: string;
  estimated_duration_minutes?: number | null;
  academic_deadline?: string | null;
  status: string;
  created_at: string;
}

export interface LearningSnapshotData {
  id: number;
  trigger_event: string;
  snapshot_at: string;
  total_study_minutes: number;
  topics_completed: number;
  total_topics: number;
  objective_accuracy_percent?: number | null;
  readiness_indicator?: number | null;
  due_revisions_count: number;
  state_delta: Record<string, any>;
}

export interface StudentLearningTwinData {
  algorithm_version: string;
  last_updated_at?: string | null;
  update_behavior_notice: string;
  has_sufficient_history: boolean;
  empty_state_message?: string | null;
  personalization_enabled: boolean;
  ai_insights_enabled: boolean;

  evidence_count: number;
  total_recorded_study_minutes: number;
  total_assessment_attempts: number;
  total_viva_sessions: number;
  total_flashcard_reviews: number;
  total_completed_revisions: number;

  consistency: {
    current_streak_days: number;
    longest_streak_days: number;
    active_study_days_30d: number;
    daily_target_completion_rate?: number | null;
    weekly_target_completion_rate?: number | null;
    qualifying_rule?: string;
  };

  readiness: {
    insufficient_data: boolean;
    readiness_indicator?: number | null;
    readiness_status: string;
    label: string;
    factors: Record<
      string,
      { label: string; score_percent: number; weight: number; detail: string }
    >;
    disclaimer: string;
  };

  workload: {
    pending_syllabus_hours: number;
    pending_revision_hours: number;
    scheduled_study_hours_7d: number;
    recorded_study_hours_7d: number;
    available_hours_7d: number;
    unscheduled_workload_minutes: number;
    upcoming_exams_count: number;
    capacity_utilization_percent: number;
    workload_status: string;
    advisory_message: string;
  };

  subject_profiles: SubjectLearningProfileData[];
  topic_states: TopicLearningStateData[];
  due_revisions_count: number;
  retention_summary_message: string;
  recommendations: LearningRecommendationData[];
  snapshots: LearningSnapshotData[];
  ai_narrative_explanation?: string | null;
}

export interface LearningAnalyticsData {
  range_key: string;
  start_date: string;
  end_date: string;
  timezone: string;
  total_study_minutes: number;
  daily_study_minutes: number;
  weekly_study_minutes: number;
  monthly_study_minutes: number;
  planned_study_minutes: number;
  completed_sessions_count: number;
  missed_sessions_count: number;
  completed_topics_count: number;
  total_topics_count: number;
  completed_revisions_count: number;
  pending_revisions_count: number;

  objective_average_percent?: number | null;
  quiz_attempts_count: number;
  mock_exam_average_percent?: number | null;
  mock_exam_attempts_count: number;
  ai_estimated_viva_average_percent?: number | null;
  viva_sessions_count: number;
  student_confidence_average?: number | null;
  flashcard_reviews_count: number;
  flashcard_positive_recall_percent?: number | null;

  daily_planned_vs_actual_series: Array<{
    date: string;
    label: string;
    planned_minutes: number;
    actual_minutes: number;
  }>;
  subject_study_distribution: Array<{
    subject_id?: number | null;
    name: string;
    minutes: number;
    hours: number;
  }>;
  assessment_trend_series: Array<{
    date: string;
    label: string;
    title: string;
    objective_score_percent?: number;
    ai_viva_percent?: number;
    mode: string;
  }>;
  topic_state_breakdown: Array<{ state: string; count: number }>;
  revision_completion_series: Array<{ status: string; count: number }>;
  flashcard_recall_series: Array<{ rating: string; count: number }>;
  syllabus_coverage_series: Array<{
    subject: string;
    completed: number;
    pending: number;
    coverage_percent: number;
  }>;
  confidence_distribution: Array<{ level: string; count: number }>;
  consistency_calendar_30d: Array<{
    date: string;
    minutes: number;
    active: boolean;
    is_rest_day: boolean;
  }>;
}

export interface WhatIfSimulationData {
  id: number;
  label: string;
  is_hypothetical: boolean;
  is_applied: boolean;
  disclaimer: string;
  input_parameters: Record<string, any>;
  projected_outcome: {
    baseline_capacity_hours: number;
    projected_available_capacity_hours: number;
    projected_required_workload_hours: number;
    projected_unscheduled_workload_hours: number;
    capacity_delta_hours: number;
    feasibility_status: string;
    exam_horizon_note?: string | null;
  };
  created_at: string;
}

export const learningTwinApi = {
  getTwin: () => apiClient<StudentLearningTwinData>('/learning-twin'),

  recomputeTwin: () =>
    apiClient<StudentLearningTwinData>('/learning-twin/recompute', { method: 'POST' }),

  getAnalytics: (params: { range_key?: string; start_date?: string; end_date?: string } = {}) => {
    const q = new URLSearchParams();
    if (params.range_key) q.set('range_key', params.range_key);
    if (params.start_date) q.set('start_date', params.start_date);
    if (params.end_date) q.set('end_date', params.end_date);
    const qs = q.toString();
    return apiClient<LearningAnalyticsData>(`/learning-twin/analytics${qs ? `?${qs}` : ''}`);
  },

  actOnRecommendation: (recId: number, action: 'dismiss' | 'complete' | 'suggest_session') =>
    apiClient<{ recommendation: LearningRecommendationData; proposal_created?: boolean; message?: string }>(
      `/learning-twin/recommendations/${recId}/action?action=${action}`,
      { method: 'POST' }
    ),

  runWhatIf: (payload: {
    label?: string;
    hypothetical_daily_hours: number;
    additional_revision_minutes_per_week?: number;
    extra_subject_hours?: number;
    hypothetical_exam_date?: string | null;
    days_horizon?: number;
  }) =>
    apiClient<WhatIfSimulationData>('/learning-twin/what-if', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listWhatIfHistory: () => apiClient<WhatIfSimulationData[]>('/learning-twin/what-if/history'),

  applyWhatIf: (simId: number) =>
    apiClient<WhatIfSimulationData>(`/learning-twin/what-if/${simId}/apply`, { method: 'POST' }),

  generateNarrative: () =>
    apiClient<{ generated: boolean; ai_narrative_explanation: string; privacy_blocked?: boolean }>(
      '/learning-twin/narrative',
      { method: 'POST' }
    ),

  exportPdf: (reportType: 'comprehensive' | 'subject' | 'assessment' | 'revision' | 'readiness' = 'comprehensive', rangeKey = '30d') =>
    apiClient<{ export_id: number; filename: string; file_size_bytes: number; download_url: string }>(
      `/learning-twin/export/pdf?report_type=${reportType}&range_key=${rangeKey}`,
      { method: 'POST' }
    ),

  downloadExportBlob: async (exportId: number, filename: string) => {
    const token = getStoredTokens()?.access_token;
    const baseUrl = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1';
    const resp = await fetch(`${baseUrl}/learning-twin/exports/${exportId}/download`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!resp.ok) throw new Error('Failed to download report.');
    const blob = await resp.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename || 'studyorbit_learning_report.pdf';
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  },
};
