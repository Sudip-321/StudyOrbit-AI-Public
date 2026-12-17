import React, { useState, useEffect, useRef } from 'react';
import {
  User,
  ShieldCheck,
  Sliders,
  Cpu,
  Bell,
  Server,
  KeyRound,
  Eye,
  EyeOff,
  Save,
  Upload,
  Trash2,
  AlertTriangle,
  CheckCircle2,
  RefreshCw,
  Clock,
  Globe,
  Building,
  Briefcase,
  Lock,
  Database,
  Smartphone,
  AlertCircle,
} from 'lucide-react';
import { Card, CardHeader, CardTitle, CardDescription } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
import { Badge } from '../components/ui/Badge';
import { UserAvatar } from '../components/ui/UserAvatar';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import {
  adminApi,
  AdminProfileData,
  AdminSessionItem,
  AdminAiConfigData,
  AdminNotificationPreferencesData,
  AdminSystemInfoData,
} from '../api/admin';

type AdminTabId = 'profile' | 'security' | 'platform' | 'ai' | 'notifications' | 'system';

export const AdminSettingsPage: React.FC = () => {
  const { user, updateProfile } = useAuth();
  const { showToast } = useToast();

  const fileInputRef = useRef<HTMLInputElement>(null);
  const [activeTab, setActiveTab] = useState<AdminTabId>('profile');
  const [isLoading, setIsLoading] = useState(true);

  // ---------------------------------------------------------------------------
  // Tab 1: Profile State
  // ---------------------------------------------------------------------------
  const [profileData, setProfileData] = useState<AdminProfileData | null>(null);
  const [fullName, setFullName] = useState(user?.name || '');
  const [designation, setDesignation] = useState('System Administrator');
  const [organization, setOrganization] = useState('StudyOrbit AI');
  const [timeZone, setTimeZone] = useState('Asia/Kolkata');
  const [preferredLanguage, setPreferredLanguage] = useState('en');
  const [phoneNumber, setPhoneNumber] = useState('');
  const [isSavingProfile, setIsSavingProfile] = useState(false);

  // ---------------------------------------------------------------------------
  // Tab 2: Security State
  // ---------------------------------------------------------------------------
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showCurrentPw, setShowCurrentPw] = useState(false);
  const [showNewPw, setShowNewPw] = useState(false);
  const [showConfirmPw, setShowConfirmPw] = useState(false);
  const [isChangingPassword, setIsChangingPassword] = useState(false);
  const [sessions, setSessions] = useState<AdminSessionItem[]>([]);
  const [isRevokingSessions, setIsRevokingSessions] = useState(false);
  const [showRevokeConfirmModal, setShowRevokeConfirmModal] = useState(false);

  // ---------------------------------------------------------------------------
  // Tab 3: Platform Settings State
  // ---------------------------------------------------------------------------
  const [appName, setAppName] = useState('StudyOrbit AI');
  const [platformLang, setPlatformLang] = useState('en');
  const [platformTz, setPlatformTz] = useState('Asia/Kolkata');
  const [allowRegistration, setAllowRegistration] = useState(true);
  const [maintenanceMode, setMaintenanceMode] = useState(false);
  const [systemEmails, setSystemEmails] = useState(true);
  const [maxUploadMb, setMaxUploadMb] = useState(20);
  const [allowedExts, setAllowedExts] = useState<string[]>(['pdf', 'docx', 'txt']);
  const [isSavingPlatform, setIsSavingPlatform] = useState(false);
  const [platformPendingAction, setPlatformPendingAction] = useState<{
    type: 'registration' | 'maintenance';
    targetValue: boolean;
  } | null>(null);

  // ---------------------------------------------------------------------------
  // Tab 4: AI Engine Configuration State
  // ---------------------------------------------------------------------------
  const [aiConfig, setAiConfig] = useState<AdminAiConfigData | null>(null);
  const [aiProvider, setAiProvider] = useState('gemini');
  const [aiModel, setAiModel] = useState('gemini-3.1-flash-lite-preview');
  const [approvedGeminiModels, setApprovedGeminiModels] = useState<string[]>([
    'gemini-3.1-flash-lite-preview',
    'gemini-flash-lite-latest',
    'gemini-3-flash-preview',
  ]);
  const [dailyQuota, setDailyQuota] = useState(100);
  const [execTimeout, setExecTimeout] = useState(60);
  const [aiActive, setAiActive] = useState(true);
  const [isSavingAi, setIsSavingAi] = useState(false);

  // ---------------------------------------------------------------------------
  // Tab 5: Notification Preferences State
  // ---------------------------------------------------------------------------
  const [notifPrefs, setNotifPrefs] = useState<AdminNotificationPreferencesData>({
    notify_new_registrations: true,
    notify_system_errors: true,
    notify_security_alerts: true,
    notify_failed_ai_workflows: true,
    notify_weekly_health_reports: false,
  });
  const [isSavingNotifs, setIsSavingNotifs] = useState(false);

  // ---------------------------------------------------------------------------
  // Tab 6: System Telemetry State
  // ---------------------------------------------------------------------------
  const [systemInfo, setSystemInfo] = useState<AdminSystemInfoData | null>(null);
  const [isRefreshingSystem, setIsRefreshingSystem] = useState(false);

  // Initial Data Fetch
  useEffect(() => {
    let isMounted = true;
    const fetchAdminSettings = async () => {
      setIsLoading(true);
      try {
        const [prof, plat, ai, notifs, sys, sess] = await Promise.allSettled([
          adminApi.getProfile(),
          adminApi.getPlatformSettings(),
          adminApi.getAiConfig(),
          adminApi.getNotificationPreferences(),
          adminApi.getSystemInfo(),
          adminApi.listSessions(),
        ]);

        if (isMounted) {
          if (prof.status === 'fulfilled') {
            const p = prof.value;
            setProfileData(p);
            setFullName(p.full_name);
            setDesignation(p.designation);
            setOrganization(p.organization);
            setTimeZone(p.time_zone);
            setPreferredLanguage(p.preferred_language);
            setPhoneNumber(p.phone_number || '');
          }

          if (plat.status === 'fulfilled') {
            const pl = plat.value;
            setAppName(pl.app_name);
            setPlatformLang(pl.default_language);
            setPlatformTz(pl.default_time_zone);
            setAllowRegistration(pl.allow_student_registration);
            setMaintenanceMode(pl.maintenance_mode);
            setSystemEmails(pl.system_email_notifications);
            if (pl.max_upload_file_size_mb) setMaxUploadMb(pl.max_upload_file_size_mb);
            if (pl.allowed_upload_extensions?.length) setAllowedExts(pl.allowed_upload_extensions);
          }

          if (ai.status === 'fulfilled') {
            const a = ai.value;
            setAiConfig(a);
            setAiProvider(a.default_provider);
            setAiModel(a.default_model);
            if (a.approved_gemini_models?.length) {
              setApprovedGeminiModels(a.approved_gemini_models);
            }
            setDailyQuota(a.daily_request_limit_per_user);
            setExecTimeout(a.execution_timeout_seconds);
            setAiActive(a.ai_service_active);
          }

          if (notifs.status === 'fulfilled') {
            setNotifPrefs(notifs.value);
          }

          if (sys.status === 'fulfilled') {
            setSystemInfo(sys.value);
          }

          if (sess.status === 'fulfilled') {
            setSessions(sess.value.sessions);
          }
        }
      } catch (err) {
        console.error('Failed to load admin settings:', err);
      } finally {
        if (isMounted) setIsLoading(false);
      }
    };

    fetchAdminSettings();
    return () => {
      isMounted = false;
    };
  }, []);

  // ---------------------------------------------------------------------------
  // Action Handlers
  // ---------------------------------------------------------------------------

  // Profile Save
  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSavingProfile(true);
    try {
      const updated = await adminApi.updateProfile({
        full_name: fullName,
        designation,
        organization,
        time_zone: timeZone,
        preferred_language: preferredLanguage,
        phone_number: phoneNumber,
      });
      setProfileData(updated);
      await updateProfile({ name: updated.full_name });
      showToast('success', 'Profile Updated', 'Administrator account details saved successfully.');
    } catch (err: any) {
      showToast('error', 'Update Failed', err.message || 'Could not update administrator profile.');
    } finally {
      setIsSavingProfile(false);
    }
  };

  // Avatar Upload
  const handleAvatarFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) {
      showToast('error', 'Invalid Image', 'Only JPG, PNG, or WebP files are supported.');
      return;
    }

    if (file.size > 5 * 1024 * 1024) {
      showToast('error', 'File Too Large', 'Profile picture must be under 5MB.');
      return;
    }

    const reader = new FileReader();
    reader.onload = async () => {
      const base64Url = reader.result as string;
      try {
        const res = await adminApi.uploadAvatar(base64Url);
        setProfileData(res);
        await updateProfile({ avatarUrl: res.avatar_url });
        showToast('success', 'Photo Uploaded', 'Administrator profile photo updated.');
      } catch (err: any) {
        showToast('error', 'Upload Failed', err.message || 'Failed to update avatar.');
      }
    };
    reader.readAsDataURL(file);
  };

  // Avatar Removal
  const handleRemoveAvatar = async () => {
    try {
      const res = await adminApi.removeAvatar();
      setProfileData(res);
      await updateProfile({ avatarUrl: '' });
      showToast('success', 'Photo Removed', 'Dynamic initials avatar badge restored.');
    } catch (err: any) {
      showToast('error', 'Removal Failed', err.message || 'Failed to remove avatar.');
    }
  };

  // Password Change
  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    if (newPassword !== confirmPassword) {
      showToast('error', 'Passwords Mismatch', 'New password and confirmation must match.');
      return;
    }

    if (newPassword.length < 8) {
      showToast('error', 'Weak Password', 'New password must contain at least 8 characters.');
      return;
    }

    setIsChangingPassword(true);
    try {
      await adminApi.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
        confirm_password: confirmPassword,
      });
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
      showToast('success', 'Password Changed', 'Your administrator password was updated. Other sessions revoked.');
      const sessRes = await adminApi.listSessions();
      setSessions(sessRes.sessions);
    } catch (err: any) {
      showToast('error', 'Password Update Failed', err.message || 'Incorrect current password or invalid payload.');
    } finally {
      setIsChangingPassword(false);
    }
  };

  // Revoke Other Sessions
  const handleRevokeOtherSessions = async () => {
    setIsRevokingSessions(true);
    try {
      const res = await adminApi.revokeOtherSessions();
      setShowRevokeConfirmModal(false);
      showToast('success', 'Sessions Revoked', res.message || 'All other active administrator sessions terminated.');
      const sessRes = await adminApi.listSessions();
      setSessions(sessRes.sessions);
    } catch (err: any) {
      showToast('error', 'Revocation Failed', err.message || 'Failed to terminate other sessions.');
    } finally {
      setIsRevokingSessions(false);
    }
  };

  // Platform Settings Save
  const handleSavePlatform = async (e: React.FormEvent) => {
    e.preventDefault();
    if (allowedExts.length === 0) {
      showToast('error', 'Upload Settings Invalid', 'At least one allowed document format must be selected.');
      return;
    }
    setIsSavingPlatform(true);
    try {
      await adminApi.updatePlatformSettings({
        app_name: appName,
        default_language: platformLang,
        default_time_zone: platformTz,
        allow_student_registration: allowRegistration,
        maintenance_mode: maintenanceMode,
        system_email_notifications: systemEmails,
        max_upload_file_size_mb: maxUploadMb,
        allowed_upload_extensions: allowedExts,
      });
      showToast('success', 'Platform Config Saved', 'System operational & upload settings updated in PostgreSQL.');
    } catch (err: any) {
      showToast('error', 'Save Failed', err.message || 'Failed to update platform settings.');
    } finally {
      setIsSavingPlatform(false);
    }
  };

  // AI Configuration Save
  const handleSaveAi = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSavingAi(true);
    try {
      const updated = await adminApi.updateAiConfig({
        default_provider: aiProvider,
        default_model: aiModel,
        approved_gemini_models: approvedGeminiModels,
        daily_request_limit_per_user: dailyQuota,
        execution_timeout_seconds: execTimeout,
        ai_service_active: aiActive,
      });
      setAiConfig(updated);
      showToast('success', 'AI Configuration Saved', 'Approved models and student quotas updated.');
    } catch (err: any) {
      showToast('error', 'Save Failed', err.message || 'Failed to update AI configuration.');
    } finally {
      setIsSavingAi(false);
    }
  };

  // Notification Preferences Save
  const handleSaveNotifs = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSavingNotifs(true);
    try {
      const updated = await adminApi.updateNotificationPreferences(notifPrefs);
      setNotifPrefs(updated);
      showToast('success', 'Preferences Saved', 'Administrator alert dispatch preferences persisted.');
    } catch (err: any) {
      showToast('error', 'Save Failed', err.message || 'Failed to update notification preferences.');
    } finally {
      setIsSavingNotifs(false);
    }
  };

  // Refresh System Telemetry
  const handleRefreshSystem = async () => {
    setIsRefreshingSystem(true);
    try {
      const info = await adminApi.getSystemInfo();
      setSystemInfo(info);
      showToast('info', 'Telemetry Refreshed', 'Latest database ping and verified backup telemetry retrieved.');
    } catch (err: any) {
      showToast('error', 'Refresh Failed', err.message || 'Failed to query live system telemetry.');
    } finally {
      setIsRefreshingSystem(false);
    }
  };

  const tabs: { id: AdminTabId; label: string; icon: React.FC<{ className?: string }> }[] = [
    { id: 'profile', label: 'My Profile', icon: User },
    { id: 'security', label: 'Security & Access', icon: Lock },
    { id: 'platform', label: 'Platform Settings', icon: Sliders },
    { id: 'ai', label: 'AI Configuration', icon: Cpu },
    { id: 'notifications', label: 'Notification Rules', icon: Bell },
    { id: 'system', label: 'System Information', icon: Server },
  ];

  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[400px] gap-3">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-indigo-600 border-t-transparent" />
        <p className="text-xs font-semibold text-slate-500">Loading administrator governance settings...</p>
      </div>
    );
  }

  return (
    <div className="space-y-6 pb-12 max-w-6xl mx-auto">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-slate-200 dark:border-slate-800 pb-5">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Badge variant="default" className="px-2.5 py-0.5 text-xs font-bold uppercase tracking-wider bg-indigo-600 hover:bg-indigo-700">
              Governance
            </Badge>
            <span className="text-xs font-mono text-slate-400">Institutional Role: Administrator</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-heading font-black text-slate-900 dark:text-white tracking-tight">
            Administrator Settings
          </h1>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-0.5">
            Manage your administrative credentials, security parameters, platform configuration, and AI models.
          </p>
        </div>
      </div>

      {/* Settings Navigation Tabs */}
      <div className="flex items-center gap-1.5 overflow-x-auto pb-2 border-b border-slate-200 dark:border-slate-800 scrollbar-none">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs sm:text-sm font-semibold transition-all whitespace-nowrap ${
                isActive
                  ? 'bg-indigo-600 text-white shadow-md shadow-indigo-500/20'
                  : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800/60'
              }`}
            >
              <Icon className="h-4 w-4" />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      {/* ------------------------------------------------------------------- */}
      {/* TAB 1: MY PROFILE */}
      {/* ------------------------------------------------------------------- */}
      {activeTab === 'profile' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Left Column: Avatar & Role Summary Card */}
          <div className="space-y-6">
            <Card className="p-6 text-center">
              <div className="flex flex-col items-center">
                <div className="relative group mb-4">
                  <UserAvatar
                    name={profileData?.full_name || user?.name || 'Administrator'}
                    avatarUrl={profileData?.avatar_url || user?.avatarUrl}
                    size="xl"
                    showBorder={true}
                  />
                  <button
                    onClick={() => fileInputRef.current?.click()}
                    className="absolute inset-0 flex items-center justify-center bg-black/50 text-white rounded-full opacity-0 group-hover:opacity-100 transition-opacity cursor-pointer"
                    title="Upload profile picture"
                    aria-label="Upload photo"
                  >
                    <Upload className="h-5 w-5" />
                  </button>
                </div>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  className="hidden"
                  onChange={handleAvatarFileChange}
                />

                <h3 className="font-heading font-bold text-base text-slate-900 dark:text-white">
                  {profileData?.full_name || user?.name}
                </h3>
                <p className="text-xs font-mono text-slate-500 dark:text-slate-400 mt-0.5">
                  {profileData?.email || user?.email}
                </p>

                <div className="mt-3 inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300 text-xs font-semibold">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  <span>System Administrator</span>
                </div>

                <div className="flex items-center gap-2 mt-5 w-full">
                  <Button
                    variant="outline"
                    size="sm"
                    className="flex-1 text-xs"
                    onClick={() => fileInputRef.current?.click()}
                  >
                    <Upload className="h-3.5 w-3.5 mr-1.5" />
                    Upload
                  </Button>
                  {(profileData?.avatar_url || user?.avatarUrl) && (
                    <Button
                      variant="outline"
                      size="sm"
                      className="text-xs text-rose-600 hover:text-rose-700 hover:border-rose-300 dark:hover:border-rose-800"
                      onClick={handleRemoveAvatar}
                      title="Remove profile picture"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  )}
                </div>
                <p className="text-[11px] text-slate-400 mt-2">JPG, PNG, or WebP. Max 5MB.</p>
              </div>
            </Card>

            <Card className="p-5">
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-3">
                Role Governance
              </h4>
              <div className="space-y-2 text-xs">
                <div className="flex justify-between items-center py-1.5 border-b border-slate-100 dark:border-slate-800">
                  <span className="text-slate-500">Access Scope</span>
                  <span className="font-semibold text-slate-800 dark:text-slate-200">Global Administration</span>
                </div>
                <div className="flex justify-between items-center py-1.5 border-b border-slate-100 dark:border-slate-800">
                  <span className="text-slate-500">Privilege Level</span>
                  <span className="font-semibold text-slate-800 dark:text-slate-200">Root Governance</span>
                </div>
                <div className="flex justify-between items-center py-1.5">
                  <span className="text-slate-500">Role Status</span>
                  <span className="font-mono text-emerald-600 dark:text-emerald-400 font-semibold">Active & Immutable</span>
                </div>
              </div>
            </Card>
          </div>

          {/* Right Column: Editable Administrator Account Information */}
          <div className="lg:col-span-2">
            <Card className="p-6">
              <CardHeader className="p-0 pb-5">
                <CardTitle className="text-lg">Administrator Account Information</CardTitle>
                <CardDescription className="text-xs">
                  Update your contact details, designation, and localized institutional preferences.
                </CardDescription>
              </CardHeader>

              <form onSubmit={handleSaveProfile} className="space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                      Full Legal Name
                    </label>
                    <Input
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      placeholder="e.g. Dr. Sudip Kumar Yadav"
                      required
                    />
                  </div>

                  <div>
                    <div className="flex items-center justify-between mb-1">
                      <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                        Administrator Email
                      </label>
                      {user?.isEmailVerified ? (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20">
                          <CheckCircle2 className="h-3 w-3" /> Verified ✓
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-medium bg-slate-500/10 text-slate-600 dark:text-slate-400 border border-slate-500/20">
                          Active Administrator
                        </span>
                      )}
                    </div>
                    <Input
                      value={profileData?.email || user?.email || ''}
                      disabled
                      className="bg-slate-100 dark:bg-slate-800/80 cursor-not-allowed opacity-80"
                      title="Administrator email is verified and cannot be changed arbitrarily"
                    />
                    <span className="text-[10px] text-slate-400 mt-0.5 block">
                      Primary verified administrator account
                    </span>
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                      Official Designation
                    </label>
                    <div className="relative">
                      <Briefcase className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                      <Input
                        value={designation}
                        onChange={(e) => setDesignation(e.target.value)}
                        placeholder="e.g. Lead Academic Administrator"
                        className="pl-9"
                        required
                      />
                    </div>
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                      Institution / Organization
                    </label>
                    <div className="relative">
                      <Building className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                      <Input
                        value={organization}
                        onChange={(e) => setOrganization(e.target.value)}
                        placeholder="e.g. StudyOrbit AI Academic Platform"
                        className="pl-9"
                        required
                      />
                    </div>
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                      Configured Time Zone
                    </label>
                    <div className="relative">
                      <Clock className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                      <select
                        value={timeZone}
                        onChange={(e) => setTimeZone(e.target.value)}
                        className="w-full h-10 pl-9 pr-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs text-slate-800 dark:text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                      >
                        <option value="Asia/Kolkata">Asia/Kolkata (IST - UTC+05:30)</option>
                        <option value="UTC">UTC (Coordinated Universal Time)</option>
                        <option value="America/New_York">America/New_York (EST/EDT)</option>
                        <option value="Europe/London">Europe/London (GMT/BST)</option>
                        <option value="Asia/Kathmandu">Asia/Kathmandu (NPT - UTC+05:45)</option>
                        <option value="Asia/Tokyo">Asia/Tokyo (JST - UTC+09:00)</option>
                      </select>
                    </div>
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                      Preferred Language
                    </label>
                    <div className="relative">
                      <Globe className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                      <select
                        value={preferredLanguage}
                        onChange={(e) => setPreferredLanguage(e.target.value)}
                        className="w-full h-10 pl-9 pr-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs text-slate-800 dark:text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                      >
                        <option value="en">English (Official)</option>
                        <option value="hi">Hindi (हिन्दी)</option>
                        <option value="ne">Nepali (नेपाली)</option>
                      </select>
                    </div>
                  </div>

                  <div className="sm:col-span-2">
                    <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                      Direct Telephone / Contact (Optional)
                    </label>
                    <Input
                      value={phoneNumber}
                      onChange={(e) => setPhoneNumber(e.target.value)}
                      placeholder="e.g. +91 9876543210"
                    />
                  </div>
                </div>

                <div className="pt-4 flex justify-end">
                  <Button type="submit" disabled={isSavingProfile} className="text-xs">
                    {isSavingProfile ? (
                      <>
                        <RefreshCw className="h-3.5 w-3.5 animate-spin mr-1.5" />
                        Saving Profile...
                      </>
                    ) : (
                      <>
                        <Save className="h-3.5 w-3.5 mr-1.5" />
                        Save Changes
                      </>
                    )}
                  </Button>
                </div>
              </form>
            </Card>
          </div>
        </div>
      )}

      {/* ------------------------------------------------------------------- */}
      {/* TAB 2: SECURITY & ACCESS */}
      {/* ------------------------------------------------------------------- */}
      {activeTab === 'security' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Change Password Card */}
            <Card className="p-6">
              <CardHeader className="p-0 pb-4">
                <div className="flex items-center gap-2">
                  <KeyRound className="h-4 w-4 text-indigo-500" />
                  <CardTitle className="text-base">Change Administrator Password</CardTitle>
                </div>
                <CardDescription className="text-xs">
                  Enforces Argon2id hashing. Changing password terminates all other active sessions.
                </CardDescription>
              </CardHeader>

              <form onSubmit={handleChangePassword} className="space-y-3.5">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    Current Password
                  </label>
                  <div className="relative">
                    <Input
                      type={showCurrentPw ? 'text' : 'password'}
                      value={currentPassword}
                      onChange={(e) => setCurrentPassword(e.target.value)}
                      placeholder="Enter existing password"
                      required
                    />
                    <button
                      type="button"
                      onClick={() => setShowCurrentPw(!showCurrentPw)}
                      className="absolute right-3 top-2.5 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
                    >
                      {showCurrentPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    New Password
                  </label>
                  <div className="relative">
                    <Input
                      type={showNewPw ? 'text' : 'password'}
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                      placeholder="Minimum 8 characters"
                      required
                    />
                    <button
                      type="button"
                      onClick={() => setShowNewPw(!showNewPw)}
                      className="absolute right-3 top-2.5 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
                    >
                      {showNewPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  </div>
                  {newPassword && (
                    <span
                      className={`text-[10px] mt-1 block font-medium ${
                        newPassword.length >= 8 ? 'text-emerald-500' : 'text-amber-500'
                      }`}
                    >
                      {newPassword.length >= 8 ? '✓ Strong length criterion met' : '⚠ Must be at least 8 characters'}
                    </span>
                  )}
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    Confirm New Password
                  </label>
                  <div className="relative">
                    <Input
                      type={showConfirmPw ? 'text' : 'password'}
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      placeholder="Re-type new password"
                      required
                    />
                    <button
                      type="button"
                      onClick={() => setShowConfirmPw(!showConfirmPw)}
                      className="absolute right-3 top-2.5 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
                    >
                      {showConfirmPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  </div>
                </div>

                <div className="pt-2">
                  <Button type="submit" disabled={isChangingPassword} className="w-full text-xs">
                    {isChangingPassword ? (
                      <>
                        <RefreshCw className="h-3.5 w-3.5 animate-spin mr-1.5" />
                        Verifying & Updating...
                      </>
                    ) : (
                      <>
                        <Lock className="h-3.5 w-3.5 mr-1.5" />
                        Update Password
                      </>
                    )}
                  </Button>
                </div>
              </form>
            </Card>

            {/* Two-Factor Authentication Card */}
            <Card className="p-6">
              <CardHeader className="p-0 pb-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Smartphone className="h-4 w-4 text-indigo-500" />
                    <CardTitle className="text-base">Two-Factor Authentication (2FA)</CardTitle>
                  </div>
                  <Badge variant="outline" className="text-[10px] font-semibold border-amber-300 text-amber-600 dark:text-amber-400">
                    Coming Soon
                  </Badge>
                </div>
                <CardDescription className="text-xs">
                  Hardware FIDO2 Security Keys and Time-Based One-Time Password (TOTP) Authenticator support.
                </CardDescription>
              </CardHeader>

              <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/50 space-y-3">
                <div className="flex items-start gap-3">
                  <div className="p-2 rounded-lg bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400 shrink-0">
                    <ShieldCheck className="h-4 w-4" />
                  </div>
                  <div>
                    <h5 className="text-xs font-bold text-slate-800 dark:text-slate-200">
                      Two-Factor Authentication (2FA)
                    </h5>
                    <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5 leading-relaxed">
                      Two-factor authentication with Google Authenticator, YubiKey, and recovery codes is scheduled for the upcoming Production Hardening release.
                    </p>
                  </div>
                </div>
                <Button variant="outline" disabled size="sm" className="w-full text-xs opacity-60">
                  Configure 2FA Authenticator (Coming Soon)
                </Button>
              </div>
            </Card>
          </div>

          {/* Active Cryptographic Sessions */}
          <Card className="p-6">
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 pb-4 border-b border-slate-100 dark:border-slate-800">
              <div>
                <CardTitle className="text-base flex items-center gap-2">
                  <span>Active Login Sessions</span>
                  <Badge variant="default" className="text-[10px] bg-indigo-600">
                    {sessions.length} Active
                  </Badge>
                </CardTitle>
                <CardDescription className="text-xs">
                  Real-time cryptographic refresh tokens active in PostgreSQL for your account.
                </CardDescription>
              </div>
              {sessions.length > 1 && (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setShowRevokeConfirmModal(true)}
                  className="text-xs text-rose-600 hover:text-rose-700 hover:border-rose-300 dark:hover:border-rose-800"
                >
                  Terminate Other Sessions
                </Button>
              )}
            </div>

            <div className="mt-4 divide-y divide-slate-100 dark:divide-slate-800">
              {sessions.map((sess) => (
                <div key={sess.id} className="py-3 flex items-center justify-between text-xs">
                  <div className="space-y-0.5">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-slate-800 dark:text-slate-200">
                        {sess.user_agent || 'Web Browser'}
                      </span>
                      {sess.is_current && (
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300">
                          Current Session
                        </span>
                      )}
                    </div>
                    <p className="text-[11px] font-mono text-slate-400">
                      IP: {sess.ip_address} • Created: {new Date(sess.created_at).toLocaleString()}
                    </p>
                  </div>
                  <span className="text-[11px] text-slate-400">
                    Expires: {new Date(sess.expires_at).toLocaleDateString()}
                  </span>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}

      {/* ------------------------------------------------------------------- */}
      {/* TAB 3: PLATFORM OPERATIONAL CONFIGURATION */}
      {/* ------------------------------------------------------------------- */}
      {activeTab === 'platform' && (
        <Card className="p-6">
          <CardHeader className="p-0 pb-5">
            <CardTitle className="text-lg">Institutional Platform Configuration</CardTitle>
            <CardDescription className="text-xs">
              Govern system-wide settings, self-registration controls, and scheduled maintenance status.
            </CardDescription>
          </CardHeader>

          <form onSubmit={handleSavePlatform} className="space-y-6">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Application Display Name
                </label>
                <Input
                  value={appName}
                  onChange={(e) => setAppName(e.target.value)}
                  placeholder="e.g. StudyOrbit AI"
                  required
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Default Platform Locale
                </label>
                <select
                  value={platformLang}
                  onChange={(e) => setPlatformLang(e.target.value)}
                  className="w-full h-10 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs text-slate-800 dark:text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  <option value="en">English (Official)</option>
                  <option value="hi">Hindi (हिन्दी)</option>
                  <option value="ne">Nepali (नेपाली)</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Default System Time Zone
                </label>
                <select
                  value={platformTz}
                  onChange={(e) => setPlatformTz(e.target.value)}
                  className="w-full h-10 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs text-slate-800 dark:text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  <option value="Asia/Kolkata">Asia/Kolkata (IST - UTC+05:30)</option>
                  <option value="UTC">UTC (Universal Time)</option>
                  <option value="America/New_York">America/New_York (EST)</option>
                </select>
              </div>

              <div className="flex flex-col justify-center gap-1 pt-4">
                <div className="flex items-center gap-3">
                  <input
                    type="checkbox"
                    id="systemEmailsToggle"
                    checked={systemEmails}
                    onChange={(e) => setSystemEmails(e.target.checked)}
                    className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                  />
                  <label htmlFor="systemEmailsToggle" className="text-xs font-semibold text-slate-700 dark:text-slate-300 cursor-pointer">
                    Record Email Digest Flag (Future SMTP Integration)
                  </label>
                </div>
                <p className="text-[10px] text-slate-400 pl-7">
                  SMTP outbound mail delivery is disabled in this environment; all active alerts deliver via in-app notifications.
                </p>
              </div>
            </div>

            {/* Document Upload Governance */}
            <div className="pt-4 border-t border-slate-100 dark:border-slate-800 space-y-3">
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                Document Upload Limits & Allowed Formats
              </h4>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 items-start">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    Maximum File Upload Size (MB, 1–50)
                  </label>
                  <Input
                    type="number"
                    min={1}
                    max={50}
                    value={maxUploadMb}
                    onChange={(e) => setMaxUploadMb(Math.max(1, Math.min(50, Number(e.target.value) || 20)))}
                  />
                </div>
                <div>
                  <span className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-2">
                    Permitted Document Types
                  </span>
                  <div className="flex flex-wrap gap-3">
                    {(['pdf', 'docx', 'txt'] as const).map((ext) => {
                      const checked = allowedExts.includes(ext);
                      return (
                        <label
                          key={ext}
                          className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-semibold uppercase cursor-pointer select-none"
                        >
                          <input
                            type="checkbox"
                            checked={checked}
                            onChange={(e) => {
                              if (e.target.checked) {
                                setAllowedExts((prev) => Array.from(new Set([...prev, ext])));
                              } else {
                                setAllowedExts((prev) => prev.filter((item) => item !== ext));
                              }
                            }}
                            className="h-3.5 w-3.5 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                          />
                          .{ext}
                        </label>
                      );
                    })}
                  </div>
                </div>
              </div>
            </div>

            {/* Critical Toggles Requiring Confirmation */}
            <div className="pt-4 border-t border-slate-100 dark:border-slate-800 space-y-4">
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                Institutional Access Safeguards
              </h4>

              {/* Student Registration Toggle */}
              <div className="flex items-center justify-between p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/40">
                <div>
                  <h5 className="text-xs font-bold text-slate-800 dark:text-slate-200">
                    Public Student Self-Registration
                  </h5>
                  <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
                    When disabled, new students cannot self-register; registration endpoints reject with 403 Forbidden.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() =>
                    setPlatformPendingAction({
                      type: 'registration',
                      targetValue: !allowRegistration,
                    })
                  }
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                    allowRegistration
                      ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
                      : 'bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300'
                  }`}
                >
                  {allowRegistration ? 'Registration Enabled' : 'Registration Suspended'}
                </button>
              </div>

              {/* Maintenance Mode Toggle */}
              <div className="flex items-center justify-between p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/40">
                <div>
                  <h5 className="text-xs font-bold text-slate-800 dark:text-slate-200">
                    Platform Maintenance Mode
                  </h5>
                  <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
                    When activated, non-administrator logins are halted with HTTP 503. Only administrators can sign in.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() =>
                    setPlatformPendingAction({
                      type: 'maintenance',
                      targetValue: !maintenanceMode,
                    })
                  }
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                    maintenanceMode
                      ? 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300'
                      : 'bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
                  }`}
                >
                  {maintenanceMode ? 'Maintenance ACTIVE' : 'Operational (Normal)'}
                </button>
              </div>
            </div>

            <div className="pt-4 flex justify-end">
              <Button type="submit" disabled={isSavingPlatform} className="text-xs">
                {isSavingPlatform ? (
                  <>
                    <RefreshCw className="h-3.5 w-3.5 animate-spin mr-1.5" />
                    Saving Platform Settings...
                  </>
                ) : (
                  <>
                    <Save className="h-3.5 w-3.5 mr-1.5" />
                    Save Platform Configuration
                  </>
                )}
              </Button>
            </div>
          </form>
        </Card>
      )}

      {/* ------------------------------------------------------------------- */}
      {/* TAB 4: AI ENGINE CONFIGURATION */}
      {/* ------------------------------------------------------------------- */}
      {activeTab === 'ai' && (
        <Card className="p-6">
          <CardHeader className="p-0 pb-5">
            <div className="flex items-center justify-between">
              <div>
                <CardTitle className="text-lg">AI Provider & Model Configuration</CardTitle>
                <CardDescription className="text-xs">
                  Govern academic LLM providers, token quotas, and agent execution timeouts.
                </CardDescription>
              </div>
              <Badge variant="default" className="text-xs bg-indigo-600">
                Zero Client Secrets
              </Badge>
            </div>
          </CardHeader>

          <form onSubmit={handleSaveAi} className="space-y-6">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Default AI Provider
                </label>
                <select
                  value={aiProvider}
                  onChange={(e) => setAiProvider(e.target.value)}
                  className="w-full h-10 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs text-slate-800 dark:text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  <option value="gemini">Google Gemini (Recommended)</option>
                  <option value="openai">OpenAI GPT</option>
                  <option value="anthropic" disabled>Anthropic Claude (Coming Soon)</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Default Language Model
                </label>
                <select
                  value={aiModel}
                  onChange={(e) => setAiModel(e.target.value)}
                  className="w-full h-10 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs text-slate-800 dark:text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  {(approvedGeminiModels.length
                    ? approvedGeminiModels
                    : ['gemini-3.1-flash-lite-preview', 'gemini-flash-lite-latest', 'gemini-3-flash-preview']
                  ).map((m) => (
                    <option key={m} value={m}>
                      {m}
                    </option>
                  ))}
                  {aiConfig?.available_providers
                    ?.find((p) => p.provider_id === 'openai' && p.is_configured)
                    ?.available_models?.map((m) => (
                      <option key={m} value={m}>
                        {m} (OpenAI)
                      </option>
                    ))}
                </select>
              </div>
            </div>

            {/* Approved Student Gemini Models Governance */}
            <div className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-900/40 space-y-2.5">
              <div className="flex items-center justify-between flex-wrap gap-2">
                <div>
                  <h4 className="text-xs font-bold text-slate-800 dark:text-slate-200">
                    Administrator-Approved Student Gemini Models
                  </h4>
                  <p className="text-[11px] text-slate-500 dark:text-slate-400">
                    Students can only choose from models enabled here. Deprecated models (e.g. gemini-1.5-pro) are blocked server-side.
                  </p>
                </div>
                {aiConfig?.live_discovery_status && (
                  <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-indigo-500/10 text-indigo-600 dark:text-indigo-300">
                    Discovery: {aiConfig.live_discovery_status}
                  </span>
                )}
              </div>
              <div className="flex flex-wrap gap-2">
                {Array.from(
                  new Set([
                    'gemini-3.1-flash-lite-preview',
                    'gemini-flash-lite-latest',
                    'gemini-3-flash-preview',
                    ...(aiConfig?.live_discovered_gemini_models || []).slice(0, 6),
                  ])
                ).map((modelId) => {
                  const isApproved = approvedGeminiModels.includes(modelId);
                  return (
                    <button
                      key={modelId}
                      type="button"
                      onClick={() => {
                        if (isApproved && approvedGeminiModels.length <= 1) return;
                        setApprovedGeminiModels((prev) =>
                          prev.includes(modelId)
                            ? prev.filter((x) => x !== modelId)
                            : [...prev, modelId]
                        );
                      }}
                      className={`px-2.5 py-1 rounded-lg text-[11px] font-mono border transition-colors ${
                        isApproved
                          ? 'bg-indigo-600 text-white border-indigo-600'
                          : 'bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-400 border-slate-200 dark:border-slate-700'
                      }`}
                    >
                      {isApproved ? '✓ ' : '+ '}
                      {modelId}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">

              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Per-Student Daily Request Limit ({dailyQuota} req/day)
                </label>
                <input
                  type="range"
                  min="20"
                  max="500"
                  step="10"
                  value={dailyQuota}
                  onChange={(e) => setDailyQuota(Number(e.target.value))}
                  className="w-full accent-indigo-600"
                />
                <div className="flex justify-between text-[10px] text-slate-400 mt-0.5">
                  <span>20 req</span>
                  <span>100 req (Default)</span>
                  <span>500 req</span>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Agent Step Execution Timeout ({execTimeout} seconds)
                </label>
                <input
                  type="range"
                  min="15"
                  max="180"
                  step="5"
                  value={execTimeout}
                  onChange={(e) => setExecTimeout(Number(e.target.value))}
                  className="w-full accent-indigo-600"
                />
                <div className="flex justify-between text-[10px] text-slate-400 mt-0.5">
                  <span>15s</span>
                  <span>60s (Default)</span>
                  <span>180s</span>
                </div>
              </div>
            </div>

            {/* Provider Connectivity Snapshot */}
            <div className="pt-4 border-t border-slate-100 dark:border-slate-800 space-y-3">
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                AI Service Telemetry & Connectivity
              </h4>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                {aiConfig?.available_providers.map((p) => (
                  <div
                    key={p.provider_id}
                    className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/40"
                  >
                    <div className="flex items-center justify-between mb-1.5">
                      <span className="font-semibold text-xs text-slate-800 dark:text-slate-200">
                        {p.display_name}
                      </span>
                      <span
                        className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                          p.is_configured
                            ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300'
                            : 'bg-amber-100 text-amber-700 dark:bg-amber-950 dark:text-amber-300'
                        }`}
                      >
                        {p.status_label}
                      </span>
                    </div>
                    <p className="text-[10px] text-slate-400">
                      Models: {p.available_models.slice(0, 2).join(', ')}
                    </p>
                  </div>
                ))}
              </div>
              <p className="text-[11px] text-slate-400 italic">
                Security Guarantee: Sensitive API Keys remain strictly isolated on the FastAPI backend server and are never delivered to the client.
              </p>
            </div>

            <div className="pt-4 flex justify-end">
              <Button type="submit" disabled={isSavingAi} className="text-xs">
                {isSavingAi ? (
                  <>
                    <RefreshCw className="h-3.5 w-3.5 animate-spin mr-1.5" />
                    Saving AI Config...
                  </>
                ) : (
                  <>
                    <Save className="h-3.5 w-3.5 mr-1.5" />
                    Save AI Configuration
                  </>
                )}
              </Button>
            </div>
          </form>
        </Card>
      )}

      {/* ------------------------------------------------------------------- */}
      {/* TAB 5: NOTIFICATION PREFERENCES */}
      {/* ------------------------------------------------------------------- */}
      {activeTab === 'notifications' && (
        <Card className="p-6">
          <CardHeader className="p-0 pb-5">
            <CardTitle className="text-lg">Administrator Notification Preferences</CardTitle>
            <CardDescription className="text-xs">
              Choose which operational, security, and student activity alerts trigger notifications for your account.
            </CardDescription>
          </CardHeader>

          <form onSubmit={handleSaveNotifs} className="space-y-4">
            <div className="space-y-3">
              <label className="flex items-start gap-3 p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/40 cursor-pointer">
                <input
                  type="checkbox"
                  checked={notifPrefs.notify_new_registrations}
                  onChange={(e) =>
                    setNotifPrefs({ ...notifPrefs, notify_new_registrations: e.target.checked })
                  }
                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                />
                <div>
                  <span className="text-xs font-semibold text-slate-800 dark:text-slate-200 block">
                    New Student Registrations
                  </span>
                  <span className="text-[11px] text-slate-500 dark:text-slate-400">
                    Receive notification whenever a new student successfully creates an account.
                  </span>
                </div>
              </label>

              <label className="flex items-start gap-3 p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/40 cursor-pointer">
                <input
                  type="checkbox"
                  checked={notifPrefs.notify_system_errors}
                  onChange={(e) =>
                    setNotifPrefs({ ...notifPrefs, notify_system_errors: e.target.checked })
                  }
                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                />
                <div>
                  <span className="text-xs font-semibold text-slate-800 dark:text-slate-200 block">
                    Critical System & Database Errors
                  </span>
                  <span className="text-[11px] text-slate-500 dark:text-slate-400">
                    Instant alerts for database timeouts, connection pool exhaustion, and unhandled 500s.
                  </span>
                </div>
              </label>

              <label className="flex items-start gap-3 p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/40 cursor-pointer">
                <input
                  type="checkbox"
                  checked={notifPrefs.notify_security_alerts}
                  onChange={(e) =>
                    setNotifPrefs({ ...notifPrefs, notify_security_alerts: e.target.checked })
                  }
                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                />
                <div>
                  <span className="text-xs font-semibold text-slate-800 dark:text-slate-200 block">
                    Security Alerts & Rate Limit Thresholds
                  </span>
                  <span className="text-[11px] text-slate-500 dark:text-slate-400">
                    Alerts for repeated failed logins, token replay attempts, and privilege escalations.
                  </span>
                </div>
              </label>

              <label className="flex items-start gap-3 p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/40 cursor-pointer">
                <input
                  type="checkbox"
                  checked={notifPrefs.notify_failed_ai_workflows}
                  onChange={(e) =>
                    setNotifPrefs({ ...notifPrefs, notify_failed_ai_workflows: e.target.checked })
                  }
                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                />
                <div>
                  <span className="text-xs font-semibold text-slate-800 dark:text-slate-200 block">
                    AI Agent Execution Failures
                  </span>
                  <span className="text-[11px] text-slate-500 dark:text-slate-400">
                    Alerts when LangGraph agents encounter model exhaustion or context parsing errors.
                  </span>
                </div>
              </label>

              <label className="flex items-start gap-3 p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/40 cursor-pointer">
                <input
                  type="checkbox"
                  checked={notifPrefs.notify_weekly_health_reports}
                  onChange={(e) =>
                    setNotifPrefs({ ...notifPrefs, notify_weekly_health_reports: e.target.checked })
                  }
                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                />
                <div>
                  <span className="text-xs font-semibold text-slate-800 dark:text-slate-200 block">
                    Weekly Institutional Health & Cohort Digest
                  </span>
                  <span className="text-[11px] text-slate-500 dark:text-slate-400">
                    Consolidated weekly summary of student engagement and retention metrics.
                  </span>
                </div>
              </label>
            </div>

            <div className="pt-4 flex justify-end">
              <Button type="submit" disabled={isSavingNotifs} className="text-xs">
                {isSavingNotifs ? (
                  <>
                    <RefreshCw className="h-3.5 w-3.5 animate-spin mr-1.5" />
                    Saving Preferences...
                  </>
                ) : (
                  <>
                    <Save className="h-3.5 w-3.5 mr-1.5" />
                    Save Notification Rules
                  </>
                )}
              </Button>
            </div>
          </form>
        </Card>
      )}

      {/* ------------------------------------------------------------------- */}
      {/* TAB 6: SYSTEM INFORMATION & DATABASE TELEMETRY */}
      {/* ------------------------------------------------------------------- */}
      {activeTab === 'system' && (
        <div className="space-y-6">
          <Card className="p-6">
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-5 border-b border-slate-100 dark:border-slate-800">
              <div>
                <CardTitle className="text-lg">Live PostgreSQL & Backend Telemetry</CardTitle>
                <CardDescription className="text-xs">
                  Real-time status of backend services and database connection health.
                </CardDescription>
              </div>
              <Button
                variant="outline"
                size="sm"
                onClick={handleRefreshSystem}
                disabled={isRefreshingSystem}
                className="text-xs self-start sm:self-auto"
              >
                <RefreshCw className={`h-3.5 w-3.5 mr-1.5 ${isRefreshingSystem ? 'animate-spin' : ''}`} />
                Ping Database
              </Button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mt-5">
              <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/40">
                <span className="text-[11px] text-slate-400 uppercase tracking-wider block font-bold">
                  PostgreSQL Status
                </span>
                <div className="flex items-center gap-2 mt-1">
                  <span className="h-2.5 w-2.5 rounded-full bg-emerald-500 animate-pulse" />
                  <span className="text-sm font-bold text-slate-800 dark:text-slate-100">
                    {systemInfo?.postgresql_connectivity ? 'Connected' : 'Offline'}
                  </span>
                </div>
                <span className="text-[11px] text-slate-400 font-mono mt-1 block">
                  Ping: {systemInfo?.database_latency_ms} ms
                </span>
              </div>

              <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/40">
                <span className="text-[11px] text-slate-400 uppercase tracking-wider block font-bold">
                  Active Database
                </span>
                <span className="text-sm font-bold font-mono text-slate-800 dark:text-slate-100 mt-1 block">
                  {systemInfo?.database_name}
                </span>
                <span className="text-[11px] text-emerald-600 dark:text-emerald-400 mt-1 block font-semibold">
                  Protected & Isolated
                </span>
              </div>

              <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/40">
                <span className="text-[11px] text-slate-400 uppercase tracking-wider block font-bold">
                  FastAPI Version
                </span>
                <span className="text-sm font-bold font-mono text-slate-800 dark:text-slate-100 mt-1 block">
                  v{systemInfo?.application_version}
                </span>
                <span className="text-[11px] text-slate-400 mt-1 block">
                  Environment: {systemInfo?.environment}
                </span>
              </div>

              <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/40">
                <span className="text-[11px] text-slate-400 uppercase tracking-wider block font-bold">
                  UTC Server Time
                </span>
                <span className="text-xs font-mono text-slate-800 dark:text-slate-200 mt-1 block truncate">
                  {systemInfo?.server_time ? new Date(systemInfo.server_time).toUTCString() : 'Syncing...'}
                </span>
                <span className="text-[10px] text-slate-400 mt-1 block">
                  ISO: {systemInfo?.server_time?.slice(0, 19)}Z
                </span>
              </div>
            </div>
          </Card>

          {/* Database Backup Information Card */}
          <Card className="p-6">
            <CardHeader className="p-0 pb-4">
              <div className="flex items-center gap-2">
                <Database className="h-4 w-4 text-indigo-500" />
                <CardTitle className="text-base">Verified Database Backup Status</CardTitle>
              </div>
              <CardDescription className="text-xs">
                Physical PostgreSQL dump verified prior to automated test isolation.
              </CardDescription>
            </CardHeader>

            {systemInfo?.latest_backup ? (
              <div className="p-4 rounded-xl border border-emerald-200 dark:border-emerald-800/60 bg-emerald-50/40 dark:bg-emerald-950/20 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-bold text-slate-800 dark:text-slate-200">
                      {systemInfo.latest_backup.filename}
                    </span>
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                      Verified
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-500 dark:text-slate-400">
                    Size: {systemInfo.latest_backup.size_kb} KB ({systemInfo.latest_backup.size_bytes.toLocaleString()} bytes) • Created: {new Date(systemInfo.latest_backup.created_at).toLocaleString()}
                  </p>
                </div>
                <span className="text-xs font-semibold text-emerald-600 dark:text-emerald-400 flex items-center gap-1.5 shrink-0">
                  <CheckCircle2 className="h-4 w-4" />
                  <span>Backup Verified</span>
                </span>
              </div>
            ) : (
              <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 text-xs text-slate-400">
                No local backup dump located in backend/backups.
              </div>
            )}
          </Card>
        </div>
      )}

      {/* ------------------------------------------------------------------- */}
      {/* CONFIRMATION MODALS */}
      {/* ------------------------------------------------------------------- */}

      {/* Platform Toggle Safeguard Modal */}
      {platformPendingAction && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
          <div className="w-full max-w-md rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-2xl space-y-4">
            <div className="flex items-center gap-3">
              <div className="p-2.5 rounded-xl bg-amber-50 dark:bg-amber-950/60 text-amber-600 dark:text-amber-400">
                <AlertTriangle className="h-6 w-6" />
              </div>
              <div>
                <h3 className="font-heading font-bold text-base text-slate-900 dark:text-white">
                  Confirm Safeguard Modification
                </h3>
                <p className="text-xs text-slate-500">Requires explicit administrator authorization</p>
              </div>
            </div>

            <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
              {platformPendingAction.type === 'registration'
                ? platformPendingAction.targetValue
                  ? 'Are you sure you want to re-enable public student self-registration?'
                  : 'Are you sure you want to suspend student registration? New students will be blocked from creating accounts.'
                : platformPendingAction.targetValue
                ? 'Are you sure you want to activate Platform Maintenance Mode? All student logins will be halted with HTTP 503.'
                : 'Deactivate Maintenance Mode and restore normal student access to StudyOrbit AI?'}
            </p>

            <div className="flex items-center justify-end gap-2 pt-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setPlatformPendingAction(null)}
                className="text-xs"
              >
                Cancel
              </Button>
              <Button
                size="sm"
                className="text-xs bg-amber-600 hover:bg-amber-700 text-white"
                onClick={() => {
                  if (platformPendingAction.type === 'registration') {
                    setAllowRegistration(platformPendingAction.targetValue);
                  } else {
                    setMaintenanceMode(platformPendingAction.targetValue);
                  }
                  setPlatformPendingAction(null);
                }}
              >
                Confirm Modification
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* Revoke Sessions Confirmation Modal */}
      {showRevokeConfirmModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
          <div className="w-full max-w-md rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-2xl space-y-4">
            <div className="flex items-center gap-3">
              <div className="p-2.5 rounded-xl bg-rose-50 dark:bg-rose-950/60 text-rose-600 dark:text-rose-400">
                <AlertCircle className="h-6 w-6" />
              </div>
              <div>
                <h3 className="font-heading font-bold text-base text-slate-900 dark:text-white">
                  Terminate Other Active Sessions?
                </h3>
                <p className="text-xs text-slate-500">Immediate session revocation</p>
              </div>
            </div>

            <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
              This will revoke all cryptographic refresh tokens for other browser sessions. Any other device currently logged in under your administrator account will be immediately signed out.
            </p>

            <div className="flex items-center justify-end gap-2 pt-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setShowRevokeConfirmModal(false)}
                className="text-xs"
              >
                Cancel
              </Button>
              <Button
                size="sm"
                className="text-xs bg-rose-600 hover:bg-rose-700 text-white"
                disabled={isRevokingSessions}
                onClick={handleRevokeOtherSessions}
              >
                {isRevokingSessions ? 'Revoking...' : 'Terminate Other Sessions'}
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
