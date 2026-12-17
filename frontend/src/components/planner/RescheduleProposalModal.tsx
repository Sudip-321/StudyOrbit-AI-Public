import React, { useState } from 'react';
import { RefreshCw, CheckCircle2, XCircle, AlertTriangle, ArrowRight } from 'lucide-react';
import { Modal } from '../ui/Modal';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import { useToast } from '../../context/ToastContext';
import { plannerApi, ReschedulingProposalItem } from '../../api/planner';

interface RescheduleProposalModalProps {
  isOpen: boolean;
  onClose: () => void;
  proposals: ReschedulingProposalItem[];
  onResolved: () => void;
}

export const RescheduleProposalModal: React.FC<RescheduleProposalModalProps> = ({
  isOpen,
  onClose,
  proposals,
  onResolved,
}) => {
  const { showToast } = useToast();
  const [busyId, setBusyId] = useState<number | null>(null);

  const handleApprove = async (id: number) => {
    setBusyId(id);
    try {
      await plannerApi.approveProposal(id);
      showToast('success', 'Self-Healing Schedule Applied', 'Missed/conflicted sessions recovered safely while preserving completed & locked sessions.');
      onResolved();
    } catch (err: any) {
      showToast('error', 'Failed to apply proposal', err.message);
    } finally {
      setBusyId(null);
    }
  };

  const handleReject = async (id: number) => {
    setBusyId(id);
    try {
      await plannerApi.rejectProposal(id);
      showToast('info', 'Proposal Rejected', 'Original timetable remains unchanged.');
      onResolved();
    } catch (err: any) {
      showToast('error', 'Failed to reject proposal', err.message);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Self-Healing Rescheduling Proposals"
      description="Review conflict-free replacement slots computed while strictly protecting completed and locked sessions."
      maxWidth="2xl"
    >
      <div className="space-y-4 max-h-[75vh] overflow-y-auto pr-1">
        {proposals.length === 0 ? (
          <p className="text-xs text-slate-400 text-center py-6">
            No rescheduling proposals recorded yet.
          </p>
        ) : (
          proposals.map((prop) => (
            <div
              key={prop.id}
              className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/60 space-y-3"
            >
              <div className="flex items-center justify-between flex-wrap gap-2">
                <div className="flex items-center gap-2">
                  <RefreshCw className="h-4 w-4 text-indigo-500" />
                  <span className="font-bold text-xs text-slate-900 dark:text-white">
                    Trigger: {prop.trigger_reason.replace(/_/g, ' ').toUpperCase()}
                  </span>
                  <Badge
                    variant={
                      prop.impact_level === 'high'
                        ? 'destructive'
                        : prop.impact_level === 'medium'
                        ? 'secondary'
                        : 'outline'
                    }
                    size="sm"
                  >
                    {prop.impact_level} impact
                  </Badge>
                </div>
                <Badge
                  variant={
                    prop.status === 'approved'
                      ? 'success'
                      : prop.status === 'pending'
                      ? 'default'
                      : 'outline'
                  }
                  size="sm"
                >
                  {prop.status}
                </Badge>
              </div>

              <p className="text-xs text-slate-600 dark:text-slate-300">{prop.explanation}</p>

              {prop.proposed_changes.length > 0 && (
                <div className="space-y-1.5">
                  {prop.proposed_changes.map((ch, idx) => (
                    <div
                      key={idx}
                      className="px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800/50 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-1"
                    >
                      <div>
                        <p className="font-semibold text-slate-800 dark:text-slate-100">{ch.title}</p>
                        <p className="text-[11px] text-slate-500">{ch.reason}</p>
                      </div>
                      <div className="flex items-center gap-1.5 font-mono text-[11px]">
                        <span className="text-rose-500 line-through">
                          {ch.original_date} {ch.original_time}
                        </span>
                        <ArrowRight className="h-3 w-3 text-slate-400" />
                        <span className="text-emerald-500 font-bold">
                          {ch.new_date} {ch.new_start_time}–{ch.new_end_time}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {prop.unscheduled_workload.length > 0 && (
                <div className="p-2.5 rounded-lg bg-amber-500/10 border border-amber-500/30 text-[11px] text-amber-600 dark:text-amber-300">
                  <p className="font-bold flex items-center gap-1">
                    <AlertTriangle className="h-3.5 w-3.5" /> Unresolved Scheduling Conflicts:
                  </p>
                  {prop.unscheduled_workload.map((u: any, i: number) => (
                    <p key={i}>• {u.title} ({u.planned_duration_minutes}m) — {u.reason}</p>
                  ))}
                </div>
              )}

              {prop.status === 'pending' && (
                <div className="flex justify-end gap-2 pt-2 border-t border-slate-100 dark:border-slate-800">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => handleReject(prop.id)}
                    isLoading={busyId === prop.id}
                  >
                    <XCircle className="h-3.5 w-3.5 mr-1 text-rose-500" /> Reject
                  </Button>
                  <Button
                    type="button"
                    variant="emerald"
                    size="sm"
                    onClick={() => handleApprove(prop.id)}
                    isLoading={busyId === prop.id}
                    disabled={prop.proposed_changes.length === 0}
                  >
                    <CheckCircle2 className="h-3.5 w-3.5 mr-1" /> Approve & Apply
                  </Button>
                </div>
              )}
            </div>
          ))
        )}
      </div>
    </Modal>
  );
};
