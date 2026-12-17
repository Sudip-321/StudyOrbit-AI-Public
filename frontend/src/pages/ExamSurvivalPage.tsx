import React, { useEffect, useRef, useState } from 'react';
import {
  Flame,
  Clock,
  AlertTriangle,
  CheckCircle2,
  FileSearch,
  BookMarked,
  FileDown,
  RefreshCw,
  CalendarCheck,
  Sparkles,
  Award,
  Upload,
  FileText,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { AcademicMarkdownRenderer } from '../components/learning/AcademicMarkdownRenderer';
import { MermaidDiagramViewer } from '../components/learning/MermaidDiagramViewer';
import { useToast } from '../context/ToastContext';
import { documentsApi, DocumentData } from '../api/documents';
import {
  downloadProtectedPdf,
  examSurvivalApi,
  ExamSurvivalConfigData,
  ExamSurvivalPlanData,
  PastPaperAnalysisData,
  pastPapersApi,
  RecurringQuestionAnalysisData,
  RevisionKitData,
} from '../api/phase10';
import type { NavPageId } from '../components/layout/CollapsibleSidebar';

interface ExamSurvivalPageProps {
  onNavigate?: (page: NavPageId) => void;
}

export const ExamSurvivalPage: React.FC<ExamSurvivalPageProps> = ({ onNavigate }) => {
  const { showToast } = useToast();
  const [activeTab, setActiveTab] = useState<'survival' | 'past-papers' | 'revision-kit'>('survival');
  const [loading, setLoading] = useState(true);

  const [config, setConfig] = useState<ExamSurvivalConfigData | null>(null);
  const [_plans, setPlans] = useState<ExamSurvivalPlanData[]>([]);
  const [activePlan, setActivePlan] = useState<ExamSurvivalPlanData | null>(null);

  // Survival configuration inputs
  const [examId, setExamId] = useState<string>('');
  const [windowType, setWindowType] = useState<'24h' | '48h' | '3d' | '7d' | '15d' | 'custom'>('48h');
  const [customDate, setCustomDate] = useState<string>('');
  const [customTime, setCustomTime] = useState<string>('09:00');
  const [selectedSubjectIds, setSelectedSubjectIds] = useState<number[]>([]);
  const [dailyHours, setDailyHours] = useState<number>(4);
  const [language, setLanguage] = useState<'english' | 'hindi' | 'nepali'>('english');
  const [depth, setDepth] = useState<'concise' | 'exam_focused' | 'comprehensive'>('exam_focused');
  const [approach, setApproach] = useState<'balanced' | 'high_yield_first' | 'past_paper_driven' | 'flashcard_intensive'>('balanced');
  const [generatingPlan, setGeneratingPlan] = useState(false);

  // Past Paper Analysis
  const MAX_PAPER_SIZE_BYTES = 20 * 1024 * 1024;
  const ALLOWED_PAPER_EXTS = ['pdf', 'docx', 'txt'];
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [documents, setDocuments] = useState<DocumentData[]>([]);
  const [selectedDocId, setSelectedDocId] = useState<string>('');
  const [paperSubjectId, setPaperSubjectId] = useState<string>('');
  const [paperClass, setPaperClass] = useState<string>('university_previous');
  const [examYear, setExamYear] = useState<string>('');
  const [analyses, setAnalyses] = useState<PastPaperAnalysisData[]>([]);
  const [recurring, setRecurring] = useState<RecurringQuestionAnalysisData | null>(null);
  const [analyzingPaper, setAnalyzingPaper] = useState(false);
  const [uploadingPaper, setUploadingPaper] = useState(false);
  const [isDragActive, setIsDragActive] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadSuccessMessage, setUploadSuccessMessage] = useState<string | null>(null);
  const [paperHistoryError, setPaperHistoryError] = useState<string | null>(null);
  const [loadingPaperData, setLoadingPaperData] = useState(false);
  const [expandedAnalysisId, setExpandedAnalysisId] = useState<number | null>(null);

  // Revision Kits
  const [kits, setKits] = useState<RevisionKitData[]>([]);
  const [activeKit, setActiveKit] = useState<RevisionKitData | null>(null);
  const [kitSubjectId, setKitSubjectId] = useState<string>('');
  const [kitType, setKitType] = useState<'comprehensive' | 'formulas' | 'questions' | 'checklist'>('comprehensive');
  const [kitLang, setKitLang] = useState<'english' | 'hindi' | 'nepali'>('english');
  const [saveToNotes, setSaveToNotes] = useState<boolean>(true);
  const [generatingKit, setGeneratingKit] = useState(false);

  const loadAll = async (isCancelled?: () => boolean) => {
    setLoading(true);
    try {
      const [cfg, planList, docs, paperList, recurData, kitList] = await Promise.all([
        examSurvivalApi.getConfig(),
        examSurvivalApi.listPlans().catch(() => []),
        documentsApi.getDocuments().catch(() => []),
        pastPapersApi.listAnalyses().catch(() => []),
        pastPapersApi.getRecurring().catch(() => null),
        examSurvivalApi.listRevisionKits().catch(() => []),
      ]);
      if (isCancelled?.()) return;
      setConfig(cfg);
      setDailyHours(cfg.default_daily_hours || 4);
      if (cfg.preferred_language === 'hindi' || cfg.preferred_language === 'nepali') {
        setLanguage(cfg.preferred_language);
        setKitLang(cfg.preferred_language);
      }
      if (cfg.subjects.length > 0 && selectedSubjectIds.length === 0) {
        setSelectedSubjectIds([cfg.subjects[0].id]);
        setKitSubjectId(String(cfg.subjects[0].id));
        setPaperSubjectId(String(cfg.subjects[0].id));
      }
      if (cfg.examinations.length > 0 && !examId) {
        setExamId(String(cfg.examinations[0].id));
      }
      setPlans(planList);
      if (planList.length > 0) setActivePlan(planList[0]);
      const eligibleDocs = docs.filter((d) =>
        ALLOWED_PAPER_EXTS.includes((d.file_type || '').toLowerCase())
      );
      setDocuments(eligibleDocs);
      if (eligibleDocs.length > 0 && !selectedDocId) setSelectedDocId(String(eligibleDocs[0].id));
      setAnalyses(paperList);
      if (paperList.length > 0) setExpandedAnalysisId(paperList[0].id);
      setRecurring(recurData);
      setKits(kitList);
      if (kitList.length > 0) setActiveKit(kitList[0]);
    } catch (err: any) {
      if (isCancelled?.()) return;
      showToast('error', 'Failed to Load Exam Survival', err?.message || 'Unable to load configuration.');
    } finally {
      if (!isCancelled?.()) {
        setLoading(false);
      }
    }
  };

  useEffect(() => {
    let cancelled = false;
    void loadAll(() => cancelled);
    return () => {
      cancelled = true;
    };
  }, []);

  const handleGenerateSurvival = async () => {
    setGeneratingPlan(true);
    try {
      const plan = await examSurvivalApi.generatePlan({
        examination_id: examId ? Number(examId) : null,
        subject_ids: selectedSubjectIds,
        window_type: windowType,
        custom_exam_date: windowType === 'custom' && customDate ? customDate : null,
        custom_exam_time: customTime || '09:00',
        daily_study_hours: dailyHours,
        preferred_language: language,
        explanation_depth: depth,
        revision_approach: approach,
      });
      setActivePlan(plan);
      setPlans((prev) => [plan, ...prev]);
      showToast('success', 'Emergency Plan Proposed', 'Review priority topics & approve when ready.');
    } catch (err: any) {
      showToast('error', 'Plan Generation Failed', err?.message || 'Unable to generate emergency plan.');
    } finally {
      setGeneratingPlan(false);
    }
  };

  const handleApprovePlan = async () => {
    if (!activePlan) return;
    try {
      await examSurvivalApi.approvePlan(activePlan.id);
      showToast('success', 'Approved into Smart Study Planner', 'Emergency study blocks scheduled without overlapping locked sessions.');
      setActivePlan({ ...activePlan, status: 'approved' });
    } catch (err: any) {
      showToast('error', 'Approval Failed', err?.message || 'Could not approve emergency plan.');
    }
  };

  const handleSelfHealPlan = async () => {
    if (!activePlan) return;
    setGeneratingPlan(true);
    try {
      const updated = await examSurvivalApi.selfHealPlan(activePlan.id);
      setActivePlan(updated);
      showToast('success', 'Plan Recalculated', 'Updated remaining uncompleted sessions while preserving completed & locked work.');
    } catch (err: any) {
      showToast('error', 'Recalculation Failed', err?.message || 'Unable to recalculate plan.');
    } finally {
      setGeneratingPlan(false);
    }
  };

  const refreshPastPaperData = async (subjIdStr: string) => {
    setLoadingPaperData(true);
    setPaperHistoryError(null);
    const parsedSubjId = subjIdStr ? Number(subjIdStr) : undefined;
    try {
      const [paperList, recurData] = await Promise.all([
        pastPapersApi.listAnalyses(parsedSubjId),
        pastPapersApi.getRecurring(parsedSubjId),
      ]);
      setAnalyses(paperList);
      setRecurring(recurData);
      if (paperList.length > 0 && !expandedAnalysisId) {
        setExpandedAnalysisId(paperList[0].id);
      }
    } catch (err: any) {
      setPaperHistoryError(err?.message || 'Unable to load past paper analysis history.');
    } finally {
      setLoadingPaperData(false);
    }
  };

  const handlePaperSubjectChange = async (newSubjectId: string) => {
    setPaperSubjectId(newSubjectId);
    await refreshPastPaperData(newSubjectId);
  };

  const handleUploadPastPaper = async (file: File | null | undefined) => {
    if (!file) return;
    setUploadError(null);
    setUploadSuccessMessage(null);

    const ext = file.name.split('.').pop()?.toLowerCase() || '';
    if (!ALLOWED_PAPER_EXTS.includes(ext)) {
      const msg = 'Unsupported file format. Please upload a PDF, DOCX, or TXT examination paper.';
      setUploadError(msg);
      showToast('error', 'Unsupported File Type', msg);
      return;
    }
    if (file.size <= 0) {
      const msg = 'The selected file is empty.';
      setUploadError(msg);
      showToast('error', 'Empty File', msg);
      return;
    }
    if (file.size > MAX_PAPER_SIZE_BYTES) {
      const msg = 'File exceeds the 20 MB maximum size limit.';
      setUploadError(msg);
      showToast('error', 'File Too Large', msg);
      return;
    }

    setUploadingPaper(true);
    try {
      const uploaded = await documentsApi.uploadDocument(
        file,
        paperSubjectId ? Number(paperSubjectId) : undefined
      );
      const latestDocs = await documentsApi.getDocuments().catch(() => []);
      const eligible = latestDocs.filter((d) =>
        ALLOWED_PAPER_EXTS.includes((d.file_type || '').toLowerCase())
      );
      const mergedDocs = eligible.some((d) => d.id === uploaded.id)
        ? eligible
        : [uploaded, ...eligible];
      setDocuments(mergedDocs);
      setSelectedDocId(String(uploaded.id));

      if (uploaded.is_scanned) {
        setUploadSuccessMessage(
          `Uploaded "${uploaded.filename}", but it appears scanned/image-based. Analysis may detect limited extractable text.`
        );
      } else {
        setUploadSuccessMessage(
          `Uploaded "${uploaded.filename}" (${uploaded.page_count || 1} page(s)) and selected it for analysis.`
        );
      }
      showToast(
        'success',
        'Exam Paper Uploaded',
        `"${uploaded.filename}" is selected and ready to analyze.`
      );
    } catch (err: any) {
      const msg = err?.message || 'Failed to upload examination paper.';
      setUploadError(msg);
      showToast('error', 'Upload Failed', msg);
    } finally {
      setUploadingPaper(false);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
    }
  };

  const handleAnalyzePaper = async () => {
    if (!selectedDocId) return;
    setAnalyzingPaper(true);
    setPaperHistoryError(null);
    try {
      const analyzed = await pastPapersApi.analyzePaper({
        document_id: Number(selectedDocId),
        subject_id: paperSubjectId ? Number(paperSubjectId) : null,
        paper_classification: paperClass,
        exam_year: examYear.trim() || undefined,
      });
      const [paperList, recurData] = await Promise.all([
        pastPapersApi.listAnalyses(paperSubjectId ? Number(paperSubjectId) : undefined),
        pastPapersApi.getRecurring(paperSubjectId ? Number(paperSubjectId) : undefined),
      ]);
      setAnalyses(paperList);
      setRecurring(recurData);
      if (analyzed?.id) setExpandedAnalysisId(analyzed.id);
      showToast(
        'success',
        'Question Paper Analyzed',
        analyzed?.extraction_status === 'limited_text'
          ? 'Document saved with limited-text notice (scanned or non-standard text).'
          : `Extracted ${analyzed?.questions_extracted_count ?? 0} question(s) and refreshed recurrence evidence.`
      );
    } catch (err: any) {
      const msg = err?.message || 'Could not analyze uploaded document.';
      setPaperHistoryError(msg);
      showToast('error', 'Analysis Failed', msg);
    } finally {
      setAnalyzingPaper(false);
    }
  };

  const handleGenerateKit = async () => {
    setGeneratingKit(true);
    try {
      const kit = await examSurvivalApi.generateRevisionKit({
        subject_id: kitSubjectId ? Number(kitSubjectId) : null,
        survival_plan_id: activePlan?.id || null,
        language: kitLang,
        kit_type: kitType,
        save_to_notebook: saveToNotes,
      });
      setActiveKit(kit);
      setKits((prev) => [kit, ...prev]);
      showToast('success', 'Revision Kit Ready', saveToNotes ? 'Saved to your Academic Notebook as well.' : 'Revision Kit generated.');
    } catch (err: any) {
      showToast('error', 'Revision Kit Error', err?.message || 'Unable to build revision kit.');
    } finally {
      setGeneratingKit(false);
    }
  };

  const exportSurvivalPdf = async (
    exportType: 'exam_survival_plan' | 'priority_checklist' | 'revision_kit' | 'formula_sheet' | 'practice_questions',
    targetId: number
  ) => {
    try {
      const res = await examSurvivalApi.exportPdf(exportType, targetId);
      await downloadProtectedPdf(res.download_url, res.filename);
      showToast('success', 'PDF Downloaded', res.filename);
    } catch (err: any) {
      showToast('error', 'PDF Export Failed', err?.message || 'Unable to export PDF.');
    }
  };

  const exportPastPaperPdf = async () => {
    try {
      const res = await pastPapersApi.exportPdf(paperSubjectId ? Number(paperSubjectId) : undefined);
      await downloadProtectedPdf(res.download_url, res.filename);
      showToast('success', 'Report Downloaded', res.filename);
    } catch (err: any) {
      showToast('error', 'PDF Export Failed', err?.message || 'Unable to export report.');
    }
  };

  return (
    <div className="space-y-6 animate-in fade-in duration-300">
      {/* Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="min-w-0">
          <h1 className="font-heading text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white flex flex-wrap items-center gap-2.5 leading-tight break-words">
            <Flame className="h-7 w-7 text-amber-500 shrink-0" />
            <span>Exam Survival Mode</span>
          </h1>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
            Structured short-term exam triage, recurring past paper evidence, realistic catch-up schedules, and multi-language revision kits.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {onNavigate && (
            <>
              <Button variant="outline" size="sm" onClick={() => onNavigate('quiz')} className="gap-1.5">
                <Award className="h-3.5 w-3.5 text-amber-500" />
                Quick Practice Quiz
              </Button>
              <Button variant="outline" size="sm" onClick={() => onNavigate('timer')} className="gap-1.5">
                <Clock className="h-3.5 w-3.5 text-indigo-500" />
                Start Focus Session
              </Button>
            </>
          )}
        </div>
      </div>

      {/* Mode Navigation Tabs */}
      <div className="flex flex-wrap items-center gap-2 border-b border-slate-200 dark:border-slate-800 pb-3">
        {[
          { id: 'survival', label: 'Strategy & Emergency Plan', icon: Flame },
          { id: 'past-papers', label: `Previous Exam Papers (${analyses.length})`, icon: FileSearch },
          { id: 'revision-kit', label: `Last-Minute Revision Kit (${kits.length})`, icon: BookMarked },
        ].map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id as any)}
              className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-bold transition-all ${
                active
                  ? 'bg-indigo-600 text-white shadow-md shadow-indigo-500/20'
                  : 'bg-slate-100 dark:bg-slate-800/70 text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-800'
              }`}
            >
              <Icon className="h-4 w-4" />
              {tab.label}
            </button>
          );
        })}
      </div>

      {loading ? (
        <Card className="p-8 text-center text-xs text-slate-400">Loading examination context...</Card>
      ) : activeTab === 'survival' ? (
        <div className="space-y-6">
          {/* Configuration Panel (Module 10) */}
          <Card className="p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="font-heading font-bold text-base text-slate-900 dark:text-white">
                  Preparation Configuration
                </h2>
                <p className="text-xs text-slate-500">
                  Timezone: {config?.timezone || 'UTC'} • System: {config?.academic_system || 'semester'} • Defaults loaded from your saved profile
                </p>
              </div>
              <Button variant="primary" size="md" onClick={handleGenerateSurvival} isLoading={generatingPlan}>
                <Sparkles className="h-4 w-4 mr-1.5" />
                Build Realistic Survival Plan
              </Button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
              <div>
                <label className="font-bold text-slate-500 uppercase">Saved Examination</label>
                <select
                  value={examId}
                  onChange={(e) => setExamId(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2"
                >
                  <option value="">Hypothetical Urgent Deadline</option>
                  {(config?.examinations || []).map((ex) => (
                    <option key={ex.id} value={ex.id}>
                      {ex.title} ({ex.exam_date || 'No date'})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="font-bold text-slate-500 uppercase">Preparation Window</label>
                <select
                  value={windowType}
                  onChange={(e) => setWindowType(e.target.value as any)}
                  className="mt-1 w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2"
                >
                  <option value="24h">24 Hours</option>
                  <option value="48h">48 Hours</option>
                  <option value="3d">3 Days</option>
                  <option value="7d">7 Days</option>
                  <option value="15d">15 Days</option>
                  <option value="custom">Custom Deadline</option>
                </select>
              </div>

              <div>
                <label className="font-bold text-slate-500 uppercase">Daily Study Hours Cap</label>
                <input
                  type="number"
                  min={0.5}
                  max={12}
                  step={0.5}
                  value={dailyHours}
                  onChange={(e) => setDailyHours(Number(e.target.value) || 4)}
                  className="mt-1 w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2"
                />
              </div>

              <div>
                <label className="font-bold text-slate-500 uppercase">Explanation Depth</label>
                <select
                  value={depth}
                  onChange={(e) => setDepth(e.target.value as any)}
                  className="mt-1 w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2"
                >
                  <option value="concise">Concise Summary</option>
                  <option value="exam_focused">Exam-Focused</option>
                  <option value="comprehensive">Comprehensive Depth</option>
                </select>
              </div>
              <div>
                <label className="font-bold text-slate-500 uppercase">Revision Approach</label>
                <select
                  value={approach}
                  onChange={(e) => setApproach(e.target.value as any)}
                  className="mt-1 w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2"
                >
                  <option value="balanced">Balanced Triage</option>
                  <option value="high_yield_first">High-Weightage First</option>
                  <option value="past_paper_driven">Past Paper Recurrence Driven</option>
                  <option value="flashcard_intensive">Active Recall Intensive</option>
                </select>
              </div>
            </div>

            {windowType === 'custom' && !examId && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs max-w-md">
                <div>
                  <label className="font-bold text-slate-500 uppercase">Hypothetical Target Date</label>
                  <input
                    type="date"
                    value={customDate}
                    onChange={(e) => setCustomDate(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2"
                  />
                </div>
                <div>
                  <label className="font-bold text-slate-500 uppercase">Exam Time</label>
                  <input
                    type="time"
                    value={customTime}
                    onChange={(e) => setCustomTime(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2"
                  />
                </div>
              </div>
            )}

            {/* Subject Filter Chips */}
            {(config?.subjects || []).length > 0 && (
              <div className="flex flex-wrap items-center gap-2 text-xs pt-1">
                <span className="font-bold text-slate-500 uppercase text-[10px]">Subjects:</span>
                {(config?.subjects || []).map((s) => {
                  const chosen = selectedSubjectIds.includes(s.id);
                  return (
                    <button
                      key={s.id}
                      type="button"
                      onClick={() =>
                        setSelectedSubjectIds((prev) =>
                          prev.includes(s.id) ? prev.filter((x) => x !== s.id) : [...prev, s.id]
                        )
                      }
                      className={`px-3 py-1 rounded-full font-semibold border transition-colors ${
                        chosen
                          ? 'bg-indigo-600 text-white border-indigo-600'
                          : 'bg-slate-50 dark:bg-slate-900 border-slate-300 dark:border-slate-700 text-slate-700 dark:text-slate-300'
                      }`}
                    >
                      {s.code}: {s.name}
                    </button>
                  );
                })}
              </div>
            )}
          </Card>

          {/* Strategy Dashboard Result (Modules 11, 12, 16, 17) */}
          {activePlan ? (
            <div className="space-y-5">
              {/* Honest Readiness & KPI Row */}
              <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                <Card className="p-4">
                  <span className="text-[11px] font-bold text-slate-500 uppercase">Deadline Status</span>
                  <p className="text-xl font-extrabold text-slate-900 dark:text-white mt-1">
                    {activePlan.hours_remaining}h left
                  </p>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    {activePlan.exam_date} • {activePlan.is_hypothetical_deadline ? 'Hypothetical deadline' : 'Saved exam'}
                  </p>
                </Card>
                <Card className="p-4">
                  <span className="text-[11px] font-bold text-slate-500 uppercase">Usable Capacity</span>
                  <p className="text-xl font-extrabold text-indigo-600 dark:text-indigo-400 mt-1">
                    {activePlan.available_study_hours}h
                  </p>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    {activePlan.proposed_sessions.length} conflict-free blocks
                  </p>
                </Card>
                <Card className="p-4">
                  <span className="text-[11px] font-bold text-slate-500 uppercase">Unscheduled Load</span>
                  <p className="text-xl font-extrabold text-amber-600 dark:text-amber-400 mt-1">
                    {activePlan.unscheduled_topics.length} topic(s)
                  </p>
                  <p className="text-[11px] text-slate-400 mt-0.5">Honest capacity boundary</p>
                </Card>
                <Card className="p-4">
                  <span className="text-[11px] font-bold text-slate-500 uppercase">Preparation Indicator</span>
                  <p className="text-xl font-extrabold text-slate-900 dark:text-white mt-1">
                    {activePlan.readiness?.readiness_indicator !== null &&
                    activePlan.readiness?.readiness_indicator !== undefined
                      ? `${activePlan.readiness.readiness_indicator}%`
                      : 'Not enough data'}
                  </p>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    {activePlan.readiness?.label || 'Never predicts official grades'}
                  </p>
                </Card>
              </div>

              {/* Controls & Disclaimers */}
              <Card className="p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h3 className="font-heading font-bold text-base text-slate-900 dark:text-white">
                      {activePlan.title}
                    </h3>
                    <p className="text-xs text-slate-500">{activePlan.disclaimer}</p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => exportSurvivalPdf('exam_survival_plan', activePlan.id)}
                    >
                      <FileDown className="h-3.5 w-3.5 mr-1" /> Plan PDF
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => exportSurvivalPdf('priority_checklist', activePlan.id)}
                    >
                      <FileDown className="h-3.5 w-3.5 mr-1" /> Checklist PDF
                    </Button>
                    <Button variant="outline" size="sm" onClick={handleSelfHealPlan} isLoading={generatingPlan}>
                      <RefreshCw className="h-3.5 w-3.5 mr-1" /> Recalculate (Self-Heal)
                    </Button>
                    <Button
                      variant="primary"
                      size="sm"
                      onClick={handleApprovePlan}
                      disabled={activePlan.status === 'approved'}
                    >
                      <CalendarCheck className="h-3.5 w-3.5 mr-1" />
                      {activePlan.status === 'approved' ? 'Approved in Study Planner' : 'Approve Emergency Plan'}
                    </Button>
                  </div>
                </div>

                {activePlan.limitations.length > 0 && (
                  <div className="p-3 rounded-xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900 text-xs text-amber-800 dark:text-amber-300 space-y-1">
                    {activePlan.limitations.map((lim, i) => (
                      <p key={i} className="flex items-center gap-1.5">
                        <AlertTriangle className="h-3.5 w-3.5 shrink-0" /> {lim}
                      </p>
                    ))}
                  </div>
                )}

                <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                  {/* Priority Topics */}
                  <div className="space-y-2.5">
                    <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                      High-Priority Topics ({activePlan.priority_topics.length})
                    </h4>
                    <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
                      {activePlan.priority_topics.map((pt, idx) => (
                        <div
                          key={idx}
                          className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-900/40 space-y-1 text-xs"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-bold text-slate-900 dark:text-white">
                              {pt.subject_code}: {pt.title}
                            </span>
                            <Badge
                              variant={pt.priority_label === 'critical' ? 'destructive' : 'warning'}
                              size="sm"
                            >
                              {pt.priority_label} ({pt.priority_score})
                            </Badge>
                          </div>
                          <p className="text-slate-600 dark:text-slate-300">{pt.reason}</p>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Proposed Sessions */}
                  <div className="space-y-2.5">
                    <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                      Proposed Study Blocks ({activePlan.proposed_sessions.length})
                    </h4>
                    <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
                      {activePlan.proposed_sessions.length === 0 ? (
                        <p className="text-xs text-slate-400">
                          No available free windows detected before the selected deadline. Adjust availability or daily hours.
                        </p>
                      ) : (
                        activePlan.proposed_sessions.map((sess, idx) => (
                          <div
                            key={idx}
                            className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 flex items-center justify-between gap-2 text-xs"
                          >
                            <div className="min-w-0">
                              <p className="font-bold text-slate-900 dark:text-white truncate">{sess.title}</p>
                              <p className="text-[11px] text-slate-500">
                                {sess.scheduled_date} • {sess.start_time}–{sess.end_time} ({sess.planned_duration_minutes}m)
                              </p>
                            </div>
                            <Badge variant="outline" size="sm">
                              {String(sess.session_type).replace(/_/g, ' ')}
                            </Badge>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                </div>
              </Card>
            </div>
          ) : (
            <Card className="p-8 text-center space-y-2 border-dashed">
              <Flame className="h-8 w-8 text-amber-500 mx-auto" />
              <p className="text-sm font-bold text-slate-800 dark:text-slate-200">
                Configure your target window above and click "Build Realistic Survival Plan"
              </p>
              <p className="text-xs text-slate-500">
                Uses only your confirmed subjects, availability windows, Learning Twin progress, and analyzed past papers.
              </p>
            </Card>
          )}
        </div>
      ) : activeTab === 'past-papers' ? (
        /* Previous Exam Papers & Recurring Question Analysis (Modules 14 & 15) */
        <div className="space-y-5">
          {/* Direct Examination Paper Upload + Selection Panel */}
          <Card className="p-5 space-y-4">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0">
                <h2 className="font-heading font-bold text-base text-slate-900 dark:text-white leading-snug break-words">
                  Upload or Select Previous Examination Papers
                </h2>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                  Upload a PDF, DOCX, or TXT past paper directly here (up to 20 MB) or choose an existing document from your Document Library.
                </p>
              </div>
              <Button
                variant="outline"
                size="sm"
                onClick={() => void refreshPastPaperData(paperSubjectId)}
                disabled={loadingPaperData}
              >
                <RefreshCw className={`h-3.5 w-3.5 mr-1 ${loadingPaperData ? 'animate-spin' : ''}`} />
                Refresh
              </Button>
            </div>

            {/* Direct Drag & Drop / Browse Uploader */}
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setIsDragActive(true);
              }}
              onDragLeave={() => setIsDragActive(false)}
              onDrop={(e) => {
                e.preventDefault();
                setIsDragActive(false);
                const droppedFile = e.dataTransfer?.files?.[0];
                void handleUploadPastPaper(droppedFile);
              }}
              className={`rounded-2xl border-2 border-dashed p-5 transition-colors flex flex-col sm:flex-row items-center justify-between gap-4 ${
                isDragActive
                  ? 'border-indigo-500 bg-indigo-50/70 dark:bg-indigo-950/30'
                  : 'border-slate-300 dark:border-slate-700 bg-slate-50/70 dark:bg-slate-900/40'
              }`}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.docx,.txt"
                aria-label="Upload examination paper file"
                className="hidden"
                onChange={(e) => void handleUploadPastPaper(e.target.files?.[0])}
              />
              <div className="flex items-center gap-3 text-center sm:text-left">
                <div className="p-2.5 rounded-xl bg-indigo-100 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400 shrink-0">
                  <Upload className="h-5 w-5" />
                </div>
                <div>
                  <p className="text-sm font-semibold text-slate-900 dark:text-white">
                    Drag & drop previous exam paper here, or click Browse
                  </p>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    Supports PDF, DOCX, and TXT files (max 20 MB). Uploaded papers are also saved in your Document Library.
                  </p>
                </div>
              </div>
              <Button
                type="button"
                variant="outline"
                size="sm"
                isLoading={uploadingPaper}
                disabled={uploadingPaper}
                onClick={() => fileInputRef.current?.click()}
                className="shrink-0"
              >
                <Upload className="h-3.5 w-3.5 mr-1.5" />
                {uploadingPaper ? 'Uploading Paper...' : 'Browse Exam Paper'}
              </Button>
            </div>

            {uploadError && (
              <div
                role="alert"
                className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-900 text-xs text-rose-700 dark:text-rose-300 flex items-center gap-2"
              >
                <AlertTriangle className="h-4 w-4 shrink-0" />
                <span>{uploadError}</span>
              </div>
            )}

            {uploadSuccessMessage && (
              <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-900 text-xs text-emerald-700 dark:text-emerald-300 flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 shrink-0" />
                <span>{uploadSuccessMessage}</span>
              </div>
            )}

            {/* Metadata + Document Selector Grid */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3 items-end text-xs">
              <div>
                <label htmlFor="past-paper-subject" className="font-bold text-slate-500 uppercase">
                  Subject
                </label>
                <select
                  id="past-paper-subject"
                  value={paperSubjectId}
                  onChange={(e) => void handlePaperSubjectChange(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-900 dark:text-slate-100 px-3 py-2"
                >
                  <option value="">All Subjects (General)</option>
                  {(config?.subjects || []).map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.code}: {s.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="lg:col-span-2">
                <label htmlFor="past-paper-document" className="font-bold text-slate-500 uppercase">
                  Select Document from Library
                </label>
                <select
                  id="past-paper-document"
                  value={selectedDocId}
                  onChange={(e) => setSelectedDocId(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-900 dark:text-slate-100 px-3 py-2"
                >
                  <option value="">
                    {documents.length === 0
                      ? 'No papers uploaded yet — upload above'
                      : 'Choose uploaded paper...'}
                  </option>
                  {documents.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.filename} ({d.file_type.toUpperCase()} • {d.page_count || 1}p{d.is_scanned ? ' • Scanned' : ''})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="past-paper-class" className="font-bold text-slate-500 uppercase">
                  Classification
                </label>
                <select
                  id="past-paper-class"
                  value={paperClass}
                  onChange={(e) => setPaperClass(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-900 dark:text-slate-100 px-3 py-2"
                >
                  <option value="university_previous">University Past Paper</option>
                  <option value="internal_exam">Internal Assessment</option>
                  <option value="model_paper">Model Question Paper</option>
                  <option value="practice_paper">Practice Paper</option>
                </select>
              </div>

              <div>
                <label htmlFor="past-paper-year" className="font-bold text-slate-500 uppercase">
                  Exam Year (optional)
                </label>
                <input
                  id="past-paper-year"
                  type="text"
                  value={examYear}
                  onChange={(e) => setExamYear(e.target.value)}
                  placeholder="e.g. 2024 or blank"
                  className="mt-1 w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-900 dark:text-slate-100 px-3 py-2"
                />
              </div>

              <Button
                variant="primary"
                size="md"
                onClick={handleAnalyzePaper}
                isLoading={analyzingPaper}
                disabled={!selectedDocId || analyzingPaper || uploadingPaper}
              >
                Analyze Paper
              </Button>
            </div>

            {documents.length === 0 && (
              <p className="text-xs text-slate-500 dark:text-slate-400">
                No PDF, DOCX, or TXT documents found in your library yet. Upload a question paper above to select and analyze it immediately.
              </p>
            )}
          </Card>

          {paperHistoryError && (
            <Card className="p-4 border-rose-200 dark:border-rose-900 bg-rose-50/70 dark:bg-rose-950/30">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-rose-700 dark:text-rose-300">
                <div className="flex items-center gap-2">
                  <AlertTriangle className="h-4 w-4 shrink-0" />
                  <span>{paperHistoryError}</span>
                </div>
                <Button variant="outline" size="sm" onClick={() => void refreshPastPaperData(paperSubjectId)}>
                  Retry
                </Button>
              </div>
            </Card>
          )}

          {/* Saved Paper Analysis History */}
          <Card className="p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="font-heading font-bold text-base text-slate-900 dark:text-white leading-snug">
                  Saved Paper Analysis History ({analyses.length})
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Extracted questions, explicit marks, source pages, and curriculum topic mappings from your analyzed papers.
                </p>
              </div>
              {loadingPaperData && (
                <span className="text-xs text-indigo-600 dark:text-indigo-400 font-medium">
                  Refreshing analysis history...
                </span>
              )}
            </div>

            {analyses.length === 0 ? (
              <div className="p-6 rounded-xl border border-dashed border-slate-200 dark:border-slate-800 text-center space-y-1.5">
                <FileText className="h-6 w-6 mx-auto text-slate-400" />
                <p className="text-sm font-semibold text-slate-700 dark:text-slate-300">
                  No analyzed question papers yet
                </p>
                <p className="text-xs text-slate-500 dark:text-slate-400 max-w-md mx-auto">
                  Upload or select an examination paper above and click &ldquo;Analyze Paper&rdquo; to inspect extracted questions and recurrence trends.
                </p>
              </div>
            ) : (
              <div className="space-y-3">
                {analyses.map((rec) => {
                  const isExpanded = expandedAnalysisId === rec.id;
                  const subjMatch = (config?.subjects || []).find((s) => s.id === rec.subject_id);
                  return (
                    <div
                      key={rec.id}
                      className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/40 overflow-hidden"
                    >
                      <div className="p-3.5 flex flex-wrap items-center justify-between gap-3">
                        <div className="min-w-0 space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-bold text-sm text-slate-900 dark:text-white break-all">
                              {rec.document_name}
                            </span>
                            <Badge
                              variant={rec.extraction_status === 'completed' ? 'success' : 'warning'}
                              size="sm"
                            >
                              {rec.extraction_status === 'completed'
                                ? `${rec.questions_extracted_count} question(s)`
                                : 'Limited text'}
                            </Badge>
                            <Badge variant="secondary" size="sm">
                              {rec.paper_classification.replace(/_/g, ' ')}
                            </Badge>
                            {rec.exam_year && rec.exam_year !== 'unknown' && (
                              <Badge variant="info" size="sm">
                                Year {rec.exam_year}
                              </Badge>
                            )}
                            {subjMatch && (
                              <Badge variant="info" size="sm">
                                {subjMatch.code}
                              </Badge>
                            )}
                          </div>
                          {rec.extraction_note && (
                            <p className="text-xs text-slate-500 dark:text-slate-400">
                              {rec.extraction_note}
                            </p>
                          )}
                        </div>

                        {rec.questions.length > 0 && (
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => setExpandedAnalysisId(isExpanded ? null : rec.id)}
                          >
                            {isExpanded ? (
                              <>
                                <ChevronUp className="h-3.5 w-3.5 mr-1" /> Hide Questions
                              </>
                            ) : (
                              <>
                                <ChevronDown className="h-3.5 w-3.5 mr-1" /> View Questions ({rec.questions.length})
                              </>
                            )}
                          </Button>
                        )}
                      </div>

                      {isExpanded && rec.questions.length > 0 && (
                        <div className="border-t border-slate-200 dark:border-slate-800 p-3.5 space-y-2 bg-white/80 dark:bg-slate-950/40">
                          {rec.questions.map((q) => (
                            <div
                              key={q.id}
                              className="p-2.5 rounded-lg border border-slate-200/80 dark:border-slate-800 text-xs space-y-1"
                            >
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <div className="flex flex-wrap items-center gap-1.5">
                                  <span className="font-bold text-indigo-600 dark:text-indigo-400">
                                    {q.question_number}
                                  </span>
                                  <Badge variant="secondary" size="sm">
                                    {q.topic_label}
                                  </Badge>
                                </div>
                                <div className="flex items-center gap-2 text-[11px] text-slate-500 dark:text-slate-400">
                                  <span>
                                    {q.marks_display && q.marks_display !== 'unknown'
                                      ? `${q.marks_display} marks`
                                      : 'Marks unspecified'}
                                  </span>
                                  <span>• p.{q.source_page || 1}</span>
                                </div>
                              </div>
                              <p className="text-slate-800 dark:text-slate-200 leading-relaxed">
                                {q.question_text}
                              </p>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </Card>

          {recurring && (
            <Card className="p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="font-heading font-bold text-base text-slate-900 dark:text-white leading-snug">
                    Recurring Topics & Repeated Question Evidence ({recurring.total_unique_papers} unique papers)
                  </h3>
                  <p className="text-xs text-slate-500 dark:text-slate-400">{recurring.disclaimer}</p>
                </div>
                <Button variant="outline" size="sm" onClick={exportPastPaperPdf} disabled={recurring.total_unique_papers === 0}>
                  <FileDown className="h-3.5 w-3.5 mr-1" /> Export Past Paper Report PDF
                </Button>
              </div>

              {recurring.limited_evidence_notice && (
                <div className="p-3 rounded-xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900 text-xs text-amber-800 dark:text-amber-300">
                  {recurring.limited_evidence_notice}
                </div>
              )}

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                <div className="space-y-2">
                  <h4 className="text-xs font-bold uppercase text-slate-500">Recurring Academic Topics</h4>
                  {recurring.recurring_topics.length === 0 ? (
                    <p className="text-xs text-slate-400">No recurring topics extracted yet.</p>
                  ) : (
                    recurring.recurring_topics.map((rt, idx) => (
                      <div key={idx} className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 text-xs">
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-slate-900 dark:text-white">{rt.topic_label}</span>
                          <Badge variant="info" size="sm">
                            {rt.appeared_in_papers}/{rt.total_papers} papers
                          </Badge>
                        </div>
                        <p className="text-slate-500 mt-0.5">{rt.evidence_label}</p>
                      </div>
                    ))
                  )}
                </div>

                <div className="space-y-2">
                  <h4 className="text-xs font-bold uppercase text-slate-500">Repeated & Similar Questions</h4>
                  {recurring.repeated_questions.length === 0 ? (
                    <p className="text-xs text-slate-400">Analyze multiple question papers to detect repeated items.</p>
                  ) : (
                    recurring.repeated_questions.map((rq, idx) => (
                      <div key={idx} className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 text-xs space-y-1">
                        <p className="font-semibold text-slate-900 dark:text-white">{rq.question_text}</p>
                        <p className="text-[11px] text-indigo-600 dark:text-indigo-400">{rq.evidence_label}</p>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </Card>
          )}
        </div>
      ) : (
        /* Last-Minute Revision Kit Studio (Module 13) */
        <div className="space-y-5">
          <Card className="p-5 space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 items-end text-xs">
              <div>
                <label className="font-bold text-slate-500 uppercase">Subject</label>
                <select
                  value={kitSubjectId}
                  onChange={(e) => setKitSubjectId(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2"
                >
                  <option value="">All Enrolled Subjects</option>
                  {(config?.subjects || []).map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.code}: {s.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="font-bold text-slate-500 uppercase">Kit Focus</label>
                <select
                  value={kitType}
                  onChange={(e) => setKitType(e.target.value as any)}
                  className="mt-1 w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2"
                >
                  <option value="comprehensive">Comprehensive Revision Kit</option>
                  <option value="formulas">Formula & Theorem Sheet</option>
                  <option value="questions">Short & Long Exam Q&A</option>
                  <option value="checklist">Final Checklist</option>
                </select>
              </div>
              <div>
                <label className="font-bold text-slate-500 uppercase">Language</label>
                <select
                  value={kitLang}
                  onChange={(e) => setKitLang(e.target.value as any)}
                  className="mt-1 w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2"
                >
                  <option value="english">English</option>
                  <option value="hindi">Hindi (हिन्दी)</option>
                  <option value="nepali">Nepali (नेपाली)</option>
                </select>
              </div>
              <label className="flex items-center gap-2 pb-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={saveToNotes}
                  onChange={(e) => setSaveToNotes(e.target.checked)}
                />
                <span>Save to Academic Notebook</span>
              </label>
              <Button variant="primary" size="md" onClick={handleGenerateKit} isLoading={generatingKit}>
                Generate Revision Kit
              </Button>
            </div>
          </Card>

          {activeKit && (
            <Card className="p-6 space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="font-heading font-bold text-lg text-slate-900 dark:text-white">{activeKit.title}</h3>
                  <p className="text-xs text-slate-500">
                    Language: {activeKit.language} • {activeKit.saved_note_id ? 'Saved in Academic Notebook' : 'Unsaved draft'}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button variant="outline" size="sm" onClick={() => exportSurvivalPdf('formula_sheet', activeKit.id)}>
                    <FileDown className="h-3.5 w-3.5 mr-1" /> Formula PDF
                  </Button>
                  <Button variant="outline" size="sm" onClick={() => exportSurvivalPdf('practice_questions', activeKit.id)}>
                    <FileDown className="h-3.5 w-3.5 mr-1" /> Practice Q&A PDF
                  </Button>
                  <Button variant="primary" size="sm" onClick={() => exportSurvivalPdf('revision_kit', activeKit.id)}>
                    <FileDown className="h-3.5 w-3.5 mr-1" /> Full Kit PDF
                  </Button>
                </div>
              </div>

              <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/40">
                <AcademicMarkdownRenderer content={activeKit.summary_markdown} />
              </div>

              {activeKit.formulas.length > 0 && (
                <div className="space-y-2">
                  <h4 className="text-xs font-bold uppercase text-slate-500">Key Formulas</h4>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {activeKit.formulas.map((f, idx) => (
                      <div key={idx} className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 text-xs">
                        <p className="font-bold text-slate-900 dark:text-white">{f.name}</p>
                        <code className="block mt-1 text-indigo-600 dark:text-indigo-400">{f.latex_formula}</code>
                        {f.variables && <p className="text-[11px] text-slate-500 mt-1">{f.variables}</p>}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {activeKit.diagrams && activeKit.diagrams.length > 0 && (
                <div className="space-y-3">
                  <h4 className="text-xs font-bold uppercase text-slate-500">Concept Diagrams</h4>
                  {activeKit.diagrams.map((d, idx) => (
                    <MermaidDiagramViewer
                      key={idx}
                      syntax={d.mermaid_code || ''}
                      title={d.title || 'Revision Concept Diagram'}
                    />
                  ))}
                </div>
              )}

              {activeKit.checklist.length > 0 && (
                <div className="space-y-2">
                  <h4 className="text-xs font-bold uppercase text-slate-500">Final Revision Checklist</h4>
                  <div className="space-y-1.5">
                    {activeKit.checklist.map((c, idx) => (
                      <div key={idx} className="flex items-center gap-2 text-xs text-slate-700 dark:text-slate-300">
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500 shrink-0" />
                        <span>{c.item}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </Card>
          )}
        </div>
      )}
    </div>
  );
};
