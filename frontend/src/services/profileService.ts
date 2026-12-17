import { UserProfile, DEFAULT_STUDENT_PROFILE, DEFAULT_ADMIN_PROFILE } from '../types/user';

const STORAGE_KEY = 'studyorbit_student_profile';

/**
 * Profile service providing localized persistence for Phase 2.1
 * and prepared asynchronous API hooks for Phase 3 PostgreSQL/FastAPI integration.
 *
 * NOTE: Security guarantee: Passwords, authorization tokens, and API secret keys
 * are never stored in localStorage.
 */
export const profileService = {
  /**
   * Retrieves current student profile from local cache or returns default demo student.
   */
  async getProfile(): Promise<UserProfile> {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        // Ensure all required fields exist if upgraded from older schema
        return {
          ...DEFAULT_STUDENT_PROFILE,
          ...parsed,
          weeklyAvailability: {
            ...DEFAULT_STUDENT_PROFILE.weeklyAvailability,
            ...(parsed.weeklyAvailability || {}),
          },
        };
      }
    } catch (err) {
      console.warn('Failed to parse cached profile, using default demo student.', err);
    }
    return DEFAULT_STUDENT_PROFILE;
  },

  /**
   * Persists updated profile to local cache (or FastAPI endpoint in Phase 3).
   */
  async updateProfile(updates: Partial<UserProfile>): Promise<UserProfile> {
    const current = await this.getProfile();
    const updated: UserProfile = {
      ...current,
      ...updates,
      // Keep academicLevel in sync for backwards compatibility
      academicLevel: `${updates.academicYear || current.academicYear} (${updates.semester || current.semester})`,
    };

    // Sanitize any accidental sensitive fields before storage
    const sanitized = { ...updated };
    delete (sanitized as Record<string, unknown>).password;
    delete (sanitized as Record<string, unknown>).token;
    delete (sanitized as Record<string, unknown>).apiKey;

    localStorage.setItem(STORAGE_KEY, JSON.stringify(sanitized));
    return sanitized;
  },

  /**
   * Resets profile back to the initial demo student specification.
   */
  async resetToDefault(): Promise<UserProfile> {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(DEFAULT_STUDENT_PROFILE));
    return DEFAULT_STUDENT_PROFILE;
  },

  /**
   * Switches profile between Student and Admin demo profiles.
   */
  async getProfileForRole(role: 'student' | 'admin'): Promise<UserProfile> {
    if (role === 'admin') {
      return DEFAULT_ADMIN_PROFILE;
    }
    return this.getProfile();
  },
};
