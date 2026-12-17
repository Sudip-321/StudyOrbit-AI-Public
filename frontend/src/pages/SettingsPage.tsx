import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle,
  Bell,
  Bot,
  Calendar,
  Camera,
  CheckCircle2,
  Cpu,
  GraduationCap,
  Lock,
  Monitor,
  Moon,
  Palette,
  RefreshCw,
  RotateCcw,
  Save,
  Shield,
  ShieldCheck,
  Sparkles,
  Sun,
  Trash2,
  User as UserIcon,
} from 'lucide-react';
import { Card, CardDescription, CardHeader, CardTitle } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
import { Badge } from '../components/ui/Badge';
import { UserAvatar } from '../components/ui/UserAvatar';
import { useAuth } from '../context/AuthContext';
import { ThemePreference, useTheme } from '../context/ThemeContext';
import { useToast } from '../context/ToastContext';
import { profileApi, StudentAiPreferencesMeta } from '../api/profile';
import { AvailabilitySettingsPanel } from '../components/settings/AvailabilitySettingsPanel';
import { AccountSecurityPanel, PrivacyDataPanel } from '../components/settings/SecurityPrivacyPanels';
import {
  AiLearningPreferences,
  DEFAULT_AI_LEARNING_PREFERENCES,
  DEFAULT_NOTIFICATION_PREFERENCES,
  DEFAULT_PRIVACY_PREFERENCES,
  NotificationPreferences,
  PrivacyPreferences,
  WeeklyAvailability,
} from '../types/user';

type SettingsTabId =
  | 'profile'
  | 'academic'
  | 'availability'
  | 'ai_learning'
  | 'notifications'
  | 'security'
  | 'appearance'
  | 'privacy';

const TABS: Array<{ id: SettingsTabId; label: string; icon: React.FC<{ className?: string }> }> = [
  { id: 'profile', label: 'Personal Profile', icon: UserIcon },
  { id: 'academic', label: 'Academic Preferences', icon: GraduationCap },
  { id: 'availability', label: 'Study Availability', icon: Calendar },
  { id: 'ai_learning', label: 'AI Learning Preferences', icon: Bot },
  { id: 'notifications', label: 'Notifications', icon: Bell },
  { id: 'security', label: 'Account & Security', icon: Lock },
  { id: 'appearance', label: 'Appearance', icon: Palette },
  { id: 'privacy', label: 'Privacy & Data', icon: Shield },
];

const SUGGESTED_GOALS = [
  'Ace Academic Examinations',
  'Master Core Subject Knowledge',
  'Maintain High GPA / CGPA',
  'Daily Consistent Revision',
  'Crack Technical Interviews / Placements',
];

interface SettingsPageProps {
  onNavigate?: (page: string) => void;
  onDirtyChange?: (dirty: boolean) => void;
}

export const SettingsPage: React.FC<SettingsPageProps> = ({ onNavigate, onDirtyChange }) => {
  const { user, emailVerificationRequired, updateProfile, uploadAvatar, removeAvatar } = useAuth();
  const { themePreference, setThemePreference } = useTheme();
  const { showToast } = useToast();

  const fileInputRef = useRef<HTMLInputElement>(null);
  const [activeTab, setActiveTab] = useState<SettingsTabId>('profile');

  // 1. Personal Profile State
  const [fullName, setFullName] = useState(user?.name || '');
  const [bio, setBio] = useState(user?.bio || '');

  // 2. Academic Preferences State
  const [university, setUniversity] = useState(user?.university || '');
  const [degreeProgram, setDegreeProgram] = useState(user?.degreeProgram || user?.major || '');
  const [major, setMajor] = useState(user?.major || '');
  const [programDurationYears, setProgramDurationYears] = useState(user?.programDurationYears || 4);
  const [academicSystem, setAcademicSystem] = useState(user?.academicSystem || 'semester');
  const [academicYear, setAcademicYear] = useState(user?.academicYear || 'Final Year');
  const [semester, setSemester] = useState(user?.semester || '7th Semester');
  const [trimester, setTrimester] = useState(user?.trimester || '');
  const [currentTermLabel, setCurrentTermLabel] = useState(user?.currentTermLabel || '');
  const [gradingSystem, setGradingSystem] = useState(user?.gradingSystem || 'gpa_4');
  const [targetScore, setTargetScore] = useState(
    (user?.targetScore ?? user?.targetGpa ?? 3.85).toString()
  );
  const [currentScore, setCurrentScore] = useState(
    (user?.currentScore ?? user?.currentGpa ?? 3.75).toString()
  );
  const [topicDifficulty, setTopicDifficulty] = useState<'foundational' | 'balanced' | 'rigorous'>(
    user?.topicDifficultyPreference || 'balanced'
  );
  const [learningGoals, setLearningGoals] = useState<string[]>(user?.learningGoals || SUGGESTED_GOALS.slice(0, 2));

  // 3. Availability State
  const [dailyAvailabilityHours, setDailyAvailabilityHours] = useState(user?.dailyAvailabilityHours || 4);
  const [weeklyAvailability, setWeeklyAvailability] = useState<WeeklyAvailability>(
    user?.weeklyAvailability || { Mon: 4, Tue: 4, Wed: 3, Thu: 5, Fri: 3, Sat: 6, Sun: 4 }
  );

  // 4. AI Learning & Catalog Metadata State
  const [aiProvider, setAiProvider] = useState<'gemini' | 'openai'>(user?.aiProvider || 'gemini');
  const [geminiModel, setGeminiModel] = useState(user?.geminiModel || 'gemini-3.1-flash-lite-preview');
  const [preferredLanguageCode, setPreferredLanguageCode] = useState<
    'en' | 'hi' | 'ne' | 'en_hi' | 'en_ne'
  >(user?.preferredLanguageCode || 'en');
  const [aiLearningPrefs, setAiLearningPrefs] = useState<AiLearningPreferences>(
    user?.aiLearningPreferences || DEFAULT_AI_LEARNING_PREFERENCES
  );
  const [aiMeta, setAiMeta] = useState<StudentAiPreferencesMeta | null>(null);
  const [isRefreshingMeta, setIsRefreshingMeta] = useState(false);

  // 5. Notifications, 7. Appearance, 8. Privacy
  const [notifPrefs, setNotifPrefs] = useState<NotificationPreferences>(
    user?.notificationPreferences || DEFAULT_NOTIFICATION_PREFERENCES
  );
  const [draftThemePref, setDraftThemePref] = useState<ThemePreference>(
    user?.themePreference || themePreference || 'system'
  );
  const [privacyPrefs, setPrivacyPrefs] = useState<PrivacyPreferences>(
    user?.privacyPreferences || DEFAULT_PRIVACY_PREFERENCES
  );

  const [isSaving, setIsSaving] = useState(false);
  const [isResetting, setIsResetting] = useState(false);

  const syncFromUser = () => {
    if (!user) return;
    setFullName(user.name || '');
    setBio(user.bio || '');
    setUniversity(user.university || '');
    setDegreeProgram(user.degreeProgram || user.major || '');
    setMajor(user.major || '');
    setProgramDurationYears(user.programDurationYears || 4);
    setAcademicSystem(user.academicSystem || 'semester');
    setAcademicYear(user.academicYear || 'Final Year');
    setSemester(user.semester || '7th Semester');
    setTrimester(user.trimester || '');
    setCurrentTermLabel(user.currentTermLabel || '');
    setGradingSystem(user.gradingSystem || 'gpa_4');
    setTargetScore((user.targetScore ?? user.targetGpa ?? 3.85).toString());
    setCurrentScore((user.currentScore ?? user.currentGpa ?? 3.75).toString());
    setTopicDifficulty(user.topicDifficultyPreference || 'balanced');
    setLearningGoals(user.learningGoals || SUGGESTED_GOALS.slice(0, 2));
    setDailyAvailabilityHours(user.dailyAvailabilityHours || 4);
    setWeeklyAvailability(
      user.weeklyAvailability || { Mon: 4, Tue: 4, Wed: 3, Thu: 5, Fri: 3, Sat: 6, Sun: 4 }
    );
    setAiProvider(user.aiProvider || 'gemini');
    setGeminiModel(user.geminiModel || 'gemini-3.1-flash-lite-preview');
    setPreferredLanguageCode(user.preferredLanguageCode || 'en');
    setAiLearningPrefs(user.aiLearningPreferences || DEFAULT_AI_LEARNING_PREFERENCES);
    setNotifPrefs(user.notificationPreferences || DEFAULT_NOTIFICATION_PREFERENCES);
    const savedTheme = user.themePreference || 'system';
    setDraftThemePref(savedTheme);
    setPrivacyPrefs(user.privacyPreferences || DEFAULT_PRIVACY_PREFERENCES);
  };

  useEffect(() => {
    syncFromUser();
  }, [user]);

  const loadAiMeta = async (liveCheck = false) => {
    setIsRefreshingMeta(liveCheck);
    try {
      const meta = await profileApi.getAiPreferencesMeta(liveCheck);
      setAiMeta(meta);
    } catch {
      // Safe silent fallback if mocked tests don't stub metadata endpoint
    } finally {
      setIsRefreshingMeta(false);
    }
  };

  useEffect(() => {
    void loadAiMeta(false);
  }, []);

  // Build snapshot hashes for reliable dirty detection
  const savedSnapshot = useMemo(() => {
    if (!user) return '';
    return JSON.stringify({
      name: user.name || '',
      bio: user.bio || '',
      university: user.university || '',
      degreeProgram: user.degreeProgram || user.major || '',
      major: user.major || '',
      programDurationYears: user.programDurationYears || 4,
      academicSystem: user.academicSystem || 'semester',
      academicYear: user.academicYear || 'Final Year',
      semester: user.semester || '7th Semester',
      trimester: user.trimester || '',
      currentTermLabel: user.currentTermLabel || '',
      gradingSystem: user.gradingSystem || 'gpa_4',
      targetScore: (user.targetScore ?? user.targetGpa ?? 3.85).toString(),
      currentScore: (user.currentScore ?? user.currentGpa ?? 3.75).toString(),
      topicDifficulty: user.topicDifficultyPreference || 'balanced',
      learningGoals: user.learningGoals || SUGGESTED_GOALS.slice(0, 2),
      dailyAvailabilityHours: user.dailyAvailabilityHours || 4,
      weeklyAvailability:
        user.weeklyAvailability || { Mon: 4, Tue: 4, Wed: 3, Thu: 5, Fri: 3, Sat: 6, Sun: 4 },
      aiProvider: user.aiProvider || 'gemini',
      geminiModel: user.geminiModel || 'gemini-3.1-flash-lite-preview',
      preferredLanguageCode: user.preferredLanguageCode || 'en',
      aiLearningPrefs: user.aiLearningPreferences || DEFAULT_AI_LEARNING_PREFERENCES,
      notifPrefs: user.notificationPreferences || DEFAULT_NOTIFICATION_PREFERENCES,
      draftThemePref: user.themePreference || 'system',
      privacyPrefs: user.privacyPreferences || DEFAULT_PRIVACY_PREFERENCES,
    });
  }, [user]);

  const currentSnapshot = useMemo(
    () =>
      JSON.stringify({
        name: fullName,
        bio,
        university,
        degreeProgram,
        major,
        programDurationYears,
        academicSystem,
        academicYear,
        semester,
        trimester,
        currentTermLabel,
        gradingSystem,
        targetScore,
        currentScore,
        topicDifficulty,
        learningGoals,
        dailyAvailabilityHours,
        weeklyAvailability,
        aiProvider,
        geminiModel,
        preferredLanguageCode,
        aiLearningPrefs,
        notifPrefs,
        draftThemePref,
        privacyPrefs,
      }),
    [
      fullName,
      bio,
      university,
      degreeProgram,
      major,
      programDurationYears,
      academicSystem,
      academicYear,
      semester,
      trimester,
      currentTermLabel,
      gradingSystem,
      targetScore,
      currentScore,
      topicDifficulty,
      learningGoals,
      dailyAvailabilityHours,
      weeklyAvailability,
      aiProvider,
      geminiModel,
      preferredLanguageCode,
      aiLearningPrefs,
      notifPrefs,
      draftThemePref,
      privacyPrefs,
    ]
  );

  const isDirty = Boolean(user && savedSnapshot !== currentSnapshot);

  useEffect(() => {
    onDirtyChange?.(isDirty);
    const handler = (e: BeforeUnloadEvent) => {
      if (isDirty) {
        e.preventDefault();
        e.returnValue = '';
      }
    };
    window.addEventListener('beforeunload', handler);
    return () => window.removeEventListener('beforeunload', handler);
  }, [isDirty, onDirtyChange]);

  const handleAvatarUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const res = await uploadAvatar(file);
    if (res.success) {
      showToast('success', 'Photo Updated', 'Your profile photo was validated and saved.');
    } else {
      showToast('error', 'Upload Rejected', res.error || 'Please choose a valid JPG, PNG, or WebP under 5MB.');
    }
    e.target.value = '';
  };

  const handleRemoveAvatar = async () => {
    await removeAvatar();
    showToast('info', 'Avatar Removed', 'Reverted to dynamic initials badge.');
  };

  const handleSave = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!isDirty) return;

    const parsedTarget = parseFloat(targetScore);
    const parsedCurrent = parseFloat(currentScore);
    if (gradingSystem === 'percentage' && (parsedTarget < 0 || parsedTarget > 100 || parsedCurrent < 0 || parsedCurrent > 100)) {
      showToast('error', 'Invalid Score', 'Percentage targets must be between 0 and 100.');
      setActiveTab('academic');
      return;
    }
    if (gradingSystem === 'gpa_4' && (parsedTarget < 0 || parsedTarget > 4.0 || parsedCurrent < 0 || parsedCurrent > 4.0)) {
      showToast('error', 'Invalid GPA', 'GPA 4.0 scores must be between 0.0 and 4.0.');
      setActiveTab('academic');
      return;
    }
    if (gradingSystem === 'cgpa_10' && (parsedTarget < 0 || parsedTarget > 10.0 || parsedCurrent < 0 || parsedCurrent > 10.0)) {
      showToast('error', 'Invalid CGPA', 'CGPA 10.0 scores must be between 0.0 and 10.0.');
      setActiveTab('academic');
      return;
    }

    setIsSaving(true);
    try {
      await updateProfile({
        name: fullName.trim(),
        bio,
        university: university.trim(),
        degreeProgram: degreeProgram.trim() || major.trim(),
        major: major.trim() || degreeProgram.trim(),
        programDurationYears,
        academicSystem,
        academicYear,
        semester: academicSystem === 'semester' ? semester : '',
        trimester: academicSystem === 'trimester' ? trimester : '',
        currentTermLabel,
        gradingSystem,
        targetScore: isNaN(parsedTarget) ? 3.85 : parsedTarget,
        currentScore: isNaN(parsedCurrent) ? 3.75 : parsedCurrent,
        targetGpa: isNaN(parsedTarget) ? 3.85 : parsedTarget,
        currentGpa: isNaN(parsedCurrent) ? 3.75 : parsedCurrent,
        gradingScale: gradingSystem === 'percentage' ? '100%' : gradingSystem === 'cgpa_10' ? '10.0' : '4.0',
        topicDifficultyPreference: topicDifficulty,
        learningGoals,
        dailyAvailabilityHours,
        weeklyAvailability,
        aiProvider,
        geminiModel,
        preferredLanguageCode,
        themePreference: draftThemePref,
        aiLearningPreferences: aiLearningPrefs,
        notificationPreferences: notifPrefs,
        privacyPreferences: privacyPrefs,
      });
      setThemePreference(draftThemePref);
      void loadAiMeta(false);
      showToast('success', 'Settings Saved', 'Your StudyOrbit AI profile and preferences are saved.');
    } catch (err: any) {
      showToast('error', 'Save Failed', err?.message || 'Unable to save settings.');
    } finally {
      setIsSaving(false);
    }
  };

  const handleCancel = () => {
    syncFromUser();
    setThemePreference(user?.themePreference || 'system');
    showToast('info', 'Changes Reverted', 'Restored your last saved configuration.');
  };

  const handleResetDefaults = async () => {
    const confirmed = window.confirm(
      'Reset AI learning defaults, notification switches, privacy toggles, and theme preference to defaults? Your enrolled subjects, syllabus, and account identity will stay untouched.'
    );
    if (!confirmed) return;
    setIsResetting(true);
    try {
      const updated = await profileApi.resetDefaults();
      setAiLearningPrefs(updated.ai_learning_preferences || DEFAULT_AI_LEARNING_PREFERENCES);
      setNotifPrefs(updated.notification_preferences || DEFAULT_NOTIFICATION_PREFERENCES);
      setPrivacyPrefs(updated.privacy_preferences || DEFAULT_PRIVACY_PREFERENCES);
      setDraftThemePref(updated.theme_preference || 'system');
      setThemePreference(updated.theme_preference || 'system');
      setPreferredLanguageCode(updated.preferred_language || 'en');
      setGeminiModel(updated.gemini_model || 'gemini-3.1-flash-lite-preview');
      showToast('success', 'Defaults Restored', 'Supported preference sections reset safely.');
    } catch (err: any) {
      showToast('error', 'Reset Failed', err?.message || 'Could not reset defaults.');
    } finally {
      setIsResetting(false);
    }
  };

  const approvedGeminiModels = useMemo(() => {
    const gemProv = aiMeta?.providers?.find((p) => p.provider_id === 'gemini');
    if (gemProv?.models?.length) return gemProv.models;
    return [
      {
        id: 'gemini-3.1-flash-lite-preview',
        display_name: 'Gemini 3.1 Flash Lite (Default)',
        tier: 'balanced',
        description: 'Fast, verified default Gemini model.',
        is_default: true,
      },
      {
        id: 'gemini-flash-lite-latest',
        display_name: 'Gemini Flash Lite Latest',
        tier: 'fast',
        description: 'Low-latency rolling Gemini Flash Lite model.',
        is_default: false,
      },
      {
        id: 'gemini-3-flash-preview',
        display_name: 'Gemini 3 Flash Preview',
        tier: 'reasoning',
        description: 'Higher-capacity model for complex derivations.',
        is_default: false,
      },
    ];
  }, [aiMeta]);

  const openaiProvider = aiMeta?.providers?.find((p) => p.provider_id === 'openai');

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-12">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="font-heading font-bold text-2xl sm:text-3xl text-slate-900 dark:text-white tracking-tight">
            Student Profile & Settings
          </h1>
          <p className="text-slate-500 dark:text-slate-400 mt-1 text-sm">
            Manage your academic standing, study schedule rhythm, AI Tutor defaults, security, and privacy.
          </p>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          {isDirty ? (
            <Badge variant="warning">Unsaved Changes</Badge>
          ) : (
            <Badge variant="success">All Changes Saved</Badge>
          )}
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={handleResetDefaults}
            isLoading={isResetting}
            className="text-xs"
          >
            <RotateCcw className="h-3.5 w-3.5 mr-1.5" />
            Reset Defaults
          </Button>
        </div>
      </div>

      {/* Mobile Section Selector */}
      <div className="lg:hidden space-y-2">
        <select
          aria-label="Settings Section"
          value={activeTab}
          onChange={(e) => setActiveTab(e.target.value as SettingsTabId)}
          className="w-full h-10 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 text-sm font-semibold text-slate-800 dark:text-slate-100"
        >
          {TABS.map((t) => (
            <option key={t.id} value={t.id}>
              {t.label}
            </option>
          ))}
        </select>
      </div>

      <div className="flex flex-col lg:flex-row gap-6 items-start">
        {/* Desktop Sticky Left Navigation */}
        <aside className="hidden lg:block w-64 shrink-0 sticky top-20">
          <Card className="p-2 space-y-1">
            {TABS.map((tab) => {
              const Icon = tab.icon;
              const active = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveTab(tab.id)}
                  className={`w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-xs font-semibold transition-all text-left ${
                    active
                      ? 'bg-indigo-600 text-white shadow-sm shadow-indigo-500/20'
                      : 'text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800/70'
                  }`}
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{tab.label}</span>
                </button>
              );
            })}
          </Card>
        </aside>

        {/* Main Active Tab Content */}
        <div className="flex-1 min-w-0 w-full space-y-6">
          {/* TAB 1: PERSONAL PROFILE */}
          {activeTab === 'profile' && (
            <Card className="p-4 sm:p-6 space-y-6">
              <CardHeader className="p-0 pb-3 border-b border-slate-100 dark:border-slate-800">
                <CardTitle className="text-base flex items-center gap-2">
                  <UserIcon className="h-4 w-4 text-indigo-500" />
                  Personal Profile & Photo
                </CardTitle>
                <CardDescription>
                  Synced live across the top bar, sidebar, dashboard, and AI Tutor workspace.
                </CardDescription>
              </CardHeader>

              <div className="flex flex-col sm:flex-row sm:items-center gap-5 p-4 rounded-2xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800">
                <div className="relative group self-start sm:self-center">
                  <UserAvatar name={fullName || user?.name} avatarUrl={user?.avatarUrl} size="2xl" showBorder />
                  <button
                    type="button"
                    onClick={() => fileInputRef.current?.click()}
                    className="absolute bottom-0 right-0 h-8 w-8 rounded-full bg-indigo-600 text-white flex items-center justify-center shadow-lg hover:bg-indigo-700"
                    title="Upload Profile Photo"
                  >
                    <Camera className="h-4 w-4" />
                  </button>
                </div>
                <div className="space-y-2 flex-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <h4 className="font-bold text-slate-900 dark:text-white">{fullName || user?.name}</h4>
                    <Badge variant="info" className="capitalize">
                      {user?.role || 'student'}
                    </Badge>
                    {user?.isEmailVerified ? (
                      <Badge variant="success">
                        <CheckCircle2 className="h-3 w-3 mr-1" /> Email Verified
                      </Badge>
                    ) : emailVerificationRequired ? (
                      <Badge variant="warning">Verification Pending</Badge>
                    ) : (
                      <Badge variant="info">
                        <ShieldCheck className="h-3 w-3 mr-1" /> Active Account
                      </Badge>
                    )}
                  </div>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    Accepted formats: JPG, PNG, or WebP up to 5 MB (magic-byte verified on server).
                  </p>
                  <div className="flex flex-wrap gap-2">
                    <input
                      ref={fileInputRef}
                      type="file"
                      accept="image/jpeg,image/png,image/webp"
                      onChange={handleAvatarUpload}
                      className="hidden"
                    />
                    <Button type="button" variant="primary" size="sm" onClick={() => fileInputRef.current?.click()} className="text-xs">
                      {user?.avatarUrl ? 'Replace Photo' : 'Upload Photo'}
                    </Button>
                    {user?.avatarUrl && (
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={handleRemoveAvatar}
                        className="text-xs text-rose-500 border-rose-200 dark:border-rose-900/50"
                      >
                        <Trash2 className="h-3.5 w-3.5 mr-1" /> Remove Photo
                      </Button>
                    )}
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    Full Name
                  </label>
                  <Input
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Enter your full name"
                    required
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    Account Email (Read-only)
                  </label>
                  <Input value={user?.email || ''} disabled className="opacity-75 cursor-not-allowed" />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Short Academic Bio ({bio.length}/600)
                </label>
                <textarea
                  rows={3}
                  maxLength={600}
                  value={bio}
                  onChange={(e) => setBio(e.target.value)}
                  placeholder="Share your study focus, core interests, or academic target..."
                  className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 p-3 text-sm text-slate-800 dark:text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
            </Card>
          )}

          {/* TAB 2: ACADEMIC PREFERENCES */}
          {activeTab === 'academic' && (
            <Card className="p-4 sm:p-6 space-y-5">
              <CardHeader className="p-0 pb-3 border-b border-slate-100 dark:border-slate-800">
                <CardTitle className="text-base flex items-center gap-2">
                  <GraduationCap className="h-4 w-4 text-indigo-500" />
                  Academic Standing, Grading Scale & Goals
                </CardTitle>
                <CardDescription>
                  Updates academic metadata across Dashboard, AI Tutor context, Syllabus Manager, and Analytics without resetting onboarding.
                </CardDescription>
              </CardHeader>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    University / Institution
                  </label>
                  <Input value={university} onChange={(e) => setUniversity(e.target.value)} placeholder="e.g. Tribhuvan University" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    Degree / Program
                  </label>
                  <Input value={degreeProgram} onChange={(e) => setDegreeProgram(e.target.value)} placeholder="e.g. B.Tech Engineering" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    Major / Specialization
                  </label>
                  <Input value={major} onChange={(e) => setMajor(e.target.value)} placeholder="e.g. Computer Science & AI" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    Program Duration (Years)
                  </label>
                  <Input
                    type="number"
                    min={1}
                    max={10}
                    value={programDurationYears}
                    onChange={(e) => setProgramDurationYears(Math.max(1, Math.min(10, Number(e.target.value) || 4)))}
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    Academic Structure
                  </label>
                  <select
                    value={academicSystem}
                    onChange={(e) => setAcademicSystem(e.target.value)}
                    className="w-full h-10 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 text-sm"
                  >
                    <option value="semester">Semester System</option>
                    <option value="annual">Annual / Year System</option>
                    <option value="trimester">Trimester System</option>
                    <option value="other">Other Structure</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    Academic Year
                  </label>
                  <select
                    value={academicYear}
                    onChange={(e) => setAcademicYear(e.target.value)}
                    className="w-full h-10 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 text-sm"
                  >
                    <option value="First Year">First Year</option>
                    <option value="Second Year">Second Year</option>
                    <option value="Third Year">Third Year</option>
                    <option value="Final Year">Final Year</option>
                    <option value="Postgraduate">Postgraduate</option>
                  </select>
                </div>

                {academicSystem === 'semester' && (
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">Current Semester</label>
                    <Input value={semester} onChange={(e) => setSemester(e.target.value)} />
                  </div>
                )}
                {academicSystem === 'trimester' && (
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">Current Trimester</label>
                    <Input value={trimester} onChange={(e) => setTrimester(e.target.value)} />
                  </div>
                )}
                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    Current Term Label
                  </label>
                  <Input
                    value={currentTermLabel}
                    onChange={(e) => setCurrentTermLabel(e.target.value)}
                    placeholder="e.g. Fall 2026 / 8th Sem"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    Topic Pacing Preference
                  </label>
                  <select
                    value={topicDifficulty}
                    onChange={(e) => setTopicDifficulty(e.target.value as any)}
                    className="w-full h-10 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 text-sm"
                  >
                    <option value="foundational">Foundational (Step-by-step Intuition)</option>
                    <option value="balanced">Balanced (Core + Application)</option>
                    <option value="rigorous">Rigorous (Deep Proofs & Derivations)</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    Grading Scale
                  </label>
                  <select
                    value={gradingSystem}
                    onChange={(e) => setGradingSystem(e.target.value)}
                    className="w-full h-10 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 text-sm"
                  >
                    <option value="gpa_4">4.0 GPA Scale</option>
                    <option value="cgpa_10">10.0 CGPA Scale</option>
                    <option value="percentage">Percentage (0–100%)</option>
                    <option value="custom">Custom Scale</option>
                  </select>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                      Current Score
                    </label>
                    <Input type="number" step="0.01" value={currentScore} onChange={(e) => setCurrentScore(e.target.value)} />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                      Target Score
                    </label>
                    <Input type="number" step="0.01" value={targetScore} onChange={(e) => setTargetScore(e.target.value)} />
                  </div>
                </div>
              </div>

              <div className="space-y-2 pt-2">
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                  Study Objectives & Academic Goals
                </label>
                <div className="flex flex-wrap gap-2">
                  {SUGGESTED_GOALS.map((goal) => {
                    const selected = learningGoals.includes(goal);
                    return (
                      <button
                        key={goal}
                        type="button"
                        onClick={() =>
                          setLearningGoals((prev) =>
                            prev.includes(goal) ? prev.filter((g) => g !== goal) : [...prev, goal]
                          )
                        }
                        className={`px-3 py-1.5 rounded-xl text-xs font-medium border transition-colors ${
                          selected
                            ? 'bg-indigo-600 text-white border-indigo-600'
                            : 'bg-slate-50 dark:bg-slate-900 border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300'
                        }`}
                      >
                        {selected ? '✓ ' : '+ '}
                        {goal}
                      </button>
                    );
                  })}
                </div>
              </div>
            </Card>
          )}

          {/* TAB 3: STUDY AVAILABILITY */}
          {activeTab === 'availability' && (
            <AvailabilitySettingsPanel
              dailyAvailabilityHours={dailyAvailabilityHours}
              setDailyAvailabilityHours={setDailyAvailabilityHours}
              weeklyAvailability={weeklyAvailability}
              setWeeklyAvailability={setWeeklyAvailability}
              onNavigate={onNavigate}
            />
          )}

          {/* TAB 4: AI LEARNING PREFERENCES */}
          {activeTab === 'ai_learning' && (
            <div className="space-y-6">
              {/* Server Provider Status & Active Model Transparency */}
              <Card className="p-4 sm:p-6 space-y-4">
                <CardHeader className="p-0 pb-3 border-b border-slate-100 dark:border-slate-800">
                  <div className="flex items-center justify-between flex-wrap gap-2">
                    <div>
                      <CardTitle className="text-base flex items-center gap-2">
                        <Cpu className="h-4 w-4 text-indigo-500" />
                        AI Provider Status & Administrator-Approved Models
                      </CardTitle>
                      <CardDescription>
                        Server-controlled credentials & model catalog. API keys remain strictly server-side.
                      </CardDescription>
                    </div>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => void loadAiMeta(true)}
                      isLoading={isRefreshingMeta}
                      className="text-xs"
                    >
                      <RefreshCw className="h-3.5 w-3.5 mr-1.5" /> Verify Live Status
                    </Button>
                  </div>
                </CardHeader>

                {aiMeta?.fallback_applied && aiMeta.fallback_notice && (
                  <div className="p-3 rounded-xl border border-amber-500/30 bg-amber-500/10 text-xs text-amber-800 dark:text-amber-300 flex items-start gap-2">
                    <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
                    <span>{aiMeta.fallback_notice}</span>
                  </div>
                )}

                <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
                  <div className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/50">
                    <span className="text-[10px] font-bold uppercase text-slate-400">Active Runtime Model</span>
                    <p className="font-mono font-bold text-indigo-600 dark:text-indigo-400 mt-0.5">
                      {aiMeta?.active_model || geminiModel}
                    </p>
                    <span className="text-[11px] text-slate-500">
                      Provider: {aiMeta?.active_provider || 'gemini'}
                    </span>
                  </div>
                  <div className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/50">
                    <span className="text-[10px] font-bold uppercase text-slate-400">Connectivity State</span>
                    <p className="font-semibold text-emerald-600 dark:text-emerald-400 mt-0.5 capitalize">
                      {aiMeta?.providers?.[0]?.status || 'configured'}
                    </p>
                    <span className="text-[11px] text-slate-500">
                      {aiMeta?.providers?.[0]?.detail || 'Google Gemini backend configured'}
                    </span>
                  </div>
                  <div className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/50">
                    <span className="text-[10px] font-bold uppercase text-slate-400">Document-Grounded Answers</span>
                    <p className="font-mono text-[11px] font-semibold text-slate-800 dark:text-slate-200 mt-0.5">
                      {aiMeta?.rag_retrieval_method || 'hybrid_fts_plus_cosine_embedding'}
                    </p>
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2">
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                      AI Provider
                    </label>
                    <select
                      value={aiProvider}
                      onChange={(e) => setAiProvider(e.target.value as 'gemini' | 'openai')}
                      className="w-full h-10 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 text-sm"
                    >
                      <option value="gemini">Google Gemini (Active)</option>
                      <option value="openai" disabled={!openaiProvider?.enabled}>
                        OpenAI GPT ({openaiProvider?.enabled ? 'Available' : 'Disabled on Server'})
                      </option>
                    </select>
                    {openaiProvider && !openaiProvider.enabled && (
                      <p className="text-[11px] text-slate-400 mt-1">{openaiProvider.detail}</p>
                    )}
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                      Approved Gemini Model Preference
                    </label>
                    <select
                      aria-label="Gemini Model Tier"
                      value={geminiModel}
                      onChange={(e) => setGeminiModel(e.target.value)}
                      className="w-full h-10 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 text-sm font-mono"
                    >
                      {approvedGeminiModels.map((m) => (
                        <option key={m.id} value={m.id}>
                          {m.display_name} ({m.id})
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
              </Card>

              {/* Pedagogical & Tutor Studio Defaults */}
              <Card className="p-4 sm:p-6 space-y-5">
                <CardHeader className="p-0 pb-3 border-b border-slate-100 dark:border-slate-800">
                  <CardTitle className="text-base flex items-center gap-2">
                    <Sparkles className="h-4 w-4 text-indigo-500" />
                    Default AI Tutor & Learning Studio Behavior
                  </CardTitle>
                  <CardDescription>
                    Saved to your account and applied automatically when opening new AI Tutor sessions.
                  </CardDescription>
                </CardHeader>

                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                      Preferred AI Language
                    </label>
                    <select
                      aria-label="Preferred Study Language"
                      value={preferredLanguageCode}
                      onChange={(e) => setPreferredLanguageCode(e.target.value as any)}
                      className="w-full h-10 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 text-xs"
                    >
                      <option value="en">English</option>
                      <option value="hi">Hindi (हिंदी)</option>
                      <option value="ne">Nepali (नेपाली)</option>
                      <option value="en_hi">English + Hindi</option>
                      <option value="en_ne">English + Nepali</option>
                    </select>
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                      Default Teaching Mode
                    </label>
                    <select
                      value={aiLearningPrefs.default_teaching_mode}
                      onChange={(e) =>
                        setAiLearningPrefs({ ...aiLearningPrefs, default_teaching_mode: e.target.value })
                      }
                      className="w-full h-10 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 text-xs"
                    >
                      <option value="concept_learning">Concept Learning</option>
                      <option value="beginner">Beginner Friendly</option>
                      <option value="examination">Examination Answer</option>
                      <option value="numerical">Numerical Solver</option>
                      <option value="programming">Programming / Code</option>
                      <option value="revision">Quick Revision</option>
                      <option value="socratic">Socratic Mentor</option>
                      <option value="viva">Viva Preparation</option>
                    </select>
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                      Default Answer Length
                    </label>
                    <select
                      value={aiLearningPrefs.default_answer_length}
                      onChange={(e) =>
                        setAiLearningPrefs({
                          ...aiLearningPrefs,
                          default_answer_length: e.target.value as 'concise' | 'balanced' | 'detailed',
                        })
                      }
                      className="w-full h-10 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 text-xs"
                    >
                      <option value="concise">Concise (Quick Focus)</option>
                      <option value="balanced">Balanced (Default)</option>
                      <option value="detailed">Detailed (In-Depth)</option>
                    </select>
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                      Default Source Mode
                    </label>
                    <select
                      value={aiLearningPrefs.default_source_mode}
                      onChange={(e) =>
                        setAiLearningPrefs({ ...aiLearningPrefs, default_source_mode: e.target.value })
                      }
                      className="w-full h-10 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 text-xs"
                    >
                      <option value="hybrid">My Documents + AI Knowledge</option>
                      <option value="my_documents">My Documents Only</option>
                      <option value="my_syllabus">My Syllabus</option>
                      <option value="general">General Knowledge</option>
                    </select>
                  </div>
                </div>

                <div className="max-w-xs">
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    Default Exam Marks Weightage
                  </label>
                  <select
                    value={aiLearningPrefs.default_exam_marks}
                    onChange={(e) =>
                      setAiLearningPrefs({ ...aiLearningPrefs, default_exam_marks: Number(e.target.value) })
                    }
                    className="w-full h-9 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 text-xs"
                  >
                    {[1, 2, 3, 5, 7, 8, 10, 15].map((m) => (
                      <option key={m} value={m}>
                        {m} Marks Answer Format
                      </option>
                    ))}
                  </select>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 pt-1">
                  {[
                    { key: 'include_diagrams' as const, label: 'Include Mermaid Diagrams by default' },
                    { key: 'include_examples' as const, label: 'Include Concrete Worked Examples' },
                    { key: 'include_formulas' as const, label: 'Highlight Key Formulas & Equations' },
                    { key: 'include_revision_summary' as const, label: 'Append Quick Revision Summary' },
                    { key: 'include_citations' as const, label: 'Show Document Citations & Sources' },
                    { key: 'use_personal_context' as const, label: 'Use Personal Academic Context' },
                  ].map((item) => (
                    <label
                      key={item.key}
                      className="flex items-center gap-2.5 p-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-900/40 text-xs cursor-pointer"
                    >
                      <input
                        type="checkbox"
                        checked={Boolean(aiLearningPrefs[item.key])}
                        onChange={(e) =>
                          setAiLearningPrefs({ ...aiLearningPrefs, [item.key]: e.target.checked })
                        }
                        className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                      />
                      <span className="text-slate-700 dark:text-slate-200">{item.label}</span>
                    </label>
                  ))}
                </div>
              </Card>
            </div>
          )}

          {/* TAB 5: NOTIFICATIONS */}
          {activeTab === 'notifications' && (
            <Card className="p-4 sm:p-6 space-y-4">
              <CardHeader className="p-0 pb-3 border-b border-slate-100 dark:border-slate-800">
                <CardTitle className="text-base flex items-center gap-2">
                  <Bell className="h-4 w-4 text-indigo-500" />
                  Study Notifications & Planner Alerts
                </CardTitle>
                <CardDescription>
                  Control real in-app scheduling alerts generated by self-healing and revision schedules.
                </CardDescription>
              </CardHeader>

              <div className="space-y-3">
                {[
                  {
                    key: 'in_app_notifications' as const,
                    title: 'In-App Notification Center',
                    desc: 'Display live reminders and rescheduling updates in the top navigation bell.',
                  },
                  {
                    key: 'study_session_reminders' as const,
                    title: 'Study Session Alerts',
                    desc: 'Highlight upcoming planned sessions from your active timetable.',
                  },
                  {
                    key: 'missed_session_alerts' as const,
                    title: 'Missed Session Alerts',
                    desc: 'Notify when scheduled sessions pass unfinished in your timezone.',
                  },
                  {
                    key: 'rescheduling_proposals' as const,
                    title: 'Self-Healing Rescheduling Proposals',
                    desc: 'Alert when new conflict-free catch-up proposals await your approval.',
                  },
                  {
                    key: 'exam_countdown_alerts' as const,
                    title: 'Upcoming Exam Countdowns',
                    desc: 'Prioritize alerts as enrolled subject examination dates approach.',
                  },
                  {
                    key: 'revision_reminders' as const,
                    title: 'Spaced Revision & Flashcard Reminders',
                    desc: 'Show prompts for scheduled spaced-repetition revision intervals.',
                  },
                ].map((n) => (
                  <label
                    key={n.key}
                    className="flex items-start justify-between gap-4 p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-900/40 cursor-pointer"
                  >
                    <div>
                      <p className="text-xs font-semibold text-slate-800 dark:text-slate-200">{n.title}</p>
                      <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">{n.desc}</p>
                    </div>
                    <input
                      type="checkbox"
                      checked={Boolean(notifPrefs[n.key])}
                      onChange={(e) => setNotifPrefs({ ...notifPrefs, [n.key]: e.target.checked })}
                      className="mt-1 h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                    />
                  </label>
                ))}

                <div className="flex items-start justify-between gap-4 p-3 rounded-xl border border-dashed border-slate-300 dark:border-slate-700 opacity-75">
                  <div>
                    <p className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                      External Email Digest Notifications
                    </p>
                    <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
                      Unavailable right now: external SMTP email delivery is disabled in local development mode.
                    </p>
                  </div>
                  <Badge variant="warning">Unavailable</Badge>
                </div>
              </div>
            </Card>
          )}

          {/* TAB 6: ACCOUNT & SECURITY */}
          {activeTab === 'security' && (
            <AccountSecurityPanel
              email={user?.email || ''}
              isEmailVerified={Boolean(user?.isEmailVerified)}
              emailVerificationRequired={emailVerificationRequired}
            />
          )}

          {/* TAB 7: APPEARANCE */}
          {activeTab === 'appearance' && (
            <Card className="p-4 sm:p-6 space-y-5">
              <CardHeader className="p-0 pb-3 border-b border-slate-100 dark:border-slate-800">
                <CardTitle className="text-base flex items-center gap-2">
                  <Palette className="h-4 w-4 text-indigo-500" />
                  Interface Appearance & Theme Mode
                </CardTitle>
                <CardDescription>
                  Choose Light, High-Contrast Dark, or automatic OS System Default with instant preview and persisted storage.
                </CardDescription>
              </CardHeader>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                {(
                  [
                    {
                      id: 'light',
                      label: 'Clean Light',
                      desc: 'Bright crisp surface optimized for daytime reading.',
                      icon: Sun,
                    },
                    {
                      id: 'dark',
                      label: 'High-Contrast Dark',
                      desc: 'Deep slate (#0F172A) easy on the eyes for late-night study.',
                      icon: Moon,
                    },
                    {
                      id: 'system',
                      label: 'System Default',
                      desc: 'Matches your operating system light/dark schedule live.',
                      icon: Monitor,
                    },
                  ] as const
                ).map((opt) => {
                  const Icon = opt.icon;
                  const selected = draftThemePref === opt.id;
                  return (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => {
                        setDraftThemePref(opt.id);
                        setThemePreference(opt.id);
                      }}
                      className={`p-4 rounded-2xl border text-left transition-all ${
                        selected
                          ? 'border-indigo-600 bg-indigo-500/10 ring-2 ring-indigo-500/30'
                          : 'border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-900/40 hover:border-indigo-400'
                      }`}
                    >
                      <div className="flex items-center justify-between mb-2">
                        <Icon className={`h-5 w-5 ${selected ? 'text-indigo-500' : 'text-slate-400'}`} />
                        {selected && <Badge variant="info">Selected</Badge>}
                      </div>
                      <h4 className="font-bold text-sm text-slate-900 dark:text-white">{opt.label}</h4>
                      <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">{opt.desc}</p>
                    </button>
                  );
                })}
              </div>
            </Card>
          )}

          {/* TAB 8: PRIVACY & DATA */}
          {activeTab === 'privacy' && (
            <PrivacyDataPanel privacyPrefs={privacyPrefs} setPrivacyPrefs={setPrivacyPrefs} />
          )}

          {/* Sticky Bottom Save / Cancel Action Bar (shown on profile-persisted tabs) */}
          {activeTab !== 'security' && (
            <div className="flex items-center justify-between flex-wrap gap-3 pt-4 border-t border-slate-200 dark:border-slate-800">
              <div className="text-xs text-slate-500 dark:text-slate-400">
                {isDirty
                  ? 'You have unsaved preference changes.'
                  : 'All preferences are up to date with your saved profile.'}
              </div>
              <div className="flex items-center gap-3">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleCancel}
                  disabled={!isDirty || isSaving}
                  className="text-xs font-semibold"
                >
                  Cancel
                </Button>
                <Button
                  type="button"
                  variant="primary"
                  size="sm"
                  onClick={() => void handleSave()}
                  disabled={!isDirty || isSaving}
                  isLoading={isSaving}
                  className="font-bold text-xs"
                >
                  <Save className="h-3.5 w-3.5 mr-1.5" />
                  Save Changes
                </Button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
