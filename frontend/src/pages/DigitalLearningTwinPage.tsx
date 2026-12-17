import React, { useEffect, useState, useMemo } from 'react';
import {
  Zap,
  RefreshCw,
  Download,
  Sparkles,
  Clock,
  CheckCircle2,
  AlertTriangle,
  Brain,
  Sliders,
  History,
  Flame,
  ShieldCheck,
  ArrowRight,
  Layers,
  Award,
  Mic,
  MessageSquare,
  Calendar,
  Info,
} from 'lucide-react';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { useToast } from '../context/ToastContext';
import {
  learningTwinApi,
  StudentLearningTwinData,
  SubjectLearningProfileData,
  TopicLearningStateData,
  WhatIfSimulationData,
} from '../api/learningTwin';
import type { NavPageId } from '../components/layout/CollapsibleSidebar';

interface DigitalLearningTwinPageProps {
  onNavigate: (page: NavPageId) => void;
}

type TwinTab = 'overview' | 'subjects' | 'retention' | 'readiness' | 'whatif';

const stateBadgeClass = (cat: string) => {
  switch (cat) {
    case 'Strong Performance':
      return 'bg-emerald-50 dark:bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-200 dark:border-emerald-500/30';
    case 'Developing Understanding':
      return 'bg-indigo-50 dark:bg-indigo-500/15 text-indigo-700 dark:text-indigo-300 border-indigo-200 dark:border-indigo-500/30';
    case 'Needs Practice':
      return 'bg-amber-50 dark:bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-200 dark:border-amber-500/30';
    case 'Learning':
      return 'bg-sky-50 dark:bg-sky-500/15 text-sky-700 dark:text-sky-300 border-sky-200 dark:border-sky-500/30';
    default:
      return 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700';
  }
};

const confidenceBadgeClass = (level: string) => {
  switch (level) {
    case 'Strong evidence':
      return 'text-emerald-700 dark:text-emerald-300 bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-800';
    case 'Moderate evidence':
      return 'text-indigo-700 dark:text-indigo-300 bg-indigo-50 dark:bg-indigo-950/40 border-indigo-200 dark:border-indigo-800';
    case 'Limited evidence':
      return 'text-amber-700 dark:text-amber-300 bg-amber-50 dark:bg-amber-950/40 border-amber-200 dark:border-amber-800';
    default:
      return 'text-slate-600 dark:text-slate-400 bg-slate-100 dark:bg-slate-800 border-slate-200 dark:border-slate-700';
  }
};

export const DigitalLearningTwinPage: React.FC<DigitalLearningTwinPageProps> = ({ onNavigate }) => {
  const { showToast } = useToast();
  const [twin, setTwin] = useState<StudentLearningTwinData | null>(null);
  const [loading, setLoading] = useState(true);
  const [recomputing, setRecomputing] = useState(false);
  const [activeTab, setActiveTab] = useState<TwinTab>('overview');
  const [selectedSubject, setSelectedSubject] = useState<SubjectLearningProfileData | null>(null);
  const [selectedTopic, setSelectedTopic] = useState<TopicLearningStateData | null>(null);

  // What-If Simulation state
  const [simDailyHours, setSimDailyHours] = useState<string>('4.0');
  const [simExtraRevisionMins, setSimExtraRevisionMins] = useState<string>('90');
  const [simExtraSubjectHours, setSimExtraSubjectHours] = useState<string>('0');
  const [simHorizonDays, setSimHorizonDays] = useState<string>('7');
  const [simExamDate, setSimExamDate] = useState<string>('');
  const [simLoading, setSimLoading] = useState(false);
  const [simResult, setSimResult] = useState<WhatIfSimulationData | null>(null);
  const [narrativeLoading, setNarrativeLoading] = useState(false);
  const [exportingPdf, setExportingPdf] = useState(false);

  const loadTwin = async (isRecompute = false) => {
    if (isRecompute) setRecomputing(true);
    else setLoading(true);
    try {
      const data = isRecompute
        ? await learningTwinApi.recomputeTwin()
        : await learningTwinApi.getTwin();
      setTwin(data);
      if (data.subject_profiles.length > 0 && !selectedSubject) {
        setSelectedSubject(data.subject_profiles[0]);
      } else if (selectedSubject) {
        const refreshedSub = data.subject_profiles.find(
          (s) => s.subject_id === selectedSubject.subject_id
        );
        if (refreshedSub) setSelectedSubject(refreshedSub);
      }
      if (data.workload?.available_hours_7d) {
        const estDaily = Math.max(1, Math.min(12, Math.round((data.workload.available_hours_7d / 7) * 2) / 2));
        setSimDailyHours(String(estDaily));
      }
    } catch (err: any) {
      showToast('error', 'Unable to Load Learning Profile', err?.message || 'Please check your connection.');
    } finally {
      setLoading(false);
      setRecomputing(false);
    }
  };

  useEffect(() => {
    void loadTwin(false);
  }, []);

  const handleRecommendationAction = async (
    recId: number,
    action: 'dismiss' | 'complete' | 'suggest_session'
  ) => {
    try {
      const res = await learningTwinApi.actOnRecommendation(recId, action);
      showToast(
        'success',
        action === 'suggest_session'
          ? 'Study Proposal Queued'
          : action === 'complete'
          ? 'Marked Completed'
          : 'Recommendation Dismissed',
        res.message || 'Learning recommendation updated.'
      );
      await loadTwin(false);
    } catch (err: any) {
      showToast('error', 'Action Failed', err?.message || 'Could not update recommendation.');
    }
  };

  const handleOpenInFeature = (target: string, topicTitle?: string) => {
    if (target === 'tutor') {
      if (topicTitle) {
        try {
          sessionStorage.setItem(
            'studyorbit_tutor_prefill_prompt',
            `Explain ${topicTitle} clearly with structured examples and common exam pitfalls.`
          );
        } catch {
          // ignore storage issue
        }
      }
      onNavigate('tutor');
    } else if (target === 'flashcards' || target === 'notes') {
      onNavigate('learning-studio');
    } else if (target === 'quiz' || target === 'mock_exam') {
      onNavigate('quiz');
    } else if (target === 'viva') {
      onNavigate('viva');
    } else {
      onNavigate('planner');
    }
  };

  const handleRunWhatIf = async (e: React.FormEvent) => {
    e.preventDefault();
    setSimLoading(true);
    try {
      const res = await learningTwinApi.runWhatIf({
        label: 'Capacity & Workload Simulation',
        hypothetical_daily_hours: parseFloat(simDailyHours) || 4.0,
        additional_revision_minutes_per_week: parseInt(simExtraRevisionMins, 10) || 0,
        extra_subject_hours: parseFloat(simExtraSubjectHours) || 0,
        days_horizon: parseInt(simHorizonDays, 10) || 7,
        hypothetical_exam_date: simExamDate || null,
      });
      setSimResult(res);
      showToast('info', 'Simulation Calculated', 'Review your hypothetical capacity impact below.');
    } catch (err: any) {
      showToast('error', 'Simulation Error', err?.message || 'Could not compute What-If simulation.');
    } finally {
      setSimLoading(false);
    }
  };

  const handleApplySimulation = async () => {
    if (!simResult) return;
    try {
      const applied = await learningTwinApi.applyWhatIf(simResult.id);
      setSimResult(applied);
      showToast('success', 'Daily Capacity Updated', 'Your daily availability hours have been updated.');
      await loadTwin(true);
    } catch (err: any) {
      showToast('error', 'Update Failed', err?.message || 'Could not apply simulation hours.');
    }
  };

  const handleGenerateNarrative = async () => {
    setNarrativeLoading(true);
    try {
      const res = await learningTwinApi.generateNarrative();
      if (twin) {
        setTwin({ ...twin, ai_narrative_explanation: res.ai_narrative_explanation });
      }
      showToast('success', 'Coaching Summary Updated', 'Generated explanation from your recorded learning evidence.');
    } catch (err: any) {
      showToast('error', 'Summary Unavailable', err?.message || 'Unable to generate coaching summary right now.');
    } finally {
      setNarrativeLoading(false);
    }
  };

  const handleExportPdf = async () => {
    setExportingPdf(true);
    try {
      const exp = await learningTwinApi.exportPdf('comprehensive', '30d');
      await learningTwinApi.downloadExportBlob(exp.export_id, exp.filename);
      showToast('success', 'Report Downloaded', 'Your A4 Learning Progress PDF report has been downloaded.');
    } catch (err: any) {
      showToast('error', 'Export Failed', err?.message || 'Could not generate PDF report.');
    } finally {
      setExportingPdf(false);
    }
  };

  const retentionTopics = useMemo(
    () => (twin?.topic_states || []).filter((t) => t.estimated_retention !== null && t.estimated_retention !== undefined),
    [twin]
  );

  if (loading && !twin) {
    return (
      <div className="py-20 text-center space-y-3">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-indigo-600 border-t-transparent mx-auto" />
        <p className="text-xs text-slate-500">Building your personalized learning profile...</p>
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-in fade-in duration-300">
      {/* Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 pb-4 border-b border-slate-200 dark:border-slate-800">
        <div>
          <h1 className="font-heading text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2.5">
            <Zap className="h-6 w-6 text-indigo-600 dark:text-indigo-400" />
            Digital Learning Twin
          </h1>
          <p className="text-xs sm:text-sm text-slate-600 dark:text-slate-400 mt-1">
            Your evolving academic learning state derived from genuine study sessions, assessments, flashcards, and revisions.
          </p>
          {twin?.last_updated_at && (
            <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
              Last updated: {new Date(twin.last_updated_at).toLocaleString()} • {twin.update_behavior_notice}
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => loadTwin(true)} disabled={recomputing}>
            <RefreshCw className={`h-3.5 w-3.5 mr-1.5 ${recomputing ? 'animate-spin' : ''}`} />
            Refresh Insights
          </Button>
          <Button variant="outline" size="sm" onClick={handleExportPdf} disabled={exportingPdf}>
            <Download className="h-3.5 w-3.5 mr-1.5" />
            {exportingPdf ? 'Preparing PDF...' : 'Download Progress Report'}
          </Button>
          <Button variant="primary" size="sm" onClick={() => onNavigate('analytics')}>
            Learning Analytics
            <ArrowRight className="h-3.5 w-3.5 ml-1.5" />
          </Button>
        </div>
      </div>

      {/* Empty State Banner when no learning history yet */}
      {twin && !twin.has_sufficient_history && (
        <Card className="p-6 border-indigo-200 dark:border-indigo-900/50 bg-indigo-50/50 dark:bg-indigo-950/20">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="space-y-1.5">
              <h2 className="font-heading font-bold text-base text-slate-900 dark:text-white flex items-center gap-2">
                <Info className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
                Building Your Learning Profile
              </h2>
              <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed max-w-2xl">
                {twin.empty_state_message ||
                  'Your learning profile will become more informative as you complete study sessions, quizzes and revision activities.'}
              </p>
            </div>
            <div className="flex flex-wrap gap-2 shrink-0">
              <Button variant="primary" size="sm" onClick={() => onNavigate('planner')}>
                Start Study Session
              </Button>
              <Button variant="secondary" size="sm" onClick={() => onNavigate('quiz')}>
                Take Practice Quiz
              </Button>
            </div>
          </div>
        </Card>
      )}

      {/* Privacy Notice if personalization opted out */}
      {twin && !twin.ai_insights_enabled && (
        <div className="p-3.5 rounded-xl border border-amber-200 dark:border-amber-900/50 bg-amber-50 dark:bg-amber-950/20 flex items-center justify-between text-xs text-amber-800 dark:text-amber-200">
          <span>
            AI-generated personalized coaching summaries are turned off in your Privacy Settings. Only deterministic local calculations are shown.
          </span>
          <Button variant="outline" size="sm" onClick={() => onNavigate('settings')}>
            Privacy Settings
          </Button>
        </div>
      )}

      {/* Sub-Navigation Tabs */}
      <div className="flex flex-wrap gap-1.5 p-1 rounded-xl bg-slate-100 dark:bg-slate-800/80 w-fit">
        {(
          [
            { id: 'overview', label: 'Profile & Recommendations' },
            { id: 'subjects', label: 'Subjects & Topic Map' },
            { id: 'retention', label: 'Memory & Revisions' },
            { id: 'readiness', label: 'Readiness & Workload' },
            { id: 'whatif', label: 'What-If & History' },
          ] as Array<{ id: TwinTab; label: string }>
        ).map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setActiveTab(tab.id)}
            className={`px-3.5 py-1.5 rounded-lg text-xs font-bold transition-all ${
              activeTab === tab.id
                ? 'bg-white dark:bg-slate-900 text-indigo-600 dark:text-indigo-400 shadow-sm'
                : 'text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* TAB 1: Overview, Consistency & Recommendations */}
      {activeTab === 'overview' && twin && (
        <div className="space-y-6">
          {/* Top Observed vs Estimated KPI Cards */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <Card className="p-4 sm:p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">
                  Recorded Study Time
                </span>
                <Clock className="h-4 w-4 text-indigo-500" />
              </div>
              <p className="text-2xl font-extrabold text-slate-900 dark:text-white mt-2">
                {twin.total_recorded_study_minutes >= 60
                  ? `${(twin.total_recorded_study_minutes / 60).toFixed(1)}h`
                  : `${twin.total_recorded_study_minutes}m`}
              </p>
              <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
                Measured effort across {twin.consistency.active_study_days_30d ?? 0} active day(s) in 30d
              </p>
            </Card>

            <Card className="p-4 sm:p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">
                  Study Consistency Streak
                </span>
                <Flame className="h-4 w-4 text-amber-500" />
              </div>
              <p className="text-2xl font-extrabold text-amber-600 dark:text-amber-400 mt-2">
                {twin.consistency.current_streak_days ?? 0} days
              </p>
              <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
                Longest: {twin.consistency.longest_streak_days ?? 0} days (planned rest days preserved)
              </p>
            </Card>

            <Card className="p-4 sm:p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">
                  Academic Evidence Points
                </span>
                <CheckCircle2 className="h-4 w-4 text-emerald-500" />
              </div>
              <p className="text-2xl font-extrabold text-emerald-600 dark:text-emerald-400 mt-2">
                {twin.evidence_count}
              </p>
              <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
                {twin.total_assessment_attempts} quizzes/mocks • {twin.total_flashcard_reviews} flashcards • {twin.total_completed_revisions} revisions
              </p>
            </Card>

            <Card className="p-4 sm:p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">
                  Preparation Readiness (Est.)
                </span>
                <ShieldCheck className="h-4 w-4 text-violet-500" />
              </div>
              <p className="text-2xl font-extrabold text-indigo-600 dark:text-indigo-400 mt-2">
                {twin.readiness.readiness_indicator !== null &&
                twin.readiness.readiness_indicator !== undefined
                  ? `${twin.readiness.readiness_indicator}%`
                  : 'Not enough data'}
              </p>
              <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
                Preparation indicator only (not a grade prediction)
              </p>
            </Card>
          </div>

          {/* Optional AI Coach Narrative Card */}
          <Card className="p-5 space-y-3">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-indigo-500" />
                <h2 className="font-heading font-bold text-sm text-slate-900 dark:text-white">
                  Personalized Learning Summary
                </h2>
              </div>
              {twin.ai_insights_enabled && (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={handleGenerateNarrative}
                  disabled={narrativeLoading}
                >
                  {narrativeLoading ? 'Preparing summary...' : 'Explain My Current Progress'}
                </Button>
              )}
            </div>
            <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
              {twin.ai_narrative_explanation ||
                'Click "Explain My Current Progress" for a concise AI-generated explanation grounded strictly in your observed syllabus coverage, assessment accuracy, and revision schedule.'}
            </p>
          </Card>

          {/* Personalized Recommendations */}
          <Card className="p-5 space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="font-heading font-bold text-base text-slate-900 dark:text-white">
                  Actionable Recommendations
                </h2>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Evidence-backed next steps linked directly to Study Planner, AI Tutor, Quiz Studio, and Flashcards.
                </p>
              </div>
              <Badge variant="outline">{twin.recommendations.length} active</Badge>
            </div>

            {twin.recommendations.length > 0 ? (
              <div className="space-y-3">
                {twin.recommendations.map((rec) => (
                  <div
                    key={rec.id}
                    className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-900/50 space-y-2.5"
                  >
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <Badge
                          variant={rec.priority === 'high' ? 'destructive' : 'secondary'}
                          className="text-[10px] uppercase"
                        >
                          {rec.priority}
                        </Badge>
                        <h3 className="font-bold text-sm text-slate-900 dark:text-white">
                          {rec.title}
                        </h3>
                      </div>
                      {rec.estimated_duration_minutes && (
                        <span className="text-[11px] text-slate-500 font-mono">
                          Est. {rec.estimated_duration_minutes} mins
                          {rec.academic_deadline ? ` • Due ${rec.academic_deadline}` : ''}
                        </span>
                      )}
                    </div>

                    <p className="text-xs text-slate-600 dark:text-slate-300">
                      <strong className="text-slate-800 dark:text-slate-200">Evidence: </strong>
                      {rec.supporting_evidence}
                    </p>
                    <p className="text-xs text-indigo-700 dark:text-indigo-300">
                      <strong className="font-semibold">Next Action: </strong>
                      {rec.recommended_action}
                    </p>

                    <div className="flex flex-wrap items-center gap-2 pt-1">
                      <Button
                        variant="primary"
                        size="sm"
                        onClick={() => handleOpenInFeature(rec.action_target, rec.title)}
                      >
                        {rec.action_target === 'tutor'
                          ? 'Open AI Tutor'
                          : rec.action_target === 'flashcards'
                          ? 'Review Flashcards'
                          : rec.action_target === 'viva'
                          ? 'Start Topic Viva'
                          : rec.action_target === 'quiz' || rec.action_target === 'mock_exam'
                          ? 'Practice Questions'
                          : 'Open Study Planner'}
                      </Button>
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => handleRecommendationAction(rec.id, 'suggest_session')}
                      >
                        <Calendar className="h-3.5 w-3.5 mr-1" /> Suggest Session
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => handleRecommendationAction(rec.id, 'complete')}
                      >
                        Mark Done
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => handleRecommendationAction(rec.id, 'dismiss')}
                      >
                        Dismiss
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="p-6 rounded-xl border border-dashed border-slate-200 dark:border-slate-800 text-center text-xs text-slate-500">
                No urgent recommendations flagged right now. Complete study blocks or quizzes to keep insights up to date.
              </div>
            )}
          </Card>
        </div>
      )}

      {/* TAB 2: Subject Profiles & Granular Topic Map */}
      {activeTab === 'subjects' && twin && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="space-y-3">
            <h2 className="font-heading font-bold text-sm text-slate-900 dark:text-white">
              Subject Learning Profiles ({twin.subject_profiles.length})
            </h2>
            {twin.subject_profiles.length > 0 ? (
              twin.subject_profiles.map((sp) => (
                <button
                  key={sp.subject_id}
                  type="button"
                  onClick={() => {
                    setSelectedSubject(sp);
                    setSelectedTopic(null);
                  }}
                  className={`w-full text-left p-4 rounded-2xl border transition-all space-y-2 ${
                    selectedSubject?.subject_id === sp.subject_id
                      ? 'border-indigo-500 bg-indigo-50/40 dark:bg-indigo-950/30 ring-1 ring-indigo-500/40'
                      : 'border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/60 hover:border-indigo-300'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-sm text-slate-900 dark:text-white">
                      {sp.subject_code} — {sp.subject_name}
                    </span>
                    <span
                      className={`text-[10px] font-semibold px-2 py-0.5 rounded-full border ${stateBadgeClass(
                        sp.estimated_learning_state
                      )}`}
                    >
                      {sp.estimated_learning_state}
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-500 dark:text-slate-400 flex flex-wrap gap-3">
                    <span>
                      Topics: {sp.completed_topics}/{sp.total_topics}
                    </span>
                    <span>Study: {Math.round(sp.recorded_study_minutes / 60 * 10) / 10}h</span>
                    <span>
                      Objective Accuracy:{' '}
                      {sp.objective_accuracy_percent !== null && sp.objective_accuracy_percent !== undefined
                        ? `${sp.objective_accuracy_percent}%`
                        : '—'}
                    </span>
                  </div>
                  <div className="flex items-center justify-between text-[10px]">
                    <span className={`px-2 py-0.5 rounded border ${confidenceBadgeClass(sp.evidence_confidence_level)}`}>
                      {sp.evidence_confidence_level}
                    </span>
                    {sp.upcoming_exam_date && (
                      <span className="text-amber-600 dark:text-amber-400 font-semibold">
                        Exam: {sp.upcoming_exam_date} ({sp.days_to_exam}d)
                      </span>
                    )}
                  </div>
                </button>
              ))
            ) : (
              <Card className="p-6 text-center text-xs text-slate-500">
                Enroll subjects in My Subjects to track per-unit and per-topic progress.
              </Card>
            )}
          </div>

          <div className="lg:col-span-2 space-y-4">
            {selectedSubject ? (
              <Card className="p-5 space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3 border-b border-slate-200 dark:border-slate-800">
                  <div>
                    <h2 className="font-heading font-bold text-base text-slate-900 dark:text-white">
                      {selectedSubject.subject_code}: {selectedSubject.subject_name} — Topic Map
                    </h2>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      Click any topic to inspect measured evidence counts, confidence reasons, and shortcuts.
                    </p>
                  </div>
                  <Badge variant="outline">
                    {selectedSubject.completed_topics}/{selectedSubject.total_topics} completed
                  </Badge>
                </div>

                {selectedTopic && (
                  <div className="p-4 rounded-xl border border-indigo-200 dark:border-indigo-900/50 bg-indigo-50/40 dark:bg-indigo-950/20 space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <h3 className="font-bold text-sm text-slate-900 dark:text-white">
                          {selectedTopic.topic_title}
                        </h3>
                        <p className="text-[11px] text-slate-500 dark:text-slate-400">
                          Mastery Estimate:{' '}
                          <strong className="text-indigo-600 dark:text-indigo-400">
                            {selectedTopic.estimated_mastery_percent !== null &&
                            selectedTopic.estimated_mastery_percent !== undefined
                              ? `${selectedTopic.estimated_mastery_percent}% (Estimated)`
                              : 'Insufficient Evidence'}
                          </strong>{' '}
                          • Confidence: <strong>{selectedTopic.evidence_confidence_level}</strong>
                        </p>
                      </div>
                      <Button variant="ghost" size="sm" onClick={() => setSelectedTopic(null)}>
                        Close
                      </Button>
                    </div>

                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                      <div className="p-2.5 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                        <span className="text-[10px] text-slate-500">Objective Accuracy</span>
                        <p className="font-bold text-slate-900 dark:text-white">
                          {selectedTopic.objective_accuracy_percent !== null &&
                          selectedTopic.objective_accuracy_percent !== undefined
                            ? `${selectedTopic.objective_accuracy_percent}%`
                            : '—'}
                        </p>
                      </div>
                      <div className="p-2.5 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                        <span className="text-[10px] text-slate-500">Distinct Questions</span>
                        <p className="font-bold text-slate-900 dark:text-white">
                          {selectedTopic.distinct_questions_count}
                        </p>
                      </div>
                      <div className="p-2.5 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                        <span className="text-[10px] text-slate-500">Flashcard Recall</span>
                        <p className="font-bold text-slate-900 dark:text-white">
                          {selectedTopic.flashcard_recall_rate_percent !== null &&
                          selectedTopic.flashcard_recall_rate_percent !== undefined
                            ? `${selectedTopic.flashcard_recall_rate_percent}%`
                            : '—'}
                        </p>
                      </div>
                      <div className="p-2.5 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                        <span className="text-[10px] text-slate-500">Recorded Study Time</span>
                        <p className="font-bold text-slate-900 dark:text-white">
                          {selectedTopic.completed_study_minutes}m
                        </p>
                      </div>
                    </div>

                    <p className="text-xs text-slate-600 dark:text-slate-300">
                      <strong>Why confidence is {selectedTopic.evidence_confidence_level}: </strong>
                      {selectedTopic.evidence_confidence_reason}
                    </p>
                    <p className="text-xs text-slate-600 dark:text-slate-300">
                      <strong>Diagnosis ({selectedTopic.strength_gap_label}): </strong>
                      {selectedTopic.strength_gap_explanation}
                    </p>

                    <div className="flex flex-wrap gap-2 pt-1">
                      <Button
                        variant="primary"
                        size="sm"
                        onClick={() => handleOpenInFeature('tutor', selectedTopic.topic_title)}
                      >
                        <MessageSquare className="h-3.5 w-3.5 mr-1" /> Explain This Topic
                      </Button>
                      <Button variant="outline" size="sm" onClick={() => onNavigate('quiz')}>
                        <Award className="h-3.5 w-3.5 mr-1" /> Practice Questions
                      </Button>
                      <Button variant="outline" size="sm" onClick={() => onNavigate('learning-studio')}>
                        <Layers className="h-3.5 w-3.5 mr-1" /> Flashcards & Notes
                      </Button>
                      <Button variant="outline" size="sm" onClick={() => onNavigate('viva')}>
                        <Mic className="h-3.5 w-3.5 mr-1" /> Start Topic Viva
                      </Button>
                    </div>
                  </div>
                )}

                {selectedSubject.units.length > 0 ? (
                  <div className="space-y-4">
                    {selectedSubject.units.map((u) => (
                      <div key={u.unit_id} className="space-y-2">
                        <div className="flex items-center justify-between text-xs font-bold text-slate-700 dark:text-slate-200">
                          <span>
                            Unit {u.unit_number}: {u.unit_title}
                          </span>
                          <span className="text-slate-500">
                            {u.completed_topics}/{u.total_topics} completed
                          </span>
                        </div>
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                          {u.topics.map((tp) => (
                            <button
                              key={tp.topic_id}
                              type="button"
                              onClick={() => setSelectedTopic(tp)}
                              className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-900/40 hover:border-indigo-400 text-left space-y-1.5 transition"
                            >
                              <div className="flex items-start justify-between gap-2">
                                <span className="text-xs font-semibold text-slate-900 dark:text-slate-100 leading-snug">
                                  {tp.topic_title}
                                </span>
                                <span
                                  className={`text-[10px] font-semibold px-2 py-0.5 rounded-full border shrink-0 ${stateBadgeClass(
                                    tp.learning_state_category
                                  )}`}
                                >
                                  {tp.learning_state_category}
                                </span>
                              </div>
                              <div className="flex items-center justify-between text-[10px] text-slate-500">
                                <span>
                                  {tp.estimated_mastery_percent !== null &&
                                  tp.estimated_mastery_percent !== undefined
                                    ? `Est. Mastery: ${tp.estimated_mastery_percent}%`
                                    : 'No mastery estimate'}
                                </span>
                                <span>{tp.evidence_confidence_level}</span>
                              </div>
                            </button>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-500 py-6 text-center">
                    No syllabus units extracted for this subject yet.
                  </p>
                )}
              </Card>
            ) : (
              <Card className="p-8 text-center text-xs text-slate-500">
                Select a subject on the left to inspect its units, topics, and evidence map.
              </Card>
            )}
          </div>
        </div>
      )}

      {/* TAB 3: Memory Retention Modeling & Revisions */}
      {activeTab === 'retention' && twin && (
        <Card className="p-5 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3 border-b border-slate-200 dark:border-slate-800">
            <div>
              <h2 className="font-heading font-bold text-base text-slate-900 dark:text-white flex items-center gap-2">
                <Brain className="h-4 w-4 text-indigo-500" />
                Memory & Spaced Retention Insights
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Initial forgetting-curve heuristic R(t) = exp(-t / S) adjusted only by flashcard recall, revisions, and assessments. Never derived from study hours alone.
              </p>
            </div>
            <Badge variant="outline">{twin.due_revisions_count} due revisions</Badge>
          </div>

          {retentionTopics.length > 0 ? (
            <div className="overflow-x-auto border border-slate-200 dark:border-slate-800 rounded-xl">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 dark:bg-slate-950 text-slate-600 dark:text-slate-400 uppercase font-semibold border-b border-slate-200 dark:border-slate-800">
                  <tr>
                    <th className="p-3">Topic</th>
                    <th className="p-3">Observed Recall Rate</th>
                    <th className="p-3">Estimated Retention R(t)</th>
                    <th className="p-3">Heuristic Stability (S)</th>
                    <th className="p-3">Suggested Next Review</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {retentionTopics.map((rt) => (
                    <tr key={rt.topic_id}>
                      <td className="p-3 font-semibold text-slate-900 dark:text-slate-100">
                        <div>{rt.topic_title}</div>
                        <div className="text-[10px] text-slate-500">{rt.subject_code}</div>
                      </td>
                      <td className="p-3 font-mono text-slate-700 dark:text-slate-300">
                        {rt.flashcard_recall_rate_percent !== null &&
                        rt.flashcard_recall_rate_percent !== undefined
                          ? `${rt.flashcard_recall_rate_percent}% (${rt.flashcard_reviews_count} cards)`
                          : `${rt.revisions_completed_count} revision(s)`}
                      </td>
                      <td className="p-3 font-mono font-bold text-indigo-600 dark:text-indigo-400">
                        {Math.round((rt.estimated_retention || 0) * 100)}% (Est.)
                      </td>
                      <td className="p-3 font-mono text-slate-600 dark:text-slate-400">
                        {rt.memory_stability_days} days
                      </td>
                      <td className="p-3 font-mono text-slate-700 dark:text-slate-300">
                        {rt.recommended_next_revision || '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="p-8 rounded-xl border border-dashed border-slate-200 dark:border-slate-800 text-center space-y-2">
              <p className="text-xs font-semibold text-slate-700 dark:text-slate-200">
                Complete revision sessions and flashcard reviews to build your retention insights.
              </p>
              <Button variant="secondary" size="sm" onClick={() => onNavigate('learning-studio')}>
                Open Flashcard Studio
              </Button>
            </div>
          )}
        </Card>
      )}

      {/* TAB 4: Exam Preparation Readiness & Workload */}
      {activeTab === 'readiness' && twin && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <Card className="p-5 space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="font-heading font-bold text-base text-slate-900 dark:text-white">
                  Examination Preparation Readiness
                </h2>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Factor contribution breakdown
                </p>
              </div>
              <Badge variant="outline">
                {twin.readiness.readiness_indicator !== null &&
                twin.readiness.readiness_indicator !== undefined
                  ? `${twin.readiness.readiness_indicator}% Indicator`
                  : 'Not enough data'}
              </Badge>
            </div>

            <div className="p-3 rounded-xl bg-amber-50 dark:bg-amber-950/25 border border-amber-200 dark:border-amber-900/50 text-[11px] text-amber-800 dark:text-amber-200 flex items-start gap-2">
              <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-amber-600" />
              <span>{twin.readiness.disclaimer}</span>
            </div>

            <div className="space-y-3">
              {Object.values(twin.readiness.factors || {}).map((fac, idx) => (
                <div key={idx} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-slate-800 dark:text-slate-200">
                      {fac.label}
                    </span>
                    <span className="font-mono text-indigo-600 dark:text-indigo-400 font-bold">
                      {fac.score_percent}%
                    </span>
                  </div>
                  <div className="h-2 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                    <div
                      className="h-full bg-indigo-600 rounded-full"
                      style={{ width: `${Math.min(100, Math.max(0, fac.score_percent))}%` }}
                    />
                  </div>
                  <p className="text-[11px] text-slate-500 dark:text-slate-400">{fac.detail}</p>
                </div>
              ))}
              {Object.keys(twin.readiness.factors || {}).length === 0 && (
                <p className="text-xs text-slate-500 text-center py-6">
                  Not enough data yet. Confirm syllabus topics and complete assessments to calculate readiness factors.
                </p>
              )}
            </div>
          </Card>

          <Card className="p-5 space-y-4">
            <div>
              <h2 className="font-heading font-bold text-base text-slate-900 dark:text-white">
                Academic Workload Feasibility
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Distinguishes estimated pending workload from recorded study time
              </p>
            </div>

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                <span className="text-slate-500">Available Study Capacity (7d)</span>
                <p className="text-lg font-extrabold text-slate-900 dark:text-white mt-0.5">
                  {twin.workload.available_hours_7d}h
                </p>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                <span className="text-slate-500">Scheduled + Revision (7d)</span>
                <p className="text-lg font-extrabold text-indigo-600 dark:text-indigo-400 mt-0.5">
                  {(twin.workload.scheduled_study_hours_7d + twin.workload.pending_revision_hours).toFixed(1)}h
                </p>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                <span className="text-slate-500">Recorded Study Time (7d)</span>
                <p className="text-lg font-extrabold text-emerald-600 dark:text-emerald-400 mt-0.5">
                  {twin.workload.recorded_study_hours_7d}h
                </p>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                <span className="text-slate-500">Unscheduled Workload</span>
                <p className="text-lg font-extrabold text-amber-600 dark:text-amber-400 mt-0.5">
                  {twin.workload.unscheduled_workload_minutes}m
                </p>
              </div>
            </div>

            <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs text-slate-700 dark:text-slate-200">
              {twin.workload.advisory_message}
            </div>
          </Card>
        </div>
      )}

      {/* TAB 5: What-If Planning Simulator & Learning History Snapshots */}
      {activeTab === 'whatif' && twin && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <Card className="p-5 space-y-4">
            <div>
              <h2 className="font-heading font-bold text-base text-slate-900 dark:text-white flex items-center gap-2">
                <Sliders className="h-4 w-4 text-indigo-500" />
                What-If Study Capacity Simulator
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Explore hypothetical changes to daily study hours or revision load without modifying your approved timetable.
              </p>
            </div>

            <form onSubmit={handleRunWhatIf} className="space-y-3 text-xs">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div className="space-y-1">
                  <label className="font-semibold text-slate-700 dark:text-slate-300">
                    Hypothetical Daily Study Hours
                  </label>
                  <input
                    type="number"
                    step="0.5"
                    min="0.5"
                    max="14"
                    value={simDailyHours}
                    onChange={(e) => setSimDailyHours(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 p-2 text-slate-900 dark:text-white"
                  />
                </div>
                <div className="space-y-1">
                  <label className="font-semibold text-slate-700 dark:text-slate-300">
                    Extra Revision Minutes / Week
                  </label>
                  <input
                    type="number"
                    min="0"
                    max="1200"
                    value={simExtraRevisionMins}
                    onChange={(e) => setSimExtraRevisionMins(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 p-2 text-slate-900 dark:text-white"
                  />
                </div>
                <div className="space-y-1">
                  <label className="font-semibold text-slate-700 dark:text-slate-300">
                    Extra Subject Allocation (Hours)
                  </label>
                  <input
                    type="number"
                    step="0.5"
                    min="0"
                    max="30"
                    value={simExtraSubjectHours}
                    onChange={(e) => setSimExtraSubjectHours(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 p-2 text-slate-900 dark:text-white"
                  />
                </div>
                <div className="space-y-1">
                  <label className="font-semibold text-slate-700 dark:text-slate-300">
                    Horizon (Days)
                  </label>
                  <input
                    type="number"
                    min="1"
                    max="60"
                    value={simHorizonDays}
                    onChange={(e) => setSimHorizonDays(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 p-2 text-slate-900 dark:text-white"
                  />
                </div>
              </div>

              <div className="space-y-1">
                <label className="font-semibold text-slate-700 dark:text-slate-300">
                  Optional Hypothetical Exam Date
                </label>
                <input
                  type="date"
                  value={simExamDate}
                  onChange={(e) => setSimExamDate(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 p-2 text-slate-900 dark:text-white"
                />
              </div>

              <Button type="submit" variant="primary" size="sm" disabled={simLoading}>
                {simLoading ? 'Simulating...' : 'Run Hypothetical Simulation'}
              </Button>
            </form>

            {simResult && (
              <div className="p-4 rounded-xl border border-indigo-200 dark:border-indigo-900/50 bg-indigo-50/40 dark:bg-indigo-950/20 space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <Badge variant="outline">Hypothetical Simulation Only</Badge>
                  <span className="font-bold text-indigo-600 dark:text-indigo-400">
                    {simResult.projected_outcome.feasibility_status}
                  </span>
                </div>
                <p className="text-slate-600 dark:text-slate-300">{simResult.disclaimer}</p>
                <div className="grid grid-cols-2 gap-2 pt-1">
                  <div>
                    Projected Capacity:{' '}
                    <strong>{simResult.projected_outcome.projected_available_capacity_hours}h</strong>{' '}
                    ({simResult.projected_outcome.capacity_delta_hours >= 0 ? '+' : ''}
                    {simResult.projected_outcome.capacity_delta_hours}h vs current)
                  </div>
                  <div>
                    Projected Workload:{' '}
                    <strong>{simResult.projected_outcome.projected_required_workload_hours}h</strong>{' '}
                    (Unscheduled: {simResult.projected_outcome.projected_unscheduled_workload_hours}h)
                  </div>
                </div>
                {!simResult.is_applied && (
                  <div className="pt-2">
                    <Button variant="secondary" size="sm" onClick={handleApplySimulation}>
                      Apply {simResult.input_parameters.hypothetical_daily_hours}h/day to Availability
                    </Button>
                  </div>
                )}
              </div>
            )}
          </Card>

          <Card className="p-5 space-y-4">
            <div>
              <h2 className="font-heading font-bold text-base text-slate-900 dark:text-white flex items-center gap-2">
                <History className="h-4 w-4 text-violet-500" />
                Learning State History & Snapshots
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Genuine recorded state checkpoints captured only when real academic changes occur.
              </p>
            </div>

            {twin.snapshots.length > 0 ? (
              <div className="space-y-2.5 max-h-[380px] overflow-y-auto pr-1">
                {twin.snapshots.map((sn) => (
                  <div
                    key={sn.id}
                    className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-900/40 text-xs space-y-1"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-slate-900 dark:text-white capitalize">
                        {sn.trigger_event.replace(/_/g, ' ')}
                      </span>
                      <span className="text-[11px] font-mono text-slate-500">
                        {new Date(sn.snapshot_at).toLocaleString()}
                      </span>
                    </div>
                    <div className="text-slate-600 dark:text-slate-300 flex flex-wrap gap-3">
                      <span>Study: {sn.total_study_minutes}m</span>
                      <span>
                        Topics: {sn.topics_completed}/{sn.total_topics}
                      </span>
                      <span>
                        Obj. Accuracy:{' '}
                        {sn.objective_accuracy_percent !== null &&
                        sn.objective_accuracy_percent !== undefined
                          ? `${sn.objective_accuracy_percent}%`
                          : '—'}
                      </span>
                      <span>
                        Readiness:{' '}
                        {sn.readiness_indicator !== null && sn.readiness_indicator !== undefined
                          ? `${sn.readiness_indicator}%`
                          : 'Not enough data'}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="p-8 rounded-xl border border-dashed border-slate-200 dark:border-slate-800 text-center text-xs text-slate-500">
                No snapshots recorded yet. Snapshots are created automatically as you complete study sessions or assessments.
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
};
