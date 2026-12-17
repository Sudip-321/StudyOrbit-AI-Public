import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Sparkles,
  FileText,
  Clock,
  Layers,
  TrendingUp,
  RotateCcw,
  BookOpen,
  Play,
  Plus,
  Trash2,
  FileDown,
  Loader2,
  Mic,
  CheckCircle2,
  Zap,
  Archive,
  Search,
  AlertCircle,
} from 'lucide-react';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import {
  assessmentsApi,
  AssessmentAnalyticsData,
  AssessmentDetailData,
  AssessmentLanguage,
  AssessmentMode,
  AssessmentSourceMode,
  AssessmentSummaryData,
  AttemptDetailResponse,
  BlueprintSectionSpec,
  DifficultyLevel,
  QuestionBankItemData,
  RevisionRecommendationData,
  TopicEvidenceData,
} from '../api/assessments';
import { subjectsApi, SubjectData, TopicData, UnitData } from '../api/subjects';
import { documentsApi, DocumentData } from '../api/documents';
import { profileApi } from '../api/profile';
import { AttemptRunnerView } from '../components/assessments/AttemptRunnerView';
import { QuestionBankPanel } from '../components/assessments/QuestionBankPanel';
import { AnalyticsEvidencePanel } from '../components/assessments/AnalyticsEvidencePanel';
import { useToast } from '../context/ToastContext';

interface QuizExamPageProps {
  onNavigate?: (page: string) => void;
}

type StudioTab =
  | 'overview'
  | 'custom_quiz'
  | 'mock_blueprint'
  | 'question_bank'
  | 'analytics_history';

const ACTIVE_ATTEMPT_STORAGE_KEY = 'studyorbit_active_attempt_id';

const INCORRECT_EMPTY_MESSAGE =
  'Complete a practice quiz to unlock personalized incorrect-answer revision.';

const ALL_QUESTION_TYPES: Array<{ id: string; label: string }> = [
  { id: 'mcq', label: 'MCQ' },
  { id: 'multi_select', label: 'Multi-Select' },
  { id: 'true_false', label: 'True / False' },
  { id: 'fill_blank', label: 'Fill in Blank' },
  { id: 'match_following', label: 'Match Following' },
  { id: 'numerical', label: 'Numerical' },
  { id: 'short_answer', label: 'Short Answer' },
  { id: 'long_answer', label: 'Long Answer' },
  { id: 'conceptual', label: 'Conceptual' },
  { id: 'programming', label: 'Programming' },
  { id: 'diagram', label: 'Diagram' },
];

function makeClientRequestId(prefix: string): string {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) {
    return `${prefix}-${crypto.randomUUID()}`;
  }
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

export const QuizExamPage: React.FC<QuizExamPageProps> = ({ onNavigate }) => {
  const { showToast } = useToast();
  const [activeTab, setActiveTab] = useState<StudioTab>('overview');
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [quizStageIdx, setQuizStageIdx] = useState(0);
  const QUIZ_STAGES = [
    'Reviewing selected topics...',
    'Preparing practice questions...',
    'Validating questions...',
  ];

  useEffect(() => {
    if (!generating) {
      setQuizStageIdx(0);
      return;
    }
    const t = setInterval(() => {
      setQuizStageIdx((p) => (p < QUIZ_STAGES.length - 1 ? p + 1 : p));
    }, 900);
    return () => clearInterval(t);
  }, [generating]);

  // Academic & Phase 8 Data
  const [subjects, setSubjects] = useState<SubjectData[]>([]);
  const [documents, setDocuments] = useState<DocumentData[]>([]);
  const [assessments, setAssessments] = useState<AssessmentSummaryData[]>([]);
  const [bankItems, setBankItems] = useState<QuestionBankItemData[]>([]);
  const [analytics, setAnalytics] = useState<AssessmentAnalyticsData | null>(null);
  const [topicEvidence, setTopicEvidence] = useState<TopicEvidenceData[]>([]);
  const [recommendations, setRecommendations] = useState<RevisionRecommendationData[]>([]);

  // Active Runner / Preview State
  const [activeAttempt, setActiveAttempt] = useState<AttemptDetailResponse | null>(null);
  const [generatedPaperPreview, setGeneratedPaperPreview] = useState<AssessmentDetailData | null>(null);

  // Quick Practice Cascading Scope Controls (Profile Defaults Applied)
  const [quickSubjectId, setQuickSubjectId] = useState<number | ''>('');
  const [quickUnitId, setQuickUnitId] = useState<number | ''>('');
  const [quickTopicId, setQuickTopicId] = useState<number | ''>('');
  const [quickDocumentId, setQuickDocumentId] = useState<number | ''>('');
  const [quickDifficulty, setQuickDifficulty] = useState<Exclude<DifficultyLevel, 'adaptive'>>('medium');

  // Saved Assessments Filter Toolbar State
  const [filterSearch, setFilterSearch] = useState('');
  const [filterMode, setFilterMode] = useState('');
  const [filterSubjectId, setFilterSubjectId] = useState<string>('');
  const [filterDifficulty, setFilterDifficulty] = useState('');
  const [filterStatus, setFilterStatus] = useState('');
  const [filterSort, setFilterSort] = useState<'newest' | 'oldest'>('newest');
  const [includeArchived, setIncludeArchived] = useState(false);

  // Custom Quiz / Adaptive Config State
  const [genMode, setGenMode] = useState<AssessmentMode>('practice');
  const [genSourceMode, setGenSourceMode] = useState<AssessmentSourceMode>('hybrid');
  const [genTitle, setGenTitle] = useState('');
  const [selectedSubjectIds, setSelectedSubjectIds] = useState<number[]>([]);
  const [customUnitId, setCustomUnitId] = useState<number | ''>('');
  const [customTopicId, setCustomTopicId] = useState<number | ''>('');
  const [selectedDocumentIds, setSelectedDocumentIds] = useState<number[]>([]);
  const [selectedTypes, setSelectedTypes] = useState<string[]>(['mcq', 'short_answer']);
  const [difficulty, setDifficulty] = useState<DifficultyLevel>('medium');
  const [language, setLanguage] = useState<AssessmentLanguage>('en');
  const [questionCount, setQuestionCount] = useState(5);
  const [timeLimitMinutes, setTimeLimitMinutes] = useState<number>(30);
  const [negativeRatio, setNegativeRatio] = useState<number>(0);
  const [academicSystem, setAcademicSystem] = useState<'semester' | 'annual' | 'trimester' | 'other'>('semester');
  const initialDefaultsAppliedRef = useRef(false);

  // Custom University Mock Exam / Paper Blueprint State
  const [blueprintTitle, setBlueprintTitle] = useState('');
  const [blueprintMode, setBlueprintMode] = useState<'mock_exam' | 'paper'>('mock_exam');
  const [blueprintDuration, setBlueprintDuration] = useState(60);
  const [blueprintSections, setBlueprintSections] = useState<BlueprintSectionSpec[]>([
    {
      section_label: 'Section A',
      title: 'Objective & Core Concepts',
      question_type: 'mcq',
      difficulty: 'medium',
      question_count: 4,
      required_count: 4,
      marks_per_question: 1,
      negative_marks_per_wrong: 0.25,
    },
    {
      section_label: 'Section B',
      title: 'Analytical Short Answers',
      question_type: 'short_answer',
      difficulty: 'medium',
      question_count: 2,
      required_count: 2,
      marks_per_question: 5,
      negative_marks_per_wrong: 0,
    },
  ]);

  const setAndPersistAttempt = (att: AttemptDetailResponse | null) => {
    setActiveAttempt(att);
    try {
      if (att?.attempt?.id) {
        sessionStorage.setItem(ACTIVE_ATTEMPT_STORAGE_KEY, String(att.attempt.id));
      } else {
        sessionStorage.removeItem(ACTIVE_ATTEMPT_STORAGE_KEY);
      }
    } catch {
      // ignore storage errors
    }
  };

  const fetchFilteredAssessments = async () => {
    const hasFilter =
      Boolean(filterMode) ||
      Boolean(filterSubjectId) ||
      Boolean(filterDifficulty) ||
      Boolean(filterStatus) ||
      Boolean(filterSearch.trim()) ||
      filterSort !== 'newest' ||
      includeArchived;
    if (!hasFilter) {
      return assessmentsApi.listAssessments().catch(() => []);
    }
    return assessmentsApi
      .listAssessments({
        mode: filterMode || undefined,
        subject_id: filterSubjectId ? Number(filterSubjectId) : undefined,
        difficulty: filterDifficulty || undefined,
        status_filter: filterStatus || undefined,
        q: filterSearch.trim() || undefined,
        sort_order: filterSort,
        include_archived: includeArchived,
      })
      .catch(() => []);
  };

  const loadAll = async () => {
    setLoading(true);
    try {
      const [subs, docs, assessList, qb, an, ev, recs, prof] = await Promise.all([
        subjectsApi.getSubjects().catch(() => []),
        documentsApi.getDocuments().catch(() => []),
        fetchFilteredAssessments(),
        assessmentsApi.listQuestionBank().catch(() => []),
        assessmentsApi.getAnalytics().catch(() => null),
        assessmentsApi.listTopicEvidence().catch(() => []),
        assessmentsApi.listRevisionRecommendations().catch(() => []),
        profileApi.getProfile().catch(() => null),
      ]);
      setSubjects(subs);
      setDocuments(docs);
      setAssessments(assessList);
      setBankItems(qb);
      setAnalytics(an);
      setTopicEvidence(ev);
      setRecommendations(recs);

      if (prof && !initialDefaultsAppliedRef.current) {
        initialDefaultsAppliedRef.current = true;
        if (prof.preferred_language) {
          setLanguage(prof.preferred_language as AssessmentLanguage);
        }
        if (prof.topic_difficulty_preference === 'foundational') {
          setQuickDifficulty('easy');
          setDifficulty('easy');
        } else if (prof.topic_difficulty_preference === 'rigorous') {
          setQuickDifficulty('hard');
          setDifficulty('hard');
        }
      }

      // Restore active attempt across page refresh
      try {
        const savedAttRaw = sessionStorage.getItem(ACTIVE_ATTEMPT_STORAGE_KEY);
        if (savedAttRaw) {
          const savedAttId = Number(savedAttRaw);
          if (Number.isInteger(savedAttId) && savedAttId > 0) {
            const hydrated = await assessmentsApi.getAttempt(savedAttId).catch(() => null);
            if (hydrated) {
              setActiveAttempt(hydrated);
            } else {
              sessionStorage.removeItem(ACTIVE_ATTEMPT_STORAGE_KEY);
            }
          }
        }
      } catch {
        // ignore storage errors
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadAll();
  }, []);

  useEffect(() => {
    if (!loading) {
      void fetchFilteredAssessments().then(setAssessments);
    }
  }, [filterMode, filterSubjectId, filterDifficulty, filterStatus, filterSearch, filterSort, includeArchived]);

  // Cascading helpers for Quick Practice Scope
  const quickSubject = useMemo(
    () => subjects.find((s) => s.id === Number(quickSubjectId)) || null,
    [subjects, quickSubjectId]
  );
  const quickUnits: UnitData[] = useMemo(() => quickSubject?.units || [], [quickSubject]);
  const quickTopics: TopicData[] = useMemo(() => {
    if (!quickSubject) return [];
    if (quickUnitId) return quickUnits.find((u) => u.id === Number(quickUnitId))?.topics || [];
    return quickUnits.flatMap((u) => u.topics || []);
  }, [quickSubject, quickUnits, quickUnitId]);

  // Cascading helpers for Custom Quiz (when single subject chosen)
  const customFocusedSubject = useMemo(() => {
    if (selectedSubjectIds.length !== 1) return null;
    return subjects.find((s) => s.id === selectedSubjectIds[0]) || null;
  }, [subjects, selectedSubjectIds]);
  const customUnits: UnitData[] = useMemo(() => customFocusedSubject?.units || [], [customFocusedSubject]);
  const customTopics: TopicData[] = useMemo(() => {
    if (!customFocusedSubject) return [];
    if (customUnitId) return customUnits.find((u) => u.id === Number(customUnitId))?.topics || [];
    return customUnits.flatMap((u) => u.topics || []);
  }, [customFocusedSubject, customUnits, customUnitId]);

  const availableIncorrectCount = useMemo(() => {
    if (analytics && typeof analytics.available_incorrect_questions === 'number') {
      return analytics.available_incorrect_questions;
    }
    return bankItems.filter((q) => q.times_attempted - q.times_correct > 0).length;
  }, [analytics, bankItems]);

  const incompatibleCustomConfigError = useMemo(() => {
    if (genMode === 'mock_exam' && difficulty === 'adaptive') {
      return 'Adaptive difficulty cannot be combined with fixed Timed Mock Examinations.';
    }
    if (genSourceMode === 'documents' && documents.length === 0) {
      return 'No uploaded documents found in your Document Library for document-grounded mode.';
    }
    return null;
  }, [genMode, difficulty, genSourceMode, documents.length]);

  const handleStartAssessment = async (assessmentId: number, forceNew = false) => {
    try {
      const att = await assessmentsApi.startOrResumeAttempt(assessmentId, forceNew);
      setAndPersistAttempt(att);
      setGeneratedPaperPreview(null);
    } catch (err: any) {
      showToast('error', 'Launch Failed', err?.message || 'Could not start assessment attempt.');
    }
  };

  const handleOpenAttempt = async (attemptId: number) => {
    try {
      const att = await assessmentsApi.getAttempt(attemptId);
      setAndPersistAttempt(att);
    } catch (err: any) {
      showToast('error', 'Load Failed', err?.message || 'Could not load attempt.');
    }
  };

  const handleQuickPractice = async (preset: 'quick' | 'adaptive' | 'incorrect') => {
    setGenerating(true);
    try {
      if (preset === 'incorrect') {
        if (availableIncorrectCount <= 0) {
          showToast('info', 'Incorrect Revision Locked', INCORRECT_EMPTY_MESSAGE);
          setGenerating(false);
          return;
        }
        const missed = bankItems.filter((q) => q.times_attempted - q.times_correct > 0);
        const assess = await assessmentsApi.generateAssessment({
          title: 'Incorrect Answer Revision Drill',
          mode: 'incorrect_revision',
          source_mode: missed.length > 0 ? 'question_bank' : 'weak_topics',
          question_bank_item_ids: missed.length > 0 ? missed.slice(0, 15).map((m) => m.id) : [],
          difficulty: 'medium',
          language,
          immediate_feedback: true,
          client_request_id: makeClientRequestId('incorrect'),
        });
        await loadAll();
        await handleStartAssessment(assess.id, true);
        return;
      }

      const scopeSubjectId = quickSubjectId
        ? Number(quickSubjectId)
        : selectedSubjectIds[0] || subjects[0]?.id;
      const scopeSubject = subjects.find((s) => s.id === scopeSubjectId);
      const docIds = quickDocumentId ? [Number(quickDocumentId)] : [];

      const assess = await assessmentsApi.generateAssessment({
        title:
          preset === 'adaptive'
            ? `Adaptive Challenge${scopeSubject ? `: ${scopeSubject.name}` : ''}`
            : `Quick Practice${scopeSubject ? `: ${scopeSubject.name}` : ''}`,
        mode: preset === 'adaptive' ? 'adaptive' : 'practice',
        source_mode:
          docIds.length > 0 ? 'documents' : scopeSubjectId ? 'hybrid' : documents.length > 0 ? 'documents' : 'hybrid',
        subject_ids: scopeSubjectId ? [scopeSubjectId] : [],
        unit_ids: quickUnitId ? [Number(quickUnitId)] : [],
        topic_ids: quickTopicId ? [Number(quickTopicId)] : [],
        document_ids: docIds,
        question_count: preset === 'adaptive' ? 6 : 5,
        question_types: ['mcq', 'true_false'],
        difficulty: preset === 'adaptive' ? 'adaptive' : quickDifficulty,
        language,
        immediate_feedback: true,
        client_request_id: makeClientRequestId(preset),
      });
      await loadAll();
      await handleStartAssessment(assess.id, true);
    } catch (err: any) {
      showToast('error', 'Generation Failed', err?.message || 'Could not generate assessment.');
    } finally {
      setGenerating(false);
    }
  };

  const handleCustomGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (incompatibleCustomConfigError) {
      showToast('warning', 'Incompatible Configuration', incompatibleCustomConfigError);
      return;
    }
    if (selectedTypes.length === 0) {
      showToast('warning', 'Question Types Required', 'Select at least one question format.');
      return;
    }
    setGenerating(true);
    try {
      const assess = await assessmentsApi.generateAssessment({
        title: genTitle.trim() || undefined,
        mode: genMode,
        source_mode: genSourceMode,
        subject_ids: selectedSubjectIds,
        unit_ids: customUnitId ? [Number(customUnitId)] : [],
        topic_ids: customTopicId ? [Number(customTopicId)] : [],
        document_ids: selectedDocumentIds,
        question_count: questionCount,
        question_types: selectedTypes,
        difficulty: genMode === 'adaptive' ? 'adaptive' : difficulty,
        language,
        time_limit_minutes: genMode === 'mock_exam' ? timeLimitMinutes : undefined,
        negative_marking_ratio: negativeRatio,
        academic_system: academicSystem,
        immediate_feedback: genMode === 'mock_exam' ? false : true,
        client_request_id: makeClientRequestId('custom'),
      });
      await loadAll();
      if (genMode === 'paper') {
        setGeneratedPaperPreview(assess);
        showToast('success', 'Practice Paper Ready', 'Printable question paper generated.');
      } else {
        await handleStartAssessment(assess.id, true);
      }
    } catch (err: any) {
      showToast('error', 'Generation Error', err?.message || 'Could not generate custom assessment.');
    } finally {
      setGenerating(false);
    }
  };

  const handleGenerateBlueprint = async (e: React.FormEvent) => {
    e.preventDefault();
    if (blueprintSections.length === 0) {
      showToast('warning', 'Sections Required', 'Add at least one exam section.');
      return;
    }
    setGenerating(true);
    try {
      const assess = await assessmentsApi.generateAssessment({
        title: blueprintTitle.trim() || `${academicSystem.toUpperCase()} Mock Examination`,
        mode: blueprintMode,
        source_mode: selectedDocumentIds.length > 0 ? 'documents' : 'hybrid',
        subject_ids: selectedSubjectIds,
        document_ids: selectedDocumentIds,
        language,
        academic_system: academicSystem,
        time_limit_minutes: blueprintMode === 'mock_exam' ? blueprintDuration : undefined,
        sections: blueprintSections,
        immediate_feedback: false,
        client_request_id: makeClientRequestId('blueprint'),
      });
      await loadAll();
      if (blueprintMode === 'paper') {
        setGeneratedPaperPreview(assess);
        showToast('success', 'Examination Paper Generated', 'Download PDF Question Paper or launch as timed mock.');
      } else {
        await handleStartAssessment(assess.id, true);
      }
    } catch (err: any) {
      showToast('error', 'Blueprint Error', err?.message || 'Could not build examination blueprint.');
    } finally {
      setGenerating(false);
    }
  };

  const handleLaunchFromBank = async (
    itemIds: number[],
    title: string,
    mode: 'practice' | 'incorrect_revision' = 'practice'
  ) => {
    setGenerating(true);
    try {
      const assess = await assessmentsApi.generateAssessment({
        title,
        mode,
        source_mode: 'question_bank',
        question_bank_item_ids: itemIds,
        difficulty: 'medium',
        language,
        immediate_feedback: true,
        client_request_id: makeClientRequestId('bank'),
      });
      await loadAll();
      await handleStartAssessment(assess.id, true);
    } catch (err: any) {
      showToast('error', 'Launch Error', err?.message || 'Could not start bank drill.');
    } finally {
      setGenerating(false);
    }
  };

  const handleArchiveAssessment = async (a: AssessmentSummaryData) => {
    try {
      await assessmentsApi.archiveAssessment(a.id, !a.is_archived);
      await loadAll();
      showToast(
        'info',
        a.is_archived ? 'Assessment Restored' : 'Assessment Archived',
        a.is_archived ? 'Returned to Saved Assessments.' : 'Archived from active assessment view.'
      );
    } catch (err: any) {
      showToast('error', 'Archive Failed', err?.message || 'Could not update archive status.');
    }
  };

  // Active Attempt Runner / Evaluated Report Screen
  if (activeAttempt) {
    return (
      <div className="pt-1 pb-6 max-w-6xl mx-auto scroll-mt-20">
        <AttemptRunnerView
          attemptDetail={activeAttempt}
          onAttemptUpdated={(upd) => {
            setAndPersistAttempt(upd);
            if (upd.attempt.status !== 'in_progress') {
              void loadAll();
            }
          }}
          onExit={() => {
            setAndPersistAttempt(null);
            void loadAll();
          }}
          onNavigate={onNavigate}
          onPracticeIncorrect={() => handleQuickPractice('incorrect')}
        />
      </div>
    );
  }

  return (
    <div className="pt-1 pb-6 max-w-7xl mx-auto space-y-6 scroll-mt-20 animate-in fade-in duration-300">
      {/* Studio Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-heading font-extrabold text-slate-900 dark:text-white">
            Quiz and Mock Exams
          </h1>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
            Generate grounded quizzes, timed university mock exams, adaptive drills, custom blueprints & revision plans. Answer keys remain protected during active mock exams.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {onNavigate && (
            <Button variant="secondary" size="sm" onClick={() => onNavigate('viva')}>
              <Mic className="h-4 w-4 mr-1.5 text-indigo-500" /> AI Viva Simulator
            </Button>
          )}
          <Button
            variant="primary"
            size="sm"
            disabled={generating}
            onClick={() => handleQuickPractice('quick')}
          >
            {generating ? <Loader2 className="h-4 w-4 animate-spin mr-1.5" /> : <Zap className="h-4 w-4 mr-1.5" />}
            Quick 5-Q Practice
          </Button>
        </div>
      </div>

      {/* Navigation Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 dark:border-slate-800 pb-3">
        {[
          { id: 'overview', label: 'Quick Modes & Assessments', icon: Sparkles },
          { id: 'custom_quiz', label: 'Custom Quiz Generator', icon: Layers },
          { id: 'mock_blueprint', label: 'Mock Exam & Paper Blueprint', icon: FileText },
          { id: 'question_bank', label: `Question Bank (${bankItems.length})`, icon: BookOpen },
          { id: 'analytics_history', label: 'Analytics, Weak Topics & History', icon: TrendingUp },
        ].map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id as StudioTab)}
              className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold transition ${
                active
                  ? 'bg-indigo-600 text-white shadow-sm'
                  : 'bg-slate-100 dark:bg-slate-800/70 text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-800'
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* Practice Paper Preview Banner */}
      {generatedPaperPreview && (
        <Card className="p-5 border-emerald-200 dark:border-emerald-900 bg-emerald-50/40 dark:bg-emerald-950/20 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="font-heading font-bold text-base text-slate-900 dark:text-white flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                {generatedPaperPreview.title} ({generatedPaperPreview.total_questions} Qs • {generatedPaperPreview.total_marks} Marks)
              </h3>
              <p className="text-xs text-slate-500">{generatedPaperPreview.instructions}</p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Button
                variant="secondary"
                size="sm"
                onClick={() => assessmentsApi.exportArtifact('assessment_question_paper', generatedPaperPreview.id, 'pdf')}
              >
                <FileDown className="h-3.5 w-3.5 mr-1" /> Question Paper PDF
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => assessmentsApi.exportArtifact('assessment_answer_key', generatedPaperPreview.id, 'pdf')}
              >
                <FileDown className="h-3.5 w-3.5 mr-1" /> Answer Key PDF
              </Button>
              <Button variant="primary" size="sm" onClick={() => handleStartAssessment(generatedPaperPreview.id, true)}>
                <Play className="h-3.5 w-3.5 mr-1" /> Take Online Now
              </Button>
            </div>
          </div>
        </Card>
      )}

      {/* TAB 1: Quick Modes, Live KPI Strip & Saved Assessments */}
      {activeTab === 'overview' && (
        <div className="space-y-6">
          {/* Unified Live KPI Summary Strip */}
          {analytics && (
            <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
              <Card className="p-3.5">
                <p className="text-[11px] font-semibold text-slate-500">Completed Quizzes</p>
                <p className="text-xl font-extrabold text-slate-900 dark:text-white mt-0.5">
                  {analytics.completed_quizzes ?? analytics.completed_attempts}
                </p>
              </Card>
              <Card className="p-3.5">
                <p className="text-[11px] font-semibold text-slate-500">Completed Mock Exams</p>
                <p className="text-xl font-extrabold text-slate-900 dark:text-white mt-0.5">
                  {analytics.completed_mock_exams ?? 0}
                </p>
              </Card>
              <Card className="p-3.5">
                <p className="text-[11px] font-semibold text-slate-500">In Progress</p>
                <p className="text-xl font-extrabold text-amber-600 dark:text-amber-400 mt-0.5">
                  {analytics.in_progress_assessments ?? 0}
                </p>
              </Card>
              <Card className="p-3.5">
                <p className="text-[11px] font-semibold text-slate-500">Avg Objective Score</p>
                <p className="text-xl font-extrabold text-indigo-600 dark:text-indigo-400 mt-0.5">
                  {analytics.insufficient_data || analytics.average_objective_percent === null
                    ? 'Not enough data'
                    : `${analytics.average_objective_percent ?? analytics.average_accuracy_percent}%`}
                </p>
              </Card>
              <Card className="p-3.5">
                <p className="text-[11px] font-semibold text-slate-500">Incorrect Questions</p>
                <p className="text-xl font-extrabold text-rose-600 dark:text-rose-400 mt-0.5">
                  {availableIncorrectCount}
                </p>
              </Card>
              <Card className="p-3.5">
                <p className="text-[11px] font-semibold text-slate-500">Weak Topics</p>
                <p className="text-xl font-extrabold text-slate-900 dark:text-white mt-0.5">
                  {analytics.weak_topics_count ?? 0}
                </p>
              </Card>
            </div>
          )}

          {/* Quick Scope Selector Bar */}
          <Card className="p-4 space-y-2 border-slate-200 dark:border-slate-800">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-bold text-slate-700 dark:text-slate-200">
                Quick Quiz & Adaptive Practice Scope
              </span>
              <span className="text-[11px] text-slate-400">
                Pre-filled from your academic subjects & profile preferences
              </span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-2">
              <select
                aria-label="Quick Practice Subject"
                value={quickSubjectId}
                onChange={(e) => {
                  setQuickSubjectId(e.target.value ? Number(e.target.value) : '');
                  setQuickUnitId('');
                  setQuickTopicId('');
                }}
                className="px-2.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
              >
                <option value="">All / Auto Subject</option>
                {subjects.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.code} - {s.name}
                  </option>
                ))}
              </select>

              <select
                aria-label="Quick Practice Unit"
                disabled={!quickSubjectId || quickUnits.length === 0}
                value={quickUnitId}
                onChange={(e) => {
                  setQuickUnitId(e.target.value ? Number(e.target.value) : '');
                  setQuickTopicId('');
                }}
                className="px-2.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs disabled:opacity-60"
              >
                <option value="">All Units</option>
                {quickUnits.map((u) => (
                  <option key={u.id} value={u.id}>
                    Unit {u.unit_number}: {u.title}
                  </option>
                ))}
              </select>

              <select
                aria-label="Quick Practice Topic"
                disabled={!quickSubjectId || quickTopics.length === 0}
                value={quickTopicId}
                onChange={(e) => setQuickTopicId(e.target.value ? Number(e.target.value) : '')}
                className="px-2.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs disabled:opacity-60"
              >
                <option value="">All Topics</option>
                {quickTopics.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.title}
                  </option>
                ))}
              </select>

              <select
                aria-label="Quick Practice Document"
                value={quickDocumentId}
                onChange={(e) => setQuickDocumentId(e.target.value ? Number(e.target.value) : '')}
                className="px-2.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
              >
                <option value="">Optional Course Document</option>
                {documents.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.filename}
                  </option>
                ))}
              </select>

              <select
                aria-label="Quick Practice Difficulty"
                value={quickDifficulty}
                onChange={(e) => setQuickDifficulty(e.target.value as any)}
                className="px-2.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
              >
                <option value="easy">Easy</option>
                <option value="medium">Medium</option>
                <option value="hard">Hard</option>
              </select>

              <select
                aria-label="Quick Practice Language"
                value={language}
                onChange={(e) => setLanguage(e.target.value as AssessmentLanguage)}
                className="px-2.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
              >
                <option value="en">English</option>
                <option value="hi">Hindi</option>
                <option value="ne">Nepali</option>
                <option value="en_hi">EN + HI</option>
                <option value="en_ne">EN + NE</option>
              </select>
            </div>
          </Card>

          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <Card className="p-5 space-y-3 border-indigo-200 dark:border-indigo-900/50">
              <div className="p-2.5 w-fit rounded-xl bg-indigo-50 dark:bg-indigo-950 text-indigo-600">
                <Zap className="h-5 w-5" />
              </div>
              <div>
                <h3 className="font-heading font-bold text-sm text-slate-900 dark:text-white">
                  1. Quick Practice Quiz
                </h3>
                <p className="text-xs text-slate-500 mt-1">
                  Instant 5-question grounded drill with immediate feedback & source explanations.
                </p>
              </div>
              <Button variant="primary" size="sm" disabled={generating} onClick={() => handleQuickPractice('quick')}>
                Start Quick Quiz
              </Button>
            </Card>

            <Card className="p-5 space-y-3">
              <div className="p-2.5 w-fit rounded-xl bg-amber-50 dark:bg-amber-950 text-amber-600">
                <Clock className="h-5 w-5" />
              </div>
              <div>
                <h3 className="font-heading font-bold text-sm text-slate-900 dark:text-white">
                  2. Timed Mock Exam
                </h3>
                <p className="text-xs text-slate-500 mt-1">
                  Server-timed multi-section university exams with question palette & hidden answer keys.
                </p>
              </div>
              <Button variant="secondary" size="sm" onClick={() => setActiveTab('mock_blueprint')}>
                Configure Mock Exam
              </Button>
            </Card>

            <Card className="p-5 space-y-3">
              <div className="p-2.5 w-fit rounded-xl bg-emerald-50 dark:bg-emerald-950 text-emerald-600">
                <TrendingUp className="h-5 w-5" />
              </div>
              <div>
                <h3 className="font-heading font-bold text-sm text-slate-900 dark:text-white">
                  3. Adaptive Practice
                </h3>
                <p className="text-xs text-slate-500 mt-1">
                  Dynamically steps up on 2 consecutive hits and supports downward on 2 misses.
                </p>
              </div>
              <Button variant="secondary" size="sm" disabled={generating} onClick={() => handleQuickPractice('adaptive')}>
                Launch Adaptive Mode
              </Button>
            </Card>

            <Card className="p-5 space-y-3">
              <div className="flex items-center justify-between">
                <div className="p-2.5 w-fit rounded-xl bg-rose-50 dark:bg-rose-950 text-rose-600">
                  <RotateCcw className="h-5 w-5" />
                </div>
                {availableIncorrectCount > 0 && (
                  <Badge variant="warning" size="sm">
                    {availableIncorrectCount} available
                  </Badge>
                )}
              </div>
              <div>
                <h3 className="font-heading font-bold text-sm text-slate-900 dark:text-white">
                  4. Incorrect Revision
                </h3>
                <p className="text-xs text-slate-500 mt-1">
                  {availableIncorrectCount === 0
                    ? INCORRECT_EMPTY_MESSAGE
                    : 'Targeted drill pulling your previously missed questions and verified weak topics.'}
                </p>
              </div>
              <Button
                variant="secondary"
                size="sm"
                disabled={generating || availableIncorrectCount === 0}
                onClick={() => handleQuickPractice('incorrect')}
              >
                Drill Missed Questions
              </Button>
            </Card>
          </div>

          {/* Pending Weak-Topic Remediation Banner */}
          {recommendations.filter((r) => r.status === 'pending').length > 0 && (
            <Card className="p-4 border-amber-300 dark:border-amber-800 bg-amber-50/50 dark:bg-amber-950/20 flex flex-wrap items-center justify-between gap-3">
              <div className="text-xs">
                <span className="font-bold text-amber-800 dark:text-amber-300">
                  {recommendations.filter((r) => r.status === 'pending').length} Weak-Topic Planner Recommendation(s) Pending Review
                </span>
                <p className="text-slate-600 dark:text-slate-300">
                  Approve directly into your Smart Study Planner without disrupting locked study sessions.
                </p>
              </div>
              <Button variant="primary" size="sm" onClick={() => setActiveTab('analytics_history')}>
                Review & Schedule
              </Button>
            </Card>
          )}

          {/* Previous Assessments Grid with Real Filters & Archive */}
          <Card className="p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h3 className="font-heading font-bold text-sm text-slate-900 dark:text-white">
                Your Generated Quizzes, Mock Exams & Practice Papers
              </h3>
              <div className="flex items-center gap-3">
                <label className="flex items-center gap-1.5 text-[11px] text-slate-500 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={includeArchived}
                    onChange={(e) => setIncludeArchived(e.target.checked)}
                    className="accent-indigo-600"
                  />
                  Show Archived
                </label>
                <span className="text-xs text-slate-500">{assessments.length} saved</span>
              </div>
            </div>

            {/* Filter & Search Toolbar */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-2">
              <div className="relative lg:col-span-2">
                <Search className="h-3.5 w-3.5 text-slate-400 absolute left-2.5 top-2.5" />
                <input
                  type="text"
                  aria-label="Search saved assessments"
                  value={filterSearch}
                  onChange={(e) => setFilterSearch(e.target.value)}
                  placeholder="Search saved quizzes..."
                  className="w-full pl-8 pr-2.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
                />
              </div>

              <select
                aria-label="Filter by mode"
                value={filterMode}
                onChange={(e) => setFilterMode(e.target.value)}
                className="px-2.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
              >
                <option value="">All Types</option>
                <option value="practice">Practice Quiz</option>
                <option value="mock_exam">Timed Mock Exam</option>
                <option value="adaptive">Adaptive Drill</option>
                <option value="incorrect_revision">Incorrect Revision</option>
                <option value="paper">Practice Paper</option>
              </select>

              <select
                aria-label="Filter by subject"
                value={filterSubjectId}
                onChange={(e) => setFilterSubjectId(e.target.value)}
                className="px-2.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
              >
                <option value="">All Subjects</option>
                {subjects.map((s) => (
                  <option key={s.id} value={String(s.id)}>
                    {s.code} - {s.name}
                  </option>
                ))}
              </select>

              <select
                aria-label="Filter by completion status"
                value={filterStatus}
                onChange={(e) => setFilterStatus(e.target.value)}
                className="px-2.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
              >
                <option value="">All Statuses</option>
                <option value="in_progress">In Progress</option>
                <option value="completed">Completed</option>
                <option value="not_started">Not Started</option>
              </select>

              <div className="flex gap-1.5">
                <select
                  aria-label="Filter by difficulty"
                  value={filterDifficulty}
                  onChange={(e) => setFilterDifficulty(e.target.value)}
                  className="flex-1 px-2 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
                >
                  <option value="">Any Diff.</option>
                  <option value="easy">Easy</option>
                  <option value="medium">Medium</option>
                  <option value="hard">Hard</option>
                  <option value="adaptive">Adaptive</option>
                </select>
                <select
                  aria-label="Sort order"
                  value={filterSort}
                  onChange={(e) => setFilterSort(e.target.value as any)}
                  className="px-2 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
                >
                  <option value="newest">Newest</option>
                  <option value="oldest">Oldest</option>
                </select>
              </div>
            </div>

            {loading ? (
              <div className="py-10 text-center text-xs text-slate-500">Loading assessment library...</div>
            ) : assessments.length === 0 ? (
              <div className="py-10 text-center text-xs text-slate-500">
                No matching assessments found. Try clearing filters or use Quick Practice / Custom Quiz Generator to begin!
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                {assessments.map((a) => (
                  <Card key={a.id} className="p-4 flex flex-col justify-between gap-3 bg-slate-50/50 dark:bg-slate-900/50">
                    <div className="space-y-1.5">
                      <div className="flex flex-wrap items-center justify-between gap-1.5">
                        <div className="flex items-center gap-1.5">
                          <Badge variant="info" size="sm">{a.mode.replace('_', ' ')}</Badge>
                          {a.latest_attempt_status && (
                            <Badge
                              variant={a.latest_attempt_status === 'in_progress' ? 'warning' : 'success'}
                              size="sm"
                            >
                              {a.latest_attempt_status === 'in_progress'
                                ? 'In Progress'
                                : a.latest_score_percent !== null && a.latest_score_percent !== undefined
                                ? `${a.latest_score_percent}%`
                                : 'Completed'}
                            </Badge>
                          )}
                        </div>
                        <span className="text-[11px] text-slate-400">
                          {a.total_questions} Qs • {a.total_marks} marks
                        </span>
                      </div>
                      <h4 className="font-semibold text-sm text-slate-900 dark:text-white line-clamp-2">
                        {a.title}
                      </h4>
                      {a.subject_names && a.subject_names.length > 0 && (
                        <p className="text-[11px] text-indigo-600 dark:text-indigo-400 font-medium truncate">
                          {a.subject_names.join(', ')}
                        </p>
                      )}
                      <p className="text-[11px] text-slate-500 capitalize">
                        Source: {a.source_mode.replace('_', ' ')} • {a.difficulty}
                        {a.time_limit_minutes ? ` • ${a.time_limit_minutes} min` : ''}
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Button variant="primary" size="sm" onClick={() => handleStartAssessment(a.id)}>
                        <Play className="h-3.5 w-3.5 mr-1" /> Start / Resume
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => assessmentsApi.exportArtifact('assessment_question_paper', a.id, 'pdf')}
                      >
                        <FileDown className="h-3.5 w-3.5 mr-1" /> Paper PDF
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        title={a.is_archived ? 'Restore assessment' : 'Archive assessment'}
                        aria-label={a.is_archived ? `Restore ${a.title}` : `Archive ${a.title}`}
                        onClick={() => void handleArchiveAssessment(a)}
                      >
                        <Archive className="h-3.5 w-3.5" />
                      </Button>
                    </div>
                  </Card>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}

      {/* TAB 2: Generate Custom Quiz (Cascading Scope, Live Summary & Compatibility Guard) */}
      {activeTab === 'custom_quiz' && (
        <Card className="p-6 max-w-4xl">
          <form onSubmit={handleCustomGenerate} className="space-y-5">
            <div>
              <h3 className="font-heading font-bold text-base text-slate-900 dark:text-white">
                Generate Grounded Custom Quiz
              </h3>
              <p className="text-xs text-slate-500">
                Select syllabus subjects, cascading unit/topic focus, indexed PDFs/documents, 11 academic question formats, language, and negative marking.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold mb-1">Quiz Title (optional)</label>
                <input
                  type="text"
                  value={genTitle}
                  onChange={(e) => setGenTitle(e.target.value)}
                  placeholder="e.g., Unit 3 Data Structures Practice"
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold mb-1">Assessment Mode</label>
                <select
                  value={genMode}
                  onChange={(e) => {
                    const nextMode = e.target.value as AssessmentMode;
                    setGenMode(nextMode);
                    if (nextMode === 'mock_exam' && difficulty === 'adaptive') {
                      setDifficulty('medium');
                    }
                  }}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
                >
                  <option value="practice">Practice Quiz (Immediate Feedback)</option>
                  <option value="mock_exam">Timed Mock Exam (Server Enforced)</option>
                  <option value="adaptive">Adaptive Difficulty Mode</option>
                  <option value="paper">Printable Practice Paper (PDF Ready)</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold mb-1">Content Grounding Source</label>
                <select
                  value={genSourceMode}
                  onChange={(e) => setGenSourceMode(e.target.value as AssessmentSourceMode)}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
                >
                  <option value="hybrid">Hybrid (Syllabus + Uploaded Docs + Notes)</option>
                  <option value="syllabus">Enrolled Syllabus Topics</option>
                  <option value="documents">Uploaded Academic Documents</option>
                  <option value="notes">Personal & AI Notes</option>
                  <option value="weak_topics">Weak Topic Evidence Focus</option>
                </select>
              </div>

              <div className="grid grid-cols-3 gap-2">
                <div>
                  <label className="block text-xs font-semibold mb-1">Count</label>
                  <input
                    type="number"
                    min={1}
                    max={50}
                    value={questionCount}
                    onChange={(e) => setQuestionCount(Number(e.target.value) || 5)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Difficulty</label>
                  <select
                    value={genMode === 'adaptive' ? 'adaptive' : difficulty}
                    onChange={(e) => setDifficulty(e.target.value as DifficultyLevel)}
                    disabled={genMode === 'adaptive'}
                    className="w-full px-2 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs disabled:opacity-70"
                  >
                    <option value="beginner">Beginner</option>
                    <option value="easy">Easy</option>
                    <option value="medium">Medium</option>
                    <option value="hard">Hard</option>
                    <option value="advanced">Advanced</option>
                    {genMode !== 'mock_exam' && <option value="adaptive">Adaptive</option>}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Language</label>
                  <select
                    value={language}
                    onChange={(e) => setLanguage(e.target.value as AssessmentLanguage)}
                    className="w-full px-2 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
                  >
                    <option value="en">English</option>
                    <option value="hi">Hindi</option>
                    <option value="ne">Nepali</option>
                    <option value="en_hi">EN + HI</option>
                    <option value="en_ne">EN + NE</option>
                  </select>
                </div>
              </div>
            </div>

            {genMode === 'mock_exam' && (
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 p-4 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                <div>
                  <label className="block text-xs font-semibold mb-1">Exam Duration (minutes)</label>
                  <input
                    type="number"
                    min={5}
                    max={360}
                    value={timeLimitMinutes}
                    onChange={(e) => setTimeLimitMinutes(Number(e.target.value) || 30)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Negative Marking Ratio</label>
                  <select
                    value={negativeRatio}
                    onChange={(e) => setNegativeRatio(Number(e.target.value))}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-xs"
                  >
                    <option value={0}>No negative marking (0)</option>
                    <option value={0.25}>1/4 deduction (0.25)</option>
                    <option value={0.33}>1/3 deduction (0.33)</option>
                    <option value={0.5}>1/2 deduction (0.50)</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Academic Pattern</label>
                  <select
                    value={academicSystem}
                    onChange={(e) => setAcademicSystem(e.target.value as any)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-xs"
                  >
                    <option value="semester">Semester System</option>
                    <option value="annual">Annual System</option>
                    <option value="trimester">Trimester</option>
                  </select>
                </div>
              </div>
            )}

            {/* Subjects & Documents multi-select pills */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold mb-1.5">Filter by Subject(s)</label>
                <div className="flex flex-wrap gap-1.5 max-h-28 overflow-y-auto p-2 rounded-xl border border-slate-200 dark:border-slate-800">
                  {subjects.length === 0 ? (
                    <span className="text-xs text-slate-400">No subjects enrolled yet.</span>
                  ) : (
                    subjects.map((s) => {
                      const active = selectedSubjectIds.includes(s.id);
                      return (
                        <button
                          key={s.id}
                          type="button"
                          onClick={() => {
                            setCustomUnitId('');
                            setCustomTopicId('');
                            setSelectedSubjectIds((prev) =>
                              active ? prev.filter((x) => x !== s.id) : [...prev, s.id]
                            );
                          }}
                          className={`px-2.5 py-1 rounded-lg text-xs border transition ${
                            active
                              ? 'bg-indigo-600 text-white border-indigo-600'
                              : 'bg-slate-50 dark:bg-slate-900 border-slate-200 dark:border-slate-700'
                          }`}
                        >
                          {s.code} - {s.name}
                        </button>
                      );
                    })
                  )}
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold mb-1.5">Scope to Document(s)</label>
                <div className="flex flex-wrap gap-1.5 max-h-28 overflow-y-auto p-2 rounded-xl border border-slate-200 dark:border-slate-800">
                  {documents.length === 0 ? (
                    <span className="text-xs text-slate-400">No documents uploaded yet.</span>
                  ) : (
                    documents.map((d) => {
                      const active = selectedDocumentIds.includes(d.id);
                      return (
                        <button
                          key={d.id}
                          type="button"
                          onClick={() =>
                            setSelectedDocumentIds((prev) =>
                              active ? prev.filter((x) => x !== d.id) : [...prev, d.id]
                            )
                          }
                          className={`px-2.5 py-1 rounded-lg text-xs border transition truncate max-w-[200px] ${
                            active
                              ? 'bg-emerald-600 text-white border-emerald-600'
                              : 'bg-slate-50 dark:bg-slate-900 border-slate-200 dark:border-slate-700'
                          }`}
                        >
                          {d.filename}
                        </button>
                      );
                    })
                  )}
                </div>
              </div>
            </div>

            {/* Cascading Unit -> Topic Refinement (available when a single subject is focused) */}
            {customFocusedSubject && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 p-3.5 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                <div>
                  <label htmlFor="custom-unit-select" className="block text-xs font-semibold mb-1">
                    Unit / Chapter Scope ({customFocusedSubject.code})
                  </label>
                  <select
                    id="custom-unit-select"
                    value={customUnitId}
                    onChange={(e) => {
                      setCustomUnitId(e.target.value ? Number(e.target.value) : '');
                      setCustomTopicId('');
                    }}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-xs"
                  >
                    <option value="">All Units</option>
                    {customUnits.map((u) => (
                      <option key={u.id} value={u.id}>
                        Unit {u.unit_number}: {u.title}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label htmlFor="custom-topic-select" className="block text-xs font-semibold mb-1">
                    Specific Topic (optional)
                  </label>
                  <select
                    id="custom-topic-select"
                    value={customTopicId}
                    onChange={(e) => setCustomTopicId(e.target.value ? Number(e.target.value) : '')}
                    disabled={customTopics.length === 0}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-xs disabled:opacity-60"
                  >
                    <option value="">All Topics in Scope</option>
                    {customTopics.map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.title}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            )}

            {/* 11 Supported Question Types */}
            <div>
              <label className="block text-xs font-semibold mb-1.5">Question Types (11 Formats Supported)</label>
              <div className="flex flex-wrap gap-1.5">
                {ALL_QUESTION_TYPES.map((qt) => {
                  const active = selectedTypes.includes(qt.id);
                  return (
                    <button
                      key={qt.id}
                      type="button"
                      onClick={() =>
                        setSelectedTypes((prev) =>
                          active ? prev.filter((x) => x !== qt.id) : [...prev, qt.id]
                        )
                      }
                      className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
                        active
                          ? 'bg-indigo-600 text-white border-indigo-600'
                          : 'bg-slate-50 dark:bg-slate-900 border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300'
                      }`}
                    >
                      {qt.label}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Configuration Summary & Incompatible Config Guard */}
            <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs space-y-1">
              <p className="font-bold text-slate-800 dark:text-slate-200">Configuration Summary</p>
              <p className="text-slate-500">
                Mode: <strong className="capitalize">{genMode.replace('_', ' ')}</strong> • Source:{' '}
                <strong className="capitalize">{genSourceMode.replace('_', ' ')}</strong> •{' '}
                <strong>{questionCount}</strong> questions • Difficulty:{' '}
                <strong className="capitalize">{genMode === 'adaptive' ? 'adaptive' : difficulty}</strong> • Language:{' '}
                <strong>{language.toUpperCase()}</strong> •{' '}
                {genMode === 'mock_exam'
                  ? `Timed (${timeLimitMinutes} min), hidden keys during exam`
                  : 'Immediate practice feedback'}
              </p>
            </div>

            {incompatibleCustomConfigError && (
              <div
                role="alert"
                className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900 text-xs text-rose-700 dark:text-rose-300 flex flex-wrap items-center justify-between gap-2"
              >
                <span className="flex items-center gap-1.5">
                  <AlertCircle className="h-4 w-4 shrink-0" />
                  {incompatibleCustomConfigError}
                </span>
                {genSourceMode === 'documents' && documents.length === 0 && onNavigate && (
                  <Button type="button" variant="secondary" size="sm" onClick={() => onNavigate('documents')}>
                    Open Document Library
                  </Button>
                )}
              </div>
            )}

            <div className="flex justify-end">
              <Button variant="primary" type="submit" disabled={generating || Boolean(incompatibleCustomConfigError)}>
                {generating ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin mr-1.5" /> {QUIZ_STAGES[quizStageIdx]}
                  </>
                ) : (
                  <>
                    <Sparkles className="h-4 w-4 mr-1.5" /> Generate & Launch
                  </>
                )}
              </Button>
            </div>
          </form>
        </Card>
      )}

      {/* TAB 3: Custom University Blueprint & Practice Paper Generator */}
      {activeTab === 'mock_blueprint' && (
        <Card className="p-6 space-y-5">
          <form onSubmit={handleGenerateBlueprint} className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="font-heading font-bold text-base text-slate-900 dark:text-white">
                  University Mock Exam & Custom Blueprint Generator
                </h3>
                <p className="text-xs text-slate-500">
                  Design multi-section university patterns (e.g. Section A Objective, Section B Short, Section C Long with optional attempt choices).
                </p>
              </div>
              <Badge variant="outline" size="sm">
                Total Marks:{' '}
                {blueprintSections.reduce(
                  (acc, s) => acc + (s.required_count || s.question_count) * s.marks_per_question,
                  0
                )}
              </Badge>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
              <input
                type="text"
                value={blueprintTitle}
                onChange={(e) => setBlueprintTitle(e.target.value)}
                placeholder="e.g., B.Tech End-Sem Mock Paper"
                className="md:col-span-2 px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
              />
              <select
                value={blueprintMode}
                onChange={(e) => setBlueprintMode(e.target.value as any)}
                className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
              >
                <option value="mock_exam">Online Timed Mock Exam</option>
                <option value="paper">Printable Practice Paper (PDF)</option>
              </select>
              <input
                type="number"
                min={10}
                max={360}
                value={blueprintDuration}
                onChange={(e) => setBlueprintDuration(Number(e.target.value) || 60)}
                placeholder="Minutes"
                className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
              />
            </div>

            <div className="space-y-3">
              {blueprintSections.map((sec, idx) => (
                <div
                  key={idx}
                  className="grid grid-cols-2 md:grid-cols-7 gap-2 items-center p-3 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800"
                >
                  <input
                    type="text"
                    value={sec.section_label}
                    onChange={(e) => {
                      const next = [...blueprintSections];
                      next[idx] = { ...sec, section_label: e.target.value };
                      setBlueprintSections(next);
                    }}
                    placeholder="Section A"
                    className="px-2.5 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-xs"
                  />
                  <input
                    type="text"
                    value={sec.title}
                    onChange={(e) => {
                      const next = [...blueprintSections];
                      next[idx] = { ...sec, title: e.target.value };
                      setBlueprintSections(next);
                    }}
                    placeholder="Section Title"
                    className="col-span-2 px-2.5 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-xs"
                  />
                  <select
                    value={sec.question_type}
                    onChange={(e) => {
                      const next = [...blueprintSections];
                      next[idx] = { ...sec, question_type: e.target.value };
                      setBlueprintSections(next);
                    }}
                    className="px-2 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-xs"
                  >
                    {ALL_QUESTION_TYPES.map((qt) => (
                      <option key={qt.id} value={qt.id}>
                        {qt.label}
                      </option>
                    ))}
                  </select>
                  <input
                    type="number"
                    min={1}
                    max={30}
                    value={sec.question_count}
                    onChange={(e) => {
                      const cnt = Math.max(1, Number(e.target.value) || 1);
                      const next = [...blueprintSections];
                      next[idx] = { ...sec, question_count: cnt, required_count: cnt };
                      setBlueprintSections(next);
                    }}
                    title="Questions in section"
                    className="px-2.5 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-xs"
                  />
                  <input
                    type="number"
                    min={0.5}
                    max={50}
                    step="0.5"
                    value={sec.marks_per_question}
                    onChange={(e) => {
                      const next = [...blueprintSections];
                      next[idx] = { ...sec, marks_per_question: Number(e.target.value) || 1 };
                      setBlueprintSections(next);
                    }}
                    title="Marks per question"
                    className="px-2.5 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-xs"
                  />
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() =>
                      setBlueprintSections((prev) => prev.filter((_, i) => i !== idx))
                    }
                  >
                    <Trash2 className="h-3.5 w-3.5 text-rose-500" />
                  </Button>
                </div>
              ))}
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() =>
                  setBlueprintSections((prev) => [
                    ...prev,
                    {
                      section_label: `Section ${String.fromCharCode(65 + prev.length)}`,
                      title: 'Long Analytical Questions',
                      question_type: 'long_answer',
                      difficulty: 'hard',
                      question_count: 2,
                      required_count: 2,
                      marks_per_question: 10,
                      negative_marks_per_wrong: 0,
                    },
                  ])
                }
              >
                <Plus className="h-3.5 w-3.5 mr-1" /> Add Section
              </Button>

              <Button variant="primary" type="submit" disabled={generating}>
                {generating ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin mr-1.5" /> {QUIZ_STAGES[quizStageIdx]}
                  </>
                ) : (
                  <>
                    <FileText className="h-4 w-4 mr-1.5" /> Generate {blueprintMode === 'mock_exam' ? 'Timed Mock Exam' : 'Practice Paper'}
                  </>
                )}
              </Button>
            </div>
          </form>
        </Card>
      )}

      {/* TAB 4: Personal Question Bank */}
      {activeTab === 'question_bank' && (
        <QuestionBankPanel
          items={bankItems}
          subjects={subjects}
          onRefresh={loadAll}
          onLaunchFromBank={handleLaunchFromBank}
        />
      )}

      {/* TAB 5: Performance Analytics, Weak Topics & Previous Attempts */}
      {activeTab === 'analytics_history' && (
        <AnalyticsEvidencePanel
          analytics={analytics}
          topicEvidence={topicEvidence}
          recommendations={recommendations}
          onRefreshAll={loadAll}
          onOpenAttempt={handleOpenAttempt}
          onRetakeAssessment={(id) => handleStartAssessment(id, true)}
          onNavigate={onNavigate}
        />
      )}
    </div>
  );
};
