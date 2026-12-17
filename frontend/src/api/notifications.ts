import { apiClient } from './client';

export type NotificationCategory =
  | 'upcoming_exam'
  | 'upcoming_session'
  | 'missed_session'
  | 'revision_due'
  | 'pending_task'
  | 'study_plan_update'
  | 'assessment_completed'
  | 'learning_achievement'
  | 'admin_announcement'
  | 'system_alert';

export interface NotificationItem {
  id: number;
  notification_type: string;
  title: string;
  message: string;
  priority: string;
  action_url?: string | null;
  metadata_json: Record<string, unknown>;
  related_entity_type?: string | null;
  related_entity_id?: number | null;
  is_read: boolean;
  read_at?: string | null;
  created_at: string;
}

export interface NotificationListResponse {
  notifications: NotificationItem[];
  total: number;
  unread_count: number;
  limit: number;
  offset: number;
}

export interface StudentNotificationPreferences {
  study_session_reminders: boolean;
  missed_session_alerts: boolean;
  rescheduling_proposals: boolean;
  exam_countdown_alerts: boolean;
  revision_reminders: boolean;
  assessment_notifications: boolean;
  achievement_notifications: boolean;
  admin_announcements: boolean;
  system_alerts: boolean;
  in_app_notifications: boolean;
  email_notifications: boolean;
}

export const notificationsApi = {
  async list(params?: {
    category?: string;
    unreadOnly?: boolean;
    sync?: boolean;
    limit?: number;
    offset?: number;
  }): Promise<NotificationListResponse> {
    const query = new URLSearchParams();
    if (params?.category && params.category !== 'all') query.append('category', params.category);
    if (params?.unreadOnly) query.append('unread_only', 'true');
    if (params?.sync !== undefined) query.append('sync', String(params.sync));
    if (params?.limit) query.append('limit', String(params.limit));
    if (params?.offset) query.append('offset', String(params.offset));
    const qs = query.toString();
    return apiClient<NotificationListResponse>(`/notifications${qs ? `?${qs}` : ''}`);
  },

  async getUnreadCount(sync = false): Promise<{ unread_count: number }> {
    return apiClient<{ unread_count: number }>(`/notifications/unread-count?sync=${sync}`);
  },

  async markRead(notificationId: number): Promise<NotificationItem> {
    return apiClient<NotificationItem>(`/notifications/${notificationId}/read`, {
      method: 'POST',
    });
  },

  async markAllRead(category?: string): Promise<{ marked_read: number }> {
    const qs = category && category !== 'all' ? `?category=${encodeURIComponent(category)}` : '';
    return apiClient<{ marked_read: number }>(`/notifications/read-all${qs}`, {
      method: 'POST',
    });
  },

  async getPreferences(): Promise<StudentNotificationPreferences> {
    return apiClient<StudentNotificationPreferences>('/notifications/preferences');
  },

  async updatePreferences(
    prefs: StudentNotificationPreferences
  ): Promise<StudentNotificationPreferences> {
    return apiClient<StudentNotificationPreferences>('/notifications/preferences', {
      method: 'PUT',
      body: JSON.stringify(prefs),
    });
  },
};
