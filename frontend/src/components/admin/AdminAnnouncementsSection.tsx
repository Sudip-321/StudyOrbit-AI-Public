import React, { useEffect, useState } from 'react';
import {
  Archive,
  CheckCircle2,
  Megaphone,
  Plus,
  Send,
} from 'lucide-react';
import { Card } from '../ui/Card';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import { Input } from '../ui/Input';
import { EmptyState } from '../ui/EmptyState';
import { useToast } from '../../context/ToastContext';
import { adminApi, type AdminAnnouncementItem } from '../../api/admin';

const AUDIENCE_LABELS: Record<string, string> = {
  all_students: 'All Students',
  active_students: 'Active Students',
  onboarding_pending: 'Onboarding Pending',
  onboarding_completed: 'Onboarding Completed',
};

const PRIORITY_BADGE: Record<string, 'default' | 'secondary' | 'warning' | 'destructive'> = {
  low: 'default',
  normal: 'secondary',
  high: 'warning',
  urgent: 'destructive',
};

export const AdminAnnouncementsSection: React.FC = () => {
  const { showToast } = useToast();
  const [announcements, setAnnouncements] = useState<AdminAnnouncementItem[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>('');
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Form state
  const [showComposer, setShowComposer] = useState(false);
  const [title, setTitle] = useState('');
  const [content, setContent] = useState('');
  const [priority, setPriority] = useState<'low' | 'normal' | 'high' | 'urgent'>('normal');
  const [targetAudience, setTargetAudience] = useState<
    'all_students' | 'active_students' | 'onboarding_pending' | 'onboarding_completed'
  >('all_students');
  const [expiresAt, setExpiresAt] = useState('');

  const loadAnnouncements = async () => {
    setIsLoading(true);
    try {
      const res = await adminApi.listAnnouncements({
        status: statusFilter || undefined,
        limit: 50,
      });
      setAnnouncements(res.announcements);
    } catch (err: any) {
      showToast('error', 'Failed to load announcements', err.message || 'Please retry.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadAnnouncements();
  }, [statusFilter]);

  const handleCreate = async (publishNow: boolean) => {
    if (title.trim().length < 3 || content.trim().length < 5) {
      showToast('error', 'Validation Error', 'Enter a valid title and message before saving.');
      return;
    }
    setIsSubmitting(true);
    try {
      await adminApi.createAnnouncement({
        title: title.trim(),
        content: content.trim(),
        priority,
        target_audience: targetAudience,
        expires_at: expiresAt ? new Date(expiresAt).toISOString() : null,
        publish_now: publishNow,
      });
      showToast(
        'success',
        publishNow ? 'Announcement Published' : 'Draft Saved',
        publishNow
          ? 'Announcement dispatched to targeted students.'
          : 'Draft announcement saved cleanly.'
      );
      setTitle('');
      setContent('');
      setExpiresAt('');
      setShowComposer(false);
      await loadAnnouncements();
    } catch (err: any) {
      showToast('error', 'Action Failed', err.message || 'Could not save announcement.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handlePublish = async (id: number) => {
    try {
      await adminApi.publishAnnouncement(id);
      showToast('success', 'Published', 'Announcement is now live for targeted students.');
      await loadAnnouncements();
    } catch (err: any) {
      showToast('error', 'Publish Failed', err.message || 'Could not publish announcement.');
    }
  };

  const handleArchive = async (id: number) => {
    try {
      await adminApi.archiveAnnouncement(id);
      showToast('info', 'Archived', 'Announcement moved to archive.');
      await loadAnnouncements();
    } catch (err: any) {
      showToast('error', 'Archive Failed', err.message || 'Could not archive announcement.');
    }
  };

  return (
    <div className="space-y-5">
      <Card className="p-6 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <Megaphone className="h-4 w-4 text-indigo-500" />
              Institutional Announcements
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Author, schedule, publish, and archive announcements delivered directly into student notifications.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="h-9 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-semibold"
            >
              <option value="">All Statuses</option>
              <option value="draft">Drafts</option>
              <option value="published">Published</option>
              <option value="archived">Archived</option>
            </select>
            <Button size="sm" onClick={() => setShowComposer((prev) => !prev)}>
              <Plus className="h-3.5 w-3.5 mr-1" />
              New Announcement
            </Button>
          </div>
        </div>

        {showComposer && (
          <div className="p-4 rounded-xl border border-indigo-200 dark:border-indigo-800/70 bg-indigo-50/40 dark:bg-indigo-950/15 space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold mb-1">Announcement Title</label>
                <Input
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g. Semester Final Timetable Review"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-xs font-semibold mb-1">Priority</label>
                  <select
                    value={priority}
                    onChange={(e) => setPriority(e.target.value as any)}
                    className="w-full h-10 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
                  >
                    <option value="low">Low</option>
                    <option value="normal">Normal</option>
                    <option value="high">High</option>
                    <option value="urgent">Urgent</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Target Audience</label>
                  <select
                    value={targetAudience}
                    onChange={(e) => setTargetAudience(e.target.value as any)}
                    className="w-full h-10 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
                  >
                    <option value="all_students">All Students</option>
                    <option value="active_students">Active Students</option>
                    <option value="onboarding_completed">Onboarding Completed</option>
                    <option value="onboarding_pending">Onboarding Pending</option>
                  </select>
                </div>
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold mb-1">Message Content</label>
              <textarea
                rows={3}
                value={content}
                onChange={(e) => setContent(e.target.value)}
                placeholder="Write a clear notice for students (HTML tags are automatically sanitized)..."
                className="w-full p-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>

            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <label className="text-xs font-semibold text-slate-600 dark:text-slate-300">
                  Optional Expiry:
                </label>
                <input
                  type="datetime-local"
                  value={expiresAt}
                  onChange={(e) => setExpiresAt(e.target.value)}
                  className="h-9 px-2.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
                />
              </div>
              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => handleCreate(false)}
                  disabled={isSubmitting}
                >
                  Save Draft
                </Button>
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => handleCreate(true)}
                  isLoading={isSubmitting}
                >
                  <Send className="h-3.5 w-3.5 mr-1" />
                  Publish Now
                </Button>
              </div>
            </div>
          </div>
        )}

        {isLoading ? (
          <div className="py-10 text-center text-xs text-slate-400">Loading announcements...</div>
        ) : announcements.length === 0 ? (
          <EmptyState
            icon={Megaphone}
            title="No announcements recorded"
            description="Create a draft or publish an announcement to notify targeted student cohorts."
          />
        ) : (
          <div className="space-y-3">
            {announcements.map((a) => (
              <div
                key={a.id}
                className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/40 flex flex-col sm:flex-row sm:items-start justify-between gap-3"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h4 className="text-sm font-bold text-slate-900 dark:text-white">{a.title}</h4>
                    <Badge variant={PRIORITY_BADGE[a.priority] || 'default'} size="sm">
                      {a.priority}
                    </Badge>
                    <Badge
                      variant={
                        a.status === 'published'
                          ? 'success'
                          : a.status === 'archived'
                          ? 'outline'
                          : 'secondary'
                      }
                      size="sm"
                    >
                      {a.status}
                    </Badge>
                    <Badge variant="outline" size="sm">
                      {AUDIENCE_LABELS[a.target_audience] || a.target_audience}
                    </Badge>
                  </div>
                  <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
                    {a.content}
                  </p>
                  <p className="text-[11px] text-slate-400">
                    Created {new Date(a.created_at).toLocaleString()}
                    {a.published_at ? ` • Published ${new Date(a.published_at).toLocaleString()}` : ''}
                    {a.expires_at ? ` • Expires ${new Date(a.expires_at).toLocaleString()}` : ''}
                  </p>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  {a.status === 'draft' && (
                    <Button size="sm" variant="primary" onClick={() => handlePublish(a.id)}>
                      <CheckCircle2 className="h-3.5 w-3.5 mr-1" />
                      Publish
                    </Button>
                  )}
                  {a.status !== 'archived' && (
                    <Button size="sm" variant="outline" onClick={() => handleArchive(a.id)}>
                      <Archive className="h-3.5 w-3.5 mr-1" />
                      Archive
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
};
