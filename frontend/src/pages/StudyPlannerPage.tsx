import React, { useState, useEffect, useCallback } from 'react';
import {
  Calendar as CalendarIcon,
  Clock,
  Plus,
  RefreshCw,
  Sparkles,
  GraduationCap,
  Sliders,
  History,
  CheckCircle2,
  Play,
  Pause,
  SkipForward,
  Lock,
  Unlock,
  Trash2,
  AlertTriangle,
  BrainCircuit,
  Timer,
  RotateCw,
} from 'lucide-react';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { Modal } from '../components/ui/Modal';
import { Input } from '../components/ui/Input';
import { useToast } from '../context/ToastContext';
import { profileApi, StudentProfileData } from '../api/profile';
import { subjectsApi, SubjectData } from '../api/subjects';
import {
  plannerApi,
  AvailabilityOverview,
  ExaminationItem,
  PlannerDashboardSummary,
  ReschedulingProposalItem,
  RevisionScheduleItem,
  SessionType,
  StudyPlanVersionItem,
  StudySessionItem,
} from '../api/planner';
import { StudyCalendarView } from '../components/planner/StudyCalendarView';
import { AvailabilityModal } from '../components/planner/AvailabilityModal';
import { ExaminationsModal } from '../components/planner/ExaminationsModal';
import { PlanPreviewModal } from '../components/planner/PlanPreviewModal';
import { RescheduleProposalModal } from '../components/planner/RescheduleProposalModal';
import { VersionHistoryModal } from '../components/planner/VersionHistoryModal';
import type { NavPageId } from '../components/layout/CollapsibleSidebar';

interface StudyPlannerPageProps {
  onNavigate?: (page: NavPageId) => void;
}

const SESSION_TYPE_LABELS: { id: SessionType; label: string }[] = [
  { id: 'new_topic', label: 'New Topic Learning' },
  { id: 'concept_revision', label: 'Concept Revision' },
  { id: 'practice_questions', label: 'Practice Questions' },
  { id: 'numerical_solving', label: 'Numerical Problem Solving' },
  { id: 'mock_assessment', label: 'Mock Assessment' },
  { id: 'previous_questions', label: 'Previous Question Practice' },
  { id: 'active_recall', label: 'Active Recall' },
  { id: 'practical_prep', label: 'Practical Preparation' },
];

export const StudyPlannerPage: React.FC<StudyPlannerPageProps> = ({ onNavigate }) => {
  const { showToast } = useToast();

  const [loading, setLoading] = useState(true);
  const [dashboard, setDashboard] = useState<PlannerDashboardSummary | null>(null);
  const [sessions, setSessions] = useState<StudySessionItem[]>([]);
  const [exams, setExams] = useState<ExaminationItem[]>([]);
  const [availability, setAvailability] = useState<AvailabilityOverview | null>(null);
  const [proposals, setProposals] = useState<ReschedulingProposalItem[]>([]);
  const [versions, setVersions] = useState<StudyPlanVersionItem[]>([]);
  const [revisions, setRevisions] = useState<RevisionScheduleItem[]>([]);
  const [subjects, setSubjects] = useState<SubjectData[]>([]);
  const [profile, setProfile] = useState<StudentProfileData | null>(null);

  // Modals
  const [isAvailabilityOpen, setIsAvailabilityOpen] = useState(false);
  const [isExamsOpen, setIsExamsOpen] = useState(false);
  const [isGenerateOpen, setIsGenerateOpen] = useState(false);
  const [isProposalsOpen, setIsProposalsOpen] = useState(false);
  const [isVersionsOpen, setIsVersionsOpen] = useState(false);
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [selectedSession, setSelectedSession] = useState<StudySessionItem | null>(null);

  // Action states
  const [healingBusy, setHealingBusy] = useState(false);
  const [sessionActionBusy, setSessionActionBusy] = useState(false);

  // Manual Session Form State
  const [newTitle, setNewTitle] = useState('');
  const [newSubjectId, setNewSubjectId] = useState<string>('');
  const [newDate, setNewDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [newStartTime, setNewStartTime] = useState('18:00');
  const [newEndTime, setNewEndTime] = useState('19:00');
  const [newSessionType, setNewSessionType] = useState<SessionType>('new_topic');
  const [newPriority, setNewPriority] = useState<'critical' | 'high' | 'medium' | 'low'>('medium');
  const [newLocked, setNewLocked] = useState(false);

  // Session completion details state
  const [completionConfidence, setCompletionConfidence] = useState<number>(4);
  const [markTopicDone, setMarkTopicDone] = useState<boolean>(true);
  const [actualMinsInput, setActualMinsInput] = useState<string>('');
  const [sessionNotesInput, setSessionNotesInput] = useState<string>('');

  const loadAllPlannerData = useCallback(async () => {
    setLoading(true);
    try {
      const [
        dashData,
        sessData,
        examData,
        availData,
        propData,
        verData,
        revData,
        subjData,
        profData,
      ] = await Promise.all([
        plannerApi.getDashboard().catch(() => null),
        plannerApi.listSessions().catch(() => []),
        plannerApi.listExaminations(true).catch(() => []),
        plannerApi.getAvailability().catch(() => null),
        plannerApi.listRescheduleProposals().catch(() => []),
        plannerApi.listVersions().catch(() => []),
        plannerApi.listRevisions().catch(() => []),
        subjectsApi.getSubjects().catch(() => []),
        profileApi.getProfile().catch(() => null),
      ]);

      setDashboard(dashData);
      setSessions(sessData);
      setExams(examData);
      setAvailability(availData);
      setProposals(propData);
      setVersions(verData);
      setRevisions(revData);
      setSubjects(subjData);
      setProfile(profData);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAllPlannerData();
  }, [loadAllPlannerData]);

  useEffect(() => {
    if (selectedSession) {
      setActualMinsInput(String(selectedSession.actual_duration_minutes || selectedSession.planned_duration_minutes));
      setSessionNotesInput(selectedSession.notes || '');
      setCompletionConfidence(selectedSession.confidence_rating || 4);
      setMarkTopicDone(selectedSession.session_type === 'new_topic');
    }
  }, [selectedSession]);

  const subjectOptions = subjects.length > 0
    ? subjects.map((s) => ({ id: s.id, code: s.code, name: s.name }))
    : (profile?.subjects || []).map((s) => ({ id: s.id, code: s.code, name: s.name }));

  const handleQuickCreateSlot = (dateStr: string, startT: string, endT: string) => {
    setNewDate(dateStr);
    setNewStartTime(startT);
    setNewEndTime(endT);
    setIsAddModalOpen(true);
  };

  const handleAddManualSession = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim()) return;
    try {
      await plannerApi.createSession({
        subject_id: newSubjectId ? Number(newSubjectId) : null,
        title: newTitle.trim(),
        scheduled_date: newDate,
        start_time: newStartTime,
        end_time: newEndTime,
        session_type: newSessionType,
        priority_label: newPriority,
        is_locked: newLocked,
      });
      setIsAddModalOpen(false);
      setNewTitle('');
      showToast('success', 'Study Session Added', `Scheduled "${newTitle}" on ${newDate} (${newStartTime}–${newEndTime}).`);
      await loadAllPlannerData();
    } catch (err: any) {
      showToast('error', 'Schedule Conflict', err.message || 'Could not create study session.');
    }
  };

  const handleMoveSession = async (
    sessionId: number,
    movedDate: string,
    movedStart: string,
    movedEnd: string
  ): Promise<boolean> => {
    try {
      await plannerApi.updateSession(sessionId, {
        scheduled_date: movedDate,
        start_time: movedStart,
        end_time: movedEnd,
      });
      showToast('success', 'Session Rescheduled', `Moved to ${movedDate} (${movedStart}–${movedEnd}).`);
      await loadAllPlannerData();
      return true;
    } catch (err: any) {
      showToast('error', 'Move Rejected by Validator', err.message || 'Cannot move session into overlapping or locked slot.');
      return false;
    }
  };

  const handleTriggerSelfHealing = async () => {
    setHealingBusy(true);
    try {
      await plannerApi.detectMissed();
      const proposal = await plannerApi.triggerReschedule({ trigger_reason: 'manual_request' });
      await loadAllPlannerData();
      if (proposal.status === 'approved') {
        showToast('success', 'Auto-Applied Low-Impact Reschedule', proposal.explanation);
      } else {
        setIsProposalsOpen(true);
        showToast('info', 'Self-Healing Proposal Ready', 'Review proposed replacement slots before applying.');
      }
    } catch (err: any) {
      showToast('info', 'No Rescheduling Needed', err.message || 'All scheduled sessions fit cleanly within your availability.');
    } finally {
      setHealingBusy(false);
    }
  };

  const handleSessionAction = async (
    action: 'start' | 'pause' | 'resume' | 'complete' | 'partial' | 'skip' | 'cancel'
  ) => {
    if (!selectedSession) return;
    setSessionActionBusy(true);
    try {
      const updated = await plannerApi.performSessionAction(selectedSession.id, {
        action,
        actual_duration_minutes: actualMinsInput ? Number(actualMinsInput) : undefined,
        confidence_rating: action === 'complete' || action === 'partial' ? completionConfidence : undefined,
        mark_topic_completed: action === 'complete' ? markTopicDone : false,
        notes: sessionNotesInput,
      });
      setSelectedSession(updated);
      showToast('success', 'Session Updated', `Session marked as ${updated.status.replace('_', ' ')}.`);
      await loadAllPlannerData();
    } catch (err: any) {
      showToast('error', 'Action Failed', err.message);
    } finally {
      setSessionActionBusy(false);
    }
  };

  const handleToggleLock = async () => {
    if (!selectedSession) return;
    setSessionActionBusy(true);
    try {
      const updated = await plannerApi.updateSession(selectedSession.id, {
        is_locked: !selectedSession.is_locked,
      });
      setSelectedSession(updated);
      showToast('info', updated.is_locked ? 'Session Locked' : 'Session Unlocked', updated.is_locked ? 'Protected from automatic rescheduling.' : 'Available for auto-rescheduling.');
      await loadAllPlannerData();
    } catch (err: any) {
      showToast('error', 'Failed to toggle lock', err.message);
    } finally {
      setSessionActionBusy(false);
    }
  };

  const handleDeleteSession = async () => {
    if (!selectedSession) return;
    setSessionActionBusy(true);
    try {
      await plannerApi.deleteSession(selectedSession.id);
      setSelectedSession(null);
      showToast('info', 'Session Deleted', 'Removed from your calendar.');
      await loadAllPlannerData();
    } catch (err: any) {
      showToast('error', 'Delete Failed', err.message);
    } finally {
      setSessionActionBusy(false);
    }
  };

  const handleCompleteRevision = async (revId: number, conf: number) => {
    try {
      await plannerApi.completeRevision(revId, conf, true);
      showToast('success', 'Revision Completed', 'Next spaced repetition interval scheduled based on your confidence.');
      await loadAllPlannerData();
    } catch (err: any) {
      showToast('error', 'Revision Update Failed', err.message);
    }
  };

  const pendingProposals = proposals.filter((p) => p.status === 'pending');

  return (
    <div className="space-y-6 animate-in fade-in duration-300">
      {/* Top Header & Core Action Bar */}
      <div className="flex flex-col xl:flex-row xl:items-center justify-between gap-4 pb-3 border-b border-slate-200 dark:border-slate-800">
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <h1 className="font-heading text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <CalendarIcon className="h-6 w-6 text-indigo-500" />
              Smart Study Planner & Self-Healing Calendar
            </h1>
            {dashboard && (
              <Badge
                variant={
                  dashboard.feasibility_status === 'feasible'
                    ? 'success'
                    : dashboard.feasibility_status === 'overloaded'
                    ? 'destructive'
                    : 'secondary'
                }
                size="sm"
              >
                Workload: {dashboard.feasibility_status.replace('_', ' ').toUpperCase()}
              </Badge>
            )}
          </div>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
            Intelligent conflict-free scheduling, spaced repetition, and adaptive missed-session recovery.
          </p>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <Button variant="outline" size="sm" onClick={() => setIsAvailabilityOpen(true)} className="text-xs font-semibold">
            <Sliders className="h-3.5 w-3.5 mr-1 text-indigo-500" />
            Availability
          </Button>
          <Button variant="outline" size="sm" onClick={() => setIsExamsOpen(true)} className="text-xs font-semibold">
            <GraduationCap className="h-3.5 w-3.5 mr-1 text-amber-500" />
            Exams ({exams.filter((e) => !e.is_completed).length})
          </Button>
          <Button variant="outline" size="sm" onClick={() => setIsVersionsOpen(true)} className="text-xs font-semibold">
            <History className="h-3.5 w-3.5 mr-1" />
            Versions
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={handleTriggerSelfHealing}
            isLoading={healingBusy}
            className="text-xs font-semibold"
          >
            <RefreshCw className="h-3.5 w-3.5 mr-1 text-emerald-500" />
            Reschedule Missed
          </Button>
          <Button variant="outline" size="sm" onClick={() => setIsAddModalOpen(true)} className="text-xs font-semibold">
            <Plus className="h-3.5 w-3.5 mr-1" />
            Manual Session
          </Button>
          <Button variant="primary" size="sm" onClick={() => setIsGenerateOpen(true)} className="text-xs font-bold">
            <Sparkles className="h-3.5 w-3.5 mr-1.5" />
            Generate AI Study Plan
          </Button>
        </div>
      </div>

      {/* Self-Healing Alert Banner if missed sessions or pending proposals exist */}
      {((dashboard?.missed_sessions_count || 0) > 0 || pendingProposals.length > 0) && (
        <Card className="p-4 border-amber-500/40 bg-amber-500/10 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-start gap-2.5">
            <AlertTriangle className="h-5 w-5 text-amber-500 shrink-0 mt-0.5" />
            <div className="text-xs space-y-0.5">
              <p className="font-bold text-slate-900 dark:text-white">
                Self-Healing Attention: {dashboard?.missed_sessions_count || 0} missed session(s) • {pendingProposals.length} pending rescheduling proposal(s)
              </p>
              <p className="text-slate-600 dark:text-slate-300">
                Completed and locked sessions are protected. Generate or review recovery slots without disrupting your commitments.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            {pendingProposals.length > 0 ? (
              <Button variant="primary" size="sm" onClick={() => setIsProposalsOpen(true)} className="text-xs">
                Review & Approve Proposal
              </Button>
            ) : (
              <Button variant="primary" size="sm" onClick={handleTriggerSelfHealing} isLoading={healingBusy} className="text-xs">
                Recover Missed Tasks
              </Button>
            )}
          </div>
        </Card>
      )}

      {/* KPI Row: Real PostgreSQL Numbers Only */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <Card className="p-4">
          <span className="text-[11px] font-semibold text-slate-500">Daily Study Goal (Today)</span>
          <p className="text-xl font-extrabold text-slate-900 dark:text-white mt-1">
            {dashboard?.planned_today_minutes || 0}m planned
          </p>
          <p className="text-[11px] text-emerald-500 font-semibold mt-0.5">
            {dashboard?.actual_today_minutes || 0}m actual studied
          </p>
        </Card>

        <Card className="p-4">
          <span className="text-[11px] font-semibold text-slate-500">Pending Academic Tasks</span>
          <p className="text-xl font-extrabold text-slate-900 dark:text-white mt-1">
            {dashboard?.pending_tasks_count || 0}
          </p>
          <p className="text-[11px] text-slate-400 mt-0.5">
            Missed: {dashboard?.missed_sessions_count || 0}
          </p>
        </Card>

        <Card className="p-4">
          <span className="text-[11px] font-semibold text-slate-500">Upcoming Examinations</span>
          <p className="text-xl font-extrabold text-slate-900 dark:text-white mt-1">
            {dashboard?.upcoming_exams.length || 0}
          </p>
          <p className="text-[11px] text-amber-500 font-semibold mt-0.5 truncate">
            {dashboard?.upcoming_exams[0]
              ? `${dashboard.upcoming_exams[0].subject_code || ''}: ${dashboard.upcoming_exams[0].countdown_label}`
              : 'No exam deadlines set'}
          </p>
        </Card>

        <Card className="p-4">
          <span className="text-[11px] font-semibold text-slate-500">Revision Queue Due</span>
          <p className="text-xl font-extrabold text-slate-900 dark:text-white mt-1">
            {dashboard?.due_revisions_count || 0}
          </p>
          <p className="text-[11px] text-indigo-500 font-semibold mt-0.5">
            Total scheduled: {revisions.length}
          </p>
        </Card>
      </div>

      {/* Main Content Grid: Interactive Calendar + Side Intelligence Panels */}
      <div className="grid grid-cols-1 xl:grid-cols-4 gap-6">
        {/* Left 3 Columns: Interactive FullCalendar */}
        <div className="xl:col-span-3 space-y-6">
          <Card className="p-4 sm:p-5">
            {loading && sessions.length === 0 ? (
              <div className="py-16 text-center text-xs text-slate-400">
                Checking your study availability and loading schedule...
              </div>
            ) : (
              <StudyCalendarView
                sessions={sessions}
                exams={exams}
                windows={availability?.windows || []}
                subjects={subjectOptions}
                onSelectSession={(s) => setSelectedSession(s)}
                onQuickCreateSlot={handleQuickCreateSlot}
                onMoveSession={handleMoveSession}
                onRefresh={loadAllPlannerData}
              />
            )}
          </Card>
        </div>

        {/* Right Column: Today Schedule, Priority Recommendations, Upcoming Exams, Revision Queue */}
        <div className="space-y-4">
          {/* Today's Study Schedule */}
          <Card className="p-4 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="font-heading font-bold text-sm text-slate-900 dark:text-white flex items-center gap-1.5">
                <Clock className="h-4 w-4 text-indigo-500" />
                Today&apos;s Schedule
              </h3>
              <Badge variant="outline" size="sm">{dashboard?.today_sessions.length || 0}</Badge>
            </div>
            {dashboard && dashboard.today_sessions.length > 0 ? (
              <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
                {dashboard.today_sessions.map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => setSelectedSession(s)}
                    className="w-full text-left p-2.5 rounded-xl border border-slate-200 dark:border-slate-800 hover:border-indigo-500/40 bg-slate-50/70 dark:bg-slate-900/50 transition-all text-xs space-y-1"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-mono font-bold text-indigo-500">{s.start_time}–{s.end_time}</span>
                      <Badge variant={s.status === 'completed' ? 'success' : s.status === 'missed' ? 'destructive' : 'outline'} size="sm">
                        {s.status.replace('_', ' ')}
                      </Badge>
                    </div>
                    <p className="font-semibold text-slate-900 dark:text-white truncate">{s.title}</p>
                  </button>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-400">No sessions scheduled for today.</p>
            )}
          </Card>

          {/* Study Priority Recommendations */}
          <Card className="p-4 space-y-3">
            <h3 className="font-heading font-bold text-sm text-slate-900 dark:text-white flex items-center gap-1.5">
              <BrainCircuit className="h-4 w-4 text-violet-500" />
              Priority Recommendations
            </h3>
            {dashboard && dashboard.prioritized_topics.length > 0 ? (
              <div className="space-y-2">
                {dashboard.prioritized_topics.slice(0, 4).map((t: any, idx: number) => (
                  <div key={idx} className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800 text-xs space-y-0.5">
                    <div className="flex items-center justify-between gap-1">
                      <span className="font-semibold text-slate-900 dark:text-white truncate">{t.title}</span>
                      <Badge variant={t.priority_label === 'critical' ? 'destructive' : 'secondary'} size="sm">
                        {t.priority_score}
                      </Badge>
                    </div>
                    <p className="text-[11px] text-slate-500">{t.explanation}</p>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-400">
                Generate a study plan to view weighted topic priority rankings and explanations.
              </p>
            )}
          </Card>

          {/* Spaced Repetition Revision Queue */}
          <Card className="p-4 space-y-3">
            <h3 className="font-heading font-bold text-sm text-slate-900 dark:text-white flex items-center gap-1.5">
              <RotateCw className="h-4 w-4 text-emerald-500" />
              Revision Queue
            </h3>
            {revisions.filter((r) => r.status !== 'completed').length > 0 ? (
              <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
                {revisions
                  .filter((r) => r.status !== 'completed')
                  .slice(0, 5)
                  .map((rv) => (
                    <div key={rv.id} className="p-2.5 rounded-xl border border-slate-200 dark:border-slate-800 text-xs space-y-1.5">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-slate-900 dark:text-white truncate">{rv.topic_title}</span>
                        <Badge variant={rv.status === 'due' ? 'destructive' : 'outline'} size="sm">
                          Day {rv.interval_days}
                        </Badge>
                      </div>
                      <p className="text-[11px] text-slate-400">Due: {rv.due_date}</p>
                      <div className="flex items-center gap-1 pt-0.5">
                        <Button
                          type="button"
                          variant="emerald"
                          size="sm"
                          onClick={() => handleCompleteRevision(rv.id, 4)}
                          className="text-[11px] h-6 px-2"
                        >
                          Complete Review
                        </Button>
                      </div>
                    </div>
                  ))}
              </div>
            ) : (
              <p className="text-xs text-slate-400">
                Complete a new-topic study session to automatically build your Day 1–30 spaced repetition queue.
              </p>
            )}
          </Card>

          {/* Upcoming Examinations Snapshot */}
          <Card className="p-4 space-y-2">
            <div className="flex items-center justify-between">
              <h3 className="font-heading font-bold text-sm text-slate-900 dark:text-white flex items-center gap-1.5">
                <GraduationCap className="h-4 w-4 text-amber-500" />
                Upcoming Exams
              </h3>
              <button
                type="button"
                onClick={() => setIsExamsOpen(true)}
                className="text-[11px] text-indigo-500 hover:underline font-semibold"
              >
                Manage
              </button>
            </div>
            {exams.filter((e) => !e.is_completed).length > 0 ? (
              <div className="space-y-1.5">
                {exams
                  .filter((e) => !e.is_completed)
                  .slice(0, 4)
                  .map((ex) => (
                    <div key={ex.id} className="flex items-center justify-between text-xs p-2 rounded-lg bg-slate-50 dark:bg-slate-900/50">
                      <span className="font-medium text-slate-800 dark:text-slate-200 truncate">
                        {ex.subject_code ? `${ex.subject_code}: ` : ''}{ex.title}
                      </span>
                      <span className="text-[11px] font-bold text-amber-500 shrink-0 ml-2">
                        {ex.countdown_label}
                      </span>
                    </div>
                  ))}
              </div>
            ) : (
              <p className="text-xs text-slate-400">No upcoming exam deadlines registered.</p>
            )}
          </Card>
        </div>
      </div>

      {/* Add Manual Session Modal */}
      <Modal
        isOpen={isAddModalOpen}
        onClose={() => setIsAddModalOpen(false)}
        title="Add Manual Study Session"
        description="Validated against existing sessions on the backend to guarantee zero overlaps."
      >
        <form onSubmit={handleAddManualSession} className="space-y-3">
          <Input
            label="Session Title / Topic *"
            placeholder="e.g. Dynamic Programming Practice"
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
            required
          />
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">Subject</label>
              <select
                value={newSubjectId}
                onChange={(e) => setNewSubjectId(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-xs"
              >
                <option value="">General Study</option>
                {subjectOptions.filter((s) => s.id).map((s) => (
                  <option key={s.id} value={String(s.id)}>{s.code}: {s.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">Session Type</label>
              <select
                value={newSessionType}
                onChange={(e) => setNewSessionType(e.target.value as SessionType)}
                className="mt-1 w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-xs"
              >
                {SESSION_TYPE_LABELS.map((t) => (
                  <option key={t.id} value={t.id}>{t.label}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-3 gap-2">
            <Input label="Date" type="date" value={newDate} onChange={(e) => setNewDate(e.target.value)} required />
            <Input label="Start" type="time" value={newStartTime} onChange={(e) => setNewStartTime(e.target.value)} required />
            <Input label="End" type="time" value={newEndTime} onChange={(e) => setNewEndTime(e.target.value)} required />
          </div>

          <div className="grid grid-cols-2 gap-3 items-center">
            <div>
              <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">Priority</label>
              <select
                value={newPriority}
                onChange={(e) => setNewPriority(e.target.value as any)}
                className="mt-1 w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-xs"
              >
                <option value="critical">Critical</option>
                <option value="high">High</option>
                <option value="medium">Medium</option>
                <option value="low">Low</option>
              </select>
            </div>
            <label className="flex items-center gap-2 text-xs pt-5 cursor-pointer">
              <input type="checkbox" checked={newLocked} onChange={(e) => setNewLocked(e.target.checked)} />
              <span>Lock session (protect from auto-reschedule)</span>
            </label>
          </div>

          <div className="flex justify-end gap-2 pt-3 border-t border-slate-200 dark:border-slate-800">
            <Button type="button" variant="outline" size="sm" onClick={() => setIsAddModalOpen(false)}>Cancel</Button>
            <Button type="submit" variant="primary" size="sm">Save Session</Button>
          </div>
        </form>
      </Modal>

      {/* Session Details & Adaptive Controls Modal */}
      <Modal
        isOpen={Boolean(selectedSession)}
        onClose={() => setSelectedSession(null)}
        title={selectedSession?.title || 'Study Session'}
        description={selectedSession ? `${selectedSession.scheduled_date} • ${selectedSession.start_time}–${selectedSession.end_time} (${selectedSession.planned_duration_minutes}m planned)` : ''}
      >
        {selectedSession && (
          <div className="space-y-4 text-xs">
            <div className="flex items-center gap-2 flex-wrap">
              <Badge variant="outline">{selectedSession.subject_code || 'GENERAL'}</Badge>
              <Badge variant="secondary">{selectedSession.session_type.replace('_', ' ')}</Badge>
              <Badge variant={selectedSession.status === 'completed' ? 'success' : selectedSession.status === 'missed' ? 'destructive' : 'default'}>
                {selectedSession.status.replace('_', ' ').toUpperCase()}
              </Badge>
              {selectedSession.is_locked && (
                <Badge variant="outline" className="text-amber-500">Locked</Badge>
              )}
            </div>

            {selectedSession.learning_objective && (
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/50">
                <p className="font-bold text-slate-700 dark:text-slate-200 mb-0.5">Learning Objective</p>
                <p className="text-slate-600 dark:text-slate-300">{selectedSession.learning_objective}</p>
              </div>
            )}

            {selectedSession.priority_explanation && (
              <div className="p-3 rounded-xl bg-indigo-500/5 border border-indigo-500/20">
                <p className="font-bold text-indigo-500 mb-0.5">
                  Priority Score: {selectedSession.priority_score} ({selectedSession.priority_label})
                </p>
                <p className="text-slate-600 dark:text-slate-300">{selectedSession.priority_explanation}</p>
              </div>
            )}

            <div className="grid grid-cols-2 gap-3">
              <Input
                label="Actual Time Spent (mins)"
                type="number"
                min={0}
                max={600}
                value={actualMinsInput}
                onChange={(e) => setActualMinsInput(e.target.value)}
              />
              <div>
                <label className="text-[11px] font-semibold text-slate-600 dark:text-slate-300">
                  Confidence Rating (1–5)
                </label>
                <select
                  value={completionConfidence}
                  onChange={(e) => setCompletionConfidence(Number(e.target.value))}
                  className="mt-1 w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-2 text-xs"
                >
                  <option value={1}>1 – Needs immediate review</option>
                  <option value={2}>2 – Low confidence</option>
                  <option value={3}>3 – Moderate understanding</option>
                  <option value={4}>4 – Good mastery</option>
                  <option value={5}>5 – Strong mastery</option>
                </select>
              </div>
            </div>

            {selectedSession.topic_id && selectedSession.status !== 'completed' && (
              <label className="flex items-center gap-2 cursor-pointer">
                <input type="checkbox" checked={markTopicDone} onChange={(e) => setMarkTopicDone(e.target.checked)} />
                <span>Mark linked syllabus topic completed & schedule Day 1–30 spaced revision</span>
              </label>
            )}

            <div>
              <label className="text-[11px] font-semibold text-slate-600 dark:text-slate-300">Study Notes</label>
              <textarea
                rows={2}
                value={sessionNotesInput}
                onChange={(e) => setSessionNotesInput(e.target.value)}
                placeholder="Key takeaways, formulas reviewed, or blockers..."
                className="mt-1 w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-xs"
              />
            </div>

            <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-200 dark:border-slate-800">
              {selectedSession.status !== 'completed' && (
                <>
                  {selectedSession.status !== 'in_progress' ? (
                    <Button variant="primary" size="sm" onClick={() => handleSessionAction('start')} isLoading={sessionActionBusy}>
                      <Play className="h-3.5 w-3.5 mr-1" /> Start
                    </Button>
                  ) : (
                    <Button variant="outline" size="sm" onClick={() => handleSessionAction('pause')} isLoading={sessionActionBusy}>
                      <Pause className="h-3.5 w-3.5 mr-1" /> Pause
                    </Button>
                  )}
                  <Button variant="emerald" size="sm" onClick={() => handleSessionAction('complete')} isLoading={sessionActionBusy}>
                    <CheckCircle2 className="h-3.5 w-3.5 mr-1" /> Complete
                  </Button>
                  <Button variant="outline" size="sm" onClick={() => handleSessionAction('partial')} isLoading={sessionActionBusy}>
                    Partial
                  </Button>
                  <Button variant="outline" size="sm" onClick={() => handleSessionAction('skip')} isLoading={sessionActionBusy}>
                    <SkipForward className="h-3.5 w-3.5 mr-1" /> Skip
                  </Button>
                </>
              )}

              <Button variant="outline" size="sm" onClick={handleToggleLock} isLoading={sessionActionBusy}>
                {selectedSession.is_locked ? <Unlock className="h-3.5 w-3.5 mr-1" /> : <Lock className="h-3.5 w-3.5 mr-1" />}
                {selectedSession.is_locked ? 'Unlock' : 'Lock'}
              </Button>

              {onNavigate && selectedSession.status !== 'completed' && (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    localStorage.setItem(
                      'studyorbit_focus_target_session',
                      JSON.stringify({
                        session_id: selectedSession.id,
                        subject_id: selectedSession.subject_id,
                        topic_id: selectedSession.topic_id,
                        title: selectedSession.title,
                        planned_minutes: selectedSession.planned_duration_minutes,
                      })
                    );
                    setSelectedSession(null);
                    onNavigate('timer');
                  }}
                >
                  <Timer className="h-3.5 w-3.5 mr-1 text-indigo-500" /> Focus Timer
                </Button>
              )}

              {onNavigate && (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    const params = new URLSearchParams();
                    if (selectedSession.subject_id) params.set('subjectId', String(selectedSession.subject_id));
                    if (selectedSession.id) params.set('sessionId', String(selectedSession.id));
                    if (selectedSession.title) params.set('topic', selectedSession.title);
                    setSelectedSession(null);
                    window.location.hash = `tutor?${params.toString()}`;
                    onNavigate('tutor');
                  }}
                >
                  <BrainCircuit className="h-3.5 w-3.5 mr-1 text-emerald-500" /> Ask AI Tutor
                </Button>
              )}

              {selectedSession.status !== 'completed' && (
                <Button variant="outline" size="sm" onClick={handleDeleteSession} isLoading={sessionActionBusy} className="text-rose-500 ml-auto">
                  <Trash2 className="h-3.5 w-3.5 mr-1" /> Delete
                </Button>
              )}
            </div>
          </div>
        )}
      </Modal>

      {/* Modals */}
      <AvailabilityModal
        isOpen={isAvailabilityOpen}
        onClose={() => setIsAvailabilityOpen(false)}
        onSaved={loadAllPlannerData}
      />
      <ExaminationsModal
        isOpen={isExamsOpen}
        onClose={() => setIsExamsOpen(false)}
        exams={exams}
        subjects={subjectOptions}
        onUpdated={loadAllPlannerData}
      />
      <PlanPreviewModal
        isOpen={isGenerateOpen}
        onClose={() => setIsGenerateOpen(false)}
        subjects={subjectOptions}
        onApproved={loadAllPlannerData}
      />
      <RescheduleProposalModal
        isOpen={isProposalsOpen}
        onClose={() => setIsProposalsOpen(false)}
        proposals={proposals}
        onResolved={loadAllPlannerData}
      />
      <VersionHistoryModal
        isOpen={isVersionsOpen}
        onClose={() => setIsVersionsOpen(false)}
        versions={versions}
        onRestored={loadAllPlannerData}
      />
    </div>
  );
};
