import React, { useState } from 'react';
import {
  X,
  CheckCircle2,
  AlertTriangle,
  Layers,
  GraduationCap,
  HelpCircle,
  FileText,
  RotateCw,
  Eye,
  EyeOff,
  Lock,
} from 'lucide-react';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import { WorkflowStatusResponse } from '../../api/workflows';

interface WorkflowResultModalProps {
  workflow: WorkflowStatusResponse | null;
  isOpen: boolean;
  onClose: () => void;
  onRetry?: (workflowId: string) => Promise<void>;
}

export const WorkflowResultModal: React.FC<WorkflowResultModalProps> = ({
  workflow,
  isOpen,
  onClose,
  onRetry,
}) => {
  const [showAnswerKeys, setShowAnswerKeys] = useState(false);

  if (!isOpen || !workflow) return null;

  const result = workflow.final_result || {};
  const isRedacted = !workflow.final_result;
  const isStudyPlan = workflow.workflow_type === 'study_plan' || Boolean(result.study_plan);
  const isTutoring = workflow.workflow_type === 'tutoring' || Boolean(result.answer);
  const isAssessment = workflow.workflow_type === 'assessment' || Boolean(result.questions);
  const isExamStrategy = workflow.workflow_type === 'exam_strategy' || Boolean(result.high_yield_topics);
  const isRevision = workflow.workflow_type === 'revision_planning' || Boolean(result.spaced_repetition_schedule);

  const totalDurationLabel =
    typeof workflow.total_duration_ms === 'number' && workflow.total_duration_ms > 0
      ? workflow.total_duration_ms >= 1000
        ? `${(workflow.total_duration_ms / 1000).toFixed(2)}s`
        : `${workflow.total_duration_ms}ms`
      : '—';

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/75 backdrop-blur-sm animate-in fade-in duration-200">
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700/80 rounded-2xl w-full max-w-4xl max-h-[90vh] overflow-y-auto shadow-2xl flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b border-slate-200 dark:border-slate-800 bg-white/95 dark:bg-slate-900/95 sticky top-0 z-10 backdrop-blur-md">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-xl bg-emerald-50 dark:bg-emerald-500/20 text-emerald-600 dark:text-emerald-400">
              <CheckCircle2 className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-lg font-bold text-slate-900 dark:text-white capitalize">
                  {workflow.workflow_type.replace('_', ' ')} Telemetry & Trace
                </h2>
                <Badge variant={workflow.status === 'completed' ? 'default' : 'destructive'}>
                  {workflow.status}
                </Badge>
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                Workflow ID: <span className="font-mono text-slate-700 dark:text-slate-300">{workflow.workflow_id.slice(0, 8)}...</span> •{' '}
                {workflow.execution_steps.length} steps • Total Workflow Duration:{' '}
                <span className="font-mono font-semibold text-indigo-600 dark:text-indigo-400">{totalDurationLabel}</span>
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800 transition"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content Body */}
        <div className="p-6 space-y-6">
          {/* Multi-Agent Collaboration Trace */}
          <div className="bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800 rounded-xl p-4">
            <div className="flex items-center justify-between text-xs font-semibold text-slate-600 dark:text-slate-400 mb-3">
              <div className="flex items-center gap-2">
                <Layers className="w-4 h-4 text-indigo-600 dark:text-indigo-400" />
                <span>Individual Agent Step Latencies</span>
              </div>
              <span className="text-[11px] font-mono text-slate-500 dark:text-slate-400">
                Total Workflow: {totalDurationLabel}
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {workflow.execution_steps.map((step, idx) => (
                <div
                  key={idx}
                  className="flex items-center gap-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700/70 rounded-lg px-3 py-1.5 text-xs shadow-sm"
                >
                  <span className="w-4 h-4 rounded-full bg-indigo-50 dark:bg-indigo-500/20 text-indigo-600 dark:text-indigo-400 flex items-center justify-center text-[10px] font-bold">
                    {step.step_number}
                  </span>
                  <span className="font-semibold text-slate-800 dark:text-slate-200 capitalize">
                    {step.agent_name.replace('_', ' ')}
                  </span>
                  <span className="text-[10px] font-mono text-indigo-600 dark:text-indigo-400 font-semibold">
                    {step.duration_ms}ms
                  </span>
                </div>
              ))}
            </div>
          </div>

          {isRedacted && (
            <div className="p-5 rounded-xl bg-slate-50 dark:bg-slate-950/70 border border-slate-200 dark:border-slate-800 flex items-start gap-3">
              <Lock className="w-5 h-5 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5" />
              <div className="space-y-1">
                <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                  Student Content Protected by Privacy Filter
                </h3>
                <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
                  {workflow.summary || 'Anonymized workflow trace recorded for system monitoring. Private student prompts, uploaded study documents, and academic outputs are strictly excluded from administrator telemetry views.'}
                </p>
              </div>
            </div>
          )}

          {!isRedacted && isStudyPlan && (
            <div className="space-y-4">
              <div className="flex items-center justify-between pb-2 border-b border-slate-200 dark:border-slate-800">
                <div>
                  <h3 className="text-base font-bold text-slate-900 dark:text-white">
                    {result.study_plan?.title || 'Demonstration Study Plan'}
                  </h3>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    Total: {result.study_plan?.total_study_hours} Hours across {result.study_plan?.total_sessions} Sessions | Target: {result.study_plan?.daily_target_hours}h/day
                  </p>
                </div>
                <Badge variant={result.study_plan?.workload_feasibility === 'Optimal' ? 'default' : 'secondary'}>
                  Workload: {result.study_plan?.workload_feasibility}
                </Badge>
              </div>

              {result.study_plan?.feasibility_warnings?.length > 0 && (
                <div className="p-3 bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800/40 rounded-xl flex items-start gap-2.5 text-xs text-amber-800 dark:text-amber-200">
                  <AlertTriangle className="w-4 h-4 text-amber-500 shrink-0 mt-0.5" />
                  <div>
                    {result.study_plan.feasibility_warnings.map((w: string, i: number) => (
                      <div key={i}>{w}</div>
                    ))}
                  </div>
                </div>
              )}

              <div className="border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden">
                <table className="w-full text-xs text-left">
                  <thead className="bg-slate-50 dark:bg-slate-950 text-slate-600 dark:text-slate-400 border-b border-slate-200 dark:border-slate-800 font-semibold uppercase">
                    <tr>
                      <th className="p-3">Day / Slot</th>
                      <th className="p-3">Subject & Topic</th>
                      <th className="p-3">Difficulty</th>
                      <th className="p-3">Duration</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 dark:divide-slate-800/60 bg-white dark:bg-slate-900/40">
                    {(result.study_plan?.sessions || []).map((s: any, idx: number) => (
                      <tr key={idx} className="hover:bg-slate-50 dark:hover:bg-slate-800/40 transition">
                        <td className="p-3 font-medium text-slate-700 dark:text-slate-300">
                          <div>{s.day_name}</div>
                          <div className="text-[11px] font-mono text-indigo-600 dark:text-indigo-400">{s.time_slot}</div>
                        </td>
                        <td className="p-3">
                          <div className="font-semibold text-slate-900 dark:text-slate-200">{s.topic_title}</div>
                          <div className="text-[11px] text-slate-500 dark:text-slate-400">{s.subject_name}</div>
                        </td>
                        <td className="p-3">
                          <span className="capitalize px-2 py-0.5 rounded text-[10px] font-mono bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300">
                            {s.difficulty}
                          </span>
                        </td>
                        <td className="p-3 font-mono text-slate-700 dark:text-slate-300">{s.duration_minutes}m</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {!isRedacted && isTutoring && (
            <div className="space-y-4">
              <div className="flex items-center justify-between pb-2 border-b border-slate-200 dark:border-slate-800">
                <div className="flex items-center gap-2">
                  <GraduationCap className="w-5 h-5 text-indigo-600 dark:text-indigo-400" />
                  <h3 className="text-base font-bold text-slate-900 dark:text-white">Demonstration Explanation Output</h3>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant="outline" className="capitalize text-xs">
                    Mode: {result.mode}
                  </Badge>
                  <Badge variant="default" className="capitalize text-xs">
                    {result.language}
                  </Badge>
                </div>
              </div>

              {result.grounded_in_documents && result.citations?.length > 0 && (
                <div className="p-3.5 bg-emerald-50 dark:bg-emerald-950/20 border border-emerald-200 dark:border-emerald-800/40 rounded-xl space-y-2">
                  <div className="flex items-center gap-2 text-xs font-semibold text-emerald-700 dark:text-emerald-300">
                    <FileText className="w-4 h-4" />
                    <span>Reference Contexts Used</span>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
                    {result.citations.map((c: any, i: number) => (
                      <div key={i} className="bg-white dark:bg-slate-950/70 p-2.5 rounded-lg border border-emerald-200 dark:border-emerald-900/30">
                        <div className="font-semibold text-emerald-700 dark:text-emerald-200 truncate">{c.source} (Page {c.page})</div>
                        <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-1 italic line-clamp-2">"{c.excerpt}"</div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div className="bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-xl p-5 text-sm text-slate-800 dark:text-slate-200 leading-relaxed whitespace-pre-line font-sans">
                {result.answer}
              </div>
            </div>
          )}

          {!isRedacted && isAssessment && (
            <div className="space-y-4">
              <div className="flex items-center justify-between pb-2 border-b border-slate-200 dark:border-slate-800">
                <div className="flex items-center gap-2">
                  <HelpCircle className="w-5 h-5 text-violet-600 dark:text-violet-400" />
                  <h3 className="text-base font-bold text-slate-900 dark:text-white">{result.title}</h3>
                </div>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setShowAnswerKeys(!showAnswerKeys)}
                  className="gap-2 text-xs"
                >
                  {showAnswerKeys ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                  {showAnswerKeys ? 'Hide Answer Keys' : 'Reveal Answer Keys'}
                </Button>
              </div>

              <div className="space-y-3">
                {(result.questions || []).map((q: any, idx: number) => {
                  const key = (result.answer_keys_protected || []).find((k: any) => k.question_id === q.id);
                  return (
                    <div key={idx} className="bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-xl p-4 space-y-2.5">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wider">
                          Question {idx + 1} ({q.type})
                        </span>
                        <span className="capitalize px-2 py-0.5 rounded text-[10px] font-mono bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-300">
                          {q.difficulty}
                        </span>
                      </div>
                      <div className="text-sm font-semibold text-slate-900 dark:text-slate-100">{q.prompt}</div>

                      {q.options?.length > 0 && (
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1">
                          {q.options.map((opt: string, optIdx: number) => {
                            const isCorrect = key && key.correct_option_index === optIdx;
                            return (
                              <div
                                key={optIdx}
                                className={`p-2.5 rounded-lg border text-xs flex items-center gap-2 ${
                                  showAnswerKeys && isCorrect
                                    ? 'border-emerald-500 bg-emerald-50 dark:bg-emerald-950/30 text-emerald-800 dark:text-emerald-200 font-semibold'
                                    : 'border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/50 text-slate-700 dark:text-slate-300'
                                }`}
                              >
                                <span className="w-5 h-5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 text-[10px] flex items-center justify-center font-bold">
                                  {String.fromCharCode(65 + optIdx)}
                                </span>
                                <span>{opt}</span>
                              </div>
                            );
                          })}
                        </div>
                      )}

                      {showAnswerKeys && key && (
                        <div className="mt-3 p-3 bg-violet-50 dark:bg-violet-950/20 border border-violet-200 dark:border-violet-800/30 rounded-lg text-xs space-y-1">
                          <div className="font-semibold text-violet-700 dark:text-violet-300">
                            Answer: {key.correct_answer}
                          </div>
                          <div className="text-slate-600 dark:text-slate-400">{key.explanation}</div>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {!isRedacted && isExamStrategy && (
            <div className="space-y-4">
              <div className="pb-2 border-b border-slate-200 dark:border-slate-800">
                <h3 className="text-base font-bold text-slate-900 dark:text-white">{result.title}</h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  {result.days_remaining} Days Remaining | {result.total_available_hours} Available Study Hours | Workload: {result.feasibility_status}
                </p>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                {(result.preparation_phases || []).map((phase: any, idx: number) => (
                  <div key={idx} className="bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-xl p-3.5 space-y-1.5">
                    <div className="text-xs font-bold text-amber-600 dark:text-amber-300">{phase.phase}</div>
                    <div className="text-xs text-slate-600 dark:text-slate-400">{phase.action}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {!isRedacted && isRevision && (
            <div className="space-y-4">
              <div className="pb-2 border-b border-slate-200 dark:border-slate-800">
                <h3 className="text-base font-bold text-slate-900 dark:text-white">{result.title}</h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">{result.recommended_strategy}</p>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {(result.priority_revision_topics || []).map((item: any, idx: number) => (
                  <div key={idx} className="bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-xl p-4 space-y-2">
                    <div className="flex items-center justify-between">
                      <div className="font-bold text-sm text-slate-900 dark:text-slate-100">{item.title}</div>
                      <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-amber-100 dark:bg-amber-500/20 text-amber-700 dark:text-amber-300 border border-amber-200 dark:border-amber-500/30">
                        {item.priority}
                      </span>
                    </div>
                    <div className="text-xs text-slate-600 dark:text-slate-400">{item.recall_exercise}</div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="p-6 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between bg-slate-50 dark:bg-slate-900/80">
          <div className="text-xs text-slate-500 dark:text-slate-400">
            Tokens: <span className="font-mono text-slate-800 dark:text-slate-200">{workflow.total_tokens}</span> | Estimated Cost: <span className="font-mono text-slate-800 dark:text-slate-200">${workflow.estimated_cost_usd}</span>
          </div>
          <div className="flex items-center gap-3">
            {onRetry && (
              <Button
                variant="outline"
                size="sm"
                onClick={() => onRetry(workflow.workflow_id)}
                className="gap-2 text-xs"
              >
                <RotateCw className="w-3.5 h-3.5" />
                Replay Workflow
              </Button>
            )}
            <Button variant="primary" size="sm" onClick={onClose} className="text-xs">
              Close
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
};
