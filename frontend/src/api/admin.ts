import { apiClient } from './client';

export interface AdminSystemStats {
  total_users: number;
  total_students: number;
  total_admins: number;
  active_users: number;
  inactive_users: number;
  completed_onboarding_count: number;
  database_connected: boolean;
  database_latency_ms: number;
  backend_version: string;
  backend_system_health: string;
  database_name: string;
  server_time: string;
  recent_students: AdminUserItem[];
}

export interface AdminUserItem {
  id: number;
  email: string;
  full_name: string;
  role: 'student' | 'admin';
  is_active: boolean;
  created_at: string;
  course?: string | null;
  university?: string | null;
  semester?: string | null;
  target_gpa?: number | null;
  onboarding_completed: boolean;
  enrolled_subjects_count: number;
}

export interface AdminUserListResponse {
  users: AdminUserItem[];
  total: number;
  page: number;
  limit: number;
  pages: number;
}

export interface ListUsersParams {
  search?: string;
  role?: string;
  is_active?: boolean;
  page?: number;
  limit?: number;
}

export interface AdminAgentStat {
  agent_name: string;
  total_executions: number;
  successful_executions: number;
  failed_executions: number;
  avg_duration_ms: number;
  total_tokens: number;
}

export interface AdminAIMonitoringTelemetry {
  total_workflows: number;
  successful_workflows: number;
  failed_workflows: number;
  running_workflows: number;
  cancelled_workflows: number;
  total_tokens_consumed: number;
  estimated_total_cost_usd: number;
  ai_provider: string;
  ai_model: string;
  provider_connectivity: string;
  agent_telemetry: AdminAgentStat[];
  recent_error_categories: Record<string, number>;
}

export interface AdminSchedulingTelemetry {
  total_generated_plans: number;
  approved_plans: number;
  failed_plan_workflows: number;
  total_study_sessions: number;
  completed_study_sessions: number;
  missed_study_sessions: number;
  total_rescheduling_proposals: number;
  approved_reschedules: number;
  average_workflow_duration_ms: number;
  scheduling_error_categories: Record<string, number>;
}

export interface AdminTutorMonitoringTelemetry {
  total_tutor_requests: number;
  successful_tutor_requests: number;
  failed_tutor_requests: number;
  total_conversations: number;
  total_academic_notes: number;
  total_flashcard_decks: number;
  total_flashcards: number;
  total_diagrams: number;
  total_indexed_documents: number;
  total_document_chunks: number;
  total_vector_embeddings: number;
  average_response_duration_ms: number;
  total_tokens_used: number;
  estimated_cost_usd: number;
  cost_note: string;
  provider_quota_errors: number;
  provider_auth_errors: number;
  model_availability_errors: number;
  active_retrieval_method: string;
  pgvector_available: boolean;
}

export interface AdminAssessmentTelemetry {
  total_generated_assessments: number;
  total_completed_quiz_attempts: number;
  total_completed_mock_exams: number;
  total_viva_sessions: number;
  completed_viva_sessions: number;
  total_question_bank_items: number;
  assessment_generation_failures: number;
  evaluation_failures: number;
  average_generation_duration_ms: number;
  total_assessment_tokens_used: number;
  provider_quota_errors: number;
  active_speech_technology: string;
}

export interface AdminLearningTwinMonitoring {
  total_learning_events: number;
  total_student_twins: number;
  total_topic_states: number;
  total_snapshots: number;
  active_recommendations: number;
  job_runs_completed: number;
  job_runs_failed: number;
  avg_calculation_duration_ms: number;
  recommendation_failures: number;
  related_workflow_executions: number;
  privacy_notice: string;
}

export interface AdminPhase10Monitoring {
  knowledge_graphs_generated: number;
  graph_generation_failures: number;
  relationship_validation_failures: number;
  total_graph_nodes: number;
  total_graph_relationships: number;
  learning_paths_generated: number;
  exam_survival_plans_generated: number;
  revision_kits_generated: number;
  past_paper_analyses: number;
  extracted_past_questions: number;
  advanced_focus_sessions: number;
  related_workflow_executions: number;
  privacy_notice: string;
}

// -----------------------------------------------------------------------------
// Phase 3.4: Administrator Settings & Profile Interfaces
// -----------------------------------------------------------------------------

export interface AdminProfileData {
  id: number;
  user_id: number;
  email: string;
  full_name: string;
  role: 'admin';
  designation: string;
  organization: string;
  time_zone: string;
  preferred_language: string;
  avatar_url?: string;
  phone_number?: string | null;
  notification_preferences: {
    notify_new_registrations?: boolean;
    notify_system_errors?: boolean;
    notify_security_alerts?: boolean;
    notify_failed_ai_workflows?: boolean;
    notify_weekly_health_reports?: boolean;
    [key: string]: boolean | undefined;
  };
  created_at: string;
  updated_at: string;
}

export interface AdminProfileUpdatePayload {
  full_name?: string;
  designation?: string;
  organization?: string;
  time_zone?: string;
  preferred_language?: string;
  phone_number?: string;
}

export interface AdminChangePasswordPayload {
  current_password: string;
  new_password: string;
  confirm_password: string;
}

export interface AdminSessionItem {
  id: number;
  user_agent?: string | null;
  ip_address?: string | null;
  created_at: string;
  expires_at: string;
  is_current: boolean;
}

export interface AdminSessionsResponse {
  total_active_sessions: number;
  sessions: AdminSessionItem[];
}

export interface PlatformSettingsData {
  app_name: string;
  default_language: string;
  default_time_zone: string;
  allow_student_registration: boolean;
  maintenance_mode: boolean;
  system_email_notifications: boolean;
  max_upload_file_size_mb?: number;
  allowed_upload_extensions?: string[];
  updated_at: string;
}

export interface PlatformSettingsUpdatePayload {
  app_name?: string;
  default_language?: string;
  default_time_zone?: string;
  allow_student_registration?: boolean;
  maintenance_mode?: boolean;
  system_email_notifications?: boolean;
  max_upload_file_size_mb?: number;
  allowed_upload_extensions?: string[];
}

export interface AdminAiProviderInfo {
  provider_id: string;
  display_name: string;
  is_active: boolean;
  is_configured: boolean;
  available_models: string[];
  status_label: string;
}

export interface AdminAiConfigData {
  default_provider: string;
  default_model: string;
  enabled_providers?: string[];
  approved_gemini_models?: string[];
  approved_openai_models?: string[];
  live_discovered_gemini_models?: string[];
  live_discovery_status?: string;
  live_discovery_detail?: string;
  daily_request_limit_per_user: number;
  execution_timeout_seconds: number;
  ai_service_active: boolean;
  is_provider_configured: boolean;
  available_providers: AdminAiProviderInfo[];
}

export interface AdminAiConfigUpdatePayload {
  default_provider?: string;
  default_model?: string;
  enabled_providers?: string[];
  approved_gemini_models?: string[];
  approved_openai_models?: string[];
  daily_request_limit_per_user?: number;
  execution_timeout_seconds?: number;
  ai_service_active?: boolean;
}

export interface AdminNotificationPreferencesData {
  notify_new_registrations: boolean;
  notify_system_errors: boolean;
  notify_security_alerts: boolean;
  notify_failed_ai_workflows: boolean;
  notify_weekly_health_reports: boolean;
}

export interface AdminBackupInfoData {
  filename: string;
  size_bytes: number;
  size_kb: number;
  created_at: string;
  status: string;
}

export interface AdminSystemInfoData {
  backend_availability: string;
  postgresql_connectivity: boolean;
  database_name: string;
  database_latency_ms: number;
  application_version: string;
  environment: string;
  server_time: string;
  alembic_revision?: string | null;
  table_count?: number | null;
  latest_backup?: AdminBackupInfoData | null;
}

export interface AdminUserSubjectSummary {
  id: number;
  subject_code: string;
  subject_name: string;
  credits: number;
  difficulty_level: string;
  exam_date?: string | null;
  target_completion_percentage: number;
}

export interface AdminUserDetailResponse {
  id: number;
  email: string;
  full_name: string;
  role: 'student' | 'admin';
  is_active: boolean;
  created_at: string;
  course?: string | null;
  university?: string | null;
  semester?: string | null;
  target_gpa?: number | null;
  academic_standing: string;
  onboarding_completed: boolean;
  daily_study_hours_target?: number | null;
  time_zone?: string | null;
  enrolled_subjects_count: number;
  subjects: AdminUserSubjectSummary[];
  documents_count: number;
  study_plans_count: number;
  assessments_completed_count: number;
  tutor_sessions_count: number;
}

export interface AdminChartPoint {
  date: string;
  label: string;
  ai_workflows: number;
  documents_uploaded: number;
  study_sessions_completed: number;
  assessments_completed: number;
  tutor_messages: number;
  failures: number;
}

export interface AdminRecentActivityItem {
  id: string;
  category: string;
  title: string;
  detail: string;
  status: string;
  timestamp: string;
}

export interface AdminDashboardAnalyticsResponse {
  days?: number | null;
  total_users: number;
  total_students: number;
  active_users: number;
  inactive_users: number;
  total_documents: number;
  total_study_plans: number;
  total_assessments: number;
  total_quizzes_completed: number;
  total_mock_exams_completed: number;
  total_viva_completed: number;
  total_tutor_sessions: number;
  total_tutor_messages: number;
  total_workflows: number;
  successful_workflows: number;
  failed_workflows: number;
  workflow_success_rate: number;
  unread_notifications_count: number;
  active_announcements_count: number;
  chart_series: AdminChartPoint[];
  agent_breakdown: {
    agent_name: string;
    executions: number;
    failed: number;
    avg_duration_ms: number;
  }[];
  recent_activity: AdminRecentActivityItem[];
  database_connected: boolean;
  database_latency_ms: number;
  backend_health: string;
}

export interface AdminAgentUsageItem {
  agent_name: string;
  executions: number;
  succeeded: number;
  failed: number;
  success_rate: number;
  avg_duration_ms: number;
  provider_reported_input_tokens?: number | null;
  provider_reported_output_tokens?: number | null;
}

export interface AdminAIProviderErrorItem {
  id: number;
  agent_name: string;
  model_used: string;
  status: string;
  error_message: string;
  is_rate_limit: boolean;
  created_at: string;
}

export interface AdminAIUsageDetailResponse {
  days?: number | null;
  total_requests: number;
  succeeded_requests: number;
  failed_requests: number;
  success_rate: number;
  avg_latency_ms: number;
  provider_errors_count: number;
  rate_limit_errors_count: number;
  token_metadata_available: boolean;
  pricing_available: boolean;
  input_tokens?: number | null;
  output_tokens?: number | null;
  total_tokens?: number | null;
  estimated_cost_usd?: number | null;
  metadata_note: string;
  model_breakdown: { model_name: string; requests: number; total_tokens: number }[];
  agent_breakdown: AdminAgentUsageItem[];
  recent_errors: AdminAIProviderErrorItem[];
}

export interface AdminAnnouncementItem {
  id: number;
  title: string;
  content: string;
  priority: 'low' | 'normal' | 'high' | 'urgent';
  status: 'draft' | 'published' | 'archived';
  target_audience: 'all_students' | 'active_students' | 'onboarding_pending' | 'onboarding_completed';
  publish_at?: string | null;
  expires_at?: string | null;
  published_at?: string | null;
  archived_at?: string | null;
  dispatched_count: number;
  created_by_user_id?: number | null;
  published_by_user_id?: number | null;
  created_at: string;
  updated_at: string;
}

export interface AdminAnnouncementCreatePayload {
  title: string;
  content: string;
  priority?: 'low' | 'normal' | 'high' | 'urgent';
  target_audience?: 'all_students' | 'active_students' | 'onboarding_pending' | 'onboarding_completed';
  publish_at?: string | null;
  expires_at?: string | null;
  publish_now?: boolean;
}

export interface AdminAnnouncementListResponse {
  announcements: AdminAnnouncementItem[];
  total: number;
  page: number;
  limit: number;
  pages: number;
}

export interface AdminAuditLogItem {
  id: number;
  admin_user_id?: number | null;
  admin_email: string;
  action_type: string;
  target_type: string;
  target_id?: string | null;
  summary: string;
  details_json: Record<string, unknown>;
  ip_address?: string | null;
  created_at: string;
}

export interface AdminAuditLogListResponse {
  logs: AdminAuditLogItem[];
  total: number;
  page: number;
  limit: number;
  pages: number;
}

export const adminApi = {
  // Existing Dashboard Telemetry & Directory
  async getSystemStats(): Promise<AdminSystemStats> {
    return apiClient<AdminSystemStats>('/admin/stats');
  },

  async listUsers(params?: ListUsersParams): Promise<AdminUserListResponse> {
    const query = new URLSearchParams();
    if (params?.search) query.append('search', params.search);
    if (params?.role) query.append('role', params.role);
    if (params?.is_active !== undefined) query.append('is_active', String(params.is_active));
    if (params?.page) query.append('page', String(params.page));
    if (params?.limit) query.append('limit', String(params.limit));

    const qs = query.toString();
    const endpoint = `/admin/users${qs ? `?${qs}` : ''}`;
    return apiClient<AdminUserListResponse>(endpoint);
  },

  async updateUserStatus(userId: number, isActive: boolean): Promise<AdminUserItem> {
    return apiClient<AdminUserItem>(`/admin/users/${userId}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ is_active: isActive }),
    });
  },

  // Module 2: Administrator Profile
  async getProfile(): Promise<AdminProfileData> {
    return apiClient<AdminProfileData>('/admin/profile');
  },

  async updateProfile(payload: AdminProfileUpdatePayload): Promise<AdminProfileData> {
    return apiClient<AdminProfileData>('/admin/profile', {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
  },

  async uploadAvatar(avatarUrl: string): Promise<AdminProfileData> {
    return apiClient<AdminProfileData>('/admin/profile/avatar', {
      method: 'POST',
      body: JSON.stringify({ avatar_url: avatarUrl }),
    });
  },

  async removeAvatar(): Promise<AdminProfileData> {
    return apiClient<AdminProfileData>('/admin/profile/avatar', {
      method: 'DELETE',
    });
  },

  // Module 3: Account Security & Sessions
  async changePassword(payload: AdminChangePasswordPayload): Promise<{ message: string; success: boolean }> {
    return apiClient<{ message: string; success: boolean }>('/admin/security/change-password', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  async listSessions(): Promise<AdminSessionsResponse> {
    return apiClient<AdminSessionsResponse>('/admin/security/sessions');
  },

  async revokeOtherSessions(): Promise<{ message: string; success: boolean }> {
    return apiClient<{ message: string; success: boolean }>('/admin/security/revoke-other-sessions', {
      method: 'POST',
    });
  },

  // Module 4: Platform Configuration
  async getPlatformSettings(): Promise<PlatformSettingsData> {
    return apiClient<PlatformSettingsData>('/admin/platform/settings');
  },

  async updatePlatformSettings(payload: PlatformSettingsUpdatePayload): Promise<PlatformSettingsData> {
    return apiClient<PlatformSettingsData>('/admin/platform/settings', {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
  },

  // Module 5: AI Configuration
  async getAiConfig(): Promise<AdminAiConfigData> {
    return apiClient<AdminAiConfigData>('/admin/ai/config');
  },

  async updateAiConfig(payload: AdminAiConfigUpdatePayload): Promise<AdminAiConfigData> {
    return apiClient<AdminAiConfigData>('/admin/ai/config', {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
  },

  // Module 7: Notification Preferences
  async getNotificationPreferences(): Promise<AdminNotificationPreferencesData> {
    return apiClient<AdminNotificationPreferencesData>('/admin/notifications/preferences');
  },

  async updateNotificationPreferences(payload: AdminNotificationPreferencesData): Promise<AdminNotificationPreferencesData> {
    return apiClient<AdminNotificationPreferencesData>('/admin/notifications/preferences', {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
  },

  // Module 6: Live System Telemetry
  async getSystemInfo(): Promise<AdminSystemInfoData> {
    return apiClient<AdminSystemInfoData>('/admin/system/info');
  },

  // Phase 5: Multi-Agent AI System Monitoring
  async getAIMonitoring(): Promise<AdminAIMonitoringTelemetry> {
    return apiClient<AdminAIMonitoringTelemetry>('/admin/ai-monitoring');
  },

  // Phase 6: Aggregated Scheduling & Self-Healing Telemetry
  async getSchedulingMonitoring(): Promise<AdminSchedulingTelemetry> {
    return apiClient<AdminSchedulingTelemetry>('/admin/scheduling-monitoring');
  },

  // Phase 7: Aggregated AI Tutor, Hybrid RAG & Learning Studio Telemetry
  async getTutorMonitoring(): Promise<AdminTutorMonitoringTelemetry> {
    return apiClient<AdminTutorMonitoringTelemetry>('/admin/tutor-monitoring');
  },

  // Phase 8: Aggregated Assessments, Mock Exams & AI Viva Telemetry
  async getAssessmentMonitoring(): Promise<AdminAssessmentTelemetry> {
    return apiClient<AdminAssessmentTelemetry>('/admin/assessment-monitoring');
  },

  // Phase 9: Aggregated Digital Learning Twin Operational Telemetry (Zero PII)
  async getLearningTwinMonitoring(): Promise<AdminLearningTwinMonitoring> {
    return apiClient<AdminLearningTwinMonitoring>('/admin/learning-twin-monitoring');
  },

  // Phase 10: Aggregated Knowledge Graph, Exam Survival & Past Paper Telemetry (Zero PII)
  async getPhase10Monitoring(): Promise<AdminPhase10Monitoring> {
    return apiClient<AdminPhase10Monitoring>('/admin/phase10-monitoring');
  },

  async getUserDetail(userId: number): Promise<AdminUserDetailResponse> {
    return apiClient<AdminUserDetailResponse>(`/admin/users/${userId}`);
  },

  async getDashboardAnalytics(days: number | 'all' = 30): Promise<AdminDashboardAnalyticsResponse> {
    const qs = days === 'all' ? 'all_time=true' : `days=${days}`;
    return apiClient<AdminDashboardAnalyticsResponse>(`/admin/dashboard-analytics?${qs}`);
  },

  async getAIUsageDetail(days: number | 'all' = 30): Promise<AdminAIUsageDetailResponse> {
    const qs = days === 'all' ? 'all_time=true' : `days=${days}`;
    return apiClient<AdminAIUsageDetailResponse>(`/admin/ai-usage?${qs}`);
  },

  async listAnnouncements(params?: { status?: string; page?: number; limit?: number }): Promise<AdminAnnouncementListResponse> {
    const query = new URLSearchParams();
    if (params?.status) query.append('status', params.status);
    if (params?.page) query.append('page', String(params.page));
    if (params?.limit) query.append('limit', String(params.limit));
    const qs = query.toString();
    return apiClient<AdminAnnouncementListResponse>(`/admin/announcements${qs ? `?${qs}` : ''}`);
  },

  async createAnnouncement(payload: AdminAnnouncementCreatePayload): Promise<AdminAnnouncementItem> {
    return apiClient<AdminAnnouncementItem>('/admin/announcements', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  async updateAnnouncement(id: number, payload: Partial<AdminAnnouncementCreatePayload>): Promise<AdminAnnouncementItem> {
    return apiClient<AdminAnnouncementItem>(`/admin/announcements/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  },

  async publishAnnouncement(id: number): Promise<AdminAnnouncementItem> {
    return apiClient<AdminAnnouncementItem>(`/admin/announcements/${id}/publish`, {
      method: 'POST',
    });
  },

  async archiveAnnouncement(id: number): Promise<AdminAnnouncementItem> {
    return apiClient<AdminAnnouncementItem>(`/admin/announcements/${id}/archive`, {
      method: 'POST',
    });
  },

  async listAuditLogs(params?: { action_type?: string; search?: string; days?: number; page?: number; limit?: number }): Promise<AdminAuditLogListResponse> {
    const query = new URLSearchParams();
    if (params?.action_type) query.append('action_type', params.action_type);
    if (params?.search) query.append('search', params.search);
    if (params?.days) query.append('days', String(params.days));
    if (params?.page) query.append('page', String(params.page));
    if (params?.limit) query.append('limit', String(params.limit));
    const qs = query.toString();
    return apiClient<AdminAuditLogListResponse>(`/admin/audit-logs${qs ? `?${qs}` : ''}`);
  },
};
