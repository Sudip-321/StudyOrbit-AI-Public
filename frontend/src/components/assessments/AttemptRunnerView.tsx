import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Clock,
  CheckCircle2,
  XCircle,
  Bookmark,
  Flag,
  HelpCircle,
  ChevronLeft,
  ChevronRight,
  Send,
  RefreshCw,
  FileDown,
  Sparkles,
  AlertTriangle,
  Loader2,
  BookOpen,
} from 'lucide-react';
import { Card } from '../ui/Card';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import {
  assessmentsApi,
  AttemptDetailResponse,
  AttemptQuestionItem,
} from '../../api/assessments';
import { AcademicMarkdownRenderer } from '../learning/AcademicMarkdownRenderer';
import { MermaidDiagramViewer } from '../learning/MermaidDiagramViewer';
import { learningApi } from '../../api/learning';
import { useToast } from '../../context/ToastContext';

interface AttemptRunnerViewProps {
  attemptDetail: AttemptDetailResponse;
  onAttemptUpdated: (updated: AttemptDetailResponse) => void;
  onExit: () => void;
  onNavigate?: (page: string) => void;
  onPracticeIncorrect?: () => Promise<void> | void;
}

const SUBJECTIVE_TYPES = new Set([
  'short_answer',
  'long_answer',
  'conceptual',
  'programming',
  'diagram',
]);

function formatTimer(seconds: number | null | undefined): string {
  if (seconds == null || seconds < 0) return '00:00';
  const hrs = Math.floor(seconds / 3600);
  const mins = Math.floor((seconds % 3600) / 60);
  const secs = Math.floor(seconds % 60);
  const mm = String(mins).padStart(2, '0');
  const ss = String(secs).padStart(2, '0');
  return hrs > 0 ? `${String(hrs).padStart(2, '0')}:${mm}:${ss}` : `${mm}:${ss}`;
}

function isAnsweredPayload(qType: string, payload: any): boolean {
  if (!payload) return false;
  if (qType === 'mcq' || qType === 'true_false') {
    return typeof payload?.selected_option_index === 'number';
  }
  if (qType === 'multi_select') {
    return Array.isArray(payload?.selected_option_indices) && payload.selected_option_indices.length > 0;
  }
  if (qType === 'match_following') {
    return payload?.pairs && Object.keys(payload.pairs).length > 0;
  }
  if (qType === 'numerical') {
    return payload?.numeric_value !== undefined && payload?.numeric_value !== '' && payload?.numeric_value !== null;
  }
  return Boolean(String(payload?.text || payload?.code || '').trim());
}

export const AttemptRunnerView: React.FC<AttemptRunnerViewProps> = ({
  attemptDetail,
  onAttemptUpdated,
  onExit,
  onNavigate,
  onPracticeIncorrect,
}) => {
  const { showToast } = useToast();
  const { attempt, assessment, questions } = attemptDetail;
  const isCompleted = attempt.status !== 'in_progress';

  const [currentIdx, setCurrentIdx] = useState(0);
  const [creatingAsset, setCreatingAsset] = useState<null | 'note' | 'flashcards'>(null);
  const [createdAssetBanner, setCreatedAssetBanner] = useState<{ kind: 'note' | 'flashcards'; title: string } | null>(null);
  const [draftAnswers, setDraftAnswers] = useState<Record<number, any>>(() => {
    const init: Record<number, any> = {};
    questions.forEach((q) => {
      init[q.id] = q.answer_payload || {};
    });
    return init;
  });
  const [savingId, setSavingId] = useState<number | null>(null);
  const [lastSavedLabel, setLastSavedLabel] = useState<string>('');
  const [submitting, setSubmitting] = useState(false);
  const [reevaluatingId, setReevaluatingId] = useState<number | null>(null);
  const [exportingType, setExportingType] = useState<string | null>(null);
  const [confirmSubmitOpen, setConfirmSubmitOpen] = useState(false);

  // Sync draftAnswers when parent switches attempts
  useEffect(() => {
    const next: Record<number, any> = {};
    questions.forEach((q) => {
      next[q.id] = q.answer_payload || {};
    });
    setDraftAnswers(next);
  }, [attempt.id, attempt.status]);

  // Server-anchored monotonic countdown for timed mock exams
  const [remainingSec, setRemainingSec] = useState<number | null>(
    attempt.remaining_seconds ?? null
  );
  const autoSubmittedOnExpiryRef = useRef(false);

  useEffect(() => {
    setRemainingSec(attempt.remaining_seconds ?? null);
    autoSubmittedOnExpiryRef.current = false;
  }, [attempt.id, attempt.remaining_seconds, attempt.status]);

  useEffect(() => {
    if (isCompleted || remainingSec === null) return;
    const id = window.setInterval(() => {
      setRemainingSec((prev) => {
        if (prev === null) return null;
        if (prev <= 1) {
          if (!autoSubmittedOnExpiryRef.current) {
            autoSubmittedOnExpiryRef.current = true;
            void handleAutoExpireSubmit();
          }
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => window.clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isCompleted, attempt.id]);

  const activeQuestion: AttemptQuestionItem | undefined = questions[currentIdx];

  const handleAutoExpireSubmit = async () => {
    try {
      const updated = await assessmentsApi.getAttempt(attempt.id);
      onAttemptUpdated(updated);
      showToast('warning', 'Exam Time Elapsed', 'Server finalized your timed examination.');
    } catch {
      try {
        const res = await assessmentsApi.submitAttempt(attempt.id, {
          idempotency_key: `expire-${attempt.id}`,
        });
        onAttemptUpdated(res);
      } catch {
        // Ignore duplicate
      }
    }
  };

  const persistAnswer = async (
    q: AttemptQuestionItem,
    overridePayload?: any,
    opts?: { is_marked_for_review?: boolean; is_skipped?: boolean; request_hint?: boolean }
  ) => {
    if (isCompleted) return;
    const payloadToSave = overridePayload !== undefined ? overridePayload : draftAnswers[q.id] || {};
    setSavingId(q.id);
    try {
      const res = await assessmentsApi.saveAttemptAnswer(attempt.id, {
        question_id: q.id,
        answer_payload: payloadToSave,
        is_marked_for_review: opts?.is_marked_for_review,
        is_skipped: opts?.is_skipped,
        request_hint: opts?.request_hint,
      });
      onAttemptUpdated(res);
      setLastSavedLabel(new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }));
      if (res.remaining_seconds !== undefined && res.remaining_seconds !== null) {
        setRemainingSec(res.remaining_seconds);
      }
      return res;
    } catch (err: any) {
      showToast('error', 'Save Failed', err?.message || 'Could not auto-save answer.');
      try {
        const refreshed = await assessmentsApi.getAttempt(attempt.id);
        onAttemptUpdated(refreshed);
      } catch {
        // keep current
      }
    } finally {
      setSavingId(null);
    }
  };

  const handlePayloadChange = (q: AttemptQuestionItem, nextPayload: any, autoSave = false) => {
    setDraftAnswers((prev) => ({ ...prev, [q.id]: nextPayload }));
    if (autoSave) {
      void persistAnswer(q, nextPayload);
    }
  };

  const handleSubmitExam = async () => {
    setSubmitting(true);
    setConfirmSubmitOpen(false);
    try {
      const trailing = questions.map((q) => ({
        question_id: q.id,
        answer_payload: draftAnswers[q.id] ?? q.answer_payload ?? {},
      }));
      const idemKey =
        typeof crypto !== 'undefined' && crypto.randomUUID
          ? crypto.randomUUID()
          : `sub-${attempt.id}-${Date.now()}`;
      const res = await assessmentsApi.submitAttempt(attempt.id, {
        idempotency_key: idemKey,
        answers: trailing,
      });
      onAttemptUpdated(res);
      showToast('success', 'Assessment Submitted', 'All objective and subjective answers evaluated.');
    } catch (err: any) {
      showToast('error', 'Submission Error', err?.message || 'Could not submit attempt.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleReevaluate = async (qId: number) => {
    setReevaluatingId(qId);
    try {
      const res = await assessmentsApi.reevaluateSubjective(attempt.id, qId);
      onAttemptUpdated(res);
      showToast('success', 'Re-evaluated', 'Updated AI rubric evaluation for this response.');
    } catch (err: any) {
      showToast('error', 'Re-evaluation Error', err?.message || 'Could not re-evaluate answer.');
    } finally {
      setReevaluatingId(null);
    }
  };

  const handleExport = async (
    sourceType: 'assessment_question_paper' | 'assessment_answer_key' | 'assessment_report',
    sourceId: number
  ) => {
    setExportingType(sourceType);
    try {
      const res = await assessmentsApi.exportArtifact(sourceType, sourceId, 'pdf');
      showToast('success', 'PDF Downloaded', `Generated ${res.filename}`);
    } catch (err: any) {
      showToast('error', 'Export Blocked', err?.message || 'Export unavailable.');
    } finally {
      setExportingType(null);
    }
  };

  const handleExplainWithTutor = (q: AttemptQuestionItem) => {
    const prompt = `Help me deeply understand this assessment question and why the correct answer holds:\n\nQuestion (${q.topic_label || assessment.title}):\n${q.prompt_text}\n\nCorrect Answer / Model Key:\n${JSON.stringify(q.correct_answer_json || {})}\n\nMy Answer:\n${JSON.stringify(q.answer_payload || {})}`;
    try {
      sessionStorage.setItem('studyorbit_tutor_prefill_prompt', prompt);
    } catch {
      // ignore storage errors
    }
    if (onNavigate) {
      onNavigate('tutor');
    } else {
      showToast('info', 'Tutor Prompt Ready', 'Open AI Tutor Studio to ask this follow-up.');
    }
  };

  const handleReportGenerateNotes = async () => {
    setCreatingAsset('note');
    try {
      const weakTopics = Array.from(
        new Set(questions.filter((q) => q.is_correct === false && q.topic_label).map((q) => String(q.topic_label)))
      );
      const focusTopic =
        weakTopics.length > 0 ? `${assessment.title}: ${weakTopics.slice(0, 3).join(', ')}` : assessment.title;
      const note = await learningApi.generateNote({
        note_type: 'short_revision',
        subject_id: assessment.subject_ids_json?.[0] || null,
        custom_topic: focusTopic,
        language: (assessment.language as any) || 'en',
        note_length: 'standard',
        save_to_notebook: true,
      });
      setCreatedAssetBanner({ kind: 'note', title: note.title });
      showToast('success', 'Revision Notes Saved', `Generated "${note.title}" in Notes & Flashcards.`);
    } catch (err: any) {
      showToast('error', 'Note Generation Failed', err?.message || 'Could not generate revision notes.');
    } finally {
      setCreatingAsset(null);
    }
  };

  const handleReportCreateFlashcards = async () => {
    setCreatingAsset('flashcards');
    try {
      const deck = await learningApi.generateFlashcards({
        deck_title: `${assessment.title} Flashcards`,
        subject_id: assessment.subject_ids_json?.[0] || null,
        count: 6,
        language: (assessment.language as any) || 'en',
      });
      setCreatedAssetBanner({ kind: 'flashcards', title: deck.title });
      showToast('success', 'Flashcards Created', `Generated "${deck.title}" in Notes & Flashcards.`);
    } catch (err: any) {
      showToast('error', 'Flashcard Error', err?.message || 'Could not create flashcards.');
    } finally {
      setCreatingAsset(null);
    }
  };

  const handleRecommendRevisionSession = () => {
    const weakTopics = Array.from(
      new Set(questions.filter((q) => q.is_correct === false && q.topic_label).map((q) => String(q.topic_label)))
    );
    try {
      sessionStorage.setItem(
        'studyorbit_planner_suggested_topic',
        JSON.stringify({
          title: `Revise: ${weakTopics.slice(0, 2).join(', ') || assessment.title}`,
          subject_id: assessment.subject_ids_json?.[0] || null,
          source: 'assessment_report',
        })
      );
    } catch {
      // ignore
    }
    showToast('info', 'Study Planner Ready', 'Schedule a revision session for your missed assessment topics.');
    if (onNavigate) onNavigate('planner');
  };

  const pct = useMemo(() => {
    if (!attempt.total_max_marks || attempt.total_max_marks <= 0) return 0;
    return Math.round((attempt.obtained_marks / attempt.total_max_marks) * 1000) / 10;
  }, [attempt.obtained_marks, attempt.total_max_marks]);

  const hasSubjective = useMemo(
    () => questions.some((q) => SUBJECTIVE_TYPES.has(q.question_type)),
    [questions]
  );

  // ============================================================================
  // Post-Submission / Evaluated Review View
  // ============================================================================
  if (isCompleted) {
    return (
      <div className="space-y-6 animate-in fade-in duration-200">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <Badge variant={attempt.status === 'expired' ? 'warning' : 'success'} size="sm">
                {attempt.status.toUpperCase()}
              </Badge>
              <Badge variant="outline" size="sm">
                {assessment.mode.replace('_', ' ')}
              </Badge>
              {hasSubjective && (
                <Badge variant="info" size="sm">
                  Includes AI-Estimated Practice Evaluation
                </Badge>
              )}
            </div>
            <h2 className="text-xl font-heading font-bold text-slate-900 dark:text-white mt-1.5">
              {assessment.title} — Evaluation Report
            </h2>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => handleExport('assessment_question_paper', assessment.id)}
              disabled={exportingType !== null}
            >
              <FileDown className="h-4 w-4 mr-1.5" /> Question Paper PDF
            </Button>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => handleExport('assessment_answer_key', assessment.id)}
              disabled={exportingType !== null}
            >
              <FileDown className="h-4 w-4 mr-1.5" /> Answer Key PDF
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={() => handleExport('assessment_report', attempt.id)}
              disabled={exportingType !== null}
            >
              <FileDown className="h-4 w-4 mr-1.5" /> Report PDF
            </Button>
            <Button variant="ghost" size="sm" onClick={onExit}>
              Back to Studio
            </Button>
          </div>
        </div>

        {/* Score Breakdown Cards */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <Card className="p-4 border-indigo-200 dark:border-indigo-900/60 bg-indigo-50/40 dark:bg-indigo-950/20">
            <p className="text-xs font-semibold text-slate-500 dark:text-slate-400">Final Score</p>
            <p className="text-2xl font-extrabold text-indigo-600 dark:text-indigo-400 mt-1">
              {attempt.obtained_marks} / {attempt.total_max_marks}
            </p>
            <p className="text-xs text-slate-500 mt-0.5">{pct}% overall accuracy</p>
          </Card>
          <Card className="p-4">
            <p className="text-xs font-semibold text-slate-500 dark:text-slate-400">Deterministic Objective</p>
            <p className="text-2xl font-extrabold text-emerald-600 dark:text-emerald-400 mt-1">
              {attempt.objective_marks} marks
            </p>
            <p className="text-xs text-slate-500 mt-0.5">
              {attempt.correct_count} correct • {attempt.incorrect_count} incorrect • {attempt.unanswered_count} skipped
            </p>
          </Card>
          <Card className="p-4">
            <p className="text-xs font-semibold text-slate-500 dark:text-slate-400">
              AI-Estimated Practice Evaluation
            </p>
            <p className="text-2xl font-extrabold text-amber-600 dark:text-amber-400 mt-1">
              {attempt.ai_estimated_subjective_marks} marks
            </p>
            <p className="text-xs text-slate-500 mt-0.5">Rubric-clamped practice feedback</p>
          </Card>
          <Card className="p-4">
            <p className="text-xs font-semibold text-slate-500 dark:text-slate-400">Difficulty & Time</p>
            <p className="text-2xl font-extrabold text-slate-900 dark:text-white mt-1 capitalize">
              {attempt.adaptive_current_difficulty}
            </p>
            <p className="text-xs text-slate-500 mt-0.5">
              {Math.max(1, Math.round(attempt.time_spent_seconds / 60))} min spent
            </p>
          </Card>
        </div>

        {/* Report Post-Assessment Study Actions */}
        <Card className="p-4 space-y-3 border-slate-200 dark:border-slate-800">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-bold text-slate-700 dark:text-slate-200">
              Next Study Actions from This Report
            </span>
            <div className="flex flex-wrap gap-2">
              <Button
                variant="secondary"
                size="sm"
                onClick={() => {
                  const missed = questions.filter((q) => q.is_correct === false);
                  const focusQ = missed[0] || questions[0];
                  if (focusQ) handleExplainWithTutor(focusQ);
                }}
              >
                <Sparkles className="h-3.5 w-3.5 mr-1" /> Explain Weak Concepts with AI Tutor
              </Button>
              <Button
                variant="secondary"
                size="sm"
                disabled={creatingAsset !== null}
                onClick={() => void handleReportGenerateNotes()}
              >
                {creatingAsset === 'note' ? 'Generating Notes...' : 'Generate Revision Notes'}
              </Button>
              <Button
                variant="secondary"
                size="sm"
                disabled={creatingAsset !== null}
                onClick={() => void handleReportCreateFlashcards()}
              >
                {creatingAsset === 'flashcards' ? 'Creating Flashcards...' : 'Create Flashcards'}
              </Button>
              {attempt.incorrect_count > 0 && onPracticeIncorrect && (
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => void onPracticeIncorrect()}
                >
                  Practice Incorrect Questions ({attempt.incorrect_count})
                </Button>
              )}
              <Button variant="secondary" size="sm" onClick={handleRecommendRevisionSession}>
                Recommend Revision Session
              </Button>
            </div>
          </div>
          {createdAssetBanner && (
            <div className="p-2.5 rounded-xl bg-emerald-50/70 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-900 flex flex-wrap items-center justify-between gap-2 text-xs">
              <span>
                Saved {createdAssetBanner.kind === 'note' ? 'Revision Note' : 'Flashcard Deck'}:{' '}
                <strong>{createdAssetBanner.title}</strong>
              </span>
              {onNavigate && (
                <Button variant="primary" size="sm" onClick={() => onNavigate('learning-studio')}>
                  Open Notes & Flashcards
                </Button>
              )}
            </div>
          )}
        </Card>

        {/* Question-by-Question Review */}
        <div className="space-y-4">
          {questions.map((q, idx) => {
            const isSubj = SUBJECTIVE_TYPES.has(q.question_type);
            return (
              <Card key={q.id} className="p-5 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-bold px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300">
                      Q{idx + 1} • {q.question_type.replace('_', ' ').toUpperCase()}
                    </span>
                    <Badge variant="outline" size="sm" className="capitalize">
                      {q.difficulty}
                    </Badge>
                    {q.topic_label && (
                      <Badge variant="outline" size="sm">
                        {q.topic_label}
                      </Badge>
                    )}
                    {isSubj && (
                      <Badge variant="warning" size="sm">
                        AI-Estimated Practice Evaluation
                      </Badge>
                    )}
                  </div>
                  <div className="flex items-center gap-2">
                    {q.is_correct === true ? (
                      <span className="inline-flex items-center gap-1 text-xs font-bold text-emerald-600 dark:text-emerald-400">
                        <CheckCircle2 className="h-4 w-4" /> +{q.awarded_marks} / {q.max_marks}
                      </span>
                    ) : q.is_correct === false ? (
                      <span className="inline-flex items-center gap-1 text-xs font-bold text-rose-600 dark:text-rose-400">
                        <XCircle className="h-4 w-4" /> {q.awarded_marks} / {q.max_marks}
                      </span>
                    ) : (
                      <span className="text-xs font-bold text-slate-500">
                        {q.awarded_marks} / {q.max_marks} marks
                      </span>
                    )}
                  </div>
                </div>

                <div className="text-sm text-slate-900 dark:text-slate-100">
                  <AcademicMarkdownRenderer content={q.prompt_text} />
                </div>

                {q.code_snippet && (
                  <pre className="p-3 rounded-lg bg-slate-900 text-slate-100 text-xs overflow-x-auto">
                    <code>{q.code_snippet}</code>
                  </pre>
                )}
                {q.diagram_mermaid && (
                  <MermaidDiagramViewer syntax={q.diagram_mermaid} title="Question Diagram" />
                )}

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                  <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                    <p className="font-semibold text-slate-500 mb-1">Your Response</p>
                    <p className="text-slate-800 dark:text-slate-200 whitespace-pre-wrap">
                      {formatStudentResponse(q)}
                    </p>
                  </div>
                  <div className="p-3 rounded-lg bg-emerald-50/50 dark:bg-emerald-950/20 border border-emerald-200 dark:border-emerald-900/50">
                    <p className="font-semibold text-emerald-700 dark:text-emerald-400 mb-1">
                      Official Answer / Rubric Model Key
                    </p>
                    <p className="text-slate-800 dark:text-slate-200 whitespace-pre-wrap">
                      {formatCorrectKey(q)}
                    </p>
                  </div>
                </div>

                {q.answer_explanation && (
                  <div className="p-3 rounded-lg bg-indigo-50/40 dark:bg-indigo-950/20 border border-indigo-100 dark:border-indigo-900/50 text-xs">
                    <p className="font-semibold text-indigo-700 dark:text-indigo-400 mb-1">Explanation</p>
                    <AcademicMarkdownRenderer content={q.answer_explanation} />
                  </div>
                )}

                {q.evaluation_feedback_json?.feedback_summary && (
                  <div className="p-3 rounded-lg bg-amber-50/40 dark:bg-amber-950/20 border border-amber-200 dark:border-amber-900/50 text-xs space-y-1">
                    <p className="font-semibold text-amber-700 dark:text-amber-400">
                      AI Rubric Feedback:
                    </p>
                    <p className="text-slate-700 dark:text-slate-300">
                      {q.evaluation_feedback_json.feedback_summary}
                    </p>
                    {Array.isArray(q.evaluation_feedback_json.missing_points) &&
                      q.evaluation_feedback_json.missing_points.length > 0 && (
                        <p className="text-rose-600 dark:text-rose-400">
                          Missing points: {q.evaluation_feedback_json.missing_points.join('; ')}
                        </p>
                      )}
                  </div>
                )}

                {Array.isArray(q.citations_json) && q.citations_json.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {q.citations_json.map((c, ci) => (
                      <span
                        key={ci}
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300"
                      >
                        <BookOpen className="h-3 w-3" />
                        {c.document_name || 'Verified Course Material'}
                        {c.page_number ? ` (p. ${c.page_number})` : ''}
                      </span>
                    ))}
                  </div>
                )}

                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <Button variant="secondary" size="sm" onClick={() => handleExplainWithTutor(q)}>
                    <Sparkles className="h-3.5 w-3.5 mr-1.5" /> Explain with AI Tutor
                  </Button>
                  {isSubj && (
                    <Button
                      variant="ghost"
                      size="sm"
                      disabled={reevaluatingId === q.id}
                      onClick={() => handleReevaluate(q.id)}
                    >
                      {reevaluatingId === q.id ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin mr-1.5" />
                      ) : (
                        <RefreshCw className="h-3.5 w-3.5 mr-1.5" />
                      )}
                      Re-evaluate Subjective Answer
                    </Button>
                  )}
                </div>
              </Card>
            );
          })}
        </div>
      </div>
    );
  }

  // ============================================================================
  // Active Assessment / Timed Mock Exam Execution View
  // ============================================================================
  const currentPayload = activeQuestion ? draftAnswers[activeQuestion.id] || {} : {};

  return (
    <div className="space-y-4 animate-in fade-in duration-200">
      {/* Top Runner Header */}
      <Card className="p-4 flex flex-wrap items-center justify-between gap-3 sticky top-16 z-20 bg-white/95 dark:bg-slate-900/95 backdrop-blur border-indigo-200 dark:border-indigo-900/60">
        <div>
          <div className="flex items-center gap-2">
            <Badge variant="info" size="sm">
              {assessment.mode.replace('_', ' ').toUpperCase()}
            </Badge>
            <Badge variant="outline" size="sm" className="capitalize">
              Adaptive Difficulty: {attempt.adaptive_current_difficulty}
            </Badge>
            {savingId ? (
              <span className="text-xs text-indigo-500 flex items-center gap-1">
                <Loader2 className="h-3 w-3 animate-spin" /> Saving...
              </span>
            ) : lastSavedLabel ? (
              <span className="text-xs text-emerald-600 dark:text-emerald-400">
                Auto-saved at {lastSavedLabel}
              </span>
            ) : null}
          </div>
          <h2 className="font-heading font-bold text-base text-slate-900 dark:text-white mt-1">
            {assessment.title}
          </h2>
        </div>

        <div className="flex items-center gap-3">
          {remainingSec !== null && (
            <div
              data-testid="server-exam-timer"
              className={`px-3 py-1.5 rounded-xl border font-mono text-sm font-bold flex items-center gap-1.5 ${
                remainingSec <= 120
                  ? 'bg-rose-50 dark:bg-rose-950/40 border-rose-300 dark:border-rose-800 text-rose-600 dark:text-rose-400 animate-pulse'
                  : 'bg-slate-100 dark:bg-slate-800 border-slate-200 dark:border-slate-700 text-slate-800 dark:text-slate-100'
              }`}
            >
              <Clock className="h-4 w-4" />
              {formatTimer(remainingSec)}
            </div>
          )}

          <Button
            variant="primary"
            size="sm"
            disabled={submitting}
            onClick={() => setConfirmSubmitOpen(true)}
          >
            {submitting ? <Loader2 className="h-4 w-4 animate-spin mr-1.5" /> : <Send className="h-4 w-4 mr-1.5" />}
            Submit {assessment.mode === 'mock_exam' ? 'Exam' : 'Quiz'}
          </Button>
          <Button variant="ghost" size="sm" onClick={onExit}>
            Pause & Exit
          </Button>
        </div>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-5">
        {/* Main Question Card */}
        <div className="lg:col-span-3 space-y-4">
          {activeQuestion ? (
            <Card className="p-6 space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-bold px-2.5 py-1 rounded-lg bg-indigo-50 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-300">
                    Question {currentIdx + 1} of {questions.length}
                  </span>
                  <Badge variant="outline" size="sm">
                    {activeQuestion.question_type.replace('_', ' ').toUpperCase()}
                  </Badge>
                  <Badge variant="outline" size="sm" className="capitalize">
                    {activeQuestion.difficulty}
                  </Badge>
                  {activeQuestion.topic_label && (
                    <Badge variant="outline" size="sm">
                      {activeQuestion.topic_label}
                    </Badge>
                  )}
                </div>
                <span className="text-xs font-semibold text-slate-500">
                  {activeQuestion.max_marks} marks
                  {activeQuestion.negative_marks > 0 ? ` (-${activeQuestion.negative_marks} wrong)` : ''}
                </span>
              </div>

              <div className="text-base text-slate-900 dark:text-slate-100 leading-relaxed">
                <AcademicMarkdownRenderer content={activeQuestion.prompt_text} />
              </div>

              {activeQuestion.code_snippet && (
                <pre className="p-3.5 rounded-xl bg-slate-900 text-slate-100 text-xs overflow-x-auto">
                  <code>{activeQuestion.code_snippet}</code>
                </pre>
              )}

              {activeQuestion.diagram_mermaid && (
                <MermaidDiagramViewer syntax={activeQuestion.diagram_mermaid} title="Reference Diagram" />
              )}

              {/* Answer Input Control by Question Type */}
              {renderQuestionInput(activeQuestion, currentPayload, (p, saveNow) =>
                handlePayloadChange(activeQuestion, p, saveNow)
              )}

              {/* Revealed Hints */}
              {activeQuestion.revealed_hints && activeQuestion.revealed_hints.length > 0 && (
                <div className="p-3 rounded-xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900/50 text-xs space-y-1">
                  <p className="font-bold text-amber-700 dark:text-amber-400">Hints:</p>
                  {activeQuestion.revealed_hints.map((h, i) => (
                    <p key={i} className="text-slate-700 dark:text-slate-300">• {h}</p>
                  ))}
                </div>
              )}

              {/* Immediate Feedback Banner (Practice Mode only) */}
              {assessment.immediate_feedback &&
                attemptDetail.immediate_feedback &&
                activeQuestion.scoring_status === 'auto_scored' && (
                  <div
                    className={`p-3 rounded-xl border text-xs ${
                      activeQuestion.is_correct
                        ? 'bg-emerald-50 dark:bg-emerald-950/30 border-emerald-200 dark:border-emerald-900 text-emerald-800 dark:text-emerald-200'
                        : 'bg-rose-50 dark:bg-rose-950/30 border-rose-200 dark:border-rose-900 text-rose-800 dark:text-rose-200'
                    }`}
                  >
                    <p className="font-bold">
                      {activeQuestion.is_correct ? 'Correct Answer!' : 'Incorrect Answer'} ({activeQuestion.awarded_marks} / {activeQuestion.max_marks} marks)
                    </p>
                    {activeQuestion.answer_explanation && (
                      <p className="mt-1 opacity-90">{activeQuestion.answer_explanation}</p>
                    )}
                  </div>
                )}

              {/* Action Controls */}
              <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-slate-200 dark:border-slate-800">
                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() =>
                      persistAnswer(activeQuestion, currentPayload, {
                        is_marked_for_review: !activeQuestion.is_marked_for_review,
                      })
                    }
                  >
                    <Flag className="h-3.5 w-3.5 mr-1.5" />
                    {activeQuestion.is_marked_for_review ? 'Unmark Review' : 'Mark for Review'}
                  </Button>
                  {activeQuestion.hints_count > 0 && assessment.mode !== 'mock_exam' && (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => persistAnswer(activeQuestion, currentPayload, { request_hint: true })}
                    >
                      <HelpCircle className="h-3.5 w-3.5 mr-1.5" /> Hint
                    </Button>
                  )}
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => persistAnswer(activeQuestion, currentPayload)}
                  >
                    <Bookmark className="h-3.5 w-3.5 mr-1.5" /> Save Answer
                  </Button>
                </div>

                <div className="flex items-center gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={currentIdx === 0}
                    onClick={() => {
                      void persistAnswer(activeQuestion, currentPayload);
                      setCurrentIdx((i) => Math.max(0, i - 1));
                    }}
                  >
                    <ChevronLeft className="h-4 w-4 mr-1" /> Previous
                  </Button>
                  {currentIdx < questions.length - 1 ? (
                    <Button
                      variant="primary"
                      size="sm"
                      onClick={async () => {
                        const savedRes = await persistAnswer(activeQuestion, currentPayload);
                        if (assessment.mode === 'adaptive') {
                          const targetDiff =
                            savedRes?.adaptive_current_difficulty ||
                            attempt.adaptive_current_difficulty ||
                            'medium';
                          const unseenMatch = questions.findIndex(
                            (q, idx) =>
                              idx > currentIdx &&
                              !isAnsweredPayload(q.question_type, draftAnswers[q.id]) &&
                              q.difficulty === targetDiff
                          );
                          if (unseenMatch !== -1) {
                            setCurrentIdx(unseenMatch);
                            return;
                          }
                        }
                        setCurrentIdx((i) => Math.min(questions.length - 1, i + 1));
                      }}
                    >
                      Save & Next <ChevronRight className="h-4 w-4 ml-1" />
                    </Button>
                  ) : (
                    <Button
                      variant="primary"
                      size="sm"
                      onClick={() => setConfirmSubmitOpen(true)}
                    >
                      Finish & Review Submit
                    </Button>
                  )}
                </div>
              </div>
            </Card>
          ) : null}
        </div>

        {/* Question Navigation Palette */}
        <div className="space-y-4">
          <Card className="p-4 space-y-3">
            <h3 className="font-heading font-bold text-sm text-slate-900 dark:text-white">
              Question Palette
            </h3>
            <div className="grid grid-cols-5 gap-2">
              {questions.map((q, idx) => {
                const answered = isAnsweredPayload(q.question_type, draftAnswers[q.id]);
                const marked = q.is_marked_for_review;
                const isCurr = idx === currentIdx;
                let cls = 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 border-slate-200 dark:border-slate-700';
                if (marked) {
                  cls = 'bg-amber-100 dark:bg-amber-950/60 text-amber-800 dark:text-amber-300 border-amber-400';
                } else if (answered) {
                  cls = 'bg-emerald-100 dark:bg-emerald-950/60 text-emerald-800 dark:text-emerald-300 border-emerald-400';
                }
                return (
                  <button
                    key={q.id}
                    type="button"
                    onClick={() => {
                      if (activeQuestion) {
                        void persistAnswer(activeQuestion, draftAnswers[activeQuestion.id]);
                      }
                      setCurrentIdx(idx);
                    }}
                    className={`h-9 rounded-lg text-xs font-bold border transition ${cls} ${
                      isCurr ? 'ring-2 ring-indigo-500 ring-offset-1 dark:ring-offset-slate-900' : ''
                    }`}
                  >
                    {idx + 1}
                  </button>
                );
              })}
            </div>
            <div className="pt-2 border-t border-slate-200 dark:border-slate-800 text-[11px] text-slate-500 space-y-1">
              <p>• Green: Answered • Amber: Marked for Review</p>
              {assessment.mode === 'mock_exam' && (
                <p>• Answer keys remain strictly locked until submission or server expiration.</p>
              )}
            </div>
          </Card>
        </div>
      </div>

      {/* Confirm Submit Modal */}
      {confirmSubmitOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/70 backdrop-blur-sm">
          <Card className="w-full max-w-md p-6 space-y-4">
            <div className="flex items-center gap-3">
              <div className="p-2.5 rounded-xl bg-amber-100 text-amber-600 dark:bg-amber-950/50 dark:text-amber-400">
                <AlertTriangle className="h-5 w-5" />
              </div>
              <div>
                <h3 className="font-heading font-bold text-base text-slate-900 dark:text-white">
                  Submit {assessment.mode === 'mock_exam' ? 'Mock Examination' : 'Assessment'}?
                </h3>
                <p className="text-xs text-slate-500">
                  Answered {questions.filter((q) => isAnsweredPayload(q.question_type, draftAnswers[q.id])).length} of {questions.length} questions.
                </p>
              </div>
            </div>
            <p className="text-xs text-slate-600 dark:text-slate-300">
              Once submitted, answers cannot be edited. Subjective answers will be evaluated via AI practice rubric.
            </p>
            <div className="flex justify-end gap-2">
              <Button variant="ghost" size="sm" onClick={() => setConfirmSubmitOpen(false)}>
                Keep Working
              </Button>
              <Button variant="primary" size="sm" onClick={handleSubmitExam} disabled={submitting}>
                Confirm Submit
              </Button>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
};

function renderQuestionInput(
  q: AttemptQuestionItem,
  payload: any,
  onChange: (nextPayload: any, autoSave?: boolean) => void
) {
  const qType = q.question_type;

  if (qType === 'mcq' || qType === 'true_false') {
    const opts: string[] = Array.isArray(q.options_json) && q.options_json.length > 0
      ? q.options_json
      : qType === 'true_false'
      ? ['True', 'False']
      : [];
    const selected = payload?.selected_option_index;
    return (
      <div className="space-y-2.5">
        {opts.map((opt, i) => (
          <label
            key={i}
            className={`flex items-start gap-3 p-3.5 rounded-xl border cursor-pointer transition ${
              selected === i
                ? 'border-indigo-500 bg-indigo-50/70 dark:bg-indigo-950/40'
                : 'border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800/50'
            }`}
          >
            <input
              type="radio"
              name={`q-${q.id}`}
              checked={selected === i}
              onChange={() => onChange({ selected_option_index: i }, true)}
              className="mt-0.5 accent-indigo-600"
            />
            <span className="text-sm text-slate-800 dark:text-slate-100">{opt}</span>
          </label>
        ))}
      </div>
    );
  }

  if (qType === 'multi_select') {
    const opts: string[] = Array.isArray(q.options_json) ? q.options_json : [];
    const chosen: number[] = Array.isArray(payload?.selected_option_indices)
      ? payload.selected_option_indices
      : [];
    return (
      <div className="space-y-2.5">
        <p className="text-xs text-slate-500">Select all options that apply:</p>
        {opts.map((opt, i) => {
          const checked = chosen.includes(i);
          return (
            <label
              key={i}
              className={`flex items-start gap-3 p-3.5 rounded-xl border cursor-pointer transition ${
                checked
                  ? 'border-indigo-500 bg-indigo-50/70 dark:bg-indigo-950/40'
                  : 'border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800/50'
              }`}
            >
              <input
                type="checkbox"
                checked={checked}
                onChange={() => {
                  const next = checked ? chosen.filter((x) => x !== i) : [...chosen, i].sort();
                  onChange({ selected_option_indices: next }, true);
                }}
                className="mt-0.5 accent-indigo-600"
              />
              <span className="text-sm text-slate-800 dark:text-slate-100">{opt}</span>
            </label>
          );
        })}
      </div>
    );
  }

  if (qType === 'match_following') {
    const leftItems: string[] = Array.isArray(q.options_json?.left_items)
      ? q.options_json.left_items
      : [];
    const rightItems: string[] = Array.isArray(q.options_json?.right_items)
      ? q.options_json.right_items
      : [];
    const pairs: Record<string, string> = payload?.pairs || {};
    return (
      <div className="space-y-2.5">
        {leftItems.map((left, i) => (
          <div
            key={i}
            className="grid grid-cols-1 sm:grid-cols-2 gap-2 items-center p-3 rounded-xl border border-slate-200 dark:border-slate-800"
          >
            <span className="text-sm font-medium text-slate-800 dark:text-slate-200">{left}</span>
            <select
              value={pairs[left] || ''}
              onChange={(e) => {
                onChange({ pairs: { ...pairs, [left]: e.target.value } }, true);
              }}
              className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
            >
              <option value="">-- Select match --</option>
              {rightItems.map((r, ri) => (
                <option key={ri} value={r}>
                  {r}
                </option>
              ))}
            </select>
          </div>
        ))}
      </div>
    );
  }

  if (qType === 'numerical') {
    return (
      <div className="space-y-2">
        <label className="block text-xs font-semibold text-slate-600 dark:text-slate-400">
          Enter exact numerical value
        </label>
        <input
          type="number"
          step="any"
          value={payload?.numeric_value ?? ''}
          onChange={(e) => onChange({ numeric_value: e.target.value, unit: payload?.unit || '' }, false)}
          placeholder="e.g., 9.81"
          className="w-full sm:w-64 px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
        />
      </div>
    );
  }

  if (qType === 'fill_blank') {
    return (
      <div>
        <input
          type="text"
          value={payload?.text || ''}
          onChange={(e) => onChange({ text: e.target.value }, false)}
          placeholder="Type exact missing term or phrase..."
          className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
        />
      </div>
    );
  }

  // Subjective: short_answer, long_answer, conceptual, programming, diagram
  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between text-xs text-slate-500">
        <span>
          {qType === 'programming'
            ? 'Write your code/algorithm & complexity analysis (scored via AI-estimated rubric):'
            : 'Write your structured academic response (scored via AI-estimated practice rubric):'}
        </span>
      </div>
      <textarea
        rows={qType === 'long_answer' || qType === 'programming' ? 7 : 4}
        value={payload?.text || ''}
        onChange={(e) => onChange({ text: e.target.value }, false)}
        placeholder="Type your clear explanation, steps, formulas, or solution..."
        className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm font-sans"
      />
    </div>
  );
}

function formatStudentResponse(q: AttemptQuestionItem): string {
  const p = q.answer_payload;
  if (!p) return 'Unanswered';
  if (typeof p.selected_option_index === 'number' && Array.isArray(q.options_json)) {
    return q.options_json[p.selected_option_index] ?? `Option #${p.selected_option_index + 1}`;
  }
  if (Array.isArray(p.selected_option_indices) && Array.isArray(q.options_json)) {
    return p.selected_option_indices.map((i: number) => q.options_json[i] ?? i).join(', ') || 'Unanswered';
  }
  if (p.pairs) {
    return Object.entries(p.pairs)
      .map(([k, v]) => `${k} -> ${v}`)
      .join(' | ');
  }
  if (p.numeric_value !== undefined && p.numeric_value !== '') {
    return `${p.numeric_value}${p.unit ? ` ${p.unit}` : ''}`;
  }
  return String(p.text || p.code || 'Unanswered');
}

function formatCorrectKey(q: AttemptQuestionItem): string {
  const c = q.correct_answer_json;
  if (!c) return 'See explanation';
  if (typeof c.correct_text === 'string' && c.correct_text) return c.correct_text;
  if (Array.isArray(c.correct_texts) && c.correct_texts.length > 0) return c.correct_texts.join(', ');
  if (typeof c.correct_value === 'number') return `${c.correct_value}${c.unit ? ` ${c.unit}` : ''}`;
  if (c.correct_pairs) {
    return Object.entries(c.correct_pairs)
      .map(([k, v]) => `${k} -> ${v}`)
      .join(' | ');
  }
  if (typeof c.model_answer === 'string' && c.model_answer) return c.model_answer;
  return JSON.stringify(c);
}
