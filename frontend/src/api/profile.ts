import { apiClient } from './client';
import type {
  AiLearningPreferences,
  NotificationPreferences,
  PrivacyPreferences,
} from '../types/user';

export interface SubjectEnrollment {
  id?: number;
  code: string;
  name: string;
  credits: number;
  exam_date?: string;
  target_grade: string;
}

export interface StudentProfileData {
  id: number;
  user_id: number;
  full_name?: string;
  bio?: string | null;
  course: string;
  degree_program?: string | null;
  major?: string | null;
  program_duration_years?: number;
  current_term_label?: string | null;
  university?: string;
  academic_system?: string;
  semester: string;
  trimester?: string;
  academic_year: string;
  grading_system?: string;
  target_score?: number;
  current_score?: number;
  target_gpa: number;
  current_gpa: number;
  grading_scale: string;
  daily_available_hours: number;
  preferred_study_times: string[];
  weekly_availability: Record<string, number>;
  topic_difficulty_preference: 'foundational' | 'balanced' | 'rigorous';
  learning_goals: string[];
  preferred_language: 'en' | 'hi' | 'ne' | 'en_hi' | 'en_ne';
  onboarding_completed: boolean;
  onboarding_current_step?: number;
  onboarding_completed_at?: string | null;
  avatar_url?: string;
  ai_provider: 'gemini' | 'openai';
  gemini_model: string;
  openai_model: string;
  theme_preference?: 'light' | 'dark' | 'system';
  ai_learning_preferences?: AiLearningPreferences;
  notification_preferences?: NotificationPreferences;
  privacy_preferences?: PrivacyPreferences;
  subjects: SubjectEnrollment[];
}

export interface ApprovedAiModelMeta {
  id: string;
  display_name: string;
  tier: string;
  description: string;
  is_default: boolean;
  live_verified?: boolean | null;
}

export interface StudentAiProviderMeta {
  provider_id: string;
  display_name: string;
  enabled: boolean;
  configured: boolean;
  status: 'connected' | 'configured' | 'unavailable' | 'not_verified' | 'quota_exceeded';
  detail: string;
  models: ApprovedAiModelMeta[];
}

export interface StudentAiPreferencesMeta {
  ai_service_active: boolean;
  active_provider: string;
  active_model: string;
  student_preference_provider: string;
  student_preference_model: string;
  platform_default_provider: string;
  platform_default_model: string;
  fallback_applied: boolean;
  fallback_notice?: string | null;
  rag_retrieval_method: string;
  pgvector_installed: boolean;
  providers: StudentAiProviderMeta[];
}

export interface AvailabilitySyncPayload {
  daily_hours_limit?: number;
  preferred_session_minutes?: number;
  short_break_minutes?: number;
  long_break_minutes?: number;
  max_continuous_study_minutes?: number;
  timezone?: string;
  rest_days?: Array<string | number>;
  preferred_periods?: string[];
  weekly_availability?: Record<string, number>;
  auto_apply_low_impact_reschedules?: boolean;
  generate_proposal_if_conflicts?: boolean;
}

export interface AvailabilitySyncResponse {
  synced: boolean;
  daily_hours_limit: number;
  daily_target_hours: number;
  timezone: string;
  rest_days: string[];
  max_weekly_available_hours: number;
  target_weekly_hours: number;
  capacity_warning?: string | null;
  conflicting_sessions_count: number;
  conflicting_session_ids: number[];
  proposal?: {
    id: number;
    status: string;
    summary: string;
    affected_sessions_count: number;
  } | null;
}

export interface PurgeConversationsResponse {
  success: boolean;
  deleted_conversations: number;
  message: string;
}

export const profileApi = {
  async getProfile(): Promise<StudentProfileData> {
    return apiClient<StudentProfileData>('/profile/', {
      method: 'GET',
    });
  },

  async updateProfile(
    updates: Partial<StudentProfileData> & { full_name?: string }
  ): Promise<StudentProfileData> {
    return apiClient<StudentProfileData>('/profile/', {
      method: 'PUT',
      body: JSON.stringify(updates),
    });
  },

  async uploadAvatar(avatarUrl: string): Promise<StudentProfileData> {
    return apiClient<StudentProfileData>('/profile/avatar', {
      method: 'POST',
      body: JSON.stringify({ avatar_url: avatarUrl }),
    });
  },

  async uploadAvatarFile(file: File): Promise<StudentProfileData> {
    const formData = new FormData();
    formData.append('file', file);
    return apiClient<StudentProfileData>('/profile/avatar/upload', {
      method: 'POST',
      body: formData,
    });
  },

  async removeAvatar(): Promise<StudentProfileData> {
    return apiClient<StudentProfileData>('/profile/avatar', {
      method: 'DELETE',
    });
  },

  async getAiPreferencesMeta(liveCheck = false): Promise<StudentAiPreferencesMeta> {
    return apiClient<StudentAiPreferencesMeta>(
      `/profile/ai-preferences-meta${liveCheck ? '?live_check=true' : ''}`,
      { method: 'GET' }
    );
  },

  async resetDefaults(sections?: string[]): Promise<StudentProfileData> {
    return apiClient<StudentProfileData>('/profile/reset-defaults', {
      method: 'POST',
      body: JSON.stringify({ sections }),
    });
  },

  async syncAvailability(payload: AvailabilitySyncPayload): Promise<AvailabilitySyncResponse> {
    return apiClient<AvailabilitySyncResponse>('/profile/availability-sync', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  async exportPrivacyData(): Promise<Record<string, unknown>> {
    return apiClient<Record<string, unknown>>('/profile/privacy/export-data', {
      method: 'GET',
    });
  },

  async purgeTutorConversations(confirm = true): Promise<PurgeConversationsResponse> {
    return apiClient<PurgeConversationsResponse>('/profile/privacy/conversations', {
      method: 'DELETE',
      body: JSON.stringify({ confirm }),
    });
  },
};
