import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  Eye,
  EyeOff,
  KeyRound,
  LogOut,
  MailWarning,
  Shield,
  ShieldCheck,
  Smartphone,
  Trash2,
} from 'lucide-react';
import { Card, CardDescription, CardHeader, CardTitle } from '../ui/Card';
import { Button } from '../ui/Button';
import { Input } from '../ui/Input';
import { Badge } from '../ui/Badge';
import { useToast } from '../../context/ToastContext';
import { ActiveSessionItem, authApi } from '../../api/auth';
import { profileApi } from '../../api/profile';
import type { PrivacyPreferences } from '../../types/user';

interface AccountSecurityPanelProps {
  email: string;
  isEmailVerified: boolean;
  emailVerificationRequired: boolean;
}

export const AccountSecurityPanel: React.FC<AccountSecurityPanelProps> = ({
  email,
  isEmailVerified,
  emailVerificationRequired,
}) => {
  const { showToast } = useToast();

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showCurrent, setShowCurrent] = useState(false);
  const [showNew, setShowNew] = useState(false);
  const [isUpdatingPassword, setIsUpdatingPassword] = useState(false);

  const [sessions, setSessions] = useState<ActiveSessionItem[]>([]);
  const [isLoadingSessions, setIsLoadingSessions] = useState(true);
  const [isRevokingOthers, setIsRevokingOthers] = useState(false);

  const loadSessions = useCallback(async () => {
    setIsLoadingSessions(true);
    try {
      const res = await authApi.getSessions();
      setSessions(res.sessions || []);
    } catch {
      setSessions([]);
    } finally {
      setIsLoadingSessions(false);
    }
  }, []);

  useEffect(() => {
    void loadSessions();
  }, [loadSessions]);

  const handlePasswordChange = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!currentPassword || !newPassword || !confirmPassword) {
      showToast('error', 'Missing Fields', 'Enter your current, new, and confirmation passwords.');
      return;
    }
    if (newPassword.length < 8) {
      showToast('error', 'Weak Password', 'New password must be at least 8 characters long.');
      return;
    }
    if (newPassword !== confirmPassword) {
      showToast('error', 'Mismatch', 'New password and confirmation password do not match.');
      return;
    }

    setIsUpdatingPassword(true);
    try {
      const res = await authApi.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
        confirm_password: confirmPassword,
      });
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
      showToast('success', 'Password Changed', res.message || 'Password updated and other sessions revoked.');
      void loadSessions();
    } catch (err: any) {
      showToast('error', 'Password Change Failed', err?.message || 'Unable to change password.');
    } finally {
      setIsUpdatingPassword(false);
    }
  };

  const handleRevokeOthers = async () => {
    setIsRevokingOthers(true);
    try {
      const res = await authApi.revokeOtherSessions();
      showToast('success', 'Sessions Updated', res.message);
      void loadSessions();
    } catch (err: any) {
      showToast('error', 'Action Failed', err?.message || 'Could not sign out other sessions.');
    } finally {
      setIsRevokingOthers(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Honest Email Verification Status */}
      <Card className="p-4 sm:p-6 space-y-3">
        <CardHeader className="p-0">
          <CardTitle className="text-base flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-indigo-500" />
            Account Verification & Identity Status
          </CardTitle>
          <CardDescription>
            Transparent verification state backed by PostgreSQL (`is_email_verified`).
          </CardDescription>
        </CardHeader>

        <div className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-900/40 flex items-center justify-between flex-wrap gap-3">
          <div>
            <p className="text-xs font-semibold text-slate-800 dark:text-slate-200">{email}</p>
            <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
              {isEmailVerified
                ? 'Your email address has been cryptographically verified.'
                : emailVerificationRequired
                ? 'Verification link required to complete full email verification.'
                : 'Email verification is temporarily unavailable (SMTP email delivery disabled in local dev). Your account remains active.'}
            </p>
          </div>
          {isEmailVerified ? (
            <Badge variant="success">
              <CheckCircle2 className="h-3 w-3 mr-1" />
              Email Verified
            </Badge>
          ) : emailVerificationRequired ? (
            <Badge variant="warning">
              <MailWarning className="h-3 w-3 mr-1" />
              Verification Pending
            </Badge>
          ) : (
            <Badge variant="info">
              <Shield className="h-3 w-3 mr-1" />
              Active Account
            </Badge>
          )}
        </div>
      </Card>

      {/* Change Password */}
      <Card className="p-4 sm:p-6 space-y-4">
        <CardHeader className="p-0 pb-2 border-b border-slate-100 dark:border-slate-800">
          <CardTitle className="text-base flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-indigo-500" />
            Change Account Password
          </CardTitle>
          <CardDescription>
            Secured with Argon2id hashing, password reuse rejection, and automatic revocation of other sessions.
          </CardDescription>
        </CardHeader>

        <form onSubmit={handlePasswordChange} className="space-y-4 max-w-md">
          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              Current Password
            </label>
            <div className="relative">
              <Input
                type={showCurrent ? 'text' : 'password'}
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                placeholder="Enter current password"
                autoComplete="current-password"
              />
              <button
                type="button"
                onClick={() => setShowCurrent((v) => !v)}
                className="absolute right-2.5 top-2.5 text-slate-400 hover:text-slate-600"
                aria-label="Toggle current password visibility"
              >
                {showCurrent ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              New Password (min 8 characters)
            </label>
            <div className="relative">
              <Input
                type={showNew ? 'text' : 'password'}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                placeholder="Enter new strong password"
                autoComplete="new-password"
              />
              <button
                type="button"
                onClick={() => setShowNew((v) => !v)}
                className="absolute right-2.5 top-2.5 text-slate-400 hover:text-slate-600"
                aria-label="Toggle new password visibility"
              >
                {showNew ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              Confirm New Password
            </label>
            <Input
              type="password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Re-enter new password"
              autoComplete="new-password"
            />
          </div>

          <Button type="submit" variant="primary" size="sm" isLoading={isUpdatingPassword}>
            Update Password
          </Button>
        </form>
      </Card>

      {/* Genuine Active Refresh Sessions */}
      <Card className="p-4 sm:p-6 space-y-4">
        <CardHeader className="p-0 pb-2 border-b border-slate-100 dark:border-slate-800">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <div>
              <CardTitle className="text-base flex items-center gap-2">
                <Smartphone className="h-4 w-4 text-indigo-500" />
                Active Refresh Sessions ({sessions.length})
              </CardTitle>
              <CardDescription>
                Real database-tracked login sessions from PostgreSQL `refresh_tokens`.
              </CardDescription>
            </div>
            {sessions.some((s) => !s.is_current) && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={handleRevokeOthers}
                isLoading={isRevokingOthers}
              >
                <LogOut className="h-3.5 w-3.5 mr-1.5" />
                Sign Out Other Sessions
              </Button>
            )}
          </div>
        </CardHeader>

        {isLoadingSessions ? (
          <p className="text-xs text-slate-400">Checking active sessions...</p>
        ) : sessions.length === 0 ? (
          <p className="text-xs text-slate-500">No active refresh sessions recorded.</p>
        ) : (
          <div className="space-y-2">
            {sessions.map((s) => (
              <div
                key={s.id}
                className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-900/40 flex items-center justify-between gap-2 text-xs"
              >
                <div className="min-w-0">
                  <p className="font-semibold text-slate-800 dark:text-slate-200 truncate">
                    {s.user_agent || 'Browser Session'}
                  </p>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    IP: {s.ip_address || 'Localhost'} • Issued: {new Date(s.created_at).toLocaleString()}
                  </p>
                </div>
                {s.is_current && <Badge variant="success">Current Session</Badge>}
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
};

interface PrivacyDataPanelProps {
  privacyPrefs: PrivacyPreferences;
  setPrivacyPrefs: (next: PrivacyPreferences) => void;
}

export const PrivacyDataPanel: React.FC<PrivacyDataPanelProps> = ({
  privacyPrefs,
  setPrivacyPrefs,
}) => {
  const { showToast } = useToast();
  const [isExporting, setIsExporting] = useState(false);
  const [confirmPurgeOpen, setConfirmPurgeOpen] = useState(false);
  const [isPurging, setIsPurging] = useState(false);

  const toggleKey = (key: keyof PrivacyPreferences) => {
    setPrivacyPrefs({ ...privacyPrefs, [key]: !privacyPrefs[key] });
  };

  const handleExportData = async () => {
    setIsExporting(true);
    try {
      const payload = await profileApi.exportPrivacyData();
      const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `studyorbit-my-data-${new Date().toISOString().slice(0, 10)}.json`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      showToast('success', 'Data Exported', 'Downloaded your structured academic and profile JSON export.');
    } catch (err: any) {
      showToast('error', 'Export Failed', err?.message || 'Unable to export student data.');
    } finally {
      setIsExporting(false);
    }
  };

  const handlePurgeConversations = async () => {
    setIsPurging(true);
    try {
      const res = await profileApi.purgeTutorConversations(true);
      setConfirmPurgeOpen(false);
      showToast('success', 'Conversations Cleared', res.message);
    } catch (err: any) {
      showToast('error', 'Clear Failed', err?.message || 'Unable to clear AI Tutor conversations.');
    } finally {
      setIsPurging(false);
    }
  };

  return (
    <div className="space-y-6">
      <Card className="p-4 sm:p-6 space-y-4">
        <CardHeader className="p-0 pb-2 border-b border-slate-100 dark:border-slate-800">
          <CardTitle className="text-base">AI Context & Data Privacy Controls</CardTitle>
          <CardDescription>
            Decide whether your academic profile and uploaded materials are included in AI Tutor prompts.
          </CardDescription>
        </CardHeader>

        <div className="space-y-3">
          {[
            {
              key: 'use_personal_context_in_tutor' as const,
              title: 'Use Personal Academic Profile in AI Tutor',
              desc: 'Shares your university, enrolled subjects, exam dates, and weak topics for tailored answers.',
            },
            {
              key: 'use_uploaded_documents_in_ai' as const,
              title: 'Use Uploaded Study Documents',
              desc: 'Allows AI Tutor and Note Generator to search your own uploaded PDFs/notes cleanly.',
            },
            {
              key: 'save_tutor_history' as const,
              title: 'Persist AI Tutor Conversation History',
              desc: 'Stores conversation threads securely so you can resume and cite them later.',
            },
            {
              key: 'save_study_analytics' as const,
              title: 'Track Study Session & Mastery Analytics',
              desc: 'Records completed sessions and flashcard/quiz metrics on your personal dashboard.',
            },
          ].map((item) => (
            <label
              key={item.key}
              className="flex items-start justify-between gap-4 p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-900/40 cursor-pointer"
            >
              <div>
                <p className="text-xs font-semibold text-slate-800 dark:text-slate-200">{item.title}</p>
                <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">{item.desc}</p>
              </div>
              <input
                type="checkbox"
                checked={Boolean(privacyPrefs[item.key])}
                onChange={() => toggleKey(item.key)}
                className="mt-1 h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
              />
            </label>
          ))}
        </div>

        <div className="p-3.5 rounded-xl border border-indigo-500/20 bg-indigo-500/5 text-xs text-slate-600 dark:text-slate-300">
          <p className="font-semibold text-indigo-600 dark:text-indigo-400">External AI Processing Disclosure</p>
          <p className="mt-0.5 text-[11px] leading-relaxed">
            When you ask AI Tutor or run study plan generation, relevant prompt queries and enabled document excerpts
            are sent to the configured server AI provider (Google Gemini). Passwords, refresh tokens, and API secrets
            are strictly excluded and never leave the backend.
          </p>
        </div>
      </Card>

      <Card className="p-4 sm:p-6 space-y-4">
        <CardHeader className="p-0 pb-2 border-b border-slate-100 dark:border-slate-800">
          <CardTitle className="text-base">Data Portability & History Cleanup</CardTitle>
          <CardDescription>
            Download your records or clear your own AI Tutor chat threads cleanly.
          </CardDescription>
        </CardHeader>

        <div className="flex flex-wrap items-center justify-between gap-3 p-3.5 rounded-xl border border-slate-200 dark:border-slate-800">
          <div>
            <p className="text-xs font-semibold text-slate-800 dark:text-slate-200">Export My StudyOrbit Data (JSON)</p>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              Exports profile, subjects, uploaded file metadata, study sessions, and tutor titles. Zero secrets included.
            </p>
          </div>
          <Button type="button" variant="outline" size="sm" onClick={handleExportData} isLoading={isExporting}>
            <Download className="h-3.5 w-3.5 mr-1.5" /> Export JSON
          </Button>
        </div>

        <div className="p-3.5 rounded-xl border border-rose-500/25 bg-rose-500/5 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-xs font-semibold text-rose-700 dark:text-rose-300">Clear AI Tutor Conversation History</p>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                Permanently deletes your saved AI Tutor chat threads while keeping your subjects, study plans, and documents.
              </p>
            </div>
            {!confirmPurgeOpen && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="text-rose-600 border-rose-300 hover:bg-rose-50 dark:border-rose-800"
                onClick={() => setConfirmPurgeOpen(true)}
              >
                <Trash2 className="h-3.5 w-3.5 mr-1.5" /> Clear Conversations
              </Button>
            )}
          </div>

          {confirmPurgeOpen && (
            <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-rose-500/20">
              <span className="text-xs font-semibold text-rose-700 dark:text-rose-300 flex items-center gap-1.5">
                <AlertTriangle className="h-4 w-4" /> Confirm permanent deletion of all your AI Tutor conversations?
              </span>
              <div className="flex gap-2">
                <Button type="button" variant="outline" size="sm" onClick={() => setConfirmPurgeOpen(false)}>
                  Cancel
                </Button>
                <Button
                  type="button"
                  size="sm"
                  className="bg-rose-600 hover:bg-rose-700 text-white"
                  isLoading={isPurging}
                  onClick={handlePurgeConversations}
                >
                  Yes, Delete History
                </Button>
              </div>
            </div>
          )}
        </div>
      </Card>
    </div>
  );
};
