import React, { useEffect, useMemo, useState } from 'react';
import {
  Calendar,
  Clock,
  TrendingUp,
  BookOpen,
  MessageSquare,
  FileText,
  Sparkles,
  Mic,
  Layers,
  Award,
  ArrowRight,
  RotateCcw,
  Network,
  Flame,
  Timer,
} from 'lucide-react';
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { useAuth } from '../context/AuthContext';
import { profileApi, StudentProfileData } from '../api/profile';
import { plannerApi, PlannerDashboardSummary } from '../api/planner';
import { tutorApi, ConversationData } from '../api/tutor';
import { documentsApi, DocumentData } from '../api/documents';
import { learningApi, FlashcardDeckData } from '../api/learning';
import { assessmentsApi, AssessmentAnalyticsData } from '../api/assessments';
import { learningTwinApi, StudentLearningTwinData } from '../api/learningTwin';
import type { NavPageId } from '../components/layout/CollapsibleSidebar';

interface DashboardPageProps {
  onNavigate: (page: NavPageId) => void;
}

export const DashboardPage: React.FC<DashboardPageProps> = ({ onNavigate }) => {
  const { user } = useAuth();
  const [profile, setProfile] = useState<StudentProfileData | null>(null);
  const [plannerSummary, setPlannerSummary] = useState<PlannerDashboardSummary | null>(null);
  const [conversations, setConversations] = useState<ConversationData[]>([]);
  const [documents, setDocuments] = useState<DocumentData[]>([]);
  const [flashcardDecks, setFlashcardDecks] = useState<FlashcardDeckData[]>([]);
  const [assessmentAnalytics, setAssessmentAnalytics] = useState<AssessmentAnalyticsData | null>(null);
  const [learningTwin, setLearningTwin] = useState<StudentLearningTwinData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let isMounted = true;
    async function loadDashboardData() {
      setLoading(true);
      try {
        const [profRes, planRes, convRes, docRes, deckRes, assessRes, twinRes] = await Promise.all([
          profileApi.getProfile().catch(() => null),
          plannerApi.getDashboard().catch(() => null),
          tutorApi.listConversations().catch(() => []),
          documentsApi.getDocuments().catch(() => []),
          learningApi.listDecks().catch(() => []),
          assessmentsApi.getAnalytics().catch(() => null),
          learningTwinApi.getTwin().catch(() => null),
        ]);
        if (!isMounted) return;
        setProfile(profRes);
        setPlannerSummary(planRes);
        setConversations(Array.isArray(convRes) ? convRes : []);
        setDocuments(Array.isArray(docRes) ? docRes : []);
        setFlashcardDecks(Array.isArray(deckRes) ? deckRes : []);
        setAssessmentAnalytics(assessRes);
        setLearningTwin(twinRes);
      } finally {
        if (isMounted) setLoading(false);
      }
    }
    void loadDashboardData();
    return () => {
      isMounted = false;
    };
  }, []);

  const enrolledSubjects = profile?.subjects || [];
  const dailyTargetHours = profile?.daily_available_hours ?? user?.dailyAvailabilityHours ?? 0;
  const courseName = profile?.course || user?.major || 'Academic Program';
  const universityName = profile?.university || user?.university || '';
  const academicSystem = profile?.academic_system || user?.academicSystem || 'semester';
  const academicTerm =
    academicSystem === 'annual'
      ? profile?.academic_year || user?.academicYear || 'Annual System'
      : academicSystem === 'trimester'
      ? `${profile?.academic_year || user?.academicYear || ''} • ${profile?.trimester || user?.trimester || 'Trimester'}`
      : profile?.semester || user?.semester || 'Current Semester';

  const todaySessions = plannerSummary?.today_sessions || [];
  const plannedTodayMins = plannerSummary?.planned_today_minutes ?? 0;
  const actualTodayMins = plannerSummary?.actual_today_minutes ?? 0;
  const upcomingRevisions = plannerSummary?.upcoming_revisions || [];
  const recentAttempts = assessmentAnalytics?.recent_attempts || [];
  const completedAssessmentsCount =
    (assessmentAnalytics?.completed_quizzes ?? 0) +
    (assessmentAnalytics?.completed_mock_exams ?? 0);

  const dueFlashcardsCount = useMemo(
    () =>
      flashcardDecks.reduce((acc, deck) => {
        const due = typeof (deck as any).due_cards_count === 'number' ? (deck as any).due_cards_count : 0;
        return acc + due;
      }, 0),
    [flashcardDecks]
  );

  const upcomingExams = useMemo(() => {
    if (plannerSummary?.upcoming_exams && plannerSummary.upcoming_exams.length > 0) {
      return plannerSummary.upcoming_exams.slice(0, 4).map((ex) => ({
        id: `plan_ex_${ex.id}`,
        code: ex.subject_code || 'EXAM',
        name: `${ex.subject_name ? `${ex.subject_name} — ` : ''}${ex.title}`,
        date: ex.exam_date || '',
        daysRemaining: ex.days_remaining ?? null,
        countdownLabel: ex.countdown_label,
      }));
    }
    return enrolledSubjects
      .filter((s) => s.exam_date)
      .map((s) => {
        const examTime = new Date(s.exam_date!).getTime();
        if (Number.isNaN(examTime)) return null;
        const daysRemaining = Math.max(0, Math.ceil((examTime - Date.now()) / (1000 * 60 * 60 * 24)));
        return {
          id: `sub_ex_${s.code}`,
          code: s.code,
          name: s.name,
          date: s.exam_date!,
          daysRemaining,
          countdownLabel: `${daysRemaining} days left`,
        };
      })
      .filter((item): item is NonNullable<typeof item> => item !== null)
      .sort((a, b) => (a.daysRemaining ?? 999) - (b.daysRemaining ?? 999))
      .slice(0, 4);
  }, [plannerSummary?.upcoming_exams, enrolledSubjects]);

  const quickActions: Array<{ label: string; page: NavPageId; icon: React.FC<{ className?: string }> }> = [
    { label: 'Ask AI Tutor', page: 'tutor', icon: MessageSquare },
    { label: 'Generate Study Plan', page: 'planner', icon: Calendar },
    { label: 'Explore Knowledge Graph', page: 'graph', icon: Network },
    { label: 'Prepare for Exam', page: 'survival', icon: Flame },
    { label: 'Start Focus Session', page: 'timer', icon: Timer },
    { label: 'Start Quiz', page: 'quiz', icon: Award },
    { label: 'Start Viva', page: 'viva', icon: Mic },
    { label: 'Review Flashcards', page: 'learning-studio', icon: Layers },
  ];

  return (
    <div className="space-y-6 animate-in fade-in duration-300">
      {/* Welcome Banner (High contrast in both Light and Dark modes) */}
      <Card className="p-6 sm:p-7 border-indigo-200 dark:border-indigo-900/60 bg-white dark:bg-[#1E293B]">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-bold text-indigo-600 dark:text-indigo-400 uppercase tracking-wider">
                Student Dashboard
              </span>
              {enrolledSubjects.length > 0 && (
                <Badge variant="secondary" size="sm">
                  {enrolledSubjects.length} Enrolled {enrolledSubjects.length === 1 ? 'Subject' : 'Subjects'}
                </Badge>
              )}
            </div>
            <h1 className="font-heading text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white">
              Welcome back, {user?.name || 'Student'}!
            </h1>
            <p className="text-xs sm:text-sm text-slate-600 dark:text-slate-300 max-w-2xl">
              {courseName}
              {universityName ? ` • ${universityName}` : ''} • {academicTerm}
              {dailyTargetHours > 0 ? ` • ${dailyTargetHours}h daily study goal` : ''}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button variant="primary" size="sm" onClick={() => onNavigate('planner')}>
              <Calendar className="h-3.5 w-3.5 mr-1.5" /> Study Planner
            </Button>
            <Button variant="secondary" size="sm" onClick={() => onNavigate('timer')}>
              <Clock className="h-3.5 w-3.5 mr-1.5 text-white" /> Focus Timer
            </Button>
          </div>
        </div>

        {/* Quick Actions Strip */}
        <div className="mt-5 pt-4 border-t border-slate-200 dark:border-slate-800 flex flex-wrap gap-2">
          {quickActions.map((act) => {
            const Icon = act.icon;
            return (
              <Button
                key={act.label}
                variant="outline"
                size="sm"
                onClick={() => onNavigate(act.page)}
                className="text-xs"
              >
                <Icon className="h-3.5 w-3.5 mr-1.5 text-indigo-500" />
                {act.label}
              </Button>
            );
          })}
        </div>
      </Card>

      {/* Genuine Summary Metric Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <Card className="p-4 sm:p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">
              Today&apos;s Study Progress
            </span>
            <Clock className="h-4 w-4 text-indigo-500" />
          </div>
          <p className="text-xl sm:text-2xl font-extrabold text-slate-900 dark:text-white mt-2">
            {actualTodayMins} / {plannedTodayMins}m
          </p>
          {plannedTodayMins > 0 && (
            <div className="mt-2 h-1.5 w-full rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
              <div
                className="h-full rounded-full bg-indigo-600 transition-all"
                style={{ width: `${Math.min(100, Math.round((actualTodayMins / plannedTodayMins) * 100))}%` }}
              />
            </div>
          )}
          <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1.5">
            {todaySessions.length} scheduled {todaySessions.length === 1 ? 'session' : 'sessions'} today
            {learningTwin?.consistency?.current_streak_days
              ? ` • ${learningTwin.consistency.current_streak_days}d streak`
              : ''}
          </p>
        </Card>

        <Card className="p-4 sm:p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">
              My Subjects
            </span>
            <BookOpen className="h-4 w-4 text-violet-500" />
          </div>
          <p className="text-xl sm:text-2xl font-extrabold text-slate-900 dark:text-white mt-2">
            {enrolledSubjects.length}
          </p>
          <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
            {enrolledSubjects.length > 0 ? 'Active courses in your term' : 'Add subjects to start planning'}
          </p>
        </Card>

        <Card className="p-4 sm:p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">
              Flashcards & Revisions
            </span>
            <RotateCcw className="h-4 w-4 text-emerald-500" />
          </div>
          <p className="text-xl sm:text-2xl font-extrabold text-slate-900 dark:text-white mt-2">
            {dueFlashcardsCount + upcomingRevisions.length}
          </p>
          <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
            {flashcardDecks.length} flashcard {flashcardDecks.length === 1 ? 'deck' : 'decks'} • {upcomingRevisions.length} revisions
          </p>
        </Card>

        <Card className="p-4 sm:p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">
              Assessments Completed
            </span>
            <TrendingUp className="h-4 w-4 text-amber-500" />
          </div>
          <p className="text-xl sm:text-2xl font-extrabold text-slate-900 dark:text-white mt-2">
            {completedAssessmentsCount}
          </p>
          <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
            {assessmentAnalytics &&
            !assessmentAnalytics.insufficient_data &&
            assessmentAnalytics.average_objective_percent !== null &&
            assessmentAnalytics.average_objective_percent !== undefined
              ? `Avg objective: ${assessmentAnalytics.average_objective_percent}%`
              : 'Complete a quiz to track scores'}
          </p>
        </Card>
      </div>

      {/* Primary Row: Today's Study Plan & Upcoming Examinations */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <div>
              <CardTitle className="text-base">Today&apos;s Study Plan</CardTitle>
              <CardDescription>
                {plannerSummary?.active_plan
                  ? `Active plan: ${plannerSummary.active_plan.title}`
                  : 'Scheduled sessions for today'}
              </CardDescription>
            </div>
            <button
              type="button"
              onClick={() => onNavigate('planner')}
              className="text-xs text-indigo-600 dark:text-indigo-400 hover:underline font-semibold"
            >
              Open Planner &rarr;
            </button>
          </CardHeader>
          <CardContent className="pt-3 space-y-2.5">
            {loading ? (
              <p className="text-xs text-slate-400 py-8 text-center">Loading today&apos;s schedule...</p>
            ) : todaySessions.length === 0 ? (
              <div className="p-6 rounded-xl border border-dashed border-slate-200 dark:border-slate-800 text-center space-y-2.5 bg-slate-50/60 dark:bg-slate-900/30">
                <Calendar className="h-7 w-7 text-slate-400 mx-auto" />
                <p className="text-xs font-semibold text-slate-700 dark:text-slate-200">
                  Create a personalized study plan to get started.
                </p>
                <p className="text-[11px] text-slate-500 dark:text-slate-400 max-w-sm mx-auto">
                  Generate conflict-free daily sessions tailored to your enrolled courses and weekly study availability.
                </p>
                <Button variant="primary" size="sm" onClick={() => onNavigate('planner')}>
                  Generate Study Plan <ArrowRight className="h-3.5 w-3.5 ml-1" />
                </Button>
              </div>
            ) : (
              todaySessions.slice(0, 5).map((sess) => (
                <div
                  key={sess.id}
                  className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2 bg-slate-50/50 dark:bg-slate-900/40"
                >
                  <div className="min-w-0">
                    <p className="text-xs font-bold text-slate-900 dark:text-white truncate">
                      {sess.title}
                    </p>
                    <p className="text-[11px] text-slate-500">
                      {sess.start_time} – {sess.end_time} ({sess.planned_duration_minutes} min)
                      {sess.subject_name ? ` • ${sess.subject_name}` : ''}
                    </p>
                  </div>
                  <Badge
                    variant={
                      sess.status === 'completed'
                        ? 'success'
                        : sess.status === 'missed'
                        ? 'destructive'
                        : 'outline'
                    }
                    size="sm"
                  >
                    {sess.status.replace('_', ' ')}
                  </Badge>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <div>
              <CardTitle className="text-base">Upcoming Examinations</CardTitle>
              <CardDescription>Countdowns from your subjects & planner</CardDescription>
            </div>
            <button
              type="button"
              onClick={() => onNavigate('subjects')}
              className="text-xs text-indigo-600 dark:text-indigo-400 hover:underline font-semibold"
            >
              Subjects &rarr;
            </button>
          </CardHeader>
          <CardContent className="space-y-2.5 pt-3">
            {upcomingExams.length > 0 ? (
              upcomingExams.map((exam) => (
                <div
                  key={exam.id}
                  className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/40 flex items-center justify-between gap-2"
                >
                  <div className="min-w-0">
                    <span className="font-mono text-[11px] font-bold text-indigo-600 dark:text-indigo-400">
                      {exam.code}
                    </span>
                    <p className="text-xs font-semibold text-slate-900 dark:text-white truncate">
                      {exam.name}
                    </p>
                    {exam.date && <p className="text-[11px] text-slate-400">{exam.date}</p>}
                  </div>
                  <Badge
                    variant={
                      exam.daysRemaining !== null && exam.daysRemaining <= 7
                        ? 'destructive'
                        : exam.daysRemaining !== null && exam.daysRemaining <= 21
                        ? 'warning'
                        : 'default'
                    }
                    size="sm"
                  >
                    {exam.countdownLabel}
                  </Badge>
                </div>
              ))
            ) : (
              <div className="py-8 text-center space-y-2">
                <Calendar className="h-7 w-7 text-slate-400 mx-auto" />
                <p className="text-xs font-medium text-slate-500">No upcoming exam dates set.</p>
                <Button variant="outline" size="sm" onClick={() => onNavigate('subjects')}>
                  Add Exam Dates
                </Button>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Secondary Row: Recent AI Conversations, Recent Documents, Revisions & Recent Results */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {/* Recent AI Conversations */}
        <Card className="p-5 flex flex-col justify-between gap-4">
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="font-heading font-bold text-sm text-slate-900 dark:text-white flex items-center gap-2">
                <MessageSquare className="h-4 w-4 text-indigo-500" /> Recent AI Conversations
              </h3>
              <button
                type="button"
                onClick={() => onNavigate('tutor')}
                className="text-xs text-indigo-600 dark:text-indigo-400 hover:underline font-semibold"
              >
                Open Tutor
              </button>
            </div>
            {conversations.length === 0 ? (
              <div className="py-6 text-center space-y-2">
                <p className="text-xs text-slate-500">Ask your first question to your AI Tutor.</p>
                <Button variant="secondary" size="sm" onClick={() => onNavigate('tutor')}>
                  Ask AI Tutor
                </Button>
              </div>
            ) : (
              <div className="space-y-2">
                {conversations.slice(0, 3).map((c) => (
                  <button
                    key={c.id}
                    type="button"
                    onClick={() => onNavigate('tutor')}
                    className="w-full text-left p-2.5 rounded-xl border border-slate-200 dark:border-slate-800 hover:border-indigo-400 transition text-xs"
                  >
                    <p className="font-semibold text-slate-900 dark:text-white truncate">{c.title}</p>
                    <p className="text-[11px] text-slate-500 capitalize">
                      {c.teaching_mode.replace('_', ' ')} • {c.preferred_language.toUpperCase()}
                    </p>
                  </button>
                ))}
              </div>
            )}
          </div>
        </Card>

        {/* Recent Documents */}
        <Card className="p-5 flex flex-col justify-between gap-4">
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="font-heading font-bold text-sm text-slate-900 dark:text-white flex items-center gap-2">
                <FileText className="h-4 w-4 text-violet-500" /> Recent Documents
              </h3>
              <button
                type="button"
                onClick={() => onNavigate('documents')}
                className="text-xs text-indigo-600 dark:text-indigo-400 hover:underline font-semibold"
              >
                Library
              </button>
            </div>
            {documents.length === 0 ? (
              <div className="py-6 text-center space-y-2">
                <p className="text-xs text-slate-500">No study documents uploaded yet.</p>
                <Button variant="secondary" size="sm" onClick={() => onNavigate('documents')}>
                  Upload Syllabus or Notes
                </Button>
              </div>
            ) : (
              <div className="space-y-2">
                {documents.slice(0, 3).map((d) => (
                  <button
                    key={d.id}
                    type="button"
                    onClick={() => onNavigate('documents')}
                    className="w-full text-left p-2.5 rounded-xl border border-slate-200 dark:border-slate-800 hover:border-indigo-400 transition text-xs flex items-center justify-between gap-2"
                  >
                    <span className="font-semibold text-slate-900 dark:text-white truncate">{d.filename}</span>
                    <Badge variant={d.indexing_status === 'completed' ? 'success' : 'outline'} size="sm">
                      {d.indexing_status === 'completed' ? 'Ready' : d.status}
                    </Badge>
                  </button>
                ))}
              </div>
            )}
          </div>
        </Card>

        {/* Upcoming Revisions & Recent Assessments */}
        <Card className="p-5 flex flex-col justify-between gap-4">
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="font-heading font-bold text-sm text-slate-900 dark:text-white flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-emerald-500" /> Recent Assessment Results
              </h3>
              <button
                type="button"
                onClick={() => onNavigate('quiz')}
                className="text-xs text-indigo-600 dark:text-indigo-400 hover:underline font-semibold"
              >
                All Quizzes
              </button>
            </div>
            {recentAttempts.length === 0 ? (
              <div className="py-6 text-center space-y-2">
                <p className="text-xs text-slate-500">Start a practice quiz to track your progress.</p>
                <Button variant="secondary" size="sm" onClick={() => onNavigate('quiz')}>
                  Start Quiz
                </Button>
              </div>
            ) : (
              <div className="space-y-2">
                {recentAttempts.slice(0, 3).map((att) => (
                  <div
                    key={att.attempt_id}
                    className="p-2.5 rounded-xl border border-slate-200 dark:border-slate-800 text-xs flex items-center justify-between gap-2"
                  >
                    <div className="min-w-0">
                      <p className="font-semibold text-slate-900 dark:text-white truncate">{att.title}</p>
                      <p className="text-[11px] text-slate-500 capitalize">{att.mode.replace('_', ' ')}</p>
                    </div>
                    <Badge variant={att.status === 'in_progress' ? 'warning' : 'success'} size="sm">
                      {att.status === 'in_progress' ? 'In Progress' : `${att.score_percent}%`}
                    </Badge>
                  </div>
                ))}
              </div>
            )}
          </div>
        </Card>
      </div>

      {/* Concise Digital Learning Twin Highlights */}
      {learningTwin && (
        <Card className="p-5 flex flex-col md:flex-row md:items-center justify-between gap-4 border-indigo-200 dark:border-indigo-900/50 bg-indigo-50/40 dark:bg-indigo-950/20">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="font-heading font-bold text-sm text-slate-900 dark:text-white">
                Digital Learning Twin Highlights
              </h3>
              <Badge variant="outline" size="sm">
                {learningTwin.readiness?.readiness_indicator !== null &&
                learningTwin.readiness?.readiness_indicator !== undefined
                  ? `Preparation Indicator: ${learningTwin.readiness.readiness_indicator}%`
                  : learningTwin.readiness?.label || 'Not enough data'}
              </Badge>
              {learningTwin.due_revisions_count > 0 && (
                <Badge variant="warning" size="sm">
                  {learningTwin.due_revisions_count} revisions due
                </Badge>
              )}
            </div>
            <p className="text-xs text-slate-600 dark:text-slate-300">
              {learningTwin.recommendations?.[0]
                ? `Recommended next step: ${learningTwin.recommendations[0].title} — ${learningTwin.recommendations[0].supporting_evidence}`
                : learningTwin.empty_state_message ||
                  `Current streak: ${learningTwin.consistency?.current_streak_days ?? 0} day(s) • ${learningTwin.evidence_count} evidence points recorded.`}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <Button variant="outline" size="sm" onClick={() => onNavigate('analytics')}>
              Analytics
            </Button>
            <Button variant="primary" size="sm" onClick={() => onNavigate('twin')}>
              Open Learning Twin <ArrowRight className="h-3.5 w-3.5 ml-1" />
            </Button>
          </div>
        </Card>
      )}
    </div>
  );
};
