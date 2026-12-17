import React, { useState } from 'react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from 'recharts';
import {
  CalendarPlus,
  X,
  Eye,
  RotateCcw,
  FileDown,
  AlertCircle,
  CheckCircle2,
  Loader2,
} from 'lucide-react';
import { Card } from '../ui/Card';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import {
  assessmentsApi,
  AssessmentAnalyticsData,
  RevisionRecommendationData,
  TopicEvidenceData,
} from '../../api/assessments';
import { useToast } from '../../context/ToastContext';

interface AnalyticsEvidencePanelProps {
  analytics: AssessmentAnalyticsData | null;
  topicEvidence: TopicEvidenceData[];
  recommendations: RevisionRecommendationData[];
  onRefreshAll: () => Promise<void>;
  onOpenAttempt: (attemptId: number) => Promise<void>;
  onRetakeAssessment: (assessmentId: number) => Promise<void>;
  onNavigate?: (page: string) => void;
}

export const AnalyticsEvidencePanel: React.FC<AnalyticsEvidencePanelProps> = ({
  analytics,
  topicEvidence,
  recommendations,
  onRefreshAll,
  onOpenAttempt,
  onRetakeAssessment,
  onNavigate,
}) => {
  const { showToast } = useToast();
  const [actingRecId, setActingRecId] = useState<number | null>(null);

  const handleRecommendationAction = async (recId: number, action: 'approve' | 'dismiss') => {
    setActingRecId(recId);
    try {
      const updated = await assessmentsApi.actOnRevisionRecommendation(recId, action);
      await onRefreshAll();
      if (action === 'approve') {
        showToast(
          'success',
          'Added to Study Planner',
          `Scheduled remedial session for ${updated.suggested_date || 'upcoming free slot'}.`
        );
      } else {
        showToast('info', 'Dismissed', 'Revision recommendation dismissed.');
      }
    } catch (err: any) {
      showToast('error', 'Planner Sync Failed', err?.message || 'Could not update recommendation.');
    } finally {
      setActingRecId(null);
    }
  };

  const pendingRecs = recommendations.filter((r) => r.status === 'pending');

  return (
    <div className="space-y-6">
      {/* KPI Summary Cards */}
      {analytics && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <Card className="p-4">
            <p className="text-xs font-semibold text-slate-500">Completed Quizzes & Mocks</p>
            <p className="text-2xl font-extrabold text-slate-900 dark:text-white mt-1">
              {analytics.completed_quizzes ?? analytics.completed_attempts} / {analytics.total_attempts}
            </p>
            <p className="text-[11px] text-slate-400 mt-0.5">
              Mocks: {analytics.completed_mock_exams ?? 0} • In Progress: {analytics.in_progress_assessments ?? 0} • Saved: {analytics.total_assessments}
            </p>
          </Card>
          <Card className="p-4">
            <p className="text-xs font-semibold text-slate-500">Average Objective Score</p>
            <p className="text-2xl font-extrabold text-indigo-600 dark:text-indigo-400 mt-1">
              {analytics.insufficient_data || analytics.average_objective_percent === null
                ? 'Not enough data'
                : `${analytics.average_objective_percent ?? analytics.average_accuracy_percent}%`}
            </p>
            <p className="text-[11px] text-slate-400 mt-0.5">
              {analytics.completed_attempts > 0
                ? `Best Score: ${analytics.best_score_percent}%`
                : 'Complete a graded quiz to compute averages'}
            </p>
          </Card>
          <Card className="p-4">
            <p className="text-xs font-semibold text-slate-500">Weak Topics Flagged</p>
            <p className="text-2xl font-extrabold text-rose-600 dark:text-rose-400 mt-1">
              {analytics.weak_topics_count ??
                topicEvidence.filter((e) => e.evidence_status === 'needs_additional_practice').length}
            </p>
            <p className="text-[11px] text-slate-400 mt-0.5">
              Missed Qs Pool: {analytics.available_incorrect_questions ?? 0} • Evidence ({'>='}3 Qs / {'<'}60%)
            </p>
          </Card>
          <Card className="p-4">
            <p className="text-xs font-semibold text-slate-500">AI Viva Sessions</p>
            <p className="text-2xl font-extrabold text-emerald-600 dark:text-emerald-400 mt-1">
              {analytics.completed_viva_sessions} / {analytics.total_viva_sessions}
            </p>
            <p className="text-[11px] text-slate-400 mt-0.5">
              {analytics.completed_viva_sessions > 0
                ? `Avg Viva: ${analytics.viva_average_percent}% (AI-est.)`
                : 'Not evaluated yet'}
            </p>
          </Card>
        </div>
      )}

      {/* Pending Planner Revision Recommendations */}
      {pendingRecs.length > 0 && (
        <Card className="p-5 border-amber-200 dark:border-amber-900/60 bg-amber-50/40 dark:bg-amber-950/20 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h4 className="font-heading font-bold text-sm text-slate-900 dark:text-white flex items-center gap-2">
                <AlertCircle className="h-4 w-4 text-amber-500" />
                Smart Study Planner Remediation Recommendations
              </h4>
              <p className="text-xs text-slate-500">
                Approve to insert a conflict-free revision session into your Smart Study Planner without touching locked sessions.
              </p>
            </div>
            {onNavigate && (
              <Button variant="ghost" size="sm" onClick={() => onNavigate('planner')}>
                Open Study Planner
              </Button>
            )}
          </div>

          <div className="space-y-2.5">
            {pendingRecs.map((rec) => (
              <div
                key={rec.id}
                className="flex flex-wrap items-center justify-between gap-3 p-3.5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800"
              >
                <div className="space-y-0.5">
                  <div className="flex items-center gap-2">
                    <Badge variant={rec.priority === 'high' ? 'destructive' : 'warning'} size="sm">
                      {rec.priority.toUpperCase()}
                    </Badge>
                    <span className="font-semibold text-sm text-slate-900 dark:text-white">
                      {rec.topic_label}
                    </span>
                    <span className="text-xs text-slate-500">
                      ({rec.recommended_duration_minutes} mins on {rec.suggested_date || 'next free slot'}{' '}
                      {rec.suggested_start_time ? `${rec.suggested_start_time}` : ''})
                    </span>
                  </div>
                  <p className="text-xs text-slate-600 dark:text-slate-300">{rec.reason}</p>
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    variant="primary"
                    size="sm"
                    disabled={actingRecId === rec.id}
                    onClick={() => handleRecommendationAction(rec.id, 'approve')}
                  >
                    {actingRecId === rec.id ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin mr-1" />
                    ) : (
                      <CalendarPlus className="h-3.5 w-3.5 mr-1" />
                    )}
                    Approve into Planner
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={actingRecId === rec.id}
                    onClick={() => handleRecommendationAction(rec.id, 'dismiss')}
                  >
                    <X className="h-3.5 w-3.5 mr-1" /> Dismiss
                  </Button>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* Accuracy Chart & Topic Evidence */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card className="p-5 space-y-3">
          <h4 className="font-heading font-bold text-sm text-slate-900 dark:text-white">
            Topic-Level Accuracy (%)
          </h4>
          {analytics && analytics.subject_accuracy.length > 0 ? (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analytics.subject_accuracy.slice(0, 8)}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                  <XAxis dataKey="topic_label" tick={{ fontSize: 11 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="accuracy_percent" name="Accuracy %" fill="#6366f1" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="text-xs text-slate-500 py-12 text-center">
              Complete a quiz or mock exam to populate real accuracy charts.
            </p>
          )}
        </Card>

        <Card className="p-5 space-y-3">
          <h4 className="font-heading font-bold text-sm text-slate-900 dark:text-white">
            Evidence-Based Topic Mastery
          </h4>
          {topicEvidence.length === 0 ? (
            <p className="text-xs text-slate-500 py-12 text-center">
              Not enough data yet. Complete at least 3 questions in a topic to evaluate mastery or identify weak concepts.
            </p>
          ) : (
            <div className="space-y-2.5 max-h-64 overflow-y-auto pr-1">
              {topicEvidence.map((ev) => (
                <div
                  key={ev.id}
                  className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 flex items-center justify-between gap-2"
                >
                  <div>
                    <p className="text-xs font-bold text-slate-900 dark:text-white">{ev.topic_label}</p>
                    <p className="text-[11px] text-slate-500">
                      {ev.correct_count}/{ev.total_questions_attempted} correct • Last: {ev.last_difficulty}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-extrabold text-slate-800 dark:text-slate-100">
                      {ev.accuracy_percent}%
                    </span>
                    <Badge
                      variant={
                        ev.evidence_status === 'strong_evidence'
                          ? 'success'
                          : ev.evidence_status === 'needs_additional_practice'
                          ? 'destructive'
                          : ev.evidence_status === 'insufficient_evidence'
                          ? 'outline'
                          : 'warning'
                      }
                      size="sm"
                    >
                      {ev.evidence_status.replace(/_/g, ' ')}
                    </Badge>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      {/* Previous Attempts & Immutable History */}
      <Card className="p-5 space-y-3">
        <h4 className="font-heading font-bold text-sm text-slate-900 dark:text-white">
          Previous Assessments & Attempt History
        </h4>
        {!analytics || analytics.recent_attempts.length === 0 ? (
          <p className="text-xs text-slate-500">No assessment attempts recorded yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="text-slate-500 border-b border-slate-200 dark:border-slate-800">
                <tr>
                  <th className="py-2 pr-3">Assessment</th>
                  <th className="py-2 pr-3">Mode</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 pr-3">Score</th>
                  <th className="py-2 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {analytics.recent_attempts.map((a) => (
                  <tr key={a.attempt_id}>
                    <td className="py-2.5 pr-3 font-medium text-slate-900 dark:text-white">
                      {a.title}
                    </td>
                    <td className="py-2.5 pr-3 capitalize">{a.mode.replace('_', ' ')}</td>
                    <td className="py-2.5 pr-3">
                      <Badge variant={a.status === 'in_progress' ? 'warning' : 'success'} size="sm">
                        {a.status}
                      </Badge>
                    </td>
                    <td className="py-2.5 pr-3 font-semibold">
                      {a.obtained_marks} / {a.total_max_marks} ({a.score_percent}%)
                    </td>
                    <td className="py-2.5 text-right space-x-1.5 whitespace-nowrap">
                      <Button variant="secondary" size="sm" onClick={() => onOpenAttempt(a.attempt_id)}>
                        <Eye className="h-3.5 w-3.5 mr-1" />
                        {a.status === 'in_progress' ? 'Resume' : 'Review'}
                      </Button>
                      <Button variant="ghost" size="sm" onClick={() => onRetakeAssessment(a.assessment_id)}>
                        <RotateCcw className="h-3.5 w-3.5 mr-1" /> Retake
                      </Button>
                      {a.status !== 'in_progress' && (
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => assessmentsApi.exportArtifact('assessment_report', a.attempt_id, 'pdf')}
                        >
                          <FileDown className="h-3.5 w-3.5" />
                        </Button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Completed / Approved Planner Log */}
      {recommendations.some((r) => r.status === 'approved') && (
        <Card className="p-4 text-xs text-slate-600 dark:text-slate-300 flex items-center gap-2">
          <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0" />
          <span>
            {recommendations.filter((r) => r.status === 'approved').length} remedial revision session(s) already synced to your Study Planner.
          </span>
        </Card>
      )}
    </div>
  );
};
