export type UserRole = 'student' | 'admin';

export interface WeeklyAvailability {
  Mon: number;
  Tue: number;
  Wed: number;
  Thu: number;
  Fri: number;
  Sat: number;
  Sun: number;
}

export interface AiLearningPreferences {
  default_teaching_mode: string;
  default_answer_length: 'concise' | 'balanced' | 'detailed';
  default_exam_marks: number;
  default_source_mode: string;
  include_diagrams: boolean;
  include_examples: boolean;
  include_formulas: boolean;
  include_revision_summary: boolean;
  include_citations: boolean;
  use_personal_context: boolean;
  use_uploaded_documents: boolean;
}

export interface NotificationPreferences {
  study_session_reminders: boolean;
  missed_session_alerts: boolean;
  rescheduling_proposals: boolean;
  exam_countdown_alerts: boolean;
  revision_reminders: boolean;
  in_app_notifications: boolean;
  email_notifications: boolean;
}

export interface PrivacyPreferences {
  use_personal_context_in_tutor: boolean;
  use_uploaded_documents_in_ai: boolean;
  save_tutor_history: boolean;
  save_study_analytics: boolean;
}

export interface UserProfile {
  id: string;
  name: string;
  email: string;
  bio?: string;
  university: string;
  degree: string;
  degreeProgram?: string;
  major: string;
  programDurationYears?: number;
  currentTermLabel?: string;
  academicSystem?: string; // 'semester' | 'annual' | 'trimester' | 'other'
  academicYear: string;
  semester: string;
  trimester?: string;
  role: UserRole;
  gradingSystem?: string; // 'gpa_4' | 'cgpa_10' | 'percentage' | 'custom'
  targetScore?: number;
  currentScore?: number;
  targetGpa: number;
  currentGpa: number;
  gradingScale: string;
  preferredLanguage: string;
  preferredLanguageCode?: 'en' | 'hi' | 'ne' | 'en_hi' | 'en_ne';
  dailyAvailabilityHours: number;
  weeklyAvailability: WeeklyAvailability;
  learningGoals?: string[];
  topicDifficultyPreference?: 'foundational' | 'balanced' | 'rigorous';
  avatarUrl: string; // Empty string indicates modern initials-based avatar
  aiProvider: 'gemini' | 'openai';
  geminiModel: string;
  openaiModel: string;
  themePreference?: 'light' | 'dark' | 'system';
  aiLearningPreferences?: AiLearningPreferences;
  notificationPreferences?: NotificationPreferences;
  privacyPreferences?: PrivacyPreferences;
  isEmailVerified?: boolean;
  onboardingCompleted?: boolean;
  onboardingCurrentStep?: number;
  // Legacy compatibility aliases
  academicLevel?: string;
}

export const DEFAULT_AI_LEARNING_PREFERENCES: AiLearningPreferences = {
  default_teaching_mode: 'concept_learning',
  default_answer_length: 'balanced',
  default_exam_marks: 5,
  default_source_mode: 'hybrid',
  include_diagrams: false,
  include_examples: true,
  include_formulas: true,
  include_revision_summary: false,
  include_citations: true,
  use_personal_context: true,
  use_uploaded_documents: true,
};

export const DEFAULT_NOTIFICATION_PREFERENCES: NotificationPreferences = {
  study_session_reminders: true,
  missed_session_alerts: true,
  rescheduling_proposals: true,
  exam_countdown_alerts: true,
  revision_reminders: true,
  in_app_notifications: true,
  email_notifications: false,
};

export const DEFAULT_PRIVACY_PREFERENCES: PrivacyPreferences = {
  use_personal_context_in_tutor: true,
  use_uploaded_documents_in_ai: true,
  save_tutor_history: true,
  save_study_analytics: true,
};

export const DEFAULT_STUDENT_PROFILE: UserProfile = {
  id: 'usr_student_demo',
  name: 'Sudip Kumar Yadav',
  email: '',
  bio: '',
  university: '',
  degree: 'B.Tech',
  degreeProgram: 'B.Tech Computer Science & Engineering',
  major: 'B.Tech Computer Science & Engineering',
  programDurationYears: 4,
  currentTermLabel: '7th Semester',
  academicSystem: 'semester',
  academicYear: 'Final Year',
  semester: '7th Semester',
  trimester: '',
  role: 'student',
  gradingSystem: 'gpa_4',
  targetScore: 3.85,
  currentScore: 3.75,
  targetGpa: 3.85,
  currentGpa: 3.75,
  gradingScale: '4.0',
  preferredLanguage: 'English',
  preferredLanguageCode: 'en',
  dailyAvailabilityHours: 4,
  weeklyAvailability: {
    Mon: 4,
    Tue: 4,
    Wed: 3,
    Thu: 5,
    Fri: 3,
    Sat: 6,
    Sun: 4,
  },
  learningGoals: ['Ace Academic Examinations', 'Master Core Subject Knowledge'],
  topicDifficultyPreference: 'balanced',
  avatarUrl: '', // No photo by default -> renders dynamic initials avatar
  aiProvider: 'gemini',
  geminiModel: 'gemini-3.1-flash-lite-preview',
  openaiModel: 'gpt-4o-mini',
  themePreference: 'system',
  aiLearningPreferences: DEFAULT_AI_LEARNING_PREFERENCES,
  notificationPreferences: DEFAULT_NOTIFICATION_PREFERENCES,
  privacyPreferences: DEFAULT_PRIVACY_PREFERENCES,
  academicLevel: 'Final Year (7th Semester)',
};

export const DEFAULT_ADMIN_PROFILE: UserProfile = {
  id: 'usr_admin_demo',
  name: 'Administrator',
  email: 'admin@studyorbit.ai',
  university: 'StudyOrbit AI Operations',
  degree: 'Ph.D.',
  major: 'AI Systems Engineering',
  academicYear: 'Staff',
  semester: 'N/A',
  role: 'admin',
  targetGpa: 4.0,
  currentGpa: 4.0,
  gradingScale: '4.0',
  preferredLanguage: 'English',
  dailyAvailabilityHours: 8,
  weeklyAvailability: {
    Mon: 8,
    Tue: 8,
    Wed: 8,
    Thu: 8,
    Fri: 8,
    Sat: 4,
    Sun: 0,
  },
  avatarUrl: '',
  aiProvider: 'gemini',
  geminiModel: 'gemini-3.1-flash-lite-preview',
  openaiModel: 'gpt-4o',
  academicLevel: 'Faculty & System Admin',
};
