import React, { createContext, useContext, useState, useEffect } from 'react';
import {
  UserProfile,
  DEFAULT_STUDENT_PROFILE,
  DEFAULT_ADMIN_PROFILE,
} from '../types/user';
import { authApi, RegisterPayload, UserSummary, TokenResponse } from '../api/auth';
import { profileApi } from '../api/profile';
import { getStoredTokens, setStoredTokens } from '../api/client';

export interface AuthContextType {
  user: UserProfile | null;
  isAuthenticated: boolean;
  isOnboardingCompleted: boolean;
  isLoadingSession: boolean;
  emailVerificationRequired: boolean;
  passwordResetEnabled: boolean;
  login: (email: string, password: string) => Promise<UserSummary>;
  register: (payload: RegisterPayload) => Promise<TokenResponse>;
  logout: () => Promise<void>;
  updateProfile: (updates: Partial<UserProfile>) => Promise<void>;
  uploadAvatar: (file: File) => Promise<{ success: boolean; error?: string }>;
  removeAvatar: () => Promise<void>;
  requestPasswordReset: (email: string) => Promise<void>;
  confirmPasswordReset: (token: string, newPassword: string) => Promise<void>;
  verifyEmail: (token: string) => Promise<UserSummary>;
  resendVerification: (email: string) => Promise<void>;
  markOnboardingCompleted: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

function mapLangCodeToDisplay(code?: string): string {
  if (code === 'ne') return 'Nepali';
  if (code === 'hi') return 'Hindi';
  if (code === 'en_hi') return 'English + Hindi';
  if (code === 'en_ne') return 'English + Nepali';
  return 'English';
}

function buildUserProfileFromBackend(
  summary: UserSummary,
  dbProfile?: Awaited<ReturnType<typeof profileApi.getProfile>> | null
): UserProfile {
  if (summary.role === 'admin') {
    return {
      ...DEFAULT_ADMIN_PROFILE,
      id: String(summary.id),
      name: summary.full_name || 'System Administrator',
      email: summary.email,
      role: 'admin',
      avatarUrl: summary.avatar_url || '',
      isEmailVerified: summary.is_email_verified ?? false,
    };
  }

  // Student profile
  const isCompleted = summary.onboarding_completed || Boolean(dbProfile?.onboarding_completed);
  const weeklyRaw = dbProfile?.weekly_availability as Record<string, number> | undefined;
  return {
    ...DEFAULT_STUDENT_PROFILE,
    id: String(summary.id),
    name: dbProfile?.full_name || summary.full_name,
    email: summary.email,
    bio: dbProfile?.bio || '',
    role: 'student',
    avatarUrl: dbProfile?.avatar_url || summary.avatar_url || '',
    degreeProgram: dbProfile?.degree_program || dbProfile?.course || 'B.Tech Computer Science & Engineering',
    major: dbProfile?.major || dbProfile?.course || 'Academic Program Pending',
    programDurationYears: dbProfile?.program_duration_years ?? 4,
    currentTermLabel: dbProfile?.current_term_label || dbProfile?.semester || '',
    university: dbProfile?.university || '',
    academicSystem: dbProfile?.academic_system || 'semester',
    semester: dbProfile?.semester || (dbProfile?.academic_system === 'annual' ? '' : '1st Semester'),
    trimester: dbProfile?.trimester || '',
    academicYear: dbProfile?.academic_year || 'First Year',
    gradingSystem: dbProfile?.grading_system || 'gpa_4',
    targetScore: dbProfile?.target_score ?? dbProfile?.target_gpa ?? 3.85,
    currentScore: dbProfile?.current_score ?? dbProfile?.current_gpa ?? 3.75,
    targetGpa: dbProfile?.target_gpa ?? 3.85,
    currentGpa: dbProfile?.current_gpa ?? 3.75,
    gradingScale: dbProfile?.grading_scale || '4.0',
    dailyAvailabilityHours: dbProfile?.daily_available_hours ?? 4,
    weeklyAvailability: {
      Mon: weeklyRaw?.Mon ?? 4,
      Tue: weeklyRaw?.Tue ?? 4,
      Wed: weeklyRaw?.Wed ?? 3,
      Thu: weeklyRaw?.Thu ?? 5,
      Fri: weeklyRaw?.Fri ?? 3,
      Sat: weeklyRaw?.Sat ?? 6,
      Sun: weeklyRaw?.Sun ?? 4,
    },
    learningGoals: dbProfile?.learning_goals || DEFAULT_STUDENT_PROFILE.learningGoals,
    topicDifficultyPreference: dbProfile?.topic_difficulty_preference || 'balanced',
    aiProvider: dbProfile?.ai_provider || 'gemini',
    geminiModel: dbProfile?.gemini_model || 'gemini-3.1-flash-lite-preview',
    openaiModel: dbProfile?.openai_model || 'gpt-4o-mini',
    themePreference: dbProfile?.theme_preference || 'system',
    aiLearningPreferences: dbProfile?.ai_learning_preferences || DEFAULT_STUDENT_PROFILE.aiLearningPreferences,
    notificationPreferences: dbProfile?.notification_preferences || DEFAULT_STUDENT_PROFILE.notificationPreferences,
    privacyPreferences: dbProfile?.privacy_preferences || DEFAULT_STUDENT_PROFILE.privacyPreferences,
    isEmailVerified: summary.is_email_verified ?? false,
    onboardingCompleted: isCompleted,
    onboardingCurrentStep: dbProfile?.onboarding_current_step || 1,
    preferredLanguageCode: dbProfile?.preferred_language || 'en',
    preferredLanguage: mapLangCodeToDisplay(dbProfile?.preferred_language),
  };
}

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [isOnboardingCompleted, setIsOnboardingCompleted] = useState<boolean>(false);
  const [isLoadingSession, setIsLoadingSession] = useState<boolean>(true);
  const [emailVerificationRequired, setEmailVerificationRequired] = useState<boolean>(false);
  const [passwordResetEnabled, setPasswordResetEnabled] = useState<boolean>(false);

  // Load public authentication feature configuration
  useEffect(() => {
    let isMounted = true;
    authApi
      .getAuthConfig()
      .then((cfg) => {
        if (isMounted) {
          setEmailVerificationRequired(cfg.email_verification_required);
          setPasswordResetEnabled(cfg.password_reset_enabled);
        }
      })
      .catch(() => {
        if (isMounted) {
          setEmailVerificationRequired(false);
          setPasswordResetEnabled(false);
        }
      });
    return () => {
      isMounted = false;
    };
  }, []);

  // Authenticate session on app load from real backend
  useEffect(() => {
    let isMounted = true;

    async function restoreSession() {
      const tokens = getStoredTokens();
      if (!tokens?.access_token) {
        if (isMounted) {
          setUser(null);
          setIsLoadingSession(false);
        }
        return;
      }

      try {
        const userSummary = await authApi.getCurrentUser();
        let dbProfile = null;
        if (userSummary.role === 'student') {
          try {
            dbProfile = await profileApi.getProfile();
          } catch {
            // Profile may be empty if not onboarded yet
          }
        }

        if (isMounted) {
          const mapped = buildUserProfileFromBackend(userSummary, dbProfile);
          setUser(mapped);
          setIsOnboardingCompleted(userSummary.onboarding_completed || Boolean(dbProfile?.onboarding_completed));
          setIsLoadingSession(false);
        }
      } catch (err) {
        // Token is invalid, revoked, or expired; clear session
        if (isMounted) {
          setStoredTokens(null);
          setUser(null);
          setIsLoadingSession(false);
        }
      }
    }

    restoreSession();

    return () => {
      isMounted = false;
    };
  }, []);

  const login = async (email: string, password: string): Promise<UserSummary> => {
    // Real FastAPI backend authentication call - NO DEMO FALLBACK
    const resp = await authApi.login({ email, password });

    let dbProfile = null;
    if (resp.user.role === 'student') {
      try {
        dbProfile = await profileApi.getProfile();
      } catch {
        // New or pending profile
      }
    }

    const mapped = buildUserProfileFromBackend(resp.user, dbProfile);
    setUser(mapped);
    setIsOnboardingCompleted(resp.user.onboarding_completed || Boolean(dbProfile?.onboarding_completed));
    return resp.user;
  };

  const register = async (payload: RegisterPayload): Promise<TokenResponse> => {
    // Real FastAPI backend registration call - NO DEMO FALLBACK
    const resp = await authApi.register(payload);
    if (resp.access_token) {
      const mapped = buildUserProfileFromBackend(resp.user, null);
      setUser(mapped);
      setIsOnboardingCompleted(false);
    }
    return resp;
  };

  const logout = async () => {
    try {
      await authApi.logout();
    } catch {
      // Ignore network errors on logout
    } finally {
      setStoredTokens(null);
      setUser(null);
      setIsOnboardingCompleted(false);
      localStorage.removeItem('studyorbit_student_profile');
    }
  };

  const updateProfile = async (updates: Partial<UserProfile>) => {
    if (!user) return;
    const tokens = getStoredTokens();
    if (tokens?.access_token && user.role === 'student') {
      const langCode =
        updates.preferredLanguageCode ||
        (updates.preferredLanguage === 'Nepali'
          ? 'ne'
          : updates.preferredLanguage === 'Hindi'
          ? 'hi'
          : updates.preferredLanguage === 'English + Hindi'
          ? 'en_hi'
          : updates.preferredLanguage === 'English + Nepali'
          ? 'en_ne'
          : updates.preferredLanguage === 'English'
          ? 'en'
          : undefined);

      const saved = await profileApi.updateProfile({
        full_name: updates.name,
        bio: updates.bio,
        degree_program: updates.degreeProgram,
        major: updates.major,
        course: updates.major || updates.degreeProgram,
        program_duration_years: updates.programDurationYears,
        current_term_label: updates.currentTermLabel,
        university: updates.university,
        academic_system: updates.academicSystem,
        semester: updates.semester,
        trimester: updates.trimester,
        academic_year: updates.academicYear,
        grading_system: updates.gradingSystem,
        target_score: updates.targetScore,
        current_score: updates.currentScore,
        target_gpa: updates.targetGpa,
        current_gpa: updates.currentGpa,
        grading_scale: updates.gradingScale,
        daily_available_hours: updates.dailyAvailabilityHours,
        weekly_availability: updates.weeklyAvailability as unknown as Record<string, number>,
        learning_goals: updates.learningGoals,
        topic_difficulty_preference: updates.topicDifficultyPreference,
        preferred_language: langCode,
        ai_provider: updates.aiProvider,
        gemini_model: updates.geminiModel,
        openai_model: updates.openaiModel,
        theme_preference: updates.themePreference,
        ai_learning_preferences: updates.aiLearningPreferences,
        notification_preferences: updates.notificationPreferences,
        privacy_preferences: updates.privacyPreferences,
      });

      setUser((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          ...updates,
          name: saved.full_name || updates.name || prev.name,
          bio: saved.bio ?? prev.bio,
          degreeProgram: saved.degree_program ?? saved.course ?? prev.degreeProgram,
          major: saved.major ?? saved.course ?? prev.major,
          programDurationYears: saved.program_duration_years ?? prev.programDurationYears,
          currentTermLabel: saved.current_term_label ?? prev.currentTermLabel,
          avatarUrl: saved.avatar_url ?? prev.avatarUrl,
          aiProvider: saved.ai_provider || prev.aiProvider,
          geminiModel: saved.gemini_model || prev.geminiModel,
          openaiModel: saved.openai_model || prev.openaiModel,
          themePreference: saved.theme_preference || prev.themePreference,
          aiLearningPreferences: saved.ai_learning_preferences || prev.aiLearningPreferences,
          notificationPreferences: saved.notification_preferences || prev.notificationPreferences,
          privacyPreferences: saved.privacy_preferences || prev.privacyPreferences,
          preferredLanguageCode: saved.preferred_language || prev.preferredLanguageCode,
          preferredLanguage: mapLangCodeToDisplay(saved.preferred_language),
          onboardingCompleted: saved.onboarding_completed,
        };
      });
      return;
    }

    setUser({ ...user, ...updates });
  };

  const uploadAvatar = async (file: File): Promise<{ success: boolean; error?: string }> => {
    const validMimes = ['image/jpeg', 'image/png', 'image/webp'];
    if (!validMimes.includes(file.type)) {
      return {
        success: false,
        error: 'Unsupported image format. Please select a JPG, PNG, or WebP photo.',
      };
    }

    const MAX_SIZE = 5 * 1024 * 1024; // 5 MB
    if (file.size > MAX_SIZE) {
      return {
        success: false,
        error: 'File exceeds 5MB limit. Please choose a smaller image.',
      };
    }

    const tokens = getStoredTokens();
    if (tokens?.access_token && user?.role === 'student') {
      try {
        const saved = await profileApi.uploadAvatarFile(file);
        setUser((prev) => (prev ? { ...prev, avatarUrl: saved.avatar_url || '' } : prev));
        return { success: true };
      } catch (err) {
        return {
          success: false,
          error: err instanceof Error ? err.message : 'Failed to upload profile photo.',
        };
      }
    }

    return new Promise((resolve) => {
      const reader = new FileReader();
      reader.onload = async () => {
        const base64Data = reader.result as string;
        await updateProfile({ avatarUrl: base64Data });
        resolve({ success: true });
      };
      reader.onerror = () => {
        resolve({ success: false, error: 'Failed to read image file.' });
      };
      reader.readAsDataURL(file);
    });
  };

  const removeAvatar = async () => {
    await updateProfile({ avatarUrl: '' });
    const tokens = getStoredTokens();
    if (tokens?.access_token && user?.role === 'student') {
      try {
        await profileApi.removeAvatar();
      } catch {
        // Ignore
      }
    }
  };

  const requestPasswordReset = async (email: string) => {
    await authApi.requestPasswordReset(email);
  };

  const confirmPasswordReset = async (token: string, newPassword: string) => {
    await authApi.confirmPasswordReset(token, newPassword);
  };

  const verifyEmail = async (token: string): Promise<UserSummary> => {
    const res = await authApi.verifyEmail(token);
    return res.user;
  };

  const resendVerification = async (email: string): Promise<void> => {
    await authApi.resendVerification(email);
  };

  const markOnboardingCompleted = () => {
    setIsOnboardingCompleted(true);
    setUser((prev) => (prev ? { ...prev, onboardingCompleted: true } : null));
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: !!user && !!getStoredTokens()?.access_token,
        isOnboardingCompleted,
        isLoadingSession,
        emailVerificationRequired,
        passwordResetEnabled,
        login,
        register,
        logout,
        updateProfile,
        uploadAvatar,
        removeAvatar,
        requestPasswordReset,
        confirmPasswordReset,
        verifyEmail,
        resendVerification,
        markOnboardingCompleted,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = (): AuthContextType => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};

export const useProfile = useAuth;

export type { UserProfile } from '../types/user';
