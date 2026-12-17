const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1';

const TOKEN_STORAGE_KEY = 'studyorbit_tokens';

export interface AuthTokens {
  access_token: string;
  refresh_token: string;
  expires_in_seconds?: number;
}

export class ApiError extends Error {
  public statusCode: number;
  public code?: string;
  public details?: unknown;

  constructor(message: string, statusCode: number, code?: string, details?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.statusCode = statusCode;
    this.code = code;
    this.details = details;
  }
}

export function getStoredTokens(): AuthTokens | null {
  try {
    const raw = localStorage.getItem(TOKEN_STORAGE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function setStoredTokens(tokens: AuthTokens | null): void {
  if (tokens) {
    localStorage.setItem(TOKEN_STORAGE_KEY, JSON.stringify(tokens));
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

let isRefreshing = false;
let refreshSubscribers: Array<{
  resolve: (token: string) => void;
  reject: (err: ApiError) => void;
}> = [];

function subscribeTokenRefresh(
  resolve: (token: string) => void,
  reject: (err: ApiError) => void
) {
  refreshSubscribers.push({ resolve, reject });
}

function onRefreshed(token: string) {
  refreshSubscribers.forEach((sub) => sub.resolve(token));
  refreshSubscribers = [];
}

function onRefreshFailed(err: ApiError) {
  refreshSubscribers.forEach((sub) => sub.reject(err));
  refreshSubscribers = [];
}

export async function apiClient<T>(
  endpoint: string,
  options?: RequestInit,
  retryOn401 = true
): Promise<T> {
  const url = `${API_BASE_URL}${endpoint.startsWith('/') ? endpoint : `/${endpoint}`}`;
  const tokens = getStoredTokens();

  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options?.headers as Record<string, string>),
  };

  if (options?.body instanceof FormData) {
    delete headers['Content-Type'];
  }

  if (tokens?.access_token && !headers['Authorization']) {
    headers['Authorization'] = `Bearer ${tokens.access_token}`;
  }

  try {
    const response = await fetch(url, {
      ...options,
      headers,
    });

    // Handle 401 Unauthorized with automatic refresh token rotation
    if (response.status === 401 && retryOn401 && tokens?.refresh_token && !endpoint.includes('/auth/')) {
      if (!isRefreshing) {
        isRefreshing = true;
        try {
          const refreshResp = await fetch(`${API_BASE_URL}/auth/refresh`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ refresh_token: tokens.refresh_token }),
          });

          if (refreshResp.ok) {
            const newTokens = await refreshResp.json();
            setStoredTokens({
              access_token: newTokens.access_token,
              refresh_token: newTokens.refresh_token || tokens.refresh_token,
            });
            isRefreshing = false;
            onRefreshed(newTokens.access_token);
            // Retry original call
            return apiClient<T>(endpoint, options, false);
          } else {
            isRefreshing = false;
            setStoredTokens(null);
            const expiredErr = new ApiError('Session expired. Please sign in again.', 401, 'SESSION_EXPIRED');
            onRefreshFailed(expiredErr);
            throw expiredErr;
          }
        } catch (refreshErr) {
          isRefreshing = false;
          setStoredTokens(null);
          const failedErr =
            refreshErr instanceof ApiError
              ? refreshErr
              : new ApiError('Session refresh failed. Please sign in again.', 401, 'SESSION_EXPIRED');
          onRefreshFailed(failedErr);
          throw failedErr;
        }
      } else {
        // Queue pending requests while refreshing
        return new Promise<T>((resolve, reject) => {
          subscribeTokenRefresh(
            (newToken) => {
              options = {
                ...options,
                headers: {
                  ...options?.headers,
                  Authorization: `Bearer ${newToken}`,
                },
              };
              apiClient<T>(endpoint, options, false).then(resolve).catch(reject);
            },
            (err) => reject(err)
          );
        });
      }
    }

    const rawText = await response.text();
    let data: any = null;
    if (rawText) {
      try {
        data = JSON.parse(rawText);
      } catch {
        data = { detail: rawText };
      }
    }

    if (!response.ok) {
      if (response.status === 429) {
        const retryHeader = response.headers.get('Retry-After');
        const retrySecs =
          data?.error?.details?.retry_after_seconds ||
          (retryHeader ? Number(retryHeader) : undefined);
        const rateMsg =
          data?.error?.message ||
          (retrySecs
            ? `Rate limit reached. Please wait ${retrySecs} seconds before trying again.`
            : 'Rate limit reached. Please pause briefly before sending more requests.');
        throw new ApiError(rateMsg, 429, data?.error?.code || 'RATE_LIMIT_EXCEEDED', data);
      }
      throw new ApiError(
        data?.error?.message || data?.detail || `Request failed with status ${response.status}`,
        response.status,
        data?.error?.code,
        data
      );
    }

    return data as T;
  } catch (err: unknown) {
    if (err instanceof ApiError) {
      throw err;
    }
    const rawMsg = err instanceof Error ? err.message : '';
    const isNetworkErr =
      rawMsg === 'Failed to fetch' ||
      rawMsg.includes('NetworkError') ||
      rawMsg.includes('fetch');
    const message = isNetworkErr
      ? 'Unable to connect to StudyOrbit. Check your connection and try again.'
      : rawMsg || 'Unable to connect to StudyOrbit. Check your connection and try again.';
    throw new ApiError(message, 0, isNetworkErr ? 'NETWORK_UNREACHABLE' : 'CLIENT_ERROR');
  }
}
