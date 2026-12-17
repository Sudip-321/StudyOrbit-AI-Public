import React, { useState, useEffect } from 'react';
import {
  Sparkles,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Trash2,
  Clock,
  Calendar,
  ShieldCheck,
} from 'lucide-react';
import { Modal } from '../ui/Modal';
import { Button } from '../ui/Button';
import { Input } from '../ui/Input';
import { Badge } from '../ui/Badge';
import { useToast } from '../../context/ToastContext';
import {
  plannerApi,
  ProposedSessionItem,
  StudyPlanPreviewResponse,
} from '../../api/planner';

interface SubjectOption {
  id?: number;
  code: string;
  name: string;
}

interface PlanPreviewModalProps {
  isOpen: boolean;
  onClose: () => void;
  subjects: SubjectOption[];
  initialPreview?: StudyPlanPreviewResponse | null;
  onApproved: () => void;
}

export const PlanPreviewModal: React.FC<PlanPreviewModalProps> = ({
  isOpen,
  onClose,
  subjects,
  initialPreview = null,
  onApproved,
}) => {
  const { showToast } = useToast();

  const [scope, setScope] = useState<'today' | 'tomorrow' | 'weekly' | 'monthly' | 'exam_prep' | 'custom'>('weekly');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [targetExamDate, setTargetExamDate] = useState('');
  const [focusGoal, setFocusGoal] = useState('');
  const [includeRevisions, setIncludeRevisions] = useState(true);
  const [useAiGuidance, setUseAiGuidance] = useState(true);
  const [preserveLocked, setPreserveLocked] = useState(true);
  const [selectedSubjectIds, setSelectedSubjectIds] = useState<number[]>([]);

  const [generating, setGenerating] = useState(false);
  const [stageIndex, setStageIndex] = useState(0);
  const PLAN_STAGES = [
    'Reviewing your syllabus...',
    'Checking your study availability...',
    'Preparing your personalized study plan...',
    'Validating your schedule...',
  ];

  useEffect(() => {
    if (!generating) {
      setStageIndex(0);
      return;
    }
    const timer = setInterval(() => {
      setStageIndex((prev) => (prev < PLAN_STAGES.length - 1 ? prev + 1 : prev));
    }, 900);
    return () => clearInterval(timer);
  }, [generating]);

  const [approving, setApproving] = useState(false);
  const [preview, setPreview] = useState<StudyPlanPreviewResponse | null>(initialPreview);
  const [editableSessions, setEditableSessions] = useState<ProposedSessionItem[]>(
    initialPreview?.proposed_sessions || []
  );

  useEffect(() => {
    if (initialPreview) {
      setPreview(initialPreview);
      setEditableSessions(initialPreview.proposed_sessions || []);
    }
  }, [initialPreview]);

  const toggleSubjectFilter = (id?: number) => {
    if (!id) return;
    setSelectedSubjectIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setGenerating(true);
    try {
      const res = await plannerApi.generatePlan({
        plan_scope: scope,
        start_date: startDate || undefined,
        end_date: endDate || undefined,
        target_exam_date: targetExamDate || undefined,
        subject_ids: selectedSubjectIds.length > 0 ? selectedSubjectIds : undefined,
        focus_goal: focusGoal.trim() || undefined,
        include_revisions: includeRevisions,
        use_ai_recommendations: useAiGuidance,
        preserve_locked_sessions: preserveLocked,
      });
      setPreview(res);
      setEditableSessions(res.proposed_sessions || []);
      showToast(
        res.feasible ? 'success' : 'warning',
        'Study plan ready.',
        `Prepared ${res.proposed_sessions.length} conflict-free sessions across ${res.start_date} to ${res.end_date}.`
      );
    } catch (err: any) {
      showToast('error', 'Plan Generation Failed', err.message || 'Unable to build your study schedule. Please try again.');
    } finally {
      setGenerating(false);
    }
  };

  const handleSessionEdit = (tempId: string, field: 'scheduled_date' | 'start_time' | 'end_time', val: string) => {
    setEditableSessions((prev) =>
      prev.map((s) => (s.temp_id === tempId ? { ...s, [field]: val } : s))
    );
  };

  const handleRemoveProposed = (tempId: string) => {
    setEditableSessions((prev) => prev.filter((s) => s.temp_id !== tempId));
  };

  const handleApprove = async () => {
    if (!preview) return;
    setApproving(true);
    try {
      const res = await plannerApi.approvePlan(preview.study_plan_id, {
        version_id: preview.version_id,
        edited_sessions: editableSessions,
        approval_note: 'Student reviewed and approved timetable',
      });
      showToast('success', 'Timetable Approved & Saved', res.message);
      setPreview(null);
      onApproved();
      onClose();
    } catch (err: any) {
      showToast('error', 'Approval Validation Failed', err.message || 'Check for overlaps or invalid durations.');
    } finally {
      setApproving(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Generate & Review AI Study Timetable"
      description="Constraint-validated timetable generation with prerequisite ordering. Preview and edit before saving."
      maxWidth="2xl"
    >
      <div className="space-y-5 max-h-[78vh] overflow-y-auto pr-1">
        {/* Configuration Step */}
        {!preview ? (
          <form onSubmit={handleGenerate} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                  Planning Horizon Scope
                </label>
                <select
                  value={scope}
                  onChange={(e) => setScope(e.target.value as any)}
                  className="mt-1 w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-xs font-medium"
                >
                  <option value="today">Today&apos;s Study Plan</option>
                  <option value="tomorrow">Tomorrow&apos;s Study Plan</option>
                  <option value="weekly">Weekly Study Plan (7 Days)</option>
                  <option value="monthly">Monthly Study Plan (30 Days)</option>
                  <option value="exam_prep">Examination Preparation Plan</option>
                  <option value="custom">Custom Date Range</option>
                </select>
              </div>
              <Input
                label="Target Exam Date (Optional)"
                type="date"
                value={targetExamDate}
                onChange={(e) => setTargetExamDate(e.target.value)}
              />
            </div>

            {scope === 'custom' && (
              <div className="grid grid-cols-2 gap-3">
                <Input label="Start Date" type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} required />
                <Input label="End Date" type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} required />
              </div>
            )}

            <Input
              label="Focus Goal (Optional)"
              placeholder="e.g. Finish Algorithms Unit 2 & revise Computer Networks before midterm"
              value={focusGoal}
              onChange={(e) => setFocusGoal(e.target.value)}
            />

            {subjects.length > 0 && (
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                  Filter Subjects (leave unselected to include all enrolled subjects)
                </label>
                <div className="flex flex-wrap gap-1.5">
                  {subjects.filter((s) => s.id).map((s) => (
                    <button
                      key={s.id}
                      type="button"
                      onClick={() => toggleSubjectFilter(s.id)}
                      className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold border transition-all ${
                        selectedSubjectIds.includes(s.id!)
                          ? 'bg-indigo-600 text-white border-indigo-600'
                          : 'bg-slate-50 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700'
                      }`}
                    >
                      {s.code}: {s.name}
                    </button>
                  ))}
                </div>
              </div>
            )}

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 pt-1 text-xs">
              <label className="flex items-center gap-2 p-2.5 rounded-xl border border-slate-200 dark:border-slate-800 cursor-pointer">
                <input type="checkbox" checked={includeRevisions} onChange={(e) => setIncludeRevisions(e.target.checked)} />
                <span>Include Spaced Revisions</span>
              </label>
              <label className="flex items-center gap-2 p-2.5 rounded-xl border border-slate-200 dark:border-slate-800 cursor-pointer">
                <input type="checkbox" checked={useAiGuidance} onChange={(e) => setUseAiGuidance(e.target.checked)} />
                <span>AI Study Guidance</span>
              </label>
              <label className="flex items-center gap-2 p-2.5 rounded-xl border border-slate-200 dark:border-slate-800 cursor-pointer">
                <input type="checkbox" checked={preserveLocked} onChange={(e) => setPreserveLocked(e.target.checked)} />
                <span>Preserve Locked Sessions</span>
              </label>
            </div>

            {generating && (
              <div className="p-3 rounded-xl bg-indigo-50 dark:bg-indigo-950/30 border border-indigo-200 dark:border-indigo-900/50 text-xs font-medium text-indigo-700 dark:text-indigo-300 animate-pulse">
                {PLAN_STAGES[stageIndex]}
              </div>
            )}

            <div className="flex justify-end gap-2 pt-3 border-t border-slate-200 dark:border-slate-800">
              <Button type="button" variant="outline" size="sm" onClick={onClose}>
                Cancel
              </Button>
              <Button type="submit" variant="primary" size="sm" isLoading={generating}>
                <Sparkles className="h-3.5 w-3.5 mr-1.5" />
                {generating ? PLAN_STAGES[stageIndex] : 'Build Personalized Study Plan'}
              </Button>
            </div>
          </form>
        ) : (
          /* Preview, Edit & Approval Step */
          <div className="space-y-4">
            {/* Validation & Feasibility Summary */}
            <div
              className={`p-3.5 rounded-xl border text-xs space-y-2 ${
                !preview.validation.is_valid
                  ? 'border-rose-500/40 bg-rose-500/10 text-rose-200'
                  : preview.validation.warnings.length > 0 || preview.unscheduled_workload_minutes > 0
                  ? 'border-amber-500/40 bg-amber-500/10'
                  : 'border-emerald-500/40 bg-emerald-500/10'
              }`}
            >
              <div className="flex items-center justify-between flex-wrap gap-2">
                <div className="flex items-center gap-2 font-bold">
                  {preview.validation.is_valid ? (
                    <ShieldCheck className="h-4 w-4 text-emerald-500" />
                  ) : (
                    <XCircle className="h-4 w-4 text-rose-500" />
                  )}
                  <span className="text-slate-900 dark:text-white">
                    Validator Status: {preview.validation.validation_status.toUpperCase()} ({editableSessions.length} sessions • {Math.round(preview.total_planned_minutes / 60 * 10) / 10}h)
                  </span>
                </div>
                <Badge variant="outline" size="sm">
                  {preview.start_date} → {preview.end_date}
                </Badge>
              </div>

              {preview.validation.errors.map((e, i) => (
                <p key={i} className="text-rose-500 font-medium">• Error: {e}</p>
              ))}
              {preview.validation.warnings.map((w, i) => (
                <p key={i} className="text-amber-600 dark:text-amber-300">• Warning: {w}</p>
              ))}
              {preview.validation.unscheduled_workload.length > 0 && (
                <div className="pt-1 text-amber-700 dark:text-amber-300">
                  <p className="font-bold flex items-center gap-1">
                    <AlertTriangle className="h-3.5 w-3.5" /> Unscheduled Workload ({preview.unscheduled_workload_minutes} mins did not fit constraints):
                  </p>
                  <ul className="list-disc pl-5 mt-1 space-y-0.5">
                    {preview.validation.unscheduled_workload.slice(0, 5).map((u: any, idx: number) => (
                      <li key={idx}>
                        {u.subject_code ? `[${u.subject_code}] ` : ''}{u.title} ({u.estimated_minutes}m) — {u.reason}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>

            {/* Study Guidance Summary */}
            {preview.ai_guidance && (
              <div className="p-3 rounded-xl border border-indigo-500/20 bg-indigo-500/5 text-xs space-y-1">
                <p className="font-bold text-indigo-600 dark:text-indigo-400">
                  Personalized Study Strategy Guidance
                </p>
                {preview.ai_guidance.available ? (
                  <>
                    {preview.ai_guidance.summary && <p className="text-slate-700 dark:text-slate-300">{preview.ai_guidance.summary}</p>}
                    <ul className="list-disc pl-4 text-slate-600 dark:text-slate-400">
                      {(preview.ai_guidance.tips || []).map((tip, i) => (
                        <li key={i}>{tip}</li>
                      ))}
                    </ul>
                  </>
                ) : (
                  <p className="text-amber-500">{preview.ai_guidance.error || 'Gemini strategy advice unavailable.'}</p>
                )}
              </div>
            )}

            {/* Editable Proposed Timetable */}
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Proposed Study Sessions (Review & Edit Before Saving)
                </h4>
                <Button type="button" variant="outline" size="sm" onClick={() => setPreview(null)} className="text-xs">
                  Reconfigure Scope
                </Button>
              </div>

              {editableSessions.length === 0 ? (
                <p className="text-xs text-slate-400 p-4 text-center border border-dashed rounded-xl border-slate-200 dark:border-slate-800">
                  No sessions in proposal. Reconfigure date range, availability, or enrolled subjects.
                </p>
              ) : (
                <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
                  {editableSessions.map((s) => (
                    <div
                      key={s.temp_id}
                      className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/60 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs"
                    >
                      <div className="space-y-1 flex-1">
                        <div className="flex items-center gap-1.5 flex-wrap">
                          <Badge variant="outline" size="sm" className="font-mono text-[10px]">
                            {s.subject_code || 'GEN'}
                          </Badge>
                          <span className="font-bold text-slate-900 dark:text-white">{s.title}</span>
                          <Badge
                            variant={s.priority_label === 'critical' ? 'destructive' : 'secondary'}
                            size="sm"
                          >
                            {s.priority_label} ({s.priority_score})
                          </Badge>
                        </div>
                        {s.priority_explanation && (
                          <p className="text-[11px] text-slate-500">{s.priority_explanation}</p>
                        )}
                      </div>

                      <div className="flex items-center gap-1.5 shrink-0 flex-wrap">
                        <div className="flex items-center gap-1">
                          <Calendar className="h-3 w-3 text-slate-400" />
                          <input
                            type="date"
                            value={s.scheduled_date}
                            onChange={(e) => handleSessionEdit(s.temp_id, 'scheduled_date', e.target.value)}
                            className="rounded border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-1.5 py-1 text-[11px]"
                          />
                        </div>
                        <div className="flex items-center gap-1">
                          <Clock className="h-3 w-3 text-slate-400" />
                          <input
                            type="time"
                            value={s.start_time}
                            onChange={(e) => handleSessionEdit(s.temp_id, 'start_time', e.target.value)}
                            className="rounded border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-1.5 py-1 text-[11px]"
                          />
                          <span>–</span>
                          <input
                            type="time"
                            value={s.end_time}
                            onChange={(e) => handleSessionEdit(s.temp_id, 'end_time', e.target.value)}
                            className="rounded border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-1.5 py-1 text-[11px]"
                          />
                        </div>
                        <button
                          type="button"
                          onClick={() => handleRemoveProposed(s.temp_id)}
                          className="p-1 text-rose-500 hover:bg-rose-500/10 rounded"
                          aria-label="Remove session"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="flex justify-end gap-2 pt-3 border-t border-slate-200 dark:border-slate-800">
              <Button type="button" variant="outline" size="sm" onClick={onClose}>
                Close Draft
              </Button>
              <Button
                type="button"
                variant="emerald"
                size="sm"
                onClick={handleApprove}
                isLoading={approving}
                disabled={editableSessions.length === 0 || !preview.validation.is_valid}
              >
                <CheckCircle2 className="h-3.5 w-3.5 mr-1.5" />
                Approve & Save Timetable
              </Button>
            </div>
          </div>
        )}
      </div>
    </Modal>
  );
};
