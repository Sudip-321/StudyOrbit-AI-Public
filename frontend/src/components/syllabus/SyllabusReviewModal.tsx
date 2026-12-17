import React, { useState } from 'react';
import {
  Sparkles,
  BookOpen,
  Clock,
  CheckCircle2,
  Trash2,
  Plus,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { Modal } from '../ui/Modal';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import {
  ExtractedSyllabus,
  ExtractedUnitItem,
  ExtractedTopicItem,
  SyllabusReviewPayload,
  documentsApi,
} from '../../api/documents';
import { SubjectData } from '../../api/subjects';
import { useToast } from '../../context/ToastContext';

interface SyllabusReviewModalProps {
  isOpen: boolean;
  onClose: () => void;
  documentId: number;
  extractedSyllabus: ExtractedSyllabus;
  targetSubjectId?: number;
  onConfirmed: (subject: SubjectData) => void;
}

export const SyllabusReviewModal: React.FC<SyllabusReviewModalProps> = ({
  isOpen,
  onClose,
  documentId,
  extractedSyllabus,
  targetSubjectId,
  onConfirmed,
}) => {
  const { showToast } = useToast();
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Form State
  const [subjectName, setSubjectName] = useState(extractedSyllabus.subject_name || '');
  const [subjectCode, setSubjectCode] = useState(extractedSyllabus.subject_code || 'CS401');
  const [credits, setCredits] = useState(extractedSyllabus.total_credits || 4);
  const [priority, setPriority] = useState('medium');
  const [difficulty, setDifficulty] = useState(extractedSyllabus.overall_difficulty || 'medium');
  const [examDate, setExamDate] = useState(extractedSyllabus.exam_date || '');
  const [targetGrade, setTargetGrade] = useState('A');
  const [units, setUnits] = useState<ExtractedUnitItem[]>(
    JSON.parse(JSON.stringify(extractedSyllabus.units || []))
  );

  const [expandedUnits, setExpandedUnits] = useState<Record<number, boolean>>({ 0: true });

  const toggleUnitExpand = (index: number) => {
    setExpandedUnits((prev) => ({ ...prev, [index]: !prev[index] }));
  };

  // Unit management
  const handleUnitTitleChange = (unitIndex: number, newTitle: string) => {
    const updated = [...units];
    updated[unitIndex].title = newTitle;
    setUnits(updated);
  };

  const handleUnitHoursChange = (unitIndex: number, hours: number) => {
    const updated = [...units];
    updated[unitIndex].estimated_hours = Math.max(1, hours);
    setUnits(updated);
  };

  const handleDeleteUnit = (unitIndex: number) => {
    if (units.length <= 1) {
      showToast('error', 'Cannot Delete', 'Syllabus must have at least one unit.');
      return;
    }
    const updated = units.filter((_, idx) => idx !== unitIndex);
    // Renumber units
    updated.forEach((u, i) => {
      u.unit_number = i + 1;
    });
    setUnits(updated);
  };

  const handleAddUnit = () => {
    const nextNum = units.length + 1;
    const newUnit: ExtractedUnitItem = {
      unit_number: nextNum,
      title: `Unit ${nextNum}: New Unit`,
      description: 'Overview of core topics and applications',
      estimated_hours: 8,
      topics: [
        {
          title: 'Foundational Topic',
          description: 'Key concepts and definitions',
          estimated_minutes: 60,
          difficulty: 'medium',
          marks_weightage: 10,
          learning_objectives: ['Master fundamental principles'],
          prerequisites: [],
        },
      ],
    };
    setUnits([...units, newUnit]);
    setExpandedUnits((prev) => ({ ...prev, [units.length]: true }));
  };

  // Topic management
  const handleTopicChange = (
    unitIndex: number,
    topicIndex: number,
    field: keyof ExtractedTopicItem,
    value: any
  ) => {
    const updated = [...units];
    (updated[unitIndex].topics[topicIndex] as any)[field] = value;
    setUnits(updated);
  };

  const handleDeleteTopic = (unitIndex: number, topicIndex: number) => {
    const updated = [...units];
    if (updated[unitIndex].topics.length <= 1) {
      showToast('error', 'Cannot Delete', 'Each unit must contain at least one topic.');
      return;
    }
    updated[unitIndex].topics = updated[unitIndex].topics.filter((_, idx) => idx !== topicIndex);
    setUnits(updated);
  };

  const handleAddTopic = (unitIndex: number) => {
    const updated = [...units];
    const newTopic: ExtractedTopicItem = {
      title: 'New Topic',
      description: 'Core concepts and problem solving',
      estimated_minutes: 60,
      difficulty: 'medium',
      marks_weightage: 10,
      learning_objectives: ['Understand key principles'],
      prerequisites: [],
    };
    updated[unitIndex].topics.push(newTopic);
    setUnits(updated);
  };

  const handleConfirm = async () => {
    if (!subjectName.trim()) {
      showToast('error', 'Validation Error', 'Subject name is required.');
      return;
    }
    if (!subjectCode.trim()) {
      showToast('error', 'Validation Error', 'Subject code is required.');
      return;
    }
    if (units.length === 0) {
      showToast('error', 'Validation Error', 'At least one unit is required.');
      return;
    }

    setIsSubmitting(true);
    try {
      const payload: SyllabusReviewPayload = {
        subject_id: targetSubjectId,
        code: subjectCode.trim().toUpperCase(),
        name: subjectName.trim(),
        credits: Number(credits),
        priority,
        difficulty,
        exam_date: examDate || undefined,
        target_grade: targetGrade,
        units,
      };

      const result = await documentsApi.confirmSyllabus(documentId, payload);
      showToast('success', 'Syllabus Confirmed', `Successfully generated academic hierarchy for ${result.name}!`);
      onConfirmed(result);
      onClose();
    } catch (err: any) {
      showToast('error', 'Confirmation Failed', err.message || 'Failed to save confirmed syllabus.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const totalTopics = units.reduce((acc, u) => acc + u.topics.length, 0);
  const totalHours = units.reduce((acc, u) => acc + (u.estimated_hours || 0), 0);

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Review AI-Extracted Syllabus"
      description="Inspect and adjust curriculum structure, estimated hours, and topics before committing to confirmed database records."
    >
      <div className="space-y-6 pt-2 max-h-[75vh] overflow-y-auto pr-1">
        {/* AI Confidence & Distinction Notice */}
        <div className="p-4 rounded-xl bg-indigo-50/70 dark:bg-indigo-950/30 border border-indigo-200 dark:border-indigo-800/50 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-start gap-3">
            <div className="p-2 rounded-lg bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 shrink-0">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h4 className="font-heading font-bold text-sm text-slate-900 dark:text-white">
                  Intelligent Curriculum Extraction
                </h4>
                <Badge variant="outline" size="sm">
                  {Math.round(extractedSyllabus.confidence_score * 100)}% Confidence
                </Badge>
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                Verbatim unit and topic titles extracted from your document. Estimated study hours and difficulty levels are AI suggestions that you can freely modify below.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 text-xs font-semibold text-slate-700 dark:text-slate-300 shrink-0">
            <span className="px-2.5 py-1 rounded-lg bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
              {units.length} Units
            </span>
            <span className="px-2.5 py-1 rounded-lg bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
              {totalTopics} Topics
            </span>
            <span className="px-2.5 py-1 rounded-lg bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
              ~{Math.round(totalHours)} Hours
            </span>
          </div>
        </div>

        {/* Subject Header Metadata Form */}
        <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900/40 border border-slate-200 dark:border-slate-800 space-y-4">
          <h5 className="font-heading font-bold text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400 flex items-center gap-1.5">
            <BookOpen className="h-3.5 w-3.5" /> Subject Information
          </h5>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div className="sm:col-span-2 space-y-1">
              <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                Subject Name *
              </label>
              <input
                type="text"
                value={subjectName}
                onChange={(e) => setSubjectName(e.target.value)}
                className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                placeholder="e.g. Operating Systems"
              />
            </div>

            <div className="space-y-1">
              <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                Subject Code *
              </label>
              <input
                type="text"
                value={subjectCode}
                onChange={(e) => setSubjectCode(e.target.value.toUpperCase())}
                className="w-full px-3 py-2 text-xs font-mono uppercase rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                placeholder="e.g. CS401"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div className="space-y-1">
              <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">Credits</label>
              <input
                type="number"
                min="1"
                max="20"
                value={credits}
                onChange={(e) => setCredits(Number(e.target.value))}
                className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>

            <div className="space-y-1">
              <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">Priority</label>
              <select
                value={priority}
                onChange={(e) => setPriority(e.target.value)}
                className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
              >
                <option value="high">High</option>
                <option value="medium">Medium</option>
                <option value="low">Low</option>
              </select>
            </div>

            <div className="space-y-1">
              <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">Overall Difficulty</label>
              <select
                value={difficulty}
                onChange={(e) => setDifficulty(e.target.value)}
                className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
              >
                <option value="easy">Easy</option>
                <option value="medium">Medium</option>
                <option value="hard">Hard</option>
                <option value="very_hard">Very Hard</option>
              </select>
            </div>

            <div className="space-y-1">
              <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">Exam Date</label>
              <input
                type="date"
                value={examDate}
                onChange={(e) => setExamDate(e.target.value)}
                className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>

            <div className="space-y-1">
              <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">Target Grade</label>
              <input
                type="text"
                value={targetGrade}
                onChange={(e) => setTargetGrade(e.target.value.toUpperCase())}
                placeholder="e.g. A"
                className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>
          </div>
        </div>

        {/* Units and Topics Accordion List */}
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <h5 className="font-heading font-bold text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Curriculum Modules & Topics ({units.length})
            </h5>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={handleAddUnit}
              className="text-xs"
            >
              <Plus className="h-3.5 w-3.5 mr-1" /> Add Unit
            </Button>
          </div>

          {units.map((unit, unitIdx) => {
            const isExpanded = !!expandedUnits[unitIdx];
            return (
              <div
                key={unitIdx}
                className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden shadow-sm"
              >
                {/* Unit Header */}
                <div className="p-3 sm:p-4 bg-slate-50/70 dark:bg-slate-800/40 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between gap-3">
                  <div
                    className="flex items-center gap-2.5 flex-1 cursor-pointer"
                    onClick={() => toggleUnitExpand(unitIdx)}
                  >
                    <span className="p-1 rounded-md bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 font-mono text-xs font-bold">
                      Unit {unit.unit_number}
                    </span>
                    <input
                      type="text"
                      value={unit.title}
                      onClick={(e) => e.stopPropagation()}
                      onChange={(e) => handleUnitTitleChange(unitIdx, e.target.value)}
                      className="font-heading font-bold text-sm text-slate-900 dark:text-white bg-transparent border-b border-transparent hover:border-slate-300 dark:hover:border-slate-600 focus:border-indigo-500 focus:outline-none px-1 py-0.5 flex-1 max-w-md truncate"
                    />
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    <div className="flex items-center gap-1 text-xs text-slate-500 dark:text-slate-400">
                      <Clock className="h-3.5 w-3.5" />
                      <input
                        type="number"
                        min="1"
                        max="100"
                        value={unit.estimated_hours}
                        onChange={(e) => handleUnitHoursChange(unitIdx, Number(e.target.value))}
                        className="w-12 px-1.5 py-0.5 text-xs text-center rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 font-semibold"
                      />
                      <span>hrs</span>
                    </div>

                    <button
                      type="button"
                      onClick={() => handleDeleteUnit(unitIdx)}
                      className="p-1.5 text-slate-400 hover:text-rose-500 transition-colors rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800"
                      title="Delete Unit"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>

                    <button
                      type="button"
                      onClick={() => toggleUnitExpand(unitIdx)}
                      className="p-1 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 transition-colors"
                    >
                      {isExpanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                    </button>
                  </div>
                </div>

                {/* Topics List */}
                {isExpanded && (
                  <div className="p-4 space-y-3">
                    <div className="space-y-2">
                      {unit.topics.map((topic, topicIdx) => (
                        <div
                          key={topicIdx}
                          className="p-3 rounded-lg bg-slate-50/50 dark:bg-slate-800/20 border border-slate-200/60 dark:border-slate-800/60 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                        >
                          <div className="flex-1 space-y-1">
                            <div className="flex items-center gap-2">
                              <span className="text-xs font-mono text-slate-400">
                                {unit.unit_number}.{topicIdx + 1}
                              </span>
                              <input
                                type="text"
                                value={topic.title}
                                onChange={(e) =>
                                  handleTopicChange(unitIdx, topicIdx, 'title', e.target.value)
                                }
                                className="w-full text-xs font-semibold text-slate-900 dark:text-white bg-transparent border-b border-transparent hover:border-slate-300 dark:hover:border-slate-600 focus:border-indigo-500 focus:outline-none py-0.5"
                              />
                            </div>
                            <input
                              type="text"
                              value={topic.description || ''}
                              onChange={(e) =>
                                handleTopicChange(unitIdx, topicIdx, 'description', e.target.value)
                              }
                              placeholder="Add brief topic concepts..."
                              className="w-full text-[11px] text-slate-500 dark:text-slate-400 bg-transparent border-b border-transparent hover:border-slate-200 dark:hover:border-slate-700 focus:outline-none py-0.5"
                            />
                          </div>

                          <div className="flex items-center gap-2 text-xs shrink-0 self-end sm:self-center">
                            <select
                              value={topic.difficulty}
                              onChange={(e) =>
                                handleTopicChange(unitIdx, topicIdx, 'difficulty', e.target.value)
                              }
                              className="px-2 py-1 text-[11px] rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-700 dark:text-slate-300"
                            >
                              <option value="easy">Easy</option>
                              <option value="medium">Medium</option>
                              <option value="hard">Hard</option>
                              <option value="very_hard">Very Hard</option>
                            </select>

                            <div className="flex items-center gap-1 text-[11px] text-slate-500 dark:text-slate-400">
                              <input
                                type="number"
                                min="10"
                                max="300"
                                step="10"
                                value={topic.estimated_minutes}
                                onChange={(e) =>
                                  handleTopicChange(
                                    unitIdx,
                                    topicIdx,
                                    'estimated_minutes',
                                    Number(e.target.value)
                                  )
                                }
                                className="w-12 px-1 py-0.5 text-center rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
                              />
                              <span>min</span>
                            </div>

                            <button
                              type="button"
                              onClick={() => handleDeleteTopic(unitIdx, topicIdx)}
                              className="p-1 text-slate-400 hover:text-rose-500 transition-colors"
                              title="Delete Topic"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>

                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => handleAddTopic(unitIdx)}
                      className="text-[11px] py-1 h-7 border-dashed"
                    >
                      <Plus className="h-3 w-3 mr-1" /> Add Topic to Unit {unit.unit_number}
                    </Button>
                  </div>
                )}
              </div>
            );
          })}
        </div>

        {/* References and Textbooks if present */}
        {extractedSyllabus.recommended_textbooks?.length > 0 && (
          <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-900/30 border border-slate-200 dark:border-slate-800 text-xs">
            <h6 className="font-semibold text-slate-700 dark:text-slate-300 mb-1">
              Referenced Prescribed Textbooks:
            </h6>
            <ul className="list-disc list-inside text-slate-500 dark:text-slate-400 space-y-0.5">
              {extractedSyllabus.recommended_textbooks.map((tb, i) => (
                <li key={i}>{tb}</li>
              ))}
            </ul>
          </div>
        )}

        {/* Modal Action Buttons */}
        <div className="flex justify-end items-center gap-2 pt-3 border-t border-slate-100 dark:border-slate-800">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={onClose}
            disabled={isSubmitting}
          >
            Cancel
          </Button>
          <Button
            type="button"
            variant="primary"
            size="sm"
            onClick={handleConfirm}
            isLoading={isSubmitting}
            className="font-bold text-xs"
          >
            <CheckCircle2 className="h-4 w-4 mr-1.5" />
            Confirm & Save to Subjects
          </Button>
        </div>
      </div>
    </Modal>
  );
};
