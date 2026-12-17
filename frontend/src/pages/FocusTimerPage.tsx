import React, { useState, useEffect, useRef } from 'react';
import {
  Timer,
  Play,
  Pause,
  RotateCcw,
  Square,
  CheckCircle2,
  Link2,
  Clock,
  Maximize2,
  Minimize2,
  FileText,
  MessageSquare,
  Calendar,
  BookOpen,
  Sparkles,
} from 'lucide-react';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { useToast } from '../context/ToastContext';
import { subjectsApi, SubjectData } from '../api/subjects';
import { plannerApi, StudySessionItem, FocusTimerLogItem } from '../api/planner';
import { focusModeApi, FocusWorkspaceData } from '../api/phase10';
import { documentsApi, DocumentData } from '../api/documents';
import type { NavPageId } from '../components/layout/CollapsibleSidebar';

const ACTIVE_TIMER_STORAGE_KEY = 'studyorbit_active_focus_timer_v1';

interface FocusTimerPageProps {
  onNavigate?: (page: NavPageId) => void;
}

interface PersistedTimerState {
  timerId: number | null;
  clientSessionUuid: string;
  mode: 'pomodoro' | 'custom' | 'short_break' | 'long_break';
  plannedMinutes: number;
  sessionId: number | null;
  subjectId: number | null;
  topicId: number | null;
  sessionObjective: string;
  quickNotes: string;
  startedAtEpochMs: number | null;
  accumulatedBeforePauseSec: number;
  isRunning: boolean;
}

export const FocusTimerPage: React.FC<FocusTimerPageProps> = ({ onNavigate }) => {
  const { showToast } = useToast();
  const [subjects, setSubjects] = useState<SubjectData[]>([]);
  const [scheduledSessions, setScheduledSessions] = useState<StudySessionItem[]>([]);
  const [recentLogs, setRecentLogs] = useState<FocusTimerLogItem[]>([]);
  const [documents, setDocuments] = useState<DocumentData[]>([]);
  const [workspace, setWorkspace] = useState<FocusWorkspaceData | null>(null);

  const [activeTab, setActiveTab] = useState<'focus' | 'productivity'>('focus');
  const [isFullscreen, setIsFullscreen] = useState(false);

  const [mode, setMode] = useState<'pomodoro' | 'custom' | 'short_break' | 'long_break'>('pomodoro');
  const [customMinutes, setCustomMinutes] = useState<number>(45);
  const [shortBreakMins, setShortBreakMins] = useState<number>(5);
  const [longBreakMins, setLongBreakMins] = useState<number>(15);

  const [selectedSessionId, setSelectedSessionId] = useState<number | ''>('');
  const [selectedSubjectId, setSelectedSubjectId] = useState<number | ''>('');
  const [selectedTopicId, setSelectedTopicId] = useState<number | ''>('');
  const [sessionObjective, setSessionObjective] = useState<string>('');
  const [quickNotes, setQuickNotes] = useState<string>('');
  const [reflectionText, setReflectionText] = useState<string>('');
  const [saveNotesToNotebook, setSaveNotesToNotebook] = useState<boolean>(true);
  const [confidenceRating, setConfidenceRating] = useState<number>(4);

  const [markSessionDoneOnFinish, setMarkSessionDoneOnFinish] = useState<boolean>(false);
  const [markTopicMasteredConfirm, setMarkTopicMasteredConfirm] = useState<boolean>(false);

  const [activeTimerId, setActiveTimerId] = useState<number | null>(null);
  const [clientUuid, setClientUuid] = useState<string>(
    () => `ft_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`
  );
  const [isRunning, setIsRunning] = useState(false);
  const [startedAtMs, setStartedAtMs] = useState<number | null>(null);
  const [accumulatedSec, setAccumulatedSec] = useState<number>(0);
  const [nowTickMs, setNowTickMs] = useState<number>(() => Date.now());

  const completedHandledRef = useRef(false);

  const loadContext = async () => {
    try {
      const [subjs, sess, logs, docs, ws] = await Promise.all([
        subjectsApi.getSubjects().catch(() => []),
        plannerApi.listSessions({ status: 'scheduled' }).catch(() => []),
        plannerApi.listFocusLogs().catch(() => []),
        documentsApi.getDocuments().catch(() => []),
        focusModeApi.getWorkspace().catch(() => null),
      ]);
      setSubjects(subjs);
      setScheduledSessions(sess);
      setRecentLogs(logs);
      setDocuments(docs);
      setWorkspace(ws);
      if (subjs.length > 0 && !selectedSubjectId) {
        setSelectedSubjectId(subjs[0].id);
      }
    } catch {
      // Quiet fallback
    }
  };

  useEffect(() => {
    loadContext();

    // Support launch from Study Planner or Knowledge Graph
    const targetRaw = localStorage.getItem('studyorbit_focus_target_session');
    if (targetRaw) {
      try {
        const parsed = JSON.parse(targetRaw);
        if (parsed.session_id) setSelectedSessionId(parsed.session_id);
        if (parsed.subject_id) setSelectedSubjectId(parsed.subject_id);
        if (parsed.topic_id) setSelectedTopicId(parsed.topic_id);
        if (parsed.title) setSessionObjective(parsed.title);
        if (parsed.planned_minutes && parsed.planned_minutes !== 25) {
          setMode('custom');
          setCustomMinutes(Math.min(180, Math.max(10, parsed.planned_minutes)));
        }
      } catch {
        // Ignore parse error
      }
      localStorage.removeItem('studyorbit_focus_target_session');
    }

    // Recover active timer across browser refresh safely using real timestamps
    const savedRaw = localStorage.getItem(ACTIVE_TIMER_STORAGE_KEY);
    if (savedRaw) {
      try {
        const saved: PersistedTimerState = JSON.parse(savedRaw);
        setActiveTimerId(saved.timerId);
        setClientUuid(saved.clientSessionUuid);
        setMode(saved.mode);
        if (saved.sessionId) setSelectedSessionId(saved.sessionId);
        if (saved.subjectId) setSelectedSubjectId(saved.subjectId);
        if (saved.topicId) setSelectedTopicId(saved.topicId);
        if (saved.sessionObjective) setSessionObjective(saved.sessionObjective);
        if (saved.quickNotes) setQuickNotes(saved.quickNotes);
        setStartedAtMs(saved.startedAtEpochMs);
        setAccumulatedSec(saved.accumulatedBeforePauseSec);
        setIsRunning(saved.isRunning);
      } catch {
        localStorage.removeItem(ACTIVE_TIMER_STORAGE_KEY);
      }
    }
  }, []);

  const selectedSubject = subjects.find((s) => s.id === Number(selectedSubjectId));
  const availableTopics = (selectedSubject?.units || []).flatMap((u) => u.topics || []);
  const relevantDocs = documents.filter(
    (d) => !selectedSubjectId || d.subject_id === Number(selectedSubjectId)
  );

  const plannedMinutes =
    mode === 'pomodoro'
      ? 25
      : mode === 'custom'
      ? customMinutes
      : mode === 'short_break'
      ? shortBreakMins
      : longBreakMins;

  const totalTargetSec = plannedMinutes * 60;
  const elapsedSec =
    accumulatedSec +
    (isRunning && startedAtMs ? Math.max(0, Math.floor((nowTickMs - startedAtMs) / 1000)) : 0);
  const secondsLeft = Math.max(0, totalTargetSec - elapsedSec);

  // Persist state on changes so refresh recovers accurately
  useEffect(() => {
    if (activeTimerId !== null || accumulatedSec > 0 || isRunning || quickNotes.trim()) {
      const state: PersistedTimerState = {
        timerId: activeTimerId,
        clientSessionUuid: clientUuid,
        mode,
        plannedMinutes,
        sessionId: selectedSessionId ? Number(selectedSessionId) : null,
        subjectId: selectedSubjectId ? Number(selectedSubjectId) : null,
        topicId: selectedTopicId ? Number(selectedTopicId) : null,
        sessionObjective,
        quickNotes,
        startedAtEpochMs: startedAtMs,
        accumulatedBeforePauseSec: accumulatedSec,
        isRunning,
      };
      localStorage.setItem(ACTIVE_TIMER_STORAGE_KEY, JSON.stringify(state));
    }
  }, [
    activeTimerId,
    clientUuid,
    mode,
    plannedMinutes,
    selectedSessionId,
    selectedSubjectId,
    selectedTopicId,
    sessionObjective,
    quickNotes,
    startedAtMs,
    accumulatedSec,
    isRunning,
  ]);

  useEffect(() => {
    if (!isRunning) return;
    const iv = setInterval(() => {
      setNowTickMs(Date.now());
    }, 1000);
    return () => clearInterval(iv);
  }, [isRunning]);

  useEffect(() => {
    if (isRunning && secondsLeft === 0 && !completedHandledRef.current) {
      completedHandledRef.current = true;
      finishTimer('complete');
    }
  }, [isRunning, secondsLeft]);

  const startOrResumeTimer = async () => {
    const now = Date.now();
    completedHandledRef.current = false;

    if (activeTimerId === null) {
      const freshUuid = `ft_${now}_${Math.random().toString(36).slice(2, 8)}`;
      setClientUuid(freshUuid);
      try {
        const res = await focusModeApi.startSession({
          client_session_uuid: freshUuid,
          session_id: selectedSessionId ? Number(selectedSessionId) : null,
          subject_id: selectedSubjectId ? Number(selectedSubjectId) : null,
          topic_id: selectedTopicId ? Number(selectedTopicId) : null,
          mode,
          planned_minutes: plannedMinutes,
          session_objective: sessionObjective.trim(),
          linked_document_ids: relevantDocs.slice(0, 5).map((d) => d.id),
        });
        setActiveTimerId(res.timer_log_id);
      } catch {
        try {
          const log = await plannerApi.startFocusTimer({
            client_session_uuid: freshUuid,
            session_id: selectedSessionId ? Number(selectedSessionId) : null,
            subject_id: selectedSubjectId ? Number(selectedSubjectId) : null,
            topic_id: selectedTopicId ? Number(selectedTopicId) : null,
            mode,
            planned_minutes: plannedMinutes,
          });
          setActiveTimerId(log.id);
        } catch {
          // Allow offline local countdown safely
        }
      }
      setStartedAtMs(now);
      setNowTickMs(now);
      setIsRunning(true);
      showToast('info', 'Focus Timer Started', `Tracking real study timestamps for ${plannedMinutes}m.`);
    } else if (!isRunning) {
      setStartedAtMs(now);
      setNowTickMs(now);
      setIsRunning(true);
      try {
        await focusModeApi.updateSession(activeTimerId, {
          action: 'resume',
          elapsed_seconds: accumulatedSec,
          fullscreen_used: isFullscreen,
        });
      } catch {
        // Fallback silently
      }
    }
  };

  const pauseTimer = async () => {
    if (!isRunning) return;
    const currentTotal = elapsedSec;
    setAccumulatedSec(currentTotal);
    setStartedAtMs(null);
    setIsRunning(false);
    if (activeTimerId !== null) {
      try {
        await focusModeApi.updateSession(activeTimerId, {
          action: 'pause',
          elapsed_seconds: currentTotal,
          quick_notes: quickNotes,
        });
      } catch {
        // Quiet
      }
    }
    showToast('warning', 'Focus Timer Paused', `${Math.floor(currentTotal / 60)}m ${currentTotal % 60}s active time recorded (paused time excluded).`);
  };

  const finishTimer = async (action: 'complete' | 'stop') => {
    const finalElapsed = elapsedSec;
    setIsRunning(false);
    setStartedAtMs(null);

    if (activeTimerId !== null) {
      try {
        await focusModeApi.updateSession(activeTimerId, {
          action,
          elapsed_seconds: finalElapsed,
          quick_notes: quickNotes,
          reflection_text: reflectionText,
          fullscreen_used: isFullscreen,
          mark_linked_session_completed: markSessionDoneOnFinish,
          mark_topic_completed: markSessionDoneOnFinish && markTopicMasteredConfirm,
          confidence_rating: selectedTopicId ? confidenceRating : null,
          save_quick_notes_to_notebook: saveNotesToNotebook && Boolean(quickNotes.trim()),
        });
        showToast(
          'success',
          action === 'complete' ? 'Focus Session Logged!' : 'Focus Timer Stopped & Saved',
          `Recorded ${Math.max(0, Math.round(finalElapsed / 60))} minute(s) into PostgreSQL.`
        );
      } catch (err: any) {
        showToast('error', 'Failed to persist log', err.message);
      }
    }

    localStorage.removeItem(ACTIVE_TIMER_STORAGE_KEY);
    setActiveTimerId(null);
    setAccumulatedSec(0);
    setQuickNotes('');
    setReflectionText('');
    await loadContext();
  };

  const resetTimer = () => {
    setIsRunning(false);
    setStartedAtMs(null);
    setAccumulatedSec(0);
    setActiveTimerId(null);
    localStorage.removeItem(ACTIVE_TIMER_STORAGE_KEY);
    showToast('info', 'Timer Reset', 'Ready for a fresh focus block.');
  };

  const switchMode = (newMode: typeof mode) => {
    if (isRunning) return;
    setMode(newMode);
    setAccumulatedSec(0);
    setStartedAtMs(null);
    setActiveTimerId(null);
    localStorage.removeItem(ACTIVE_TIMER_STORAGE_KEY);
  };

  const minutes = Math.floor(secondsLeft / 60);
  const seconds = secondsLeft % 60;
  const timeDisplay = `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
  const progressPercent = totalTargetSec > 0 ? Math.min(100, (elapsedSec / totalTargetSec) * 100) : 0;

  return (
    <div
      className={`${
        isFullscreen ? 'fixed inset-0 z-50 overflow-y-auto bg-[#F8FAFC] dark:bg-[#0B1120] p-6' : 'max-w-5xl mx-auto'
      } space-y-6 animate-in fade-in duration-300`}
    >
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="font-heading text-2xl sm:text-3xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Timer className="h-7 w-7 text-indigo-500" />
            Focus Timer &amp; Workspace
          </h1>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
            Distraction-reduced, timestamp-grounded study workspace. Paused time is excluded, and completing a timer never marks a topic mastered without your confirmation.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant={activeTab === 'focus' ? 'primary' : 'outline'}
            size="sm"
            onClick={() => setActiveTab('focus')}
          >
            Focus Timer
          </Button>
          <Button
            variant={activeTab === 'productivity' ? 'primary' : 'outline'}
            size="sm"
            onClick={() => setActiveTab('productivity')}
          >
            Daily Productivity
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => setIsFullscreen((f) => !f)}
            aria-label="Toggle fullscreen focus mode"
          >
            {isFullscreen ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
          </Button>
        </div>
      </div>

      {activeTab === 'focus' ? (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-start">
          {/* Left / Center Timer Column */}
          <div className="lg:col-span-2 space-y-5">
            <div className="inline-flex rounded-2xl p-1.5 bg-slate-100 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-800 w-full">
              {(
                [
                  { id: 'pomodoro', label: 'Pomodoro (25m)' },
                  { id: 'custom', label: `Custom (${customMinutes}m)` },
                  { id: 'short_break', label: `Short Break (${shortBreakMins}m)` },
                  { id: 'long_break', label: `Long Break (${longBreakMins}m)` },
                ] as const
              ).map((m) => (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => switchMode(m.id)}
                  disabled={isRunning}
                  className={`flex-1 py-2 rounded-xl text-xs font-bold transition-all ${
                    mode === m.id
                      ? 'bg-indigo-600 text-white shadow-md'
                      : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
                  } disabled:opacity-50`}
                >
                  {m.label}
                </button>
              ))}
            </div>

            <Card className="p-6 sm:p-8 text-center border-indigo-500/30 bg-white dark:bg-slate-900/80 shadow-xl space-y-5">
              {mode !== 'pomodoro' && !isRunning && activeTimerId === null && (
                <div className="max-w-xs mx-auto flex items-center justify-center gap-2 text-xs">
                  <label className="font-semibold text-slate-500">Duration (mins):</label>
                  <input
                    type="number"
                    min={1}
                    max={180}
                    value={mode === 'custom' ? customMinutes : mode === 'short_break' ? shortBreakMins : longBreakMins}
                    onChange={(e) => {
                      const v = Math.max(1, Math.min(180, Number(e.target.value) || 25));
                      if (mode === 'custom') setCustomMinutes(v);
                      else if (mode === 'short_break') setShortBreakMins(v);
                      else setLongBreakMins(v);
                    }}
                    className="w-20 rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2 py-1 text-center font-bold"
                  />
                </div>
              )}

              {/* Context Selectors: Session, Subject, Topic & Objective */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-left">
                <div>
                  <label className="text-[11px] font-bold text-slate-400 uppercase tracking-wider flex items-center gap-1">
                    <Link2 className="h-3 w-3" /> Link Scheduled Session
                  </label>
                  <select
                    value={selectedSessionId}
                    onChange={(e) => setSelectedSessionId(e.target.value ? Number(e.target.value) : '')}
                    disabled={isRunning || activeTimerId !== null}
                    className="mt-1 w-full text-xs font-semibold py-2 px-3 rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-800 dark:text-slate-200"
                  >
                    <option value="">Free Focus</option>
                    {scheduledSessions.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.scheduled_date} {s.start_time} • {s.title}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">
                    Subject
                  </label>
                  <select
                    value={selectedSubjectId}
                    onChange={(e) => {
                      setSelectedSubjectId(e.target.value ? Number(e.target.value) : '');
                      setSelectedTopicId('');
                    }}
                    disabled={isRunning || activeTimerId !== null}
                    className="mt-1 w-full text-xs font-semibold py-2 px-3 rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-800 dark:text-slate-200"
                  >
                    <option value="">General Study</option>
                    {subjects.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.code}: {s.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">
                    Study Topic
                  </label>
                  <select
                    value={selectedTopicId}
                    onChange={(e) => setSelectedTopicId(e.target.value ? Number(e.target.value) : '')}
                    disabled={isRunning || activeTimerId !== null}
                    className="mt-1 w-full text-xs font-semibold py-2 px-3 rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-800 dark:text-slate-200"
                  >
                    <option value="">Entire Subject / General</option>
                    {availableTopics.map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.title}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="text-left">
                <label className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">
                  Session Objective
                </label>
                <input
                  type="text"
                  value={sessionObjective}
                  onChange={(e) => setSessionObjective(e.target.value)}
                  placeholder="e.g., Derive banker's safety algorithm & solve 3 numericals"
                  className="mt-1 w-full text-xs py-2 px-3 rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white"
                />
              </div>

              {/* Digital Readout */}
              <div className="py-2">
                <div className="text-6xl sm:text-8xl font-heading font-black tracking-tighter text-slate-900 dark:text-white font-mono">
                  {timeDisplay}
                </div>
                <div className="w-full bg-slate-100 dark:bg-slate-800 h-2.5 rounded-full mt-4 overflow-hidden max-w-sm mx-auto">
                  <div
                    className="h-full bg-indigo-600 transition-all duration-300"
                    style={{ width: `${progressPercent}%` }}
                  />
                </div>
                <p className="text-[11px] text-slate-400 mt-2">
                  Active Elapsed: {Math.floor(elapsedSec / 60)}m {elapsedSec % 60}s / Target: {plannedMinutes}m
                </p>
              </div>

              {/* Explicit Student Confirmations */}
              {selectedSessionId !== '' && (
                <div className="max-w-md mx-auto space-y-1.5 text-left text-xs p-3 rounded-xl bg-slate-50 dark:bg-slate-800/40">
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={markSessionDoneOnFinish}
                      onChange={(e) => setMarkSessionDoneOnFinish(e.target.checked)}
                    />
                    <span>Mark linked study session completed when timer stops</span>
                  </label>
                  {markSessionDoneOnFinish && (
                    <label className="flex items-center gap-2 cursor-pointer pl-5 text-emerald-600 dark:text-emerald-400">
                      <input
                        type="checkbox"
                        checked={markTopicMasteredConfirm}
                        onChange={(e) => setMarkTopicMasteredConfirm(e.target.checked)}
                      />
                      <span>Explicitly confirm topic mastery &amp; schedule spaced repetition</span>
                    </label>
                  )}
                </div>
              )}

              {/* Controls */}
              <div className="flex items-center justify-center gap-3 flex-wrap">
                <Button variant="outline" size="md" onClick={resetTimer} title="Reset timer" className="h-12 w-12 rounded-2xl p-0">
                  <RotateCcw className="h-5 w-5" />
                </Button>

                {!isRunning ? (
                  <Button variant="primary" size="lg" onClick={startOrResumeTimer} className="h-12 px-7 text-sm font-bold rounded-2xl gap-2">
                    <Play className="h-5 w-5" />
                    <span>{activeTimerId ? 'Resume Focus' : 'Start Focus'}</span>
                  </Button>
                ) : (
                  <Button variant="outline" size="lg" onClick={pauseTimer} className="h-12 px-7 text-sm font-bold rounded-2xl gap-2">
                    <Pause className="h-5 w-5" />
                    <span>Pause</span>
                  </Button>
                )}

                {activeTimerId !== null && (
                  <Button variant="emerald" size="lg" onClick={() => finishTimer('stop')} className="h-12 px-6 text-sm font-bold rounded-2xl gap-2">
                    <Square className="h-4 w-4" />
                    <span>Stop &amp; Save Log</span>
                  </Button>
                )}
              </div>
            </Card>

            {/* Quick Notes & Reflection */}
            <Card className="p-5 space-y-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="font-heading font-bold text-sm text-slate-900 dark:text-white flex items-center gap-1.5">
                  <FileText className="h-4 w-4 text-indigo-500" />
                  Quick Study Notes &amp; Reflection
                </h3>
                <label className="flex items-center gap-1.5 cursor-pointer text-slate-600 dark:text-slate-300">
                  <input
                    type="checkbox"
                    checked={saveNotesToNotebook}
                    onChange={(e) => setSaveNotesToNotebook(e.target.checked)}
                  />
                  Save notes to Academic Notebook on completion
                </label>
              </div>
              <textarea
                rows={4}
                value={quickNotes}
                onChange={(e) => setQuickNotes(e.target.value)}
                placeholder="Jot key formulas, questions to verify, or edge cases while studying..."
                className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 p-3 text-xs"
              />
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 items-center">
                <input
                  type="text"
                  value={reflectionText}
                  onChange={(e) => setReflectionText(e.target.value)}
                  placeholder="Quick learning reflection (optional)..."
                  className="sm:col-span-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 px-3 py-2 text-xs"
                />
                <div className="flex items-center justify-between gap-2">
                  <span className="text-slate-500 font-semibold">Confidence:</span>
                  <select
                    value={confidenceRating}
                    onChange={(e) => setConfidenceRating(Number(e.target.value))}
                    className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-2 py-1"
                  >
                    <option value={1}>1 / 5</option>
                    <option value={2}>2 / 5</option>
                    <option value={3}>3 / 5</option>
                    <option value={4}>4 / 5</option>
                    <option value={5}>5 / 5</option>
                  </select>
                </div>
              </div>
            </Card>
          </div>

          {/* Right Column: Linked Resources, AI Help & Focus History */}
          <div className="space-y-5">
            <Card className="p-5 space-y-3 text-xs">
              <h3 className="font-heading font-bold text-sm text-slate-900 dark:text-white flex items-center gap-1.5">
                <BookOpen className="h-4 w-4 text-violet-500" />
                Topic Support &amp; Resources
              </h3>
              {relevantDocs.length === 0 ? (
                <p className="text-slate-400">No documents linked for the selected subject yet.</p>
              ) : (
                <ul className="space-y-1.5">
                  {relevantDocs.slice(0, 5).map((doc) => (
                    <li
                      key={doc.id}
                      className="p-2 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 truncate"
                    >
                      {doc.filename} ({doc.file_type.toUpperCase()})
                    </li>
                  ))}
                </ul>
              )}
              {onNavigate && (
                <div className="pt-2 flex flex-col gap-2">
                  <Button variant="outline" size="sm" onClick={() => onNavigate('tutor')} className="justify-start gap-1.5">
                    <MessageSquare className="h-3.5 w-3.5 text-indigo-500" />
                    Ask AI Tutor for Help
                  </Button>
                  <Button variant="outline" size="sm" onClick={() => onNavigate('learning-studio')} className="justify-start gap-1.5">
                    <Sparkles className="h-3.5 w-3.5 text-emerald-500" />
                    Open Revision Notes &amp; Flashcards
                  </Button>
                </div>
              )}
            </Card>

            <Card className="p-5 space-y-3">
              <h3 className="font-heading font-bold text-sm text-slate-900 dark:text-white flex items-center gap-1.5">
                <Clock className="h-4 w-4 text-indigo-500" />
                Recent Verified Focus History ({recentLogs.length})
              </h3>
              {recentLogs.length === 0 ? (
                <p className="text-xs text-slate-400">No focus sessions recorded yet.</p>
              ) : (
                <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
                  {recentLogs.map((log) => (
                    <div
                      key={log.id}
                      className="flex items-center justify-between p-2.5 rounded-xl border border-slate-200 dark:border-slate-800 text-xs"
                    >
                      <div className="flex items-center gap-2">
                        <CheckCircle2
                          className={`h-4 w-4 ${
                            log.status === 'completed' ? 'text-emerald-500' : 'text-indigo-500'
                          }`}
                        />
                        <div>
                          <p className="font-semibold text-slate-800 dark:text-slate-200 uppercase">
                            {log.mode.replace('_', ' ')} • {Math.round(log.actual_seconds / 60)}m logged
                          </p>
                          <p className="text-[11px] text-slate-400">
                            Started {new Date(log.started_at).toLocaleString()}
                          </p>
                        </div>
                      </div>
                      <Badge variant={log.status === 'completed' ? 'success' : 'outline'} size="sm">
                        {log.status}
                      </Badge>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </div>
        </div>
      ) : (
        /* Module 20: Unified Personal Academic Productivity Panel */
        <div className="space-y-5">
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <Card className="p-4">
              <span className="text-[11px] font-bold text-slate-500 uppercase">Planned Today</span>
              <p className="text-2xl font-extrabold text-slate-900 dark:text-white mt-1">
                {workspace?.planned_minutes_today ?? 0}m
              </p>
              <p className="text-[11px] text-slate-400">Scheduled timetable blocks</p>
            </Card>
            <Card className="p-4">
              <span className="text-[11px] font-bold text-slate-500 uppercase">Recorded Active</span>
              <p className="text-2xl font-extrabold text-emerald-600 dark:text-emerald-400 mt-1">
                {workspace?.recorded_active_minutes_today ?? 0}m
              </p>
              <p className="text-[11px] text-slate-400">Verified completed duration</p>
            </Card>
            <Card className="p-4">
              <span className="text-[11px] font-bold text-slate-500 uppercase">Due Revisions</span>
              <p className="text-2xl font-extrabold text-amber-600 dark:text-amber-400 mt-1">
                {workspace?.revision_reminders.length ?? 0}
              </p>
              <p className="text-[11px] text-slate-400">Spaced repetition queue</p>
            </Card>
            <Card className="p-4">
              <span className="text-[11px] font-bold text-slate-500 uppercase">Upcoming Exams</span>
              <p className="text-2xl font-extrabold text-indigo-600 dark:text-indigo-400 mt-1">
                {workspace?.upcoming_deadlines.length ?? 0}
              </p>
              <p className="text-[11px] text-slate-400">Saved exam deadlines</p>
            </Card>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <Card className="p-5 space-y-3">
              <h3 className="font-heading font-bold text-sm text-slate-900 dark:text-white flex items-center gap-1.5">
                <Calendar className="h-4 w-4 text-indigo-500" />
                Today&apos;s Academic Tasks ({workspace?.daily_tasks.length ?? 0})
              </h3>
              {(workspace?.daily_tasks || []).length === 0 ? (
                <p className="text-xs text-slate-400">No study sessions scheduled for today.</p>
              ) : (
                <div className="space-y-2">
                  {(workspace?.daily_tasks || []).map((t: any) => (
                    <div
                      key={t.id}
                      className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 flex items-center justify-between gap-2 text-xs"
                    >
                      <div>
                        <p className="font-bold text-slate-900 dark:text-white">{t.title}</p>
                        <p className="text-[11px] text-slate-500">
                          {t.start_time}–{t.end_time} • Planned {t.planned_duration_minutes}m / Recorded {t.actual_duration_minutes}m
                        </p>
                      </div>
                      <Badge variant={t.status === 'completed' ? 'success' : 'outline'} size="sm">
                        {t.status}
                      </Badge>
                    </div>
                  ))}
                </div>
              )}
            </Card>

            <Card className="p-5 space-y-3">
              <h3 className="font-heading font-bold text-sm text-slate-900 dark:text-white flex items-center gap-1.5">
                <FileText className="h-4 w-4 text-emerald-500" />
                Recent Notes &amp; Exam Deadlines
              </h3>
              <div className="space-y-2 text-xs">
                {(workspace?.upcoming_deadlines || []).map((ex: any) => (
                  <div key={ex.id} className="p-2.5 rounded-xl border border-slate-200 dark:border-slate-800 flex justify-between">
                    <span className="font-semibold text-slate-800 dark:text-slate-200">{ex.title}</span>
                    <Badge variant="warning" size="sm">{ex.exam_date || 'No date'}</Badge>
                  </div>
                ))}
                {(workspace?.recent_notes || []).map((nt) => (
                  <div key={nt.id} className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800">
                    <p className="font-semibold text-slate-800 dark:text-slate-200">{nt.title}</p>
                  </div>
                ))}
              </div>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
};
