import { apiClient } from './client';
import { StudentProfileData, SubjectEnrollment } from './profile';

export interface OnboardingStatus {
  user_id: number;
  email: string;
  onboarding_completed: boolean;
  onboarding_current_step: number;
  onboarding_completed_at?: string | null;
  academic_system?: string;
  grading_system?: string;
  preferred_language: 'en' | 'hi' | 'ne';
  course: string;
  enrolled_subjects_count: number;
}

export interface OnboardingSubmitPayload {
  course: string;
  university?: string;
  academic_system: string;
  semester?: string;
  trimester?: string;
  academic_year: string;
  grading_system: string;
  target_score?: number;
  target_gpa?: number;
  daily_available_hours: number;
  preferred_study_times: string[];
  weekly_availability?: Record<string, number>;
  topic_difficulty_preference: 'foundational' | 'balanced' | 'rigorous';
  learning_goals: string[];
  preferred_language: 'en' | 'hi' | 'ne';
  subjects: SubjectEnrollment[];
}

export const onboardingApi = {
  async getStatus(): Promise<OnboardingStatus> {
    return apiClient<OnboardingStatus>('/onboarding/status', {
      method: 'GET',
    });
  },

  async saveStep(step: number): Promise<{ user_id: number; onboarding_current_step: number }> {
    return apiClient<{ user_id: number; onboarding_current_step: number }>('/onboarding/step', {
      method: 'PATCH',
      body: JSON.stringify({ step }),
    });
  },

  async submitOnboarding(payload: OnboardingSubmitPayload): Promise<StudentProfileData> {
    return apiClient<StudentProfileData>('/onboarding/submit', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },
};
