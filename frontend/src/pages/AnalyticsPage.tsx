import React, { useEffect, useState } from 'react';
import {
  BarChart3,
  TrendingUp,
  Clock,
  BookOpen,
  Award,
  Mic,
  Download,
  Zap,
  Flame,
} from 'lucide-react';
import {
  BarChart,
  Bar,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
  Legend,
} from 'recharts';
import { Card, CardHeader, CardTitle, CardDescription } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { profileApi, StudentProfileData } from '../api/profile';
import { assessmentsApi, AssessmentAnalyticsData } from '../api/assessments';
import { plannerApi, PlannerDashboardSummary } from '../api/planner';
import { learningTwinApi, LearningAnalyticsData } from '../api/learningTwin';
import type { NavPageId } from '../components/layout/CollapsibleSidebar';

interface AnalyticsPageProps {
  onNavigate?: (page: NavPageId) => void;
}

type RangeKey = 'today' | '7d' | '30d' | 'term' | 'custom';

export const AnalyticsPage: React.FC<AnalyticsPageProps> = ({ onNavigate }) => {
  const { user } = useAuth();
  const { showToast } = useToast();
  const [profile, setProfile] = useState<StudentProfileData | null>(null);
  const [assessStats, setAssessStats] = useState<AssessmentAnalyticsData | null>(null);
  const [plannerStats, setPlannerStats] = useState<PlannerDashboardSummary | null>(null);
  const [analytics, setAnalytics] = useState<LearningAnalyticsData | null>(null);

  const [rangeKey, setRangeKey] = useState<RangeKey>('30d');
  const [customStart, setCustomStart] = useState('');
  const [customEnd, setCustomEnd] = useState('');
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState(false);

  const loadAnalytics = async (
    targetRange: RangeKey = rangeKey,
    cStart: string = customStart,
    cEnd: string = customEnd
  ) => {
    setLoading(true);
    try {
      const [prof, an, plan, twinAn] = await Promise.all([
        profileApi.getProfile().catch(() => null),
        assessmentsApi.getAnalytics().catch(() => null),
        plannerApi.getDashboard().catch(() => null),
        learningTwinApi
          .getAnalytics({
            range_key: targetRange,
            start_date: targetRange === 'custom' && cStart ? cStart : undefined,
            end_date: targetRange === 'custom' && cEnd ? cEnd : undefined,
          })
          .catch(() => null),
      ]);
      setProfile(prof);
      setAssessStats(an);
      setPlannerStats(plan);
      setAnalytics(twinAn);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadAnalytics('30d');
  }, []);

  const handleRangeChange = (next: RangeKey) => {
    setRangeKey(next);
    if (next !== 'custom') {
      void loadAnalytics(next);
    }
  };

  const handleExportPdf = async () => {
    setExporting(true);
    try {
      const safeKey = rangeKey === 'custom' ? '30d' : rangeKey;
      const exp = await learningTwinApi.exportPdf('comprehensive', safeKey);
      await learningTwinApi.downloadExportBlob(exp.export_id, exp.filename);
      showToast('success', 'Report Downloaded', 'Your Learning Analytics PDF report is ready.');
    } catch (err: any) {
      showToast('error', 'Export Failed', err?.message || 'Unable to generate PDF report.');
    } finally {
      setExporting(false);
    }
  };

  const targetGpa = profile?.target_gpa ?? user?.targetGpa ?? 0;
  const dailyTargetHours = profile?.daily_available_hours ?? user?.dailyAvailabilityHours ?? 0;

  const subjectPerfData = (assessStats?.subject_performance || []).map((s) => ({
    name: s.subject_name,
    score: s.average_score,
  }));

  const dailyStudySeries = (analytics?.daily_planned_vs_actual_series || []).filter(
    (d) => d.planned_minutes > 0 || d.actual_minutes > 0
  );
  const subjectDistSeries = analytics?.subject_study_distribution || [];
  const assessTrendSeries = analytics?.assessment_trend_series || [];
  const topicStatesSeries = analytics?.topic_state_breakdown || [];
  const syllabusSeries = analytics?.syllabus_coverage_series || [];
  const flashcardSeries = (analytics?.flashcard_recall_series || []).filter((r) => r.count > 0);
  const revisionSeries = (analytics?.revision_completion_series || []).filter((r) => r.count > 0);
  const consistencyCalendar = analytics?.consistency_calendar_30d || [];

  const todayMins = analytics?.daily_study_minutes ?? plannerStats?.actual_today_minutes ?? 0;
  const avgQuizPct =
    analytics?.objective_average_percent ??
    (assessStats && !assessStats.insufficient_data ? assessStats.average_objective_percent : null);
  const vivaCount = analytics?.viva_sessions_count ?? assessStats?.completed_viva_sessions ?? 0;
  const vivaAvgPct =
    analytics?.ai_estimated_viva_average_percent ??
    (assessStats && assessStats.completed_viva_sessions > 0 ? assessStats.viva_average_percent : null);

  return (
    <div className="space-y-6 animate-in fade-in duration-300">
      {/* Header & Date Filters */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between pb-4 border-b border-slate-200 dark:border-slate-800 gap-4">
        <div>
          <h1 className="font-heading text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <BarChart3 className="h-6 w-6 text-indigo-500" />
            Learning Analytics
          </h1>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
            Review real study progress, subject workload, quiz performance, and oral viva history.
            {analytics?.timezone ? ` (${analytics.timezone})` : ''}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" size="sm" onClick={handleExportPdf} disabled={exporting}>
            <Download className="h-3.5 w-3.5 mr-1.5" />
            {exporting ? 'Exporting...' : 'PDF Report'}
          </Button>
          {onNavigate && (
            <>
              <Button variant="outline" size="sm" onClick={() => onNavigate('twin')}>
                <Zap className="h-3.5 w-3.5 mr-1.5 text-indigo-500" /> Digital Learning Twin
              </Button>
              <Button variant="secondary" size="sm" onClick={() => onNavigate('quiz')}>
                <Award className="h-3.5 w-3.5 mr-1.5" /> Quiz & Exam Insights
              </Button>
            </>
          )}
        </div>
      </div>

      {/* Date Range Filter Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5 p-1 rounded-xl bg-slate-100 dark:bg-slate-800/80">
          {(
            [
              { id: 'today', label: 'Today' },
              { id: '7d', label: 'Last 7 Days' },
              { id: '30d', label: 'Last 30 Days' },
              { id: 'term', label: 'Academic Term' },
              { id: 'custom', label: 'Custom Range' },
            ] as Array<{ id: RangeKey; label: string }>
          ).map((r) => (
            <button
              key={r.id}
              type="button"
              onClick={() => handleRangeChange(r.id)}
              className={`px-3 py-1 rounded-lg text-xs font-semibold transition ${
                rangeKey === r.id
                  ? 'bg-white dark:bg-slate-900 text-indigo-600 dark:text-indigo-400 shadow-sm'
                  : 'text-slate-600 dark:text-slate-300'
              }`}
            >
              {r.label}
            </button>
          ))}
        </div>

        {rangeKey === 'custom' && (
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <input
              type="date"
              value={customStart}
              onChange={(e) => setCustomStart(e.target.value)}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-2.5 py-1 text-slate-900 dark:text-white"
            />
            <span className="text-slate-400">to</span>
            <input
              type="date"
              value={customEnd}
              onChange={(e) => setCustomEnd(e.target.value)}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-2.5 py-1 text-slate-900 dark:text-white"
            />
            <Button
              variant="primary"
              size="sm"
              onClick={() => void loadAnalytics('custom', customStart, customEnd)}
              disabled={!customStart || !customEnd || loading}
            >
              Apply
            </Button>
          </div>
        )}
      </div>

      {/* Real Baseline & Separated Assessment Highlights */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <Card className="p-4 sm:p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">
              Target Goal
            </span>
            <TrendingUp className="h-4 w-4 text-emerald-500" />
          </div>
          <p className="text-2xl font-extrabold text-indigo-600 dark:text-indigo-400 mt-2">
            {targetGpa > 0 ? targetGpa.toFixed(2) : 'Not set'}
          </p>
          <p className="text-xs text-slate-400 mt-1">
            {dailyTargetHours > 0 ? `${dailyTargetHours} hrs/day goal` : 'Set in Academic Preferences'}
          </p>
        </Card>

        <Card className="p-4 sm:p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">
              Today&apos;s Study Time
            </span>
            <Clock className="h-4 w-4 text-violet-500" />
          </div>
          <p className="text-2xl font-extrabold text-violet-600 dark:text-violet-400 mt-2">
            {todayMins}m
          </p>
          <p className="text-xs text-slate-400 mt-1">
            Planned today: {plannerStats?.planned_today_minutes ?? 0}m • Period total:{' '}
            {analytics?.total_study_minutes ?? todayMins}m
          </p>
        </Card>

        <Card className="p-4 sm:p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">
              Average Quiz Score
            </span>
            <BookOpen className="h-4 w-4 text-amber-500" />
          </div>
          <p className="text-2xl font-extrabold text-slate-900 dark:text-white mt-2">
            {avgQuizPct !== null && avgQuizPct !== undefined ? `${avgQuizPct}%` : 'Not enough data'}
          </p>
          <p className="text-xs text-slate-400 mt-1">
            {analytics?.quiz_attempts_count ?? assessStats?.completed_attempts ?? 0} objective attempt(s) •{' '}
            {analytics?.mock_exam_average_percent !== null && analytics?.mock_exam_average_percent !== undefined
              ? `Mock avg: ${analytics.mock_exam_average_percent}%`
              : 'No mock exams'}
          </p>
        </Card>

        <Card className="p-4 sm:p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">
              AI Viva Sessions
            </span>
            <Mic className="h-4 w-4 text-emerald-500" />
          </div>
          <p className="text-2xl font-extrabold text-emerald-600 dark:text-emerald-400 mt-2">
            {vivaCount}
          </p>
          <p className="text-xs text-slate-400 mt-1">
            {vivaCount > 0 && vivaAvgPct !== null
              ? `Average: ${vivaAvgPct}% (AI-est.)`
              : 'Complete a viva to view average'}
          </p>
        </Card>
      </div>

      {/* Separated Confidence & Session Completion Bar */}
      {analytics && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
          <Card className="p-3.5">
            <span className="text-slate-500">Weekly / Monthly Study</span>
            <p className="font-bold text-slate-900 dark:text-white mt-0.5">
              {analytics.weekly_study_minutes}m / {analytics.monthly_study_minutes}m
            </p>
          </Card>
          <Card className="p-3.5">
            <span className="text-slate-500">Sessions Completed / Missed</span>
            <p className="font-bold text-slate-900 dark:text-white mt-0.5">
              {analytics.completed_sessions_count} / {analytics.missed_sessions_count}
            </p>
          </Card>
          <Card className="p-3.5">
            <span className="text-slate-500">Self-Reported Confidence Avg</span>
            <p className="font-bold text-slate-900 dark:text-white mt-0.5">
              {analytics.student_confidence_average !== null && analytics.student_confidence_average !== undefined
                ? `${analytics.student_confidence_average} / 5.0`
                : 'Not rated yet'}
            </p>
          </Card>
          <Card className="p-3.5">
            <span className="text-slate-500">Flashcard Positive Recall</span>
            <p className="font-bold text-slate-900 dark:text-white mt-0.5">
              {analytics.flashcard_positive_recall_percent !== null &&
              analytics.flashcard_positive_recall_percent !== undefined
                ? `${analytics.flashcard_positive_recall_percent}% (${analytics.flashcard_reviews_count})`
                : 'No reviews in range'}
            </p>
          </Card>
        </div>
      )}

      {/* Charts Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* 1. Planned vs Actual Study Time */}
        <Card className="p-6 space-y-4">
          <CardHeader className="p-0 pb-2">
            <CardTitle className="text-base">Planned vs Actual Study Time</CardTitle>
            <CardDescription>Daily recorded focus & session minutes vs scheduled blocks</CardDescription>
          </CardHeader>
          {dailyStudySeries.length > 0 ? (
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={dailyStudySeries}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="planned_minutes" name="Planned (min)" fill="#94A3B8" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="actual_minutes" name="Recorded (min)" fill="#6366F1" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="p-8 rounded-xl border border-dashed border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/40 text-center text-xs text-slate-500">
              Complete study sessions or focus timer blocks to visualize daily study activity.
            </div>
          )}
        </Card>

        {/* 2. Subject Performance */}
        <Card className="p-6 space-y-4">
          <CardHeader className="p-0 pb-2">
            <CardTitle className="text-base">Subject Performance</CardTitle>
            <CardDescription>Average objective assessment scores across your subjects</CardDescription>
          </CardHeader>
          {subjectPerfData.length > 0 ? (
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={subjectPerfData}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                  <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="score" name="Average %" fill="#6366F1" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="p-8 rounded-xl border border-dashed border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/40 text-center space-y-2">
              <p className="text-xs font-semibold text-slate-700 dark:text-slate-200">
                Complete study sessions and quizzes to view learning insights.
              </p>
              <p className="text-xs text-slate-500 dark:text-slate-400 max-w-sm mx-auto">
                Your subject scores and topic progress will appear here automatically once you complete graded assessments.
              </p>
            </div>
          )}
        </Card>

        {/* 3. Assessment Performance Trend (Objective vs AI Viva separated) */}
        <Card className="p-6 space-y-4">
          <CardHeader className="p-0 pb-2">
            <CardTitle className="text-base">Assessment & Oral Viva Trend</CardTitle>
            <CardDescription>Objective exam accuracy tracked separately from AI-estimated viva scores</CardDescription>
          </CardHeader>
          {assessTrendSeries.length > 0 ? (
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={assessTrendSeries}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Line type="monotone" dataKey="objective_score_percent" name="Objective Quiz/Mock %" stroke="#6366F1" strokeWidth={2} />
                  <Line type="monotone" dataKey="ai_viva_percent" name="AI Viva (AI-Est. %)" stroke="#10B981" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="p-8 rounded-xl border border-dashed border-slate-200 dark:border-slate-800 text-center text-xs text-slate-500">
              No completed quizzes, mock exams, or viva sessions recorded in this period.
            </div>
          )}
        </Card>

        {/* 4. Subject Study Distribution & Syllabus Coverage */}
        <Card className="p-6 space-y-4">
          <CardHeader className="p-0 pb-2">
            <CardTitle className="text-base">Study Time Distribution & Syllabus Coverage</CardTitle>
            <CardDescription>Recorded minutes across subjects or completed syllabus percentages</CardDescription>
          </CardHeader>
          {subjectDistSeries.length > 0 ? (
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={subjectDistSeries}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                  <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="minutes" name="Recorded Minutes" fill="#8B5CF6" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : syllabusSeries.length > 0 ? (
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={syllabusSeries}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                  <XAxis dataKey="subject" tick={{ fontSize: 11 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="coverage_percent" name="Syllabus Completed %" fill="#8B5CF6" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="p-8 rounded-xl border border-dashed border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/40 text-center space-y-2">
              <p className="text-xs font-semibold text-slate-700 dark:text-slate-200">
                Add your subjects to view study time distribution.
              </p>
              <p className="text-xs text-slate-500 dark:text-slate-400 max-w-sm mx-auto">
                Syllabus topics and focus timer logs combine here to help balance your weekly study hours.
              </p>
            </div>
          )}
        </Card>

        {/* 5. Topic Learning States & Evidence Confidence */}
        <Card className="p-6 space-y-4">
          <CardHeader className="p-0 pb-2">
            <CardTitle className="text-base">Topic Learning States</CardTitle>
            <CardDescription>Distribution across Not Started, Learning, Needs Practice, Developing, Strong</CardDescription>
          </CardHeader>
          {topicStatesSeries.length > 0 ? (
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={topicStatesSeries}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                  <XAxis dataKey="state" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 11 }} allowDecimals={false} />
                  <Tooltip />
                  <Bar dataKey="count" name="Topics" fill="#4F46E5" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="p-8 rounded-xl border border-dashed border-slate-200 dark:border-slate-800 text-center text-xs text-slate-500">
              No syllabus topics registered yet.
            </div>
          )}
        </Card>

        {/* 6. Flashcard Recall & Revision Completion */}
        <Card className="p-6 space-y-4">
          <CardHeader className="p-0 pb-2">
            <CardTitle className="text-base">Flashcard Recall & Revision Status</CardTitle>
            <CardDescription>Observed recall outcomes and spaced-repetition schedule completion</CardDescription>
          </CardHeader>
          {flashcardSeries.length > 0 || revisionSeries.length > 0 ? (
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={
                    flashcardSeries.length > 0
                      ? flashcardSeries.map((r) => ({ label: r.rating, count: r.count }))
                      : revisionSeries.map((r) => ({ label: r.status, count: r.count }))
                  }
                >
                  <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} allowDecimals={false} />
                  <Tooltip />
                  <Bar dataKey="count" name="Count" fill="#10B981" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="p-8 rounded-xl border border-dashed border-slate-200 dark:border-slate-800 text-center text-xs text-slate-500">
              Complete flashcard reviews or spaced revisions to track recall outcomes.
            </div>
          )}
        </Card>
      </div>

      {/* 30-Day Study Consistency Calendar */}
      {consistencyCalendar.length > 0 && (
        <Card className="p-6 space-y-3">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <h2 className="font-heading font-bold text-base text-slate-900 dark:text-white flex items-center gap-2">
                <Flame className="h-4 w-4 text-amber-500" />
                30-Day Study Consistency Calendar
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Shows genuinely recorded study days without fabrications. Planned rest days are marked separately.
              </p>
            </div>
            <div className="flex items-center gap-3 text-[11px] text-slate-500">
              <span className="inline-flex items-center gap-1">
                <span className="w-3 h-3 rounded bg-indigo-600 inline-block" /> Active Study Day
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="w-3 h-3 rounded bg-emerald-200 dark:bg-emerald-900 inline-block" /> Planned Rest Day
              </span>
            </div>
          </div>

          <div className="grid grid-cols-10 sm:grid-cols-15 gap-1.5 pt-2">
            {consistencyCalendar.map((day) => (
              <div
                key={day.date}
                title={`${day.date}: ${day.minutes}m${day.is_rest_day ? ' (Planned Rest Day)' : ''}`}
                className={`h-7 rounded-md flex items-center justify-center text-[10px] font-mono border ${
                  day.active
                    ? 'bg-indigo-600 text-white border-indigo-700 font-bold'
                    : day.is_rest_day
                    ? 'bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800'
                    : 'bg-slate-100 dark:bg-slate-800 text-slate-500 border-slate-200 dark:border-slate-700'
                }`}
              >
                {day.date.slice(8)}
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
};
