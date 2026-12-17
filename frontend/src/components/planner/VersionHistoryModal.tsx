import React, { useState } from 'react';
import { History, RotateCcw, CheckCircle2 } from 'lucide-react';
import { Modal } from '../ui/Modal';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import { useToast } from '../../context/ToastContext';
import { plannerApi, StudyPlanVersionItem } from '../../api/planner';

interface VersionHistoryModalProps {
  isOpen: boolean;
  onClose: () => void;
  versions: StudyPlanVersionItem[];
  onRestored: () => void;
}

export const VersionHistoryModal: React.FC<VersionHistoryModalProps> = ({
  isOpen,
  onClose,
  versions,
  onRestored,
}) => {
  const { showToast } = useToast();
  const [restoringId, setRestoringId] = useState<number | null>(null);

  const handleRestore = async (ver: StudyPlanVersionItem) => {
    setRestoringId(ver.id);
    try {
      const res = await plannerApi.restoreVersion(ver.id);
      showToast('success', 'Timetable Version Restored', res.message);
      onRestored();
      onClose();
    } catch (err: any) {
      showToast('error', 'Restore Failed', err.message);
    } finally {
      setRestoringId(null);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Timetable Version History"
      description="Compare generated, approved, and self-healed timetable revisions. Restoring always preserves completed study sessions."
      maxWidth="2xl"
    >
      <div className="space-y-3 max-h-[70vh] overflow-y-auto pr-1">
        {versions.length === 0 ? (
          <p className="text-xs text-slate-400 text-center py-6">No timetable versions generated yet.</p>
        ) : (
          versions.map((v) => (
            <div
              key={v.id}
              className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/50 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
            >
              <div className="space-y-1">
                <div className="flex items-center gap-2 flex-wrap">
                  <History className="h-3.5 w-3.5 text-indigo-500" />
                  <span className="font-bold text-xs text-slate-900 dark:text-white">
                    Version #{v.version_number} (Plan #{v.study_plan_id})
                  </span>
                  <Badge variant="outline" size="sm">{v.version_type}</Badge>
                  <Badge
                    variant={v.approval_status === 'approved' ? 'success' : 'secondary'}
                    size="sm"
                  >
                    {v.approval_status === 'approved' && <CheckCircle2 className="h-3 w-3 mr-1" />}
                    {v.approval_status}
                  </Badge>
                </div>
                <p className="text-xs text-slate-600 dark:text-slate-300">
                  {v.revision_reason || 'Standard timetable snapshot'}
                </p>
                <p className="text-[11px] text-slate-400">
                  Created: {new Date(v.created_at).toLocaleString()} • {v.session_count} snapshot sessions
                </p>
              </div>

              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => handleRestore(v)}
                isLoading={restoringId === v.id}
                disabled={v.session_count === 0}
                className="text-xs shrink-0"
              >
                <RotateCcw className="h-3.5 w-3.5 mr-1" /> Restore Version
              </Button>
            </div>
          ))
        )}
      </div>
    </Modal>
  );
};
