import { apiClient, setStoredTokens, getStoredTokens } from './client';

export interface UserSummary {
  id: number;
  email: string;
  full_name: string;
  role: 'student' | 'admin';
  is_active: boolean;
  is_email_verified?: boolean;
  onboarding_completed: boolean;
  avatar_url?: string;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in_seconds: number;
  user: UserSummary;
  message?: string;
}

export interface VerifyEmailResponse {
  success: boolean;
  message: string;
  user: UserSummary;
}

export interface ResendVerificationResponse {
  success: boolean;
  message: string;
  cooldown_seconds?: number;
}

export interface AuthConfigResponse {
  email_verification_required: boolean;
  password_reset_enabled: boolean;
  registration_enabled: boolean;
}

export interface RegisterPayload {
  email: string;
  password: string;
  full_name: string;
  course?: string;
  university?: string;
  semester?: string;
  academic_year?: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface MessageResponse {
  success: boolean;
  message: string;
  details?: Record<string, unknown>;
}

export interface ChangePasswordPayload {
  current_password: string;
  new_password: string;
  confirm_password?: string;
}

export interface ActiveSessionItem {
  id: number;
  user_agent?: string | null;
  ip_address?: string | null;
  created_at: string;
  expires_at: string;
  is_current: boolean;
}

export interface ActiveSessionsResponse {
  total_active_sessions: number;
  sessions: ActiveSessionItem[];
}

export const authApi = {
  async register(payload: RegisterPayload): Promise<TokenResponse> {
    const data = await apiClient<TokenResponse>('/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    // Only store tokens if returned (when email verification is disabled)
    if (data.access_token) {
      setStoredTokens({
        access_token: data.access_token,
        refresh_token: data.refresh_token,
        expires_in_seconds: data.expires_in_seconds,
      });
    }
    return data;
  },

  async login(payload: LoginPayload): Promise<TokenResponse> {
    const data = await apiClient<TokenResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    setStoredTokens({
      access_token: data.access_token,
      refresh_token: data.refresh_token,
      expires_in_seconds: data.expires_in_seconds,
    });
    return data;
  },

  async logout(): Promise<void> {
    const tokens = getStoredTokens();
    if (tokens?.refresh_token) {
      try {
        await apiClient<MessageResponse>('/auth/logout', {
          method: 'POST',
          body: JSON.stringify({ refresh_token: tokens.refresh_token }),
        });
      } catch {
        // Ignore logout errors if token is already expired or server unreachable
      }
    }
    setStoredTokens(null);
  },

  async requestPasswordReset(email: string): Promise<MessageResponse> {
    return apiClient<MessageResponse>('/auth/password-reset-request', {
      method: 'POST',
      body: JSON.stringify({ email }),
    });
  },

  async confirmPasswordReset(token: string, new_password: string): Promise<MessageResponse> {
    return apiClient<MessageResponse>('/auth/password-reset-confirm', {
      method: 'POST',
      body: JSON.stringify({ token, new_password }),
    });
  },

  async getCurrentUser(): Promise<UserSummary> {
    return apiClient<UserSummary>('/auth/me', {
      method: 'GET',
    });
  },

  async verifyEmail(token: string): Promise<VerifyEmailResponse> {
    return apiClient<VerifyEmailResponse>('/auth/verify-email', {
      method: 'POST',
      body: JSON.stringify({ token }),
    });
  },

  async resendVerification(email: string): Promise<ResendVerificationResponse> {
    return apiClient<ResendVerificationResponse>('/auth/resend-verification', {
      method: 'POST',
      body: JSON.stringify({ email }),
    });
  },

  async getAuthConfig(): Promise<AuthConfigResponse> {
    return apiClient<AuthConfigResponse>('/auth/config', {
      method: 'GET',
    });
  },

  async changePassword(payload: ChangePasswordPayload): Promise<MessageResponse> {
    const tokens = getStoredTokens();
    return apiClient<MessageResponse>('/auth/change-password', {
      method: 'POST',
      headers: tokens?.refresh_token ? { 'X-Refresh-Token': tokens.refresh_token } : undefined,
      body: JSON.stringify(payload),
    });
  },

  async getSessions(): Promise<ActiveSessionsResponse> {
    const tokens = getStoredTokens();
    return apiClient<ActiveSessionsResponse>('/auth/sessions', {
      method: 'GET',
      headers: tokens?.refresh_token ? { 'X-Refresh-Token': tokens.refresh_token } : undefined,
    });
  },

  async revokeOtherSessions(): Promise<MessageResponse> {
    const tokens = getStoredTokens();
    return apiClient<MessageResponse>('/auth/sessions/revoke-others', {
      method: 'POST',
      headers: tokens?.refresh_token ? { 'X-Refresh-Token': tokens.refresh_token } : undefined,
    });
  },
};
