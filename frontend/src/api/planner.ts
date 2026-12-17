import { apiClient } from './client';

export type AcademicWindowType =
  | 'available'
  | 'preferred_study'
  | 'college'
  | 'work'
  | 'personal_commitment';

export type SessionStatus =
  | 'scheduled'
  | 'in_progress'
  | 'completed'
  | 'partially_completed'
  | 'missed'
  | 'rescheduled'
  | 'skipped'
  | 'cancelled';

export type SessionType =
  | 'new_topic'
  | 'concept_revision'
  | 'practice_questions'
  | 'numerical_solving'
  | 'mock_assessment'
  | 'previous_questions'
  | 'active_recall'
  | 'practical_prep';

export interface AvailabilitySetting {
  id: number;
  user_id: number;
  timezone: string;
  daily_hours_limit: number;
  preferred_session_minutes: number;
  short_break_minutes: number;
  long_break_minutes: number;
  max_continuous_study_minutes: number;
  rest_days: string[];
  preferred_periods: string[];
  auto_apply_low_impact_reschedules: boolean;
  updated_at: string;
}

export interface AvailabilityWindow {
  id: number;
  user_id: number;
  day_of_week: number;
  start_time: string;
  end_time: string;
  window_type: AcademicWindowType;
  label?: string;
  is_active: boolean;
}

export interface AvailabilityException {
  id: number;
  user_id: number;
  exception_date: string;
  is_full_day_unavailable: boolean;
  start_time?: string | null;
  end_time?: string | null;
  exception_type: 'holiday' | 'unavailable' | 'custom_hours';
  reason?: string;
}

export interface AvailabilityOverview {
  settings: AvailabilitySetting;
  windows: AvailabilityWindow[];
  exceptions: AvailabilityException[];
}

export interface ExaminationItem {
  id: number;
  user_id: number;
  subject_id: number;
  subject_code?: string | null;
  subject_name?: string | null;
  subject_color?: string;
  title: string;
  exam_type: 'annual' | 'semester' | 'internal' | 'midterm' | 'practical' | 'final' | 'viva';
  exam_date?: string | null;
  exam_time?: string | null;
  priority: 'low' | 'medium' | 'high' | 'critical';
  weightage_percent?: number | null;
  notes?: string;
  is_completed: boolean;
  completed_at?: string | null;
  days_remaining?: number | null;
  hours_remaining?: number | null;
  countdown_label: string;
  timezone: string;
  created_at: string;
  updated_at: string;
}

export interface StudySessionItem {
  id: number;
  user_id: number;
  study_plan_id?: number | null;
  version_id?: number | null;
  subject_id?: number | null;
  subject_code?: string | null;
  subject_name?: string | null;
  subject_color?: string;
  unit_id?: number | null;
  unit_title?: string | null;
  topic_id?: number | null;
  topic_title?: string | null;
  title: string;
  learning_objective?: string;
  scheduled_date: string;
  start_time: string;
  end_time: string;
  planned_duration_minutes: number;
  actual_duration_minutes: number;
  session_type: SessionType;
  priority_score: number;
  priority_label: 'critical' | 'high' | 'medium' | 'low';
  priority_explanation?: string;
  priority_source_breakdown: Record<string, any>;
  status: SessionStatus;
  is_locked: boolean;
  is_agent_generated: boolean;
  notes?: string;
  confidence_rating?: number | null;
  started_at?: string | null;
  completed_at?: string | null;
  rescheduled_from_session_id?: number | null;
}

export interface ProposedSessionItem {
  temp_id: string;
  subject_id?: number | null;
  subject_code?: string | null;
  subject_name?: string | null;
  subject_color?: string;
  unit_id?: number | null;
  unit_title?: string | null;
  topic_id?: number | null;
  topic_title?: string | null;
  title: string;
  learning_objective: string;
  scheduled_date: string;
  start_time: string;
  end_time: string;
  planned_duration_minutes: number;
  session_type: SessionType;
  priority_score: number;
  priority_label: string;
  priority_explanation: string;
  priority_source_breakdown: Record<string, any>;
}

export interface DeterministicValidationReport {
  validation_status: 'valid' | 'warning' | 'invalid';
  is_valid: boolean;
  errors: string[];
  warnings: string[];
  unscheduled_workload: any[];
  suggested_corrections: string[];
  checks_run: string[];
}

export interface StudyPlanPreviewResponse {
  study_plan_id: number;
  version_id: number;
  version_number: number;
  workflow_id?: string | null;
  title: string;
  plan_scope: string;
  start_date: string;
  end_date: string;
  status: string;
  total_planned_minutes: number;
  unscheduled_workload_minutes: number;
  feasible: boolean;
  proposed_sessions: ProposedSessionItem[];
  validation: DeterministicValidationReport;
  prioritized_topics: any[];
  revision_recommendations: any[];
  ai_guidance?: {
    available: boolean;
    model?: string;
    summary?: string;
    tips?: string[];
    error?: string | null;
  } | null;
  execution_trace: any[];
}

export interface StudyPlanVersionItem {
  id: number;
  study_plan_id: number;
  version_number: number;
  version_type: string;
  revision_reason?: string;
  approval_status: string;
  approved_at?: string | null;
  previous_version_id?: number | null;
  workflow_id?: string | null;
  validation_snapshot: Record<string, any>;
  changed_sessions_summary: any[];
  session_count: number;
  created_at: string;
}

export interface ReschedulingProposalItem {
  id: number;
  user_id: number;
  study_plan_id?: number | null;
  trigger_reason: string;
  affected_session_ids: number[];
  proposed_changes: Array<{
    action: string;
    original_session_id: number;
    title: string;
    original_date: string;
    original_time: string;
    new_date: string;
    new_start_time: string;
    new_end_time: string;
    duration_minutes: number;
    reason: string;
  }>;
  unscheduled_workload: any[];
  validation_summary: Record<string, any>;
  explanation: string;
  impact_level: 'low' | 'medium' | 'high';
  status: 'pending' | 'approved' | 'rejected' | 'expired';
  applied_version_id?: number | null;
  created_at: string;
  resolved_at?: string | null;
}

export interface RevisionScheduleItem {
  id: number;
  subject_id: number;
  subject_code?: string | null;
  subject_name?: string | null;
  topic_id: number;
  topic_title?: string | null;
  interval_days: number;
  due_date: string;
  status: string;
  confidence_rating?: number | null;
  recall_prompt?: string;
  completed_at?: string | null;
}

export interface FocusTimerLogItem {
  id: number;
  user_id: number;
  session_id?: number | null;
  subject_id?: number | null;
  topic_id?: number | null;
  mode: string;
  planned_minutes: number;
  actual_seconds: number;
  started_at: string;
  ended_at?: string | null;
  status: string;
  client_session_uuid: string;
}

export interface PlannerNotificationItem {
  id: number;
  notification_type: string;
  title: string;
  message: string;
  related_entity_type?: string | null;
  related_entity_id?: number | null;
  is_read: boolean;
  read_at?: string | null;
  created_at: string;
}

export interface PlannerDashboardSummary {
  today_date: string;
  timezone: string;
  today_sessions: StudySessionItem[];
  upcoming_exams: ExaminationItem[];
  planned_today_minutes: number;
  actual_today_minutes: number;
  pending_tasks_count: number;
  missed_sessions_count: number;
  due_revisions_count: number;
  pending_proposals_count: number;
  feasibility_status: 'feasible' | 'tight' | 'overloaded' | 'no_schedule';
  active_plan?: {
    id: number;
    title: string;
    plan_scope: string;
    start_date?: string | null;
    end_date?: string | null;
    active_version_id?: number | null;
    total_planned_minutes: number;
    unscheduled_workload_minutes: number;
  } | null;
  prioritized_topics: any[];
  upcoming_revisions: RevisionScheduleItem[];
}

export const plannerApi = {
  // Dashboard
  getDashboard: () => apiClient<PlannerDashboardSummary>('/planner/dashboard'),

  // Availability
  getAvailability: () => apiClient<AvailabilityOverview>('/planner/availability'),
  updateAvailabilitySettings: (payload: Partial<AvailabilitySetting>) =>
    apiClient<AvailabilitySetting>('/planner/availability/settings', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  createAvailabilityWindow: (payload: {
    day_of_week: number;
    start_time: string;
    end_time: string;
    window_type: AcademicWindowType;
    label?: string;
  }) =>
    apiClient<AvailabilityWindow>('/planner/availability/windows', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  deleteAvailabilityWindow: (id: number) =>
    apiClient<void>(`/planner/availability/windows/${id}`, { method: 'DELETE' }),
  createAvailabilityException: (payload: {
    exception_date: string;
    is_full_day_unavailable: boolean;
    start_time?: string;
    end_time?: string;
    exception_type: 'holiday' | 'unavailable' | 'custom_hours';
    reason?: string;
  }) =>
    apiClient<AvailabilityException>('/planner/availability/exceptions', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  deleteAvailabilityException: (id: number) =>
    apiClient<void>(`/planner/availability/exceptions/${id}`, { method: 'DELETE' }),

  // Examinations
  listExaminations: (includeCompleted = true) =>
    apiClient<ExaminationItem[]>(`/planner/examinations?include_completed=${includeCompleted}`),
  createExamination: (payload: {
    subject_id: number;
    title: string;
    exam_type: string;
    exam_date?: string | null;
    exam_time?: string | null;
    priority: string;
    weightage_percent?: number | null;
    notes?: string;
  }) =>
    apiClient<ExaminationItem>('/planner/examinations', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateExamination: (id: number, payload: Record<string, any>) =>
    apiClient<ExaminationItem>(`/planner/examinations/${id}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  deleteExamination: (id: number) =>
    apiClient<void>(`/planner/examinations/${id}`, { method: 'DELETE' }),

  // Plan Generation, Approval & Versioning
  generatePlan: (payload: {
    plan_scope: 'today' | 'tomorrow' | 'weekly' | 'monthly' | 'exam_prep' | 'custom';
    start_date?: string;
    end_date?: string;
    target_exam_date?: string;
    subject_ids?: number[];
    focus_goal?: string;
    include_revisions?: boolean;
    use_ai_recommendations?: boolean;
    preserve_locked_sessions?: boolean;
  }) =>
    apiClient<StudyPlanPreviewResponse>('/planner/generate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  approvePlan: (
    planId: number,
    payload: { version_id?: number; edited_sessions?: ProposedSessionItem[]; approval_note?: string }
  ) =>
    apiClient<{ study_plan_id: number; version_id: number; status: string; sessions_saved: number; message: string }>(
      `/planner/plans/${planId}/approve`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      }
    ),
  listVersions: (planId?: number) =>
    apiClient<StudyPlanVersionItem[]>(`/planner/versions${planId ? `?plan_id=${planId}` : ''}`),
  restoreVersion: (versionId: number) =>
    apiClient<{ restored_version_id: number; version_number: number; sessions_restored: number; message: string }>(
      `/planner/versions/${versionId}/restore`,
      { method: 'POST' }
    ),

  // Study Sessions
  listSessions: (params?: { start_date?: string; end_date?: string; subject_id?: number; status?: string }) => {
    const q = new URLSearchParams();
    if (params?.start_date) q.append('start_date', params.start_date);
    if (params?.end_date) q.append('end_date', params.end_date);
    if (params?.subject_id) q.append('subject_id', String(params.subject_id));
    if (params?.status) q.append('status', params.status);
    const qs = q.toString();
    return apiClient<StudySessionItem[]>(`/planner/sessions${qs ? `?${qs}` : ''}`);
  },
  createSession: (payload: {
    subject_id?: number | null;
    topic_id?: number | null;
    title: string;
    learning_objective?: string;
    scheduled_date: string;
    start_time: string;
    end_time: string;
    session_type: SessionType;
    priority_label?: string;
    is_locked?: boolean;
    notes?: string;
  }) =>
    apiClient<StudySessionItem>('/planner/sessions', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateSession: (id: number, payload: Record<string, any>) =>
    apiClient<StudySessionItem>(`/planner/sessions/${id}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  deleteSession: (id: number) =>
    apiClient<void>(`/planner/sessions/${id}`, { method: 'DELETE' }),
  performSessionAction: (
    id: number,
    payload: {
      action: 'start' | 'pause' | 'resume' | 'complete' | 'partial' | 'skip' | 'reschedule' | 'cancel';
      actual_duration_minutes?: number;
      confidence_rating?: number;
      notes?: string;
      mark_topic_completed?: boolean;
      new_date?: string;
      new_start_time?: string;
      new_end_time?: string;
    }
  ) =>
    apiClient<StudySessionItem>(`/planner/sessions/${id}/action`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // Self-Healing
  detectMissed: () =>
    apiClient<StudySessionItem[]>('/planner/reschedule/detect-missed', { method: 'POST' }),
  listRescheduleProposals: () =>
    apiClient<ReschedulingProposalItem[]>('/planner/reschedule/proposals'),
  triggerReschedule: (payload: {
    trigger_reason: string;
    affected_session_ids?: number[];
    horizon_days?: number;
  }) =>
    apiClient<ReschedulingProposalItem>('/planner/reschedule/propose', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  approveProposal: (id: number) =>
    apiClient<ReschedulingProposalItem>(`/planner/reschedule/${id}/approve`, { method: 'POST' }),
  rejectProposal: (id: number) =>
    apiClient<ReschedulingProposalItem>(`/planner/reschedule/${id}/reject`, { method: 'POST' }),

  // Revisions
  listRevisions: () => apiClient<RevisionScheduleItem[]>('/planner/revisions'),
  completeRevision: (id: number, confidence_rating: number, schedule_next = true) =>
    apiClient<{ completed_revision: RevisionScheduleItem; next_revision: RevisionScheduleItem | null }>(
      `/planner/revisions/${id}/complete`,
      {
        method: 'POST',
        body: JSON.stringify({ confidence_rating, schedule_next }),
      }
    ),

  // Focus Timer
  startFocusTimer: (payload: {
    client_session_uuid: string;
    session_id?: number | null;
    subject_id?: number | null;
    topic_id?: number | null;
    mode: string;
    planned_minutes: number;
  }) =>
    apiClient<FocusTimerLogItem>('/planner/focus-timer/start', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateFocusTimer: (
    timerId: number,
    payload: {
      action: 'heartbeat' | 'pause' | 'resume' | 'complete' | 'stop';
      elapsed_seconds?: number;
      mark_linked_session_completed?: boolean;
      mark_topic_completed?: boolean;
      confidence_rating?: number;
    }
  ) =>
    apiClient<FocusTimerLogItem>(`/planner/focus-timer/${timerId}/update`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  listFocusLogs: () => apiClient<FocusTimerLogItem[]>('/planner/focus-timer/logs'),

  // Notifications
  listNotifications: () => apiClient<PlannerNotificationItem[]>('/planner/notifications'),
  markNotificationRead: (id: number) =>
    apiClient<PlannerNotificationItem>(`/planner/notifications/${id}/read`, { method: 'POST' }),
  markAllNotificationsRead: () =>
    apiClient<{ marked_read: number }>('/planner/notifications/read-all', { method: 'POST' }),
};
