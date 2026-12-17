import React, { useEffect, useMemo, useState } from 'react';
import {
  Bell,
  CalendarClock,
  Check,
  CheckCheck,
  ClipboardList,
  Clock,
  FileWarning,
  GraduationCap,
  Megaphone,
  RotateCw,
  Settings,
  ShieldAlert,
  Sparkles,
  Trophy,
} from 'lucide-react';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { EmptyState } from '../components/ui/EmptyState';
import { ErrorState } from '../components/ui/ErrorState';
import { notificationsApi, type NotificationItem } from '../api/notifications';
import type { NavPageId } from '../components/layout/CollapsibleSidebar';

interface NotificationsPageProps {
  onNavigate: (page: NavPageId) => void;
  onUnreadCountChange?: (count: number) => void;
}

const CATEGORY_META: Record<
  string,
  { label: string; icon: React.FC<{ className?: string }>; badge: 'default' | 'success' | 'warning' | 'destructive' | 'secondary' }
> = {
  all: { label: 'All Alerts', icon: Bell, badge: 'default' },
  upcoming_exam: { label: 'Upcoming Exams', icon: GraduationCap, badge: 'destructive' },
  upcoming_session: { label: 'Study Sessions', icon: CalendarClock, badge: 'default' },
  missed_session: { label: 'Missed Sessions', icon: Clock, badge: 'warning' },
  revision_due: { label: 'Revision Due', icon: RotateCw, badge: 'warning' },
  pending_task: { label: 'Pending Tasks', icon: ClipboardList, badge: 'secondary' },
  study_plan_update: { label: 'Study Plan Updates', icon: Sparkles, badge: 'success' },
  assessment_completed: { label: 'Assessments & Viva', icon: Trophy, badge: 'success' },
  learning_achievement: { label: 'Achievements', icon: Trophy, badge: 'default' },
  admin_announcement: { label: 'Announcements', icon: Megaphone, badge: 'destructive' },
  system_alert: { label: 'System Alerts', icon: ShieldAlert, badge: 'destructive' },
};

const FILTER_CATEGORIES = [
  'all',
  'upcoming_exam',
  'upcoming_session',
  'missed_session',
  'revision_due',
  'pending_task',
  'study_plan_update',
  'assessment_completed',
  'learning_achievement',
  'admin_announcement',
  'system_alert',
];

export const NotificationsPage: React.FC<NotificationsPageProps> = ({
  onNavigate,
  onUnreadCountChange,
}) => {
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [activeCategory, setActiveCategory] = useState<string>('all');
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadNotifications = async (sync = true) => {
    setError(null);
    if (items.length === 0) setIsLoading(true);
    if (!sync) setIsRefreshing(true);
    try {
      const timeoutPromise = new Promise<never>((_, reject) => {
        setTimeout(() => reject(new Error('Notification request timed out. Please retry.')), 10000);
      });
      const res = await Promise.race([
        notificationsApi.list({
          category: activeCategory === 'all' ? undefined : activeCategory,
          unreadOnly,
          sync,
          limit: 100,
        }),
        timeoutPromise,
      ]);
      setItems(res.notifications);
      setUnreadCount(res.unread_count);
      onUnreadCountChange?.(res.unread_count);
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('studyorbit:notifications-updated', { detail: { unreadCount: res.unread_count } }));
      }
    } catch (err: any) {
      setError(err.message || 'Failed to load notifications.');
    } finally {
      setIsLoading(false);
      setIsRefreshing(false);
    }
  };

  useEffect(() => {
    loadNotifications(true);
  }, [activeCategory, unreadOnly]);

  const handleMarkRead = async (n: NotificationItem) => {
    if (n.is_read) return;
    try {
      const updated = await notificationsApi.markRead(n.id);
      setItems((prev) => prev.map((it) => (it.id === n.id ? updated : it)));
      const nextUnread = Math.max(0, unreadCount - 1);
      setUnreadCount(nextUnread);
      onUnreadCountChange?.(nextUnread);
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('studyorbit:notifications-updated', { detail: { unreadCount: nextUnread } }));
      }
    } catch (err: any) {
      setError(err?.message || 'Unable to mark notification as read right now.');
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await notificationsApi.markAllRead(activeCategory === 'all' ? undefined : activeCategory);
      await loadNotifications(false);
    } catch (err: any) {
      setError(err?.message || 'Unable to mark notifications as read right now.');
    }
  };

  const handleOpenDestination = async (n: NotificationItem) => {
    if (!n.is_read) {
      await handleMarkRead(n);
    }
    const url = (n.action_url || '').toLowerCase();
    if (url.includes('exam-survival')) onNavigate('survival');
    else if (url.includes('planner')) onNavigate('planner');
    else if (url.includes('assessments')) onNavigate('quiz');
    else if (url.includes('viva')) onNavigate('viva');
    else if (url.includes('learning-twin')) onNavigate('twin');
    else if (url.includes('knowledge-graph')) onNavigate('graph');
    else if (url.includes('learning-studio')) onNavigate('learning-studio');
    else if (url.includes('tutor')) onNavigate('tutor');
    else if (url.includes('documents')) onNavigate('documents');
    else if (url.includes('subjects')) onNavigate('subjects');
    else if (url.includes('analytics')) onNavigate('analytics');
    else if (url.includes('settings')) onNavigate('settings');
    else if (url.includes('notifications')) onNavigate('notifications');
    else if (url.includes('agents')) onNavigate('dashboard');
  };

  const priorityTone = useMemo(
    () => (prio: string): 'destructive' | 'warning' | 'default' => {
      if (prio === 'urgent' || prio === 'high') return 'destructive';
      if (prio === 'normal') return 'default';
      return 'warning';
    },
    []
  );

  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[360px] gap-3">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-indigo-600 border-t-transparent" />
        <p className="text-xs font-semibold text-slate-500">Loading smart notifications...</p>
      </div>
    );
  }

  if (error) {
    return <ErrorState message={error} onRetry={() => loadNotifications(true)} />;
  }

  return (
    <div className="flex flex-col gap-4 w-full max-w-5xl mx-auto md:h-full md:min-h-0">
      {/* Fixed / Sticky Notification Toolbar & Filters */}
      <div
        data-testid="notifications-toolbar"
        className="shrink-0 sticky top-0 z-10 md:static bg-[#F8FAFC]/95 dark:bg-[#0F172A]/95 backdrop-blur-sm space-y-4 pb-4 border-b border-slate-200 dark:border-slate-800"
      >
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2 mb-1">
              <h1 className="text-xl sm:text-2xl font-bold text-slate-900 dark:text-slate-100">
                Notifications Center
              </h1>
              {unreadCount > 0 && (
                <Badge variant="destructive" className="text-xs font-bold">
                  {unreadCount} Unread
                </Badge>
              )}
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Real-time academic alerts for exams, sessions, spaced repetition, achievements, and administrator announcements.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <Button
              variant="outline"
              size="sm"
              onClick={() => loadNotifications(true)}
              disabled={isRefreshing}
            >
              <RotateCw className={`h-3.5 w-3.5 mr-1.5 ${isRefreshing ? 'animate-spin' : ''}`} />
              Sync Alerts
            </Button>
            {unreadCount > 0 && (
              <Button variant="secondary" size="sm" onClick={handleMarkAllRead}>
                <CheckCheck className="h-3.5 w-3.5 mr-1.5" />
                Mark All Read
              </Button>
            )}
            <Button variant="outline" size="sm" onClick={() => onNavigate('settings')}>
              <Settings className="h-3.5 w-3.5 mr-1.5" />
              Preferences
            </Button>
          </div>
        </div>

        {/* Filters */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
          <div className="flex flex-wrap gap-1.5">
            {FILTER_CATEGORIES.map((cat) => {
              const meta = CATEGORY_META[cat] || { label: cat, icon: Bell, badge: 'default' };
              const Icon = meta.icon;
              const isSelected = activeCategory === cat;
              return (
                <button
                  key={cat}
                  onClick={() => setActiveCategory(cat)}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold transition-colors ${
                    isSelected
                      ? 'bg-indigo-600 text-white shadow-sm'
                      : 'bg-slate-100 dark:bg-slate-800/80 text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700'
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {meta.label}
                </button>
              );
            })}
          </div>

          <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-600 dark:text-slate-300 cursor-pointer shrink-0">
            <input
              type="checkbox"
              checked={unreadOnly}
              onChange={(e) => setUnreadOnly(e.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
            />
            Unread only
          </label>
        </div>
      </div>

      {/* Independently Scrollable Notification List Area */}
      <div
        data-testid="notifications-scroll-area"
        className="md:flex-1 md:min-h-0 md:overflow-y-auto md:pr-1 pb-6"
      >
        {items.length === 0 ? (
          <EmptyState
            icon={Bell}
            title={unreadOnly ? 'No unread notifications' : 'You are all caught up'}
            description="Genuine reminders appear automatically when exams approach, study sessions start, or announcements are published."
          />
        ) : (
          <div className="space-y-3">
            {items.map((n) => {
            const meta = CATEGORY_META[n.notification_type] || {
              label: n.notification_type.replace(/_/g, ' '),
              icon: FileWarning,
              badge: 'default' as const,
            };
            const Icon = meta.icon;
            return (
              <Card
                key={n.id}
                className={`p-4 transition-all ${
                  !n.is_read
                    ? 'border-indigo-300 dark:border-indigo-700/70 border-l-4 border-l-indigo-600 dark:border-l-indigo-400 bg-indigo-50/45 dark:bg-indigo-950/20'
                    : 'bg-white dark:bg-slate-900 opacity-90'
                }`}
              >
                <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
                  <div className="flex items-start gap-3">
                    <div
                      className={`p-2 rounded-xl shrink-0 mt-0.5 ${
                        n.notification_type === 'admin_announcement' || n.notification_type === 'system_alert'
                          ? 'bg-rose-500/10 text-rose-500'
                          : 'bg-indigo-500/10 text-indigo-500'
                      }`}
                    >
                      <Icon className="h-4 w-4" />
                    </div>
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="text-sm font-bold text-slate-900 dark:text-slate-100">
                          {n.title}
                        </h3>
                        <Badge variant={meta.badge} size="sm">
                          {meta.label}
                        </Badge>
                        {n.priority !== 'normal' && (
                          <Badge variant={priorityTone(n.priority)} size="sm" className="uppercase">
                            {n.priority}
                          </Badge>
                        )}
                        {!n.is_read && (
                          <Badge variant="default" size="sm">
                            Unread
                          </Badge>
                        )}
                      </div>
                      <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
                        {n.message}
                      </p>
                      <p className="text-[11px] text-slate-400">
                        {(() => {
                          const dt = new Date(n.created_at);
                          if (Number.isNaN(dt.getTime())) return n.created_at;
                          const tz = typeof n.metadata_json?.timezone === 'string' ? n.metadata_json.timezone : undefined;
                          try {
                            return new Intl.DateTimeFormat(undefined, {
                              dateStyle: 'medium',
                              timeStyle: 'short',
                              ...(tz ? { timeZone: tz } : {}),
                            }).format(dt);
                          } catch {
                            return dt.toLocaleString();
                          }
                        })()}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 shrink-0 sm:pt-0.5">
                    {n.action_url && (
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => handleOpenDestination(n)}
                      >
                        Open
                      </Button>
                    )}
                    {!n.is_read && (
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => handleMarkRead(n)}
                      >
                        <Check className="h-3.5 w-3.5 mr-1" />
                        Mark Read
                      </Button>
                    )}
                  </div>
                </div>
              </Card>
            );
          })}
        </div>
      )}
      </div>
    </div>
  );
};
