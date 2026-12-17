import React, { useState } from 'react';
import { GraduationCap, Plus, Trash2, CheckCircle2, Calendar, Clock } from 'lucide-react';
import { Modal } from '../ui/Modal';
import { Button } from '../ui/Button';
import { Input } from '../ui/Input';
import { Badge } from '../ui/Badge';
import { useToast } from '../../context/ToastContext';
import { plannerApi, ExaminationItem } from '../../api/planner';

interface SubjectOption {
  id?: number;
  code: string;
  name: string;
}

interface ExaminationsModalProps {
  isOpen: boolean;
  onClose: () => void;
  exams: ExaminationItem[];
  subjects: SubjectOption[];
  onUpdated: () => void;
}

export const ExaminationsModal: React.FC<ExaminationsModalProps> = ({
  isOpen,
  onClose,
  exams,
  subjects,
  onUpdated,
}) => {
  const { showToast } = useToast();
  const [subjectId, setSubjectId] = useState<number | ''>(subjects[0]?.id ?? '');
  const [title, setTitle] = useState('');
  const [examType, setExamType] = useState('semester');
  const [examDate, setExamDate] = useState('');
  const [examTime, setExamTime] = useState('');
  const [priority, setPriority] = useState('high');
  const [weightage, setWeightage] = useState('');
  const [notes, setNotes] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleAddExam = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!subjectId || !title.trim()) {
      showToast('warning', 'Missing Fields', 'Select an enrolled subject and enter exam title.');
      return;
    }
    setSubmitting(true);
    try {
      await plannerApi.createExamination({
        subject_id: Number(subjectId),
        title: title.trim(),
        exam_type: examType,
        exam_date: examDate || null,
        exam_time: examTime || null,
        priority,
        weightage_percent: weightage ? Number(weightage) : null,
        notes,
      });
      setTitle('');
      setExamDate('');
      setExamTime('');
      setWeightage('');
      setNotes('');
      showToast('success', 'Examination Added', 'Countdown and priority scoring updated.');
      onUpdated();
    } catch (err: any) {
      showToast('error', 'Could not add examination', err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const toggleCompleted = async (exam: ExaminationItem) => {
    try {
      await plannerApi.updateExamination(exam.id, { is_completed: !exam.is_completed });
      onUpdated();
    } catch (err: any) {
      showToast('error', 'Update failed', err.message);
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await plannerApi.deleteExamination(id);
      showToast('info', 'Examination Deleted', 'Removed from schedule.');
      onUpdated();
    } catch (err: any) {
      showToast('error', 'Delete failed', err.message);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Examination Management & Deadlines"
      description="Register examinations with optional dates and weightages. StudyOrbit never invents exam dates when unknown."
      maxWidth="2xl"
    >
      <div className="space-y-5 max-h-[75vh] overflow-y-auto pr-1">
        <form onSubmit={handleAddExam} className="space-y-3 p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-900/40">
          <h4 className="text-xs font-bold uppercase tracking-wider text-indigo-500 flex items-center gap-1.5">
            <GraduationCap className="h-3.5 w-3.5" /> Register Examination
          </h4>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label className="text-[11px] font-semibold text-slate-600 dark:text-slate-300">Subject *</label>
              <select
                value={subjectId}
                onChange={(e) => setSubjectId(e.target.value ? Number(e.target.value) : '')}
                className="mt-1 w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-1.5 text-xs"
                required
              >
                <option value="">Select subject...</option>
                {subjects.map((s) => (
                  <option key={s.id ?? s.code} value={s.id ?? ''}>
                    {s.code}: {s.name}
                  </option>
                ))}
              </select>
            </div>
            <Input
              label="Examination Title *"
              placeholder="e.g. End Semester Final"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              required
            />
            <div>
              <label className="text-[11px] font-semibold text-slate-600 dark:text-slate-300">Exam Type</label>
              <select
                value={examType}
                onChange={(e) => setExamType(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-1.5 text-xs"
              >
                <option value="semester">Semester Examination</option>
                <option value="annual">Annual Examination</option>
                <option value="midterm">Midterm</option>
                <option value="internal">Internal Assessment</option>
                <option value="practical">Practical Examination</option>
                <option value="viva">Viva Examination</option>
                <option value="final">Final Examination</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <Input label="Exam Date (Optional)" type="date" value={examDate} onChange={(e) => setExamDate(e.target.value)} />
            <Input label="Exam Time (Optional)" type="time" value={examTime} onChange={(e) => setExamTime(e.target.value)} />
            <div>
              <label className="text-[11px] font-semibold text-slate-600 dark:text-slate-300">Priority</label>
              <select
                value={priority}
                onChange={(e) => setPriority(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-1.5 text-xs"
              >
                <option value="critical">Critical</option>
                <option value="high">High</option>
                <option value="medium">Medium</option>
                <option value="low">Low</option>
              </select>
            </div>
            <Input
              label="Weightage % (Optional)"
              type="number"
              min={0}
              max={100}
              placeholder="e.g. 60"
              value={weightage}
              onChange={(e) => setWeightage(e.target.value)}
            />
          </div>

          <div className="flex flex-col sm:flex-row gap-2 items-end">
            <div className="flex-1 w-full">
              <Input label="Notes (Optional)" placeholder="Syllabus scope, room number, guidelines..." value={notes} onChange={(e) => setNotes(e.target.value)} />
            </div>
            <Button type="submit" variant="primary" size="sm" isLoading={submitting}>
              <Plus className="h-3.5 w-3.5 mr-1" /> Add Examination
            </Button>
          </div>
        </form>

        <div className="space-y-2">
          <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
            Registered Examinations ({exams.length})
          </h4>
          {exams.length === 0 ? (
            <p className="text-xs text-slate-400 py-4 text-center border border-dashed rounded-xl border-slate-200 dark:border-slate-800">
              No examinations registered yet. Flexible study planning remains active without artificial deadlines.
            </p>
          ) : (
            exams.map((ex) => (
              <div
                key={ex.id}
                className={`p-3 rounded-xl border flex flex-col sm:flex-row sm:items-center justify-between gap-2 ${
                  ex.is_completed
                    ? 'border-emerald-500/20 bg-emerald-500/5 opacity-75'
                    : 'border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/50'
                }`}
              >
                <div className="space-y-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <Badge variant="outline" size="sm" className="font-mono text-[10px]">
                      {ex.subject_code || 'SUB'}
                    </Badge>
                    <span className={`text-sm font-bold ${ex.is_completed ? 'line-through text-slate-400' : 'text-slate-900 dark:text-white'}`}>
                      {ex.title}
                    </span>
                    <Badge variant={ex.priority === 'critical' ? 'destructive' : 'secondary'} size="sm">
                      {ex.exam_type} • {ex.priority}
                    </Badge>
                    {ex.weightage_percent !== null && ex.weightage_percent !== undefined && (
                      <Badge variant="outline" size="sm">{ex.weightage_percent}% weightage</Badge>
                    )}
                  </div>
                  <div className="flex items-center gap-3 text-[11px] text-slate-500">
                    <span className="flex items-center gap-1">
                      <Calendar className="h-3 w-3" /> {ex.exam_date || 'Date not set'}
                    </span>
                    {ex.exam_time && (
                      <span className="flex items-center gap-1">
                        <Clock className="h-3 w-3" /> {ex.exam_time}
                      </span>
                    )}
                    <span className="font-semibold text-indigo-500">{ex.countdown_label}</span>
                  </div>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  <Button
                    type="button"
                    variant={ex.is_completed ? 'outline' : 'emerald'}
                    size="sm"
                    onClick={() => toggleCompleted(ex)}
                    className="text-xs"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5 mr-1" />
                    {ex.is_completed ? 'Reopen' : 'Mark Done'}
                  </Button>
                  <button
                    type="button"
                    onClick={() => handleDelete(ex.id)}
                    className="p-1.5 text-rose-500 hover:bg-rose-500/10 rounded-lg"
                    aria-label="Delete examination"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </Modal>
  );
};
