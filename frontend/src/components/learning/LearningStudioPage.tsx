import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  BookOpen,
  Brain,
  Copy,
  Download,
  Edit3,
  FileText,
  GitBranch,
  HelpCircle,
  Layers,
  Loader2,
  NotebookPen,
  Pin,
  Plus,
  RotateCcw,
  Search,
  Sparkles,
  Trash2,
} from 'lucide-react';
import {
  AcademicDiagramData,
  AcademicNoteData,
  FlashcardDeckData,
  NoteType,
  PracticeQuestionSetData,
  learningApi,
} from '../../api/learning';
import { documentsApi, DocumentData } from '../../api/documents';
import { SubjectData, subjectsApi } from '../../api/subjects';
import { TutorLanguage } from '../../api/tutor';
import { Button } from '../ui/Button';
import { Card } from '../ui/Card';
import { AcademicMarkdownRenderer } from './AcademicMarkdownRenderer';
import { MermaidDiagramViewer } from './MermaidDiagramViewer';
import { replaceMermaidBlockInMarkdown } from '../../utils/mermaidUtils';

type StudioTab = 'notes_gen' | 'notebook' | 'flashcards' | 'diagrams' | 'practice';

const formatOriginLabel = (origin?: string): string => {
  if (origin === 'ai_generated') return 'AI-generated notes';
  if (origin === 'ai_edited') return 'AI-generated notes (edited)';
  if (origin === 'student_created') return 'Personal notes';
  return 'Study notes';
};

const formatLanguageLabel = (lang?: string): string => {
  const labels: Record<string, string> = {
    en: 'English',
    hi: 'Hindi',
    ne: 'Nepali',
    en_hi: 'English + Hindi',
    en_ne: 'English + Nepali',
  };
  return labels[lang || 'en'] || 'English';
};

const formatNoteTypeLabel = (noteType?: string): string => {
  const labels: Record<string, string> = {
    short_revision: 'Short Revision Notes',
    unit: 'Detailed Academic Notes',
    subject: 'Subject Master Notes',
    chapter: 'Chapter Notes',
    topic: 'Topic Deep-Dive Notes',
    detailed_exam: 'Exam-Oriented Notes',
    important_qa: 'Important Questions & Answers',
    formula_sheet: 'Formula Sheet',
    last_minute: 'Last-Minute Revision Notes',
    definitions: 'Key Definitions Summary',
    personal: 'Personal Notes',
  };
  return labels[noteType || 'unit'] || 'Academic Notes';
};

export const LearningStudioPage: React.FC<{ initialTab?: StudioTab }> = ({ initialTab = 'notes_gen' }) => {
  const [activeTab, setActiveTab] = useState<StudioTab>(initialTab);
  const [subjects, setSubjects] = useState<SubjectData[]>([]);
  const [documents, setDocuments] = useState<DocumentData[]>([]);
  const [loadingWorkspace, setLoadingWorkspace] = useState(true);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  // Notes Generator State
  const [genNoteType, setGenNoteType] = useState<NoteType>('unit');
  const [genSubjectId, setGenSubjectId] = useState<string>('');
  const [genUnitId, setGenUnitId] = useState<string>('');
  const [genTopicId, setGenTopicId] = useState<string>('');
  const [genDocId, setGenDocId] = useState<string>('');
  const [genCustomTopic, setGenCustomTopic] = useState<string>('');
  const [genLang, setGenLang] = useState<TutorLanguage>('en');
  const [genLength, setGenLength] = useState<'concise' | 'standard' | 'comprehensive'>('standard');
  const [genMarksPreset, setGenMarksPreset] = useState<'auto' | '2' | '5' | '10' | '15' | 'custom'>('auto');
  const [genCustomMarks, setGenCustomMarks] = useState<number>(8);
  const [genIncludeDiagrams, setGenIncludeDiagrams] = useState(true);
  const [genIncludeExamples, setGenIncludeExamples] = useState(true);
  const [genIncludeFormulas, setGenIncludeFormulas] = useState(true);
  const [genIncludeSummary, setGenIncludeSummary] = useState(true);
  const [genIncludeQuestions, setGenIncludeQuestions] = useState(true);
  const [generatingNote, setGeneratingNote] = useState(false);
  const [generatedNote, setGeneratedNote] = useState<AcademicNoteData | null>(null);

  // Notebook State
  const [notes, setNotes] = useState<AcademicNoteData[]>([]);
  const [noteSearch, setNoteSearch] = useState('');
  const [libSubjectFilter, setLibSubjectFilter] = useState<string>('');
  const [libUnitFilter, setLibUnitFilter] = useState<string>('');
  const [libTypeFilter, setLibTypeFilter] = useState<string>('');
  const [selectedNote, setSelectedNote] = useState<AcademicNoteData | null>(null);
  const [editingNoteTitle, setEditingNoteTitle] = useState('');
  const [editingNoteBody, setEditingNoteBody] = useState('');
  const [isEditingNote, setIsEditingNote] = useState(false);
  const [creatingNote, setCreatingNote] = useState(false);
  const [newPersonalTitle, setNewPersonalTitle] = useState('');
  const [newPersonalBody, setNewPersonalBody] = useState('');
  const [pendingDeleteNote, setPendingDeleteNote] = useState<AcademicNoteData | null>(null);
  const [deletingNote, setDeletingNote] = useState(false);
  const [exportingFormat, setExportingFormat] = useState<string | null>(null);

  // Flashcards State
  const [decks, setDecks] = useState<FlashcardDeckData[]>([]);
  const [activeDeckId, setActiveDeckId] = useState<number | null>(null);
  const [reviewIdx, setReviewIdx] = useState<number>(0);
  const [isCardFlipped, setIsCardFlipped] = useState<boolean>(false);
  const [generatingCards, setGeneratingCards] = useState(false);
  const [newDeckTitle, setNewDeckTitle] = useState('');
  const [newFront, setNewFront] = useState('');
  const [newBack, setNewBack] = useState('');
  const [cardCount, setCardCount] = useState(6);

  // Diagrams State
  const [diagrams, setDiagrams] = useState<AcademicDiagramData[]>([]);
  const [diagPrompt, setDiagPrompt] = useState('');
  const [diagType, setDiagType] = useState('flowchart');
  const [generatingDiag, setGeneratingDiag] = useState(false);

  // Practice Questions State
  const [practiceSets, setPracticeSets] = useState<PracticeQuestionSetData[]>([]);
  const [pqTopic, setPqTopic] = useState('');
  const [pqDifficulty, setPqDifficulty] = useState('medium');
  const [pqCount, setPqCount] = useState(6);
  const [generatingPq, setGeneratingPq] = useState(false);

  const loadWorkspaceData = useCallback(async () => {
    setLoadingWorkspace(true);
    try {
      const [subjs, docs, noteList, deckList, diagList, pqList] = await Promise.all([
        subjectsApi.getSubjects(),
        documentsApi.getDocuments(),
        learningApi.listNotes(),
        learningApi.listDecks(),
        learningApi.listDiagrams(),
        learningApi.listPracticeSets(),
      ]);
      setSubjects(subjs);
      setDocuments(docs);
      setNotes(noteList);
      setDecks(deckList);
      setDiagrams(diagList);
      setPracticeSets(pqList);
      if (noteList.length > 0 && !selectedNote) setSelectedNote(noteList[0]);
      if (deckList.length > 0 && !activeDeckId) setActiveDeckId(deckList[0].id);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Unable to load Learning Studio data.');
    } finally {
      setLoadingWorkspace(false);
    }
  }, [activeDeckId, selectedNote]);

  useEffect(() => {
    void loadWorkspaceData();
  }, [loadWorkspaceData]);

  const selectedSubject = useMemo(
    () => subjects.find((s) => String(s.id) === genSubjectId) || null,
    [subjects, genSubjectId]
  );

  const selectedUnit = useMemo(
    () => selectedSubject?.units?.find((u) => String(u.id) === genUnitId) || null,
    [selectedSubject, genUnitId]
  );

  const libraryFilterSubject = useMemo(
    () => subjects.find((s) => String(s.id) === libSubjectFilter) || null,
    [subjects, libSubjectFilter]
  );

  const subjectLookup = useMemo(() => {
    const map = new Map<number, SubjectData>();
    subjects.forEach((s) => map.set(s.id, s));
    return map;
  }, [subjects]);

  const activeDeck = useMemo(
    () => decks.find((d) => d.id === activeDeckId) || decks[0] || null,
    [decks, activeDeckId]
  );

  const notify = (msg: string) => {
    setStatusMessage(msg);
    setTimeout(() => setStatusMessage(null), 3500);
  };

  // --- Handlers ---
  const handleGenerateNote = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorBanner(null);
    setGeneratingNote(true);
    const resolvedExamMarks =
      genMarksPreset === 'auto'
        ? undefined
        : genMarksPreset === 'custom'
          ? Math.min(50, Math.max(1, Number(genCustomMarks) || 5))
          : Number(genMarksPreset);
    try {
      const created = await learningApi.generateNote({
        note_type: genNoteType,
        subject_id: genSubjectId ? Number(genSubjectId) : undefined,
        unit_id: genUnitId ? Number(genUnitId) : undefined,
        topic_id: genTopicId ? Number(genTopicId) : undefined,
        document_id: genDocId ? Number(genDocId) : undefined,
        custom_topic: genCustomTopic.trim() || undefined,
        language: genLang,
        note_length: genLength,
        exam_marks: resolvedExamMarks,
        include_diagrams: genIncludeDiagrams,
        include_examples: genIncludeExamples,
        include_formulas: genIncludeFormulas,
        include_practice_questions: genIncludeQuestions,
        include_revision_summary: genIncludeSummary,
        save_to_notebook: true,
      });
      setGeneratedNote(created);
      setNotes((prev) => [created, ...prev]);
      setSelectedNote(created);
      notify('Academic note generated and saved to your Notes Library.');
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Failed to generate academic notes.');
    } finally {
      setGeneratingNote(false);
    }
  };

  const handleSaveEditedNote = async () => {
    if (!selectedNote) return;
    try {
      const updated = await learningApi.updateNote(selectedNote.id, {
        title: editingNoteTitle,
        content_markdown: editingNoteBody,
      });
      setNotes((prev) => prev.map((n) => (n.id === updated.id ? updated : n)));
      setSelectedNote(updated);
      setIsEditingNote(false);
      notify('Notebook entry updated cleanly.');
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Unable to save edits.');
    }
  };

  const handleCreatePersonalNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newPersonalTitle.trim() || !newPersonalBody.trim()) return;
    try {
      const created = await learningApi.createNote({
        title: newPersonalTitle.trim(),
        content_markdown: newPersonalBody.trim(),
        subject_id: genSubjectId ? Number(genSubjectId) : undefined,
        language: genLang,
      });
      setNotes((prev) => [created, ...prev]);
      setSelectedNote(created);
      setCreatingNote(false);
      setNewPersonalTitle('');
      setNewPersonalBody('');
      notify('Personal note added.');
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Could not create personal note.');
    }
  };

  const handleTogglePinNote = async (note: AcademicNoteData) => {
    try {
      const updated = await learningApi.updateNote(note.id, { is_pinned: !note.is_pinned });
      setNotes((prev) =>
        [...prev.map((n) => (n.id === updated.id ? updated : n))].sort(
          (a, b) => Number(b.is_pinned) - Number(a.is_pinned)
        )
      );
      if (selectedNote?.id === updated.id) setSelectedNote(updated);
      notify(updated.is_pinned ? 'Note pinned to top of library.' : 'Note unpinned.');
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Unable to update pin state.');
    }
  };

  const handleDuplicateNote = async (note: AcademicNoteData) => {
    try {
      const copy = await learningApi.duplicateNote(note.id);
      setNotes((prev) => [copy, ...prev]);
      setSelectedNote(copy);
      notify('Note duplicated cleanly.');
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Unable to duplicate note.');
    }
  };

  const handleConfirmDeleteNote = async () => {
    if (!pendingDeleteNote) return;
    setDeletingNote(true);
    try {
      await learningApi.deleteNote(pendingDeleteNote.id);
      const remaining = notes.filter((n) => n.id !== pendingDeleteNote.id);
      setNotes(remaining);
      if (selectedNote?.id === pendingDeleteNote.id) setSelectedNote(remaining[0] || null);
      if (generatedNote?.id === pendingDeleteNote.id) setGeneratedNote(null);
      notify(`Deleted "${pendingDeleteNote.title}".`);
      setPendingDeleteNote(null);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Unable to delete note.');
    } finally {
      setDeletingNote(false);
    }
  };

  const handleExportNote = async (noteId: number, format: 'pdf' | 'md') => {
    setExportingFormat(`${noteId}_${format}`);
    setErrorBanner(null);
    try {
      await learningApi.createAndDownloadExport('note', noteId, format);
      notify(format === 'pdf' ? 'A4 PDF downloaded.' : 'Markdown export downloaded.');
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : `Failed to export ${format.toUpperCase()}.`);
    } finally {
      setExportingFormat(null);
    }
  };

  const handleSaveRepairedDiagramOnNote = async (
    note: AcademicNoteData,
    originalSyntax: string,
    repairedSyntax: string
  ) => {
    const updatedBody = replaceMermaidBlockInMarkdown(
      note.content_markdown,
      originalSyntax,
      repairedSyntax
    );
    if (updatedBody === note.content_markdown) return;
    try {
      const updated = await learningApi.updateNote(note.id, {
        content_markdown: updatedBody,
      });
      setNotes((prev) => prev.map((n) => (n.id === updated.id ? updated : n)));
      if (selectedNote?.id === updated.id) setSelectedNote(updated);
      if (generatedNote?.id === updated.id) setGeneratedNote(updated);
      notify('Repaired diagram saved to your Academic Notebook.');
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Unable to save repaired diagram.');
    }
  };

  const handleCreateFlashcardsFromNote = async (noteId: number) => {
    setGeneratingCards(true);
    try {
      const deck = await learningApi.generateFlashcards({
        note_id: noteId,
        count: cardCount,
        language: genLang,
      });
      setDecks((prev) => [deck, ...prev.filter((d) => d.id !== deck.id)]);
      setActiveDeckId(deck.id);
      setActiveTab('flashcards');
      notify(`Created "${deck.title}" with ${deck.cards_count} flashcards.`);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Flashcard generation failed.');
    } finally {
      setGeneratingCards(false);
    }
  };

  const handleGenerateFlashcards = async () => {
    setGeneratingCards(true);
    setErrorBanner(null);
    try {
      const deck = await learningApi.generateFlashcards({
        subject_id: genSubjectId ? Number(genSubjectId) : undefined,
        unit_id: genUnitId ? Number(genUnitId) : undefined,
        document_id: genDocId ? Number(genDocId) : undefined,
        count: cardCount,
        language: genLang,
      });
      setDecks((prev) => [deck, ...prev.filter((d) => d.id !== deck.id)]);
      setActiveDeckId(deck.id);
      setReviewIdx(0);
      setIsCardFlipped(false);
      notify(`Generated deck "${deck.title}" cleanly.`);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Failed to generate flashcards.');
    } finally {
      setGeneratingCards(false);
    }
  };

  const handleReviewCard = async (cardId: number, rating: 'again' | 'hard' | 'good' | 'easy') => {
    try {
      const res = await learningApi.reviewCard(cardId, rating);
      setDecks((prev) =>
        prev.map((d) => ({
          ...d,
          cards: d.cards.map((c) => (c.id === cardId ? res.flashcard : c)),
        }))
      );
      setIsCardFlipped(false);
      if (activeDeck && reviewIdx + 1 < activeDeck.cards.length) {
        setReviewIdx((idx) => idx + 1);
      } else {
        setReviewIdx(0);
      }
      notify(`Scheduled next review in ${res.new_interval_days} day(s) (${res.next_review_date}).`);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Review update failed.');
    }
  };

  const handleCreateManualDeck = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newDeckTitle.trim()) return;
    const deck = await learningApi.createDeck({
      title: newDeckTitle.trim(),
      subject_id: genSubjectId ? Number(genSubjectId) : undefined,
    });
    setDecks((prev) => [deck, ...prev]);
    setActiveDeckId(deck.id);
    setNewDeckTitle('');
  };

  const handleAddCardToDeck = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeDeck || !newFront.trim() || !newBack.trim()) return;
    const card = await learningApi.createCard({
      deck_id: activeDeck.id,
      front_text: newFront.trim(),
      back_text: newBack.trim(),
    });
    setDecks((prev) =>
      prev.map((d) =>
        d.id === activeDeck.id
          ? { ...d, cards: [...d.cards.filter((c) => c.id !== card.id), card], cards_count: d.cards.length + 1 }
          : d
      )
    );
    setNewFront('');
    setNewBack('');
  };

  const handleGenerateDiagram = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!diagPrompt.trim()) return;
    setGeneratingDiag(true);
    setErrorBanner(null);
    try {
      const d = await learningApi.generateDiagram({
        prompt: diagPrompt.trim(),
        diagram_type: diagType,
        subject_id: genSubjectId ? Number(genSubjectId) : undefined,
        language: genLang,
      });
      setDiagrams((prev) => [d, ...prev]);
      setDiagPrompt('');
      notify('Diagram generated and validated.');
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Diagram generation failed.');
    } finally {
      setGeneratingDiag(false);
    }
  };

  const handleGeneratePractice = async (e: React.FormEvent) => {
    e.preventDefault();
    setGeneratingPq(true);
    setErrorBanner(null);
    try {
      const pset = await learningApi.generatePracticeQuestions({
        subject_id: genSubjectId ? Number(genSubjectId) : undefined,
        unit_id: genUnitId ? Number(genUnitId) : undefined,
        document_id: genDocId ? Number(genDocId) : undefined,
        topic_focus: pqTopic.trim() || undefined,
        difficulty: pqDifficulty,
        count: pqCount,
        language: genLang,
      });
      setPracticeSets((prev) => [pset, ...prev]);
      notify('Important practice questions generated.');
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Practice question generation failed.');
    } finally {
      setGeneratingPq(false);
    }
  };

  const filteredNotes = useMemo(() => {
    const q = noteSearch.trim().toLowerCase();
    return notes.filter((n) => {
      if (libSubjectFilter && String(n.subject_id || '') !== libSubjectFilter) return false;
      if (libUnitFilter && String(n.unit_id || '') !== libUnitFilter) return false;
      if (libTypeFilter && n.note_type !== libTypeFilter) return false;
      if (!q) return true;
      const subj = n.subject_id ? subjectLookup.get(n.subject_id) : undefined;
      return (
        n.title.toLowerCase().includes(q) ||
        n.content_markdown.toLowerCase().includes(q) ||
        (subj ? `${subj.code} ${subj.name}`.toLowerCase().includes(q) : false)
      );
    });
  }, [notes, noteSearch, libSubjectFilter, libUnitFilter, libTypeFilter, subjectLookup]);

  const currentReviewCard = activeDeck?.cards?.[reviewIdx] || null;

  return (
    <div className="space-y-6">
      {/* Header & Tabs */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2.5">
            <Sparkles className="w-6 h-6 text-indigo-500" />
            Academic Learning Studio
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Structured AI Notes, Personal Notebook, Spaced-Repetition Flashcards, Diagrams, Practice Sets & PDF Exports.
          </p>
        </div>

        <div className="flex flex-wrap gap-1.5 bg-slate-100 dark:bg-slate-800/80 p-1 rounded-xl">
          {[
            { id: 'notes_gen', label: 'Notes & Formulas', icon: Sparkles },
            { id: 'notebook', label: `Notebook (${notes.length})`, icon: NotebookPen },
            { id: 'flashcards', label: `Flashcards (${decks.length})`, icon: Layers },
            { id: 'diagrams', label: `Diagrams (${diagrams.length})`, icon: GitBranch },
            { id: 'practice', label: `Practice Qs (${practiceSets.length})`, icon: HelpCircle },
          ].map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id as StudioTab)}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
                  active
                    ? 'bg-white dark:bg-slate-900 text-indigo-600 dark:text-indigo-400 shadow-sm'
                    : 'text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white'
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>
      </div>

      {errorBanner && (
        <div className="p-3.5 rounded-xl border border-rose-200 dark:border-rose-800 bg-rose-50 dark:bg-rose-950/40 text-sm text-rose-700 dark:text-rose-300">
          {errorBanner}
        </div>
      )}
      {statusMessage && (
        <div className="p-3.5 rounded-xl border border-emerald-200 dark:border-emerald-800 bg-emerald-50 dark:bg-emerald-950/40 text-sm text-emerald-700 dark:text-emerald-300">
          {statusMessage}
        </div>
      )}

      {/* TAB 1: NOTES GENERATOR */}
      {activeTab === 'notes_gen' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <Card className="lg:col-span-4 p-5 space-y-4 h-fit">
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">
              Generate Academic Notes & Exam Guides
            </h2>
            <form onSubmit={handleGenerateNote} className="space-y-3.5">
              <div>
                <label htmlFor="ls-note-type" className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                  Note Format
                </label>
                <select
                  id="ls-note-type"
                  aria-label="Note Format"
                  value={genNoteType}
                  onChange={(e) => setGenNoteType(e.target.value as NoteType)}
                  className="w-full rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm text-slate-800 dark:text-slate-100"
                >
                  <option value="short_revision">Short Revision Notes</option>
                  <option value="unit">Detailed Academic Notes (Unit)</option>
                  <option value="subject">Detailed Academic Notes (Subject)</option>
                  <option value="topic">Topic Deep-Dive Notes</option>
                  <option value="detailed_exam">Exam-Oriented Notes</option>
                  <option value="important_qa">Important Questions &amp; Answers</option>
                  <option value="formula_sheet">Formula Sheet</option>
                  <option value="last_minute">Last-Minute Revision Notes</option>
                  <option value="definitions">Key Definitions Summary</option>
                </select>
              </div>

              <div>
                <label htmlFor="ls-gen-subject" className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                  Subject
                </label>
                <select
                  id="ls-gen-subject"
                  aria-label="Subject"
                  value={genSubjectId}
                  onChange={(e) => {
                    setGenSubjectId(e.target.value);
                    setGenUnitId('');
                    setGenTopicId('');
                  }}
                  className="w-full rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm text-slate-800 dark:text-slate-100"
                >
                  <option value="">Any / General Topic</option>
                  {subjects.map((s) => (
                    <option key={s.id} value={s.id}>{s.code} — {s.name}</option>
                  ))}
                </select>
              </div>

              {selectedSubject && selectedSubject.units?.length > 0 && (
                <div>
                  <label htmlFor="ls-gen-unit" className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                    Unit
                  </label>
                  <select
                    id="ls-gen-unit"
                    aria-label="Unit"
                    value={genUnitId}
                    onChange={(e) => {
                      setGenUnitId(e.target.value);
                      setGenTopicId('');
                    }}
                    className="w-full rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm text-slate-800 dark:text-slate-100"
                  >
                    <option value="">All Units</option>
                    {selectedSubject.units.map((u) => (
                      <option key={u.id} value={u.id}>Unit {u.unit_number}: {u.title}</option>
                    ))}
                  </select>
                </div>
              )}

              {selectedUnit && selectedUnit.topics?.length > 0 && (
                <div>
                  <label htmlFor="ls-gen-topic" className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                    Topic
                  </label>
                  <select
                    id="ls-gen-topic"
                    aria-label="Topic"
                    value={genTopicId}
                    onChange={(e) => setGenTopicId(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm text-slate-800 dark:text-slate-100"
                  >
                    <option value="">All Unit Topics</option>
                    {selectedUnit.topics.map((t) => (
                      <option key={t.id} value={t.id}>{t.title}</option>
                    ))}
                  </select>
                </div>
              )}

              <div>
                <label htmlFor="ls-gen-doc" className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                  Reference Document (Optional)
                </label>
                <select
                  id="ls-gen-doc"
                  value={genDocId}
                  onChange={(e) => setGenDocId(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm text-slate-800 dark:text-slate-100"
                >
                  <option value="">Auto-Retrieve from Library</option>
                  {documents.map((d) => (
                    <option key={d.id} value={d.id}>{d.filename}</option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="ls-custom-topic" className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                  Topic Focus / Custom Title
                </label>
                <input
                  id="ls-custom-topic"
                  type="text"
                  value={genCustomTopic}
                  onChange={(e) => setGenCustomTopic(e.target.value)}
                  placeholder="e.g., Backpropagation & Activation Functions"
                  className="w-full rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm text-slate-800 dark:text-slate-100"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="ls-gen-lang" className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                    Language
                  </label>
                  <select
                    id="ls-gen-lang"
                    aria-label="Notes Language"
                    value={genLang}
                    onChange={(e) => setGenLang(e.target.value as TutorLanguage)}
                    className="w-full rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-2 text-sm text-slate-800 dark:text-slate-100"
                  >
                    <option value="en">English</option>
                    <option value="hi">Hindi</option>
                    <option value="ne">Nepali</option>
                    <option value="en_hi">English + Hindi</option>
                    <option value="en_ne">English + Nepali</option>
                  </select>
                </div>
                <div>
                  <label htmlFor="ls-gen-length" className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                    Depth
                  </label>
                  <select
                    id="ls-gen-length"
                    value={genLength}
                    onChange={(e) => setGenLength(e.target.value as 'concise' | 'standard' | 'comprehensive')}
                    className="w-full rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-2 text-sm text-slate-800 dark:text-slate-100"
                  >
                    <option value="concise">Concise</option>
                    <option value="standard">Standard</option>
                    <option value="comprehensive">Comprehensive</option>
                  </select>
                </div>
              </div>

              <div>
                <label htmlFor="ls-exam-marks" className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                  Answer Format (Marks Weightage)
                </label>
                <div className="flex gap-2">
                  <select
                    id="ls-exam-marks"
                    aria-label="Answer Format Marks"
                    value={genMarksPreset}
                    onChange={(e) => setGenMarksPreset(e.target.value as any)}
                    className="flex-1 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-2 text-sm text-slate-800 dark:text-slate-100"
                  >
                    <option value="auto">Standard Study Format</option>
                    <option value="2">2 Marks (Short Answer)</option>
                    <option value="5">5 Marks (Medium Answer)</option>
                    <option value="10">10 Marks (Long Answer)</option>
                    <option value="15">15 Marks (Comprehensive Essay)</option>
                    <option value="custom">Custom Marks...</option>
                  </select>
                  {genMarksPreset === 'custom' && (
                    <input
                      type="number"
                      min={1}
                      max={50}
                      aria-label="Custom Marks Value"
                      value={genCustomMarks}
                      onChange={(e) => setGenCustomMarks(Number(e.target.value))}
                      className="w-20 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-2 text-sm text-slate-800 dark:text-slate-100"
                    />
                  )}
                </div>
              </div>

              <div className="space-y-1.5 text-xs text-slate-700 dark:text-slate-300 pt-1">
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" checked={genIncludeDiagrams} onChange={(e) => setGenIncludeDiagrams(e.target.checked)} />
                  Include Well-Labeled Diagrams
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" checked={genIncludeExamples} onChange={(e) => setGenIncludeExamples(e.target.checked)} />
                  Include Worked Examples &amp; Steps
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" checked={genIncludeFormulas} onChange={(e) => setGenIncludeFormulas(e.target.checked)} />
                  Include Important Formulas &amp; Equations
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" checked={genIncludeSummary} onChange={(e) => setGenIncludeSummary(e.target.checked)} />
                  Include Quick Revision Summary
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" checked={genIncludeQuestions} onChange={(e) => setGenIncludeQuestions(e.target.checked)} />
                  Include Practice Questions
                </label>
              </div>

              <Button type="submit" disabled={generatingNote} className="w-full">
                {generatingNote ? (
                  <>
                    <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                    Preparing Structured Notes...
                  </>
                ) : (
                  <>
                    <Sparkles className="w-4 h-4 mr-2" />
                    Generate Notes
                  </>
                )}
              </Button>
              {(genNoteType === 'important_qa' || genNoteType === 'detailed_exam' || genIncludeQuestions) && (
                <p className="text-[11px] text-slate-500 dark:text-slate-400 leading-relaxed">
                  Practice questions and mark-formatted answers are AI-generated from your syllabus for preparation only and are not guaranteed examination questions.
                </p>
              )}
            </form>
          </Card>

          <Card className="lg:col-span-8 p-6 space-y-5">
            {generatingNote ? (
              <div className="py-16 text-center space-y-3 text-slate-500 dark:text-slate-400">
                <Loader2 className="w-9 h-9 mx-auto animate-spin text-indigo-500" />
                <p className="text-sm font-medium text-slate-800 dark:text-slate-200">
                  Formatting structured academic notes, formulas, and visual diagrams...
                </p>
                <p className="text-xs">Grounded in your selected subject, syllabus unit, and uploaded study materials.</p>
              </div>
            ) : generatedNote ? (
              <>
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 dark:border-slate-800 pb-4">
                  <div className="space-y-1.5">
                    <h3 className="text-xl font-bold text-slate-900 dark:text-white leading-snug">{generatedNote.title}</h3>
                    <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
                      <span className="px-2.5 py-0.5 rounded-full bg-indigo-50 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-300 font-medium">
                        {formatOriginLabel(generatedNote.origin)}
                      </span>
                      <span className="px-2.5 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 font-medium">
                        {formatLanguageLabel(generatedNote.language)}
                      </span>
                      <span className="px-2.5 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 font-medium">
                        {formatNoteTypeLabel(generatedNote.note_type)}
                      </span>
                      {generatedNote.topic_coverage?.total_topics ? (
                        <span className="px-2.5 py-0.5 rounded-full bg-emerald-50 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300 font-medium">
                          Syllabus Coverage: {generatedNote.topic_coverage.covered_topics}/{generatedNote.topic_coverage.total_topics} ({generatedNote.topic_coverage.coverage_percent}%)
                        </span>
                      ) : null}
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Button
                      variant="secondary"
                      size="sm"
                      disabled={exportingFormat === `${generatedNote.id}_pdf`}
                      onClick={() => handleExportNote(generatedNote.id, 'pdf')}
                    >
                      <Download className="w-3.5 h-3.5 mr-1.5" />
                      {exportingFormat === `${generatedNote.id}_pdf` ? 'Exporting...' : 'Export PDF'}
                    </Button>
                    <Button
                      variant="secondary"
                      size="sm"
                      disabled={exportingFormat === `${generatedNote.id}_md`}
                      onClick={() => handleExportNote(generatedNote.id, 'md')}
                    >
                      <FileText className="w-3.5 h-3.5 mr-1.5" />
                      Export MD
                    </Button>
                    <Button
                      size="sm"
                      disabled={generatingCards}
                      onClick={() => handleCreateFlashcardsFromNote(generatedNote.id)}
                    >
                      <Layers className="w-3.5 h-3.5 mr-1.5" />
                      Create Flashcards
                    </Button>
                  </div>
                </div>
                <div className="max-w-[78ch]">
                  <AcademicMarkdownRenderer
                    content={generatedNote.content_markdown}
                    onSaveRepairedDiagram={(orig, rep) =>
                      handleSaveRepairedDiagramOnNote(generatedNote, orig, rep)
                    }
                  />
                </div>
              </>
            ) : (
              <div className="py-20 text-center text-slate-500 dark:text-slate-400">
                <BookOpen className="w-11 h-11 mx-auto mb-3 opacity-40" />
                <p className="font-semibold text-slate-700 dark:text-slate-200">
                  Configure your study format and generate structured academic notes
                </p>
                <p className="text-xs mt-1.5 max-w-md mx-auto leading-relaxed">
                  Choose from Short Revision, Detailed Notes, Exam-Oriented Notes, Important Q&amp;As, Formula Sheets, or Last-Minute Revision Guides.
                </p>
              </div>
            )}
          </Card>
        </div>
      )}

      {/* TAB 2: PERSONAL ACADEMIC NOTEBOOK */}
      {activeTab === 'notebook' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <Card className="lg:col-span-4 p-4 space-y-3 h-fit">
            <div className="flex items-center justify-between gap-2">
              <div className="relative flex-1">
                <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
                <input
                  type="text"
                  value={noteSearch}
                  onChange={(e) => setNoteSearch(e.target.value)}
                  placeholder="Search notes library..."
                  aria-label="Search notes library"
                  className="w-full pl-9 pr-3 py-2 text-sm rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
                />
              </div>
              <Button size="sm" onClick={() => setCreatingNote((v) => !v)}>
                <Plus className="w-4 h-4 mr-1" />
                New
              </Button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-1 gap-2">
              <select
                aria-label="Filter notes by subject"
                value={libSubjectFilter}
                onChange={(e) => {
                  setLibSubjectFilter(e.target.value);
                  setLibUnitFilter('');
                }}
                className="w-full rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-1.5 text-xs text-slate-700 dark:text-slate-200"
              >
                <option value="">All Subjects</option>
                {subjects.map((s) => (
                  <option key={s.id} value={s.id}>{s.code} — {s.name}</option>
                ))}
              </select>

              {libraryFilterSubject && libraryFilterSubject.units?.length > 0 && (
                <select
                  aria-label="Filter notes by unit"
                  value={libUnitFilter}
                  onChange={(e) => setLibUnitFilter(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-1.5 text-xs text-slate-700 dark:text-slate-200"
                >
                  <option value="">All Units</option>
                  {libraryFilterSubject.units.map((u) => (
                    <option key={u.id} value={u.id}>Unit {u.unit_number}: {u.title}</option>
                  ))}
                </select>
              )}

              <select
                aria-label="Filter notes by format"
                value={libTypeFilter}
                onChange={(e) => setLibTypeFilter(e.target.value)}
                className="w-full rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-1.5 text-xs text-slate-700 dark:text-slate-200"
              >
                <option value="">All Formats</option>
                <option value="short_revision">Short Revision Notes</option>
                <option value="unit">Detailed Academic Notes</option>
                <option value="detailed_exam">Exam-Oriented Notes</option>
                <option value="important_qa">Important Q&amp;A</option>
                <option value="formula_sheet">Formula Sheet</option>
                <option value="last_minute">Last-Minute Revision</option>
                <option value="personal">Personal Notes</option>
              </select>
            </div>

            {creatingNote && (
              <form onSubmit={handleCreatePersonalNote} className="p-3 rounded-xl border border-indigo-200 dark:border-indigo-800 space-y-2 bg-indigo-50/40 dark:bg-indigo-950/20">
                <input
                  type="text"
                  required
                  value={newPersonalTitle}
                  onChange={(e) => setNewPersonalTitle(e.target.value)}
                  placeholder="Note title..."
                  className="w-full px-2.5 py-1.5 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
                />
                <textarea
                  required
                  rows={4}
                  value={newPersonalBody}
                  onChange={(e) => setNewPersonalBody(e.target.value)}
                  placeholder="Write markdown or $LaTeX$ notes..."
                  className="w-full px-2.5 py-1.5 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
                />
                <div className="flex justify-end gap-2">
                  <Button type="button" variant="secondary" size="sm" onClick={() => setCreatingNote(false)}>Cancel</Button>
                  <Button type="submit" size="sm">Save Note</Button>
                </div>
              </form>
            )}

            <div className="space-y-2 max-h-[600px] overflow-y-auto pr-1">
              {loadingWorkspace ? (
                <div className="py-8 text-center text-xs text-slate-500">
                  <Loader2 className="w-5 h-5 mx-auto mb-2 animate-spin text-indigo-500" />
                  Loading your saved notes...
                </div>
              ) : filteredNotes.map((n) => {
                const subj = n.subject_id ? subjectLookup.get(n.subject_id) : undefined;
                return (
                  <div
                    key={n.id}
                    onClick={() => {
                      setSelectedNote(n);
                      setIsEditingNote(false);
                    }}
                    className={`p-3.5 rounded-xl border cursor-pointer transition ${
                      selectedNote?.id === n.id
                        ? 'border-indigo-500 bg-indigo-50/75 dark:bg-indigo-950/35 shadow-sm'
                        : 'border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800/40'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <h4 className="text-sm font-semibold text-slate-900 dark:text-white line-clamp-2 leading-snug">
                        {n.title}
                      </h4>
                      {n.is_pinned && <Pin className="w-3.5 h-3.5 text-amber-500 shrink-0 mt-0.5" />}
                    </div>
                    <div className="flex flex-wrap items-center gap-1.5 mt-2 text-[11px] text-slate-500 dark:text-slate-400">
                      <span className="px-2 py-0.5 rounded-md bg-slate-100 dark:bg-slate-800 font-medium text-slate-700 dark:text-slate-300">
                        {formatNoteTypeLabel(n.note_type)}
                      </span>
                      {subj && (
                        <span className="px-2 py-0.5 rounded-md bg-indigo-50 dark:bg-indigo-950/50 text-indigo-700 dark:text-indigo-300 font-medium">
                          {subj.code}
                        </span>
                      )}
                      <span>• {formatLanguageLabel(n.language)}</span>
                    </div>
                  </div>
                );
              })}
              {!loadingWorkspace && filteredNotes.length === 0 && (
                <div className="text-center py-8 px-3 space-y-1.5">
                  <BookOpen className="w-7 h-7 mx-auto text-slate-300 dark:text-slate-600" />
                  <p className="text-xs font-medium text-slate-600 dark:text-slate-300">No matching notes found</p>
                  <p className="text-[11px] text-slate-400">Adjust your filters or generate a new study note.</p>
                </div>
              )}
            </div>
          </Card>

          <Card className="lg:col-span-8 p-6 space-y-5">
            {selectedNote ? (
              <>
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 dark:border-slate-800 pb-4">
                  <div className="space-y-1.5">
                    <h2 className="text-xl md:text-2xl font-bold text-slate-900 dark:text-white leading-snug">
                      {selectedNote.title}
                    </h2>
                    <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
                      <span>
                        {formatOriginLabel(selectedNote.origin)} | {formatLanguageLabel(selectedNote.language)}
                      </span>
                      <span className="px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 font-medium">
                        {formatNoteTypeLabel(selectedNote.note_type)}
                      </span>
                      {selectedNote.subject_id && subjectLookup.get(selectedNote.subject_id) && (
                        <span className="px-2 py-0.5 rounded-full bg-indigo-50 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-300 font-medium">
                          {subjectLookup.get(selectedNote.subject_id)?.code} — {subjectLookup.get(selectedNote.subject_id)?.name}
                        </span>
                      )}
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    <Button size="sm" variant="secondary" onClick={() => handleTogglePinNote(selectedNote)}>
                      <Pin className="w-3.5 h-3.5 mr-1" /> {selectedNote.is_pinned ? 'Unpin' : 'Pin'}
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => {
                        setEditingNoteTitle(selectedNote.title);
                        setEditingNoteBody(selectedNote.content_markdown);
                        setIsEditingNote((v) => !v);
                      }}
                    >
                      <Edit3 className="w-3.5 h-3.5 mr-1" /> Edit
                    </Button>
                    <Button size="sm" variant="secondary" onClick={() => handleDuplicateNote(selectedNote)}>
                      <Copy className="w-3.5 h-3.5 mr-1" /> Duplicate
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={exportingFormat === `${selectedNote.id}_pdf`}
                      onClick={() => handleExportNote(selectedNote.id, 'pdf')}
                    >
                      <Download className="w-3.5 h-3.5 mr-1" />
                      {exportingFormat === `${selectedNote.id}_pdf` ? 'Exporting...' : 'PDF'}
                    </Button>
                    <Button size="sm" variant="secondary" onClick={() => handleCreateFlashcardsFromNote(selectedNote.id)}>
                      <Layers className="w-3.5 h-3.5 mr-1" /> Flashcards
                    </Button>
                    <Button
                      size="sm"
                      variant="destructive"
                      aria-label={`Delete note ${selectedNote.title}`}
                      onClick={() => setPendingDeleteNote(selectedNote)}
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </Button>
                  </div>
                </div>

                {isEditingNote ? (
                  <div className="space-y-3">
                    <input
                      type="text"
                      value={editingNoteTitle}
                      onChange={(e) => setEditingNoteTitle(e.target.value)}
                      className="w-full px-3 py-2 text-sm rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
                    />
                    <textarea
                      rows={14}
                      value={editingNoteBody}
                      onChange={(e) => setEditingNoteBody(e.target.value)}
                      className="w-full px-3 py-2 text-sm font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
                    />
                    <div className="flex justify-end gap-2">
                      <Button variant="secondary" size="sm" onClick={() => setIsEditingNote(false)}>Cancel</Button>
                      <Button size="sm" onClick={handleSaveEditedNote}>Save Changes</Button>
                    </div>
                  </div>
                ) : (
                  <div className="max-w-[78ch]">
                    <AcademicMarkdownRenderer
                      content={selectedNote.content_markdown}
                      onSaveRepairedDiagram={(orig, rep) =>
                        handleSaveRepairedDiagramOnNote(selectedNote, orig, rep)
                      }
                    />
                  </div>
                )}
              </>
            ) : (
              <div className="py-16 text-center text-slate-500 dark:text-slate-400 space-y-2">
                <NotebookPen className="w-10 h-10 mx-auto opacity-40" />
                <p className="text-sm font-medium text-slate-700 dark:text-slate-200">
                  Select a note from your library or create a new one
                </p>
                <p className="text-xs">Saved AI-generated notes and personal notes appear here cleanly organized.</p>
              </div>
            )}
          </Card>
        </div>
      )}

      {/* TAB 3: FLASHCARD STUDIO */}
      {activeTab === 'flashcards' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <Card className="lg:col-span-4 p-4 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold text-slate-900 dark:text-white text-sm">Flashcard Decks</h2>
              <div className="flex items-center gap-1.5">
                <input
                  type="number"
                  min={2}
                  max={20}
                  value={cardCount}
                  onChange={(e) => setCardCount(Number(e.target.value))}
                  className="w-12 px-1.5 py-1 text-xs rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
                />
                <Button size="sm" disabled={generatingCards} onClick={handleGenerateFlashcards}>
                  {generatingCards ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5 mr-1" />}
                  AI Deck
                </Button>
              </div>
            </div>

            <form onSubmit={handleCreateManualDeck} className="flex gap-2">
              <input
                type="text"
                value={newDeckTitle}
                onChange={(e) => setNewDeckTitle(e.target.value)}
                placeholder="New deck name..."
                className="flex-1 px-2.5 py-1.5 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
              />
              <Button type="submit" size="sm" variant="secondary"><Plus className="w-4 h-4" /></Button>
            </form>

            <div className="space-y-2 max-h-[450px] overflow-y-auto">
              {decks.map((d) => (
                <div
                  key={d.id}
                  onClick={() => {
                    setActiveDeckId(d.id);
                    setReviewIdx(0);
                    setIsCardFlipped(false);
                  }}
                  className={`p-3 rounded-xl border cursor-pointer flex items-center justify-between ${
                    activeDeck?.id === d.id
                      ? 'border-indigo-500 bg-indigo-50/70 dark:bg-indigo-950/30'
                      : 'border-slate-200 dark:border-slate-800'
                  }`}
                >
                  <div>
                    <p className="text-sm font-medium text-slate-900 dark:text-white">{d.title}</p>
                    <p className="text-xs text-slate-500">{d.cards_count} cards • {d.due_count} due</p>
                  </div>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      void learningApi.deleteDeck(d.id).then(() => setDecks((prev) => prev.filter((x) => x.id !== d.id)));
                    }}
                    className="p-1 text-slate-400 hover:text-rose-500"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </Card>

          <Card className="lg:col-span-8 p-6 space-y-6">
            {activeDeck ? (
              <>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="text-lg font-bold text-slate-900 dark:text-white">{activeDeck.title}</h2>
                    <p className="text-xs text-slate-500">
                      Card {activeDeck.cards.length ? reviewIdx + 1 : 0} of {activeDeck.cards.length} • SM-2 Spaced Repetition
                    </p>
                  </div>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => learningApi.createAndDownloadExport('flashcard_deck', activeDeck.id, 'pdf')}
                  >
                    <Download className="w-3.5 h-3.5 mr-1.5" /> Export Deck PDF
                  </Button>
                </div>

                {currentReviewCard ? (
                  <div className="space-y-4">
                    <div
                      onClick={() => setIsCardFlipped((f) => !f)}
                      role="button"
                      tabIndex={0}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' || e.key === ' ') setIsCardFlipped((f) => !f);
                      }}
                      className="min-h-[220px] rounded-2xl border-2 border-indigo-200 dark:border-indigo-800 bg-gradient-to-br from-white to-indigo-50/40 dark:from-slate-900 dark:to-indigo-950/30 p-6 flex flex-col justify-center items-center text-center cursor-pointer shadow-sm hover:border-indigo-400 transition"
                    >
                      <span className="text-[11px] uppercase tracking-wider font-semibold text-indigo-500 mb-3">
                        {isCardFlipped ? 'Answer / Back' : `Prompt (${currentReviewCard.card_type}) — Click to Flip`}
                      </span>
                      <div className="text-base md:text-lg font-medium text-slate-900 dark:text-white max-w-2xl">
                        <AcademicMarkdownRenderer
                          content={isCardFlipped ? currentReviewCard.back_text : currentReviewCard.front_text}
                        />
                      </div>
                      <span className="mt-4 text-xs text-slate-400">
                        Interval: {currentReviewCard.interval_days}d | Next: {currentReviewCard.next_review_date || 'Today'}
                      </span>
                    </div>

                    <div className="flex flex-wrap items-center justify-center gap-2">
                      <Button size="sm" variant="destructive" onClick={() => handleReviewCard(currentReviewCard.id, 'again')}>Again (1d)</Button>
                      <Button size="sm" variant="secondary" onClick={() => handleReviewCard(currentReviewCard.id, 'hard')}>Hard</Button>
                      <Button size="sm" onClick={() => handleReviewCard(currentReviewCard.id, 'good')}>Good</Button>
                      <Button size="sm" variant="secondary" onClick={() => handleReviewCard(currentReviewCard.id, 'easy')}>Easy</Button>
                      <Button size="sm" variant="secondary" onClick={() => setIsCardFlipped((f) => !f)}>
                        <RotateCcw className="w-3.5 h-3.5 mr-1" /> Flip
                      </Button>
                    </div>
                  </div>
                ) : (
                  <p className="text-sm text-slate-500 py-8 text-center">No cards in this deck yet. Add one below.</p>
                )}

                <form onSubmit={handleAddCardToDeck} className="pt-4 border-t border-slate-200 dark:border-slate-800 grid grid-cols-1 md:grid-cols-12 gap-2">
                  <input
                    type="text"
                    required
                    value={newFront}
                    onChange={(e) => setNewFront(e.target.value)}
                    placeholder="Front question / term..."
                    className="md:col-span-5 px-3 py-2 text-sm rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
                  />
                  <input
                    type="text"
                    required
                    value={newBack}
                    onChange={(e) => setNewBack(e.target.value)}
                    placeholder="Back answer / formula..."
                    className="md:col-span-5 px-3 py-2 text-sm rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
                  />
                  <Button type="submit" size="sm" className="md:col-span-2">Add Card</Button>
                </form>
              </>
            ) : (
              <p className="text-sm text-slate-500 text-center py-12">Create or AI-generate a flashcard deck to begin spaced repetition.</p>
            )}
          </Card>
        </div>
      )}

      {/* TAB 4: DIAGRAMS STUDIO */}
      {activeTab === 'diagrams' && (
        <div className="space-y-6">
          <Card className="p-5">
            <form onSubmit={handleGenerateDiagram} className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
              <div className="md:col-span-7">
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">Concept / Architecture / Algorithm to Visualize</label>
                <input
                  type="text"
                  required
                  value={diagPrompt}
                  onChange={(e) => setDiagPrompt(e.target.value)}
                  placeholder="e.g., TCP 3-way handshake sequence or B-Tree node splitting flowchart"
                  className="w-full px-3 py-2 text-sm rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
                />
              </div>
              <div className="md:col-span-3">
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">Diagram Type</label>
                <select
                  value={diagType}
                  onChange={(e) => setDiagType(e.target.value)}
                  className="w-full px-3 py-2 text-sm rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
                >
                  <option value="flowchart">Flowchart</option>
                  <option value="sequence">Sequence Diagram</option>
                  <option value="architecture">Architecture Block</option>
                  <option value="state">State Machine</option>
                  <option value="concept_map">Mindmap / Concept Map</option>
                  <option value="algorithm">Algorithm Trace</option>
                </select>
              </div>
              <div className="md:col-span-2">
                <Button type="submit" disabled={generatingDiag} className="w-full">
                  {generatingDiag ? <Loader2 className="w-4 h-4 animate-spin mr-1" /> : <GitBranch className="w-4 h-4 mr-1" />}
                  Generate
                </Button>
              </div>
            </form>
          </Card>

          <div className="grid grid-cols-1 gap-5">
            {diagrams.map((d) => (
              <Card key={d.id} className="p-5 space-y-2">
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="font-semibold text-slate-900 dark:text-white">{d.title}</h3>
                    <p className="text-xs text-slate-500">{d.diagram_type} • Validated: {d.is_syntax_valid ? 'Yes' : 'Fallback Active'}</p>
                  </div>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => void learningApi.deleteDiagram(d.id).then(() => setDiagrams((p) => p.filter((x) => x.id !== d.id)))}
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </Button>
                </div>
                <MermaidDiagramViewer
                  syntax={d.mermaid_syntax}
                  title={d.title}
                  textAlternative={d.text_alternative}
                  isSyntaxValid={d.is_syntax_valid}
                  validationError={d.validation_error}
                />
                {d.explanation && <p className="text-sm text-slate-600 dark:text-slate-300">{d.explanation}</p>}
              </Card>
            ))}
          </div>
        </div>
      )}

      {/* TAB 5: IMPORTANT PRACTICE QUESTIONS */}
      {activeTab === 'practice' && (
        <div className="space-y-6">
          <Card className="p-5">
            <form onSubmit={handleGeneratePractice} className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
              <div className="md:col-span-5">
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">Topic or Unit Focus</label>
                <input
                  type="text"
                  value={pqTopic}
                  onChange={(e) => setPqTopic(e.target.value)}
                  placeholder="e.g., Operating Systems Deadlocks & Banker's Algorithm"
                  className="w-full px-3 py-2 text-sm rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
                />
              </div>
              <div className="md:col-span-3">
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">Difficulty</label>
                <select
                  value={pqDifficulty}
                  onChange={(e) => setPqDifficulty(e.target.value)}
                  className="w-full px-3 py-2 text-sm rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
                >
                  <option value="easy">Easy</option>
                  <option value="medium">Medium</option>
                  <option value="hard">Hard</option>
                  <option value="mixed">Mixed</option>
                </select>
              </div>
              <div className="md:col-span-2">
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">Questions</label>
                <input
                  type="number"
                  min={2}
                  max={15}
                  value={pqCount}
                  onChange={(e) => setPqCount(Number(e.target.value))}
                  className="w-full px-3 py-2 text-sm rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
                />
              </div>
              <div className="md:col-span-2">
                <Button type="submit" disabled={generatingPq} className="w-full">
                  {generatingPq ? <Loader2 className="w-4 h-4 animate-spin mr-1" /> : <Brain className="w-4 h-4 mr-1" />}
                  Generate
                </Button>
              </div>
            </form>
            <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-2">
              Note: Questions clearly separate past-paper extracts from AI practice problems — no guaranteed exam question prediction is claimed.
            </p>
          </Card>

          <div className="space-y-4">
            {practiceSets.map((pset) => (
              <Card key={pset.id} className="p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 dark:border-slate-800 pb-3">
                  <div>
                    <h3 className="font-bold text-slate-900 dark:text-white">{pset.title}</h3>
                    <span className="text-xs text-slate-500">Difficulty: {pset.difficulty} • {pset.questions.length} items</span>
                  </div>
                  <div className="flex gap-2">
                    <Button size="sm" variant="secondary" onClick={() => learningApi.createAndDownloadExport('practice_questions', pset.id, 'pdf')}>
                      <Download className="w-3.5 h-3.5 mr-1" /> PDF
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => void learningApi.deletePracticeSet(pset.id).then(() => setPracticeSets((p) => p.filter((x) => x.id !== pset.id)))}
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </Button>
                  </div>
                </div>

                <div className="space-y-3">
                  {pset.questions.map((q, idx) => (
                    <div key={idx} className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/50 space-y-2">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-sm font-semibold text-slate-900 dark:text-white">
                          Q{idx + 1}. {q.question}
                        </span>
                        <div className="flex items-center gap-1.5 text-[11px]">
                          <span className="px-2 py-0.5 rounded-full bg-indigo-100 dark:bg-indigo-950 text-indigo-700 dark:text-indigo-300 font-medium">
                            {q.suggested_marks} Marks
                          </span>
                          <span
                            className={`px-2 py-0.5 rounded-full font-medium ${
                              q.source_classification === 'extracted_from_past_paper'
                                ? 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300'
                                : 'bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
                            }`}
                          >
                            {q.source_classification === 'extracted_from_past_paper'
                              ? 'Past Exam Paper'
                              : 'AI Practice Question'}
                          </span>
                        </div>
                      </div>
                      {q.model_answer_outline && (
                        <p className="text-xs text-slate-600 dark:text-slate-300">
                          <strong>Answer Outline:</strong> {q.model_answer_outline}
                        </p>
                      )}
                      {q.marking_scheme_points && q.marking_scheme_points.length > 0 && (
                        <ul className="list-disc pl-5 text-xs text-slate-500 dark:text-slate-400">
                          {q.marking_scheme_points.map((pt, pIdx) => (
                            <li key={pIdx}>{pt}</li>
                          ))}
                        </ul>
                      )}
                    </div>
                  ))}
                </div>
              </Card>
            ))}
          </div>
        </div>
      )}

      {pendingDeleteNote && (
        <div
          className="fixed inset-0 z-50 bg-slate-950/60 backdrop-blur-sm p-4 flex items-center justify-center"
          role="dialog"
          aria-modal="true"
          aria-labelledby="delete-note-modal-title"
        >
          <Card className="w-full max-w-md p-6 space-y-4 shadow-2xl border border-slate-200 dark:border-slate-700">
            <h3 id="delete-note-modal-title" className="text-base font-bold text-slate-900 dark:text-white">
              Delete Academic Note?
            </h3>
            <p className="text-sm text-slate-600 dark:text-slate-300 leading-relaxed">
              Are you sure you want to permanently delete <strong>{pendingDeleteNote.title}</strong>? This action cannot be undone.
            </p>
            <div className="flex justify-end gap-2 pt-2">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                disabled={deletingNote}
                onClick={() => setPendingDeleteNote(null)}
              >
                Cancel
              </Button>
              <Button
                type="button"
                variant="destructive"
                size="sm"
                disabled={deletingNote}
                onClick={handleConfirmDeleteNote}
              >
                {deletingNote ? 'Deleting...' : 'Delete Note'}
              </Button>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
};
