import React, { useState } from 'react';
import {
  Bookmark,
  Plus,
  Search,
  Trash2,
  Play,
  Loader2,
  CheckCircle2,
} from 'lucide-react';
import { Card } from '../ui/Card';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import { assessmentsApi, QuestionBankItemData } from '../../api/assessments';
import { SubjectData } from '../../api/subjects';
import { useToast } from '../../context/ToastContext';

interface QuestionBankPanelProps {
  items: QuestionBankItemData[];
  subjects: SubjectData[];
  onRefresh: () => Promise<void>;
  onLaunchFromBank: (itemIds: number[], title: string, mode?: 'practice' | 'incorrect_revision') => Promise<void>;
}

export const QuestionBankPanel: React.FC<QuestionBankPanelProps> = ({
  items,
  subjects,
  onRefresh,
  onLaunchFromBank,
}) => {
  const { showToast } = useToast();
  const [searchQ, setSearchQ] = useState('');
  const [diffFilter, setDiffFilter] = useState('');
  const [bookmarkedOnly, setBookmarkedOnly] = useState(false);
  const [incorrectOnly, setIncorrectOnly] = useState(false);
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [showCreate, setShowCreate] = useState(false);
  const [creating, setCreating] = useState(false);

  // Create form state
  const [newSubjectId, setNewSubjectId] = useState<string>('');
  const [newType, setNewType] = useState<'mcq' | 'true_false' | 'short_answer' | 'numerical'>('mcq');
  const [newDifficulty, setNewDifficulty] = useState('medium');
  const [newPrompt, setNewPrompt] = useState('');
  const [optA, setOptA] = useState('');
  const [optB, setOptB] = useState('');
  const [optC, setOptC] = useState('');
  const [optD, setOptD] = useState('');
  const [correctIdx, setCorrectIdx] = useState(0);
  const [numAnswer, setNumAnswer] = useState('');
  const [tfAnswer, setTfAnswer] = useState(true);
  const [modelAnswer, setModelAnswer] = useState('');
  const [explanation, setExplanation] = useState('');

  const filtered = items.filter((item) => {
    if (diffFilter && item.difficulty !== diffFilter) return false;
    if (bookmarkedOnly && !item.is_bookmarked) return false;
    if (incorrectOnly && item.times_attempted - item.times_correct <= 0) return false;
    if (searchQ.trim()) {
      const q = searchQ.toLowerCase();
      if (!item.prompt_text.toLowerCase().includes(q) && !item.question_type.toLowerCase().includes(q)) {
        return false;
      }
    }
    return true;
  });

  const handleToggleBookmark = async (item: QuestionBankItemData) => {
    try {
      await assessmentsApi.updateBankQuestion(item.id, { is_bookmarked: !item.is_bookmarked });
      await onRefresh();
    } catch (err: any) {
      showToast('error', 'Update Failed', err?.message || 'Could not update bookmark.');
    }
  };

  const handleDelete = async (itemId: number) => {
    try {
      await assessmentsApi.deleteBankQuestion(itemId);
      setSelectedIds((prev) => prev.filter((id) => id !== itemId));
      await onRefresh();
      showToast('success', 'Deleted', 'Removed question from your bank.');
    } catch (err: any) {
      showToast('error', 'Delete Failed', err?.message || 'Could not delete question.');
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (newPrompt.trim().length < 8) {
      showToast('warning', 'Prompt Required', 'Enter at least 8 characters for the question prompt.');
      return;
    }

    let options_json: any = [];
    let correct_answer_json: any = {};

    if (newType === 'mcq') {
      const opts = [optA, optB, optC, optD].map((s) => s.trim()).filter(Boolean);
      if (opts.length < 3 || correctIdx >= opts.length) {
        showToast('warning', 'Options Needed', 'Provide at least 3 distinct MCQ options.');
        return;
      }
      options_json = opts;
      correct_answer_json = { correct_option_index: correctIdx, correct_text: opts[correctIdx] };
    } else if (newType === 'true_false') {
      options_json = ['True', 'False'];
      correct_answer_json = { correct_bool: tfAnswer, correct_option_index: tfAnswer ? 0 : 1 };
    } else if (newType === 'numerical') {
      const parsed = Number(numAnswer);
      if (!numAnswer.trim() || Number.isNaN(parsed)) {
        showToast('warning', 'Numeric Value', 'Enter a valid numeric answer.');
        return;
      }
      correct_answer_json = { correct_value: parsed, tolerance: 0.01 };
    } else {
      if (modelAnswer.trim().length < 4) {
        showToast('warning', 'Model Answer Needed', 'Provide a reference model answer for short answers.');
        return;
      }
      correct_answer_json = { model_answer: modelAnswer.trim() };
    }

    setCreating(true);
    try {
      await assessmentsApi.createBankQuestion({
        subject_id: newSubjectId ? Number(newSubjectId) : null,
        question_type: newType,
        difficulty: newDifficulty,
        prompt_text: newPrompt.trim(),
        options_json,
        correct_answer_json,
        answer_explanation: explanation.trim(),
        default_marks: newType === 'short_answer' ? 4 : 1,
      });
      setNewPrompt('');
      setOptA('');
      setOptB('');
      setOptC('');
      setOptD('');
      setModelAnswer('');
      setExplanation('');
      setShowCreate(false);
      await onRefresh();
      showToast('success', 'Saved', 'Question validated and added to your personal Question Bank.');
    } catch (err: any) {
      showToast('error', 'Validation Error', err?.message || 'Question could not be saved.');
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="h-4 w-4 absolute left-3 top-2.5 text-slate-400" />
            <input
              type="text"
              value={searchQ}
              onChange={(e) => setSearchQ(e.target.value)}
              placeholder="Search question bank..."
              className="pl-9 pr-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs w-56"
            />
          </div>
          <select
            value={diffFilter}
            onChange={(e) => setDiffFilter(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
          >
            <option value="">All Difficulties</option>
            <option value="easy">Easy</option>
            <option value="medium">Medium</option>
            <option value="hard">Hard</option>
          </select>
          <Button
            variant={bookmarkedOnly ? 'primary' : 'secondary'}
            size="sm"
            onClick={() => setBookmarkedOnly((v) => !v)}
          >
            <Bookmark className="h-3.5 w-3.5 mr-1" /> Bookmarked
          </Button>
          <Button
            variant={incorrectOnly ? 'primary' : 'secondary'}
            size="sm"
            onClick={() => setIncorrectOnly((v) => !v)}
          >
            Missed Before
          </Button>
        </div>

        <div className="flex items-center gap-2">
          {selectedIds.length > 0 && (
            <Button
              variant="primary"
              size="sm"
              onClick={() =>
                onLaunchFromBank(
                  selectedIds,
                  `Question Bank Drill (${selectedIds.length} items)`,
                  incorrectOnly ? 'incorrect_revision' : 'practice'
                )
              }
            >
              <Play className="h-3.5 w-3.5 mr-1" /> Practice Selected ({selectedIds.length})
            </Button>
          )}
          <Button variant="primary" size="sm" onClick={() => setShowCreate((v) => !v)}>
            <Plus className="h-4 w-4 mr-1" /> Add Personal Question
          </Button>
        </div>
      </div>

      {showCreate && (
        <Card className="p-5 border-indigo-200 dark:border-indigo-900/60">
          <form onSubmit={handleCreate} className="space-y-4">
            <h4 className="font-heading font-bold text-sm text-slate-900 dark:text-white">
              Add Validated Question to Personal Bank
            </h4>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <select
                value={newSubjectId}
                onChange={(e) => setNewSubjectId(e.target.value)}
                className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
              >
                <option value="">General / All Subjects</option>
                {subjects.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.code} - {s.name}
                  </option>
                ))}
              </select>
              <select
                value={newType}
                onChange={(e) => setNewType(e.target.value as any)}
                className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
              >
                <option value="mcq">Multiple Choice (MCQ)</option>
                <option value="true_false">True / False</option>
                <option value="numerical">Numerical</option>
                <option value="short_answer">Short Answer (Subjective)</option>
              </select>
              <select
                value={newDifficulty}
                onChange={(e) => setNewDifficulty(e.target.value)}
                className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
              >
                <option value="easy">Easy</option>
                <option value="medium">Medium</option>
                <option value="hard">Hard</option>
              </select>
            </div>

            <textarea
              rows={2}
              value={newPrompt}
              onChange={(e) => setNewPrompt(e.target.value)}
              placeholder="Enter unambiguous academic question prompt..."
              className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
            />

            {newType === 'mcq' && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                {[optA, optB, optC, optD].map((val, idx) => (
                  <div key={idx} className="flex items-center gap-2">
                    <input
                      type="radio"
                      name="new_mcq_correct"
                      checked={correctIdx === idx}
                      onChange={() => setCorrectIdx(idx)}
                      className="accent-indigo-600"
                    />
                    <input
                      type="text"
                      value={val}
                      onChange={(e) => {
                        const v = e.target.value;
                        if (idx === 0) setOptA(v);
                        if (idx === 1) setOptB(v);
                        if (idx === 2) setOptC(v);
                        if (idx === 3) setOptD(v);
                      }}
                      placeholder={`Option ${idx + 1}${idx === 3 ? ' (optional)' : ''}`}
                      className="w-full px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
                    />
                  </div>
                ))}
              </div>
            )}

            {newType === 'true_false' && (
              <div className="flex items-center gap-4 text-xs">
                <span>Correct Answer:</span>
                <label className="flex items-center gap-1.5">
                  <input type="radio" checked={tfAnswer} onChange={() => setTfAnswer(true)} /> True
                </label>
                <label className="flex items-center gap-1.5">
                  <input type="radio" checked={!tfAnswer} onChange={() => setTfAnswer(false)} /> False
                </label>
              </div>
            )}

            {newType === 'numerical' && (
              <input
                type="number"
                step="any"
                value={numAnswer}
                onChange={(e) => setNumAnswer(e.target.value)}
                placeholder="Exact numerical answer"
                className="w-full sm:w-64 px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
              />
            )}

            {newType === 'short_answer' && (
              <textarea
                rows={2}
                value={modelAnswer}
                onChange={(e) => setModelAnswer(e.target.value)}
                placeholder="Key model answer points..."
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
              />
            )}

            <input
              type="text"
              value={explanation}
              onChange={(e) => setExplanation(e.target.value)}
              placeholder="Step-by-step explanation (optional)"
              className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
            />

            <div className="flex justify-end gap-2">
              <Button variant="ghost" size="sm" type="button" onClick={() => setShowCreate(false)}>
                Cancel
              </Button>
              <Button variant="primary" size="sm" type="submit" disabled={creating}>
                {creating && <Loader2 className="h-3.5 w-3.5 animate-spin mr-1" />}
                Validate & Save Question
              </Button>
            </div>
          </form>
        </Card>
      )}

      {filtered.length === 0 ? (
        <Card className="p-8 text-center text-xs text-slate-500">
          No question bank items match your filters yet. Generate a quiz or add your own custom question above.
        </Card>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {filtered.map((item) => {
            const isSel = selectedIds.includes(item.id);
            const acc =
              item.times_attempted > 0
                ? Math.round((item.times_correct / item.times_attempted) * 100)
                : null;
            return (
              <Card
                key={item.id}
                className={`p-4 space-y-2.5 transition ${
                  isSel ? 'border-indigo-500 ring-1 ring-indigo-500/40' : ''
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <input
                      type="checkbox"
                      checked={isSel}
                      onChange={() =>
                        setSelectedIds((prev) =>
                          prev.includes(item.id)
                            ? prev.filter((x) => x !== item.id)
                            : [...prev, item.id]
                        )
                      }
                      className="accent-indigo-600 mt-0.5"
                    />
                    <Badge variant="outline" size="sm">
                      {item.question_type.toUpperCase()}
                    </Badge>
                    <Badge variant="outline" size="sm" className="capitalize">
                      {item.difficulty}
                    </Badge>
                    {acc !== null && (
                      <Badge variant={acc < 60 ? 'destructive' : 'success'} size="sm">
                        {acc}% ({item.times_correct}/{item.times_attempted})
                      </Badge>
                    )}
                  </div>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => handleToggleBookmark(item)}
                      className={`p-1.5 rounded-lg transition ${
                        item.is_bookmarked
                          ? 'text-amber-500 bg-amber-50 dark:bg-amber-950/40'
                          : 'text-slate-400 hover:text-amber-500'
                      }`}
                      title="Bookmark question"
                    >
                      <Bookmark className="h-4 w-4 fill-current" />
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDelete(item.id)}
                      className="p-1.5 rounded-lg text-slate-400 hover:text-rose-500"
                      title="Delete question"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>

                <p className="text-sm font-medium text-slate-900 dark:text-slate-100 line-clamp-3">
                  {item.prompt_text}
                </p>

                {item.answer_explanation && (
                  <p className="text-xs text-slate-500 line-clamp-2 flex items-start gap-1">
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500 shrink-0 mt-0.5" />
                    {item.answer_explanation}
                  </p>
                )}
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
};
