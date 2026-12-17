import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Mic,
  MicOff,
  Volume2,
  VolumeX,
  Pause,
  Play,
  Send,
  SkipForward,
  FileDown,
  Sparkles,
  CheckCircle2,
  AlertCircle,
  Loader2,
  GraduationCap,
  FolderGit2,
  Square,
  Clock,
  Archive,
  Trash2,
  RotateCcw,
  BookOpen,
  Layers,
  CalendarPlus,
  MessageSquare,
  Eye,
  Upload,
  XCircle,
} from 'lucide-react';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import {
  assessmentsApi,
  DifficultyLevel,
  ExaminerStyle,
  VivaMode,
  VivaSessionData,
} from '../api/assessments';
import { subjectsApi, SubjectData, TopicData, UnitData } from '../api/subjects';
import { documentsApi, DocumentData } from '../api/documents';
import { learningApi } from '../api/learning';
import { profileApi } from '../api/profile';
import { useToast } from '../context/ToastContext';

interface AiVivaPageProps {
  onNavigate?: (page: string) => void;
}

const ACTIVE_VIVA_STORAGE_KEY = 'studyorbit_active_viva_id';

const VOICE_PRIVACY_DISCLOSURE =
  'StudyOrbit does not store raw audio by default. Browser speech recognition may use an external speech processing service. You can review and edit your transcript before submitting your answer.';

const EXAMINER_STYLES: Array<{ id: ExaminerStyle; label: string; desc: string }> = [
  { id: 'standard_university', label: 'Standard University', desc: 'Balanced definitions, derivations & examples' },
  { id: 'friendly_professor', label: 'Friendly Professor', desc: 'Encouraging framing while checking intuition' },
  { id: 'strict_academic', label: 'Strict Academic', desc: 'Formal invariants, precision & edge cases' },
  { id: 'conceptual_interviewer', label: 'Technical Interviewer', desc: 'Design trade-offs & architectural reasoning' },
  { id: 'project_viva_examiner', label: 'Project Jury Examiner', desc: 'Project defense: problem, architecture, DB & testing' },
];

const SPEECH_LANG_MAP: Record<string, string> = {
  en: 'en-US',
  hi: 'hi-IN',
  ne: 'ne-NP',
};

function getSpeechRecognitionCtor(): any {
  if (typeof window === 'undefined') return null;
  return (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition || null;
}

function truncateFilename(name: string, maxLen = 38): string {
  if (!name || name.length <= maxLen) return name;
  const dot = name.lastIndexOf('.');
  const ext = dot > 0 && name.length - dot <= 8 ? name.slice(dot) : '';
  const keepStart = Math.max(12, maxLen - ext.length - 5);
  return `${name.slice(0, keepStart)}...${ext}`;
}

function formatDurationClock(totalSeconds: number | null | undefined): string {
  if (totalSeconds === null || totalSeconds === undefined || totalSeconds < 0) return '--:--';
  const mins = Math.floor(totalSeconds / 60);
  const secs = Math.floor(totalSeconds % 60);
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

function formatDisplayDate(iso?: string | null): string {
  if (!iso) return '';
  try {
    return new Date(iso).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
  } catch {
    return iso.slice(0, 10);
  }
}

function getStatusBadgeVariant(status: string): 'success' | 'warning' | 'info' | 'destructive' | 'outline' {
  const s = (status || '').toLowerCase();
  if (s === 'completed') return 'success';
  if (s === 'paused') return 'warning';
  if (s === 'expired') return 'destructive';
  if (s === 'in_progress') return 'info';
  return 'outline';
}

function getStatusLabel(session: VivaSessionData): string {
  if (session.display_status) return session.display_status;
  const s = (session.status || '').toLowerCase();
  if (s === 'in_progress') return 'In Progress';
  if (s === 'paused') return 'Paused';
  if (s === 'completed') return 'Completed';
  if (s === 'expired') return 'Expired';
  if (s === 'cancelled') return 'Cancelled';
  if (s === 'archived') return 'Archived';
  return session.status;
}

export const AiVivaPage: React.FC<AiVivaPageProps> = ({ onNavigate }) => {
  const { showToast } = useToast();
  const [subjects, setSubjects] = useState<SubjectData[]>([]);
  const [documents, setDocuments] = useState<DocumentData[]>([]);
  const [sessions, setSessions] = useState<VivaSessionData[]>([]);
  const [includeArchived, setIncludeArchived] = useState(false);
  const [activeSession, setActiveSession] = useState<VivaSessionData | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [loadingPhase, setLoadingPhase] = useState<
    null | 'starting' | 'evaluating' | 'finalizing' | 'note' | 'flashcards'
  >(null);
  const [vivaEvalStep, setVivaEvalStep] = useState<'evaluating' | 'followup'>('evaluating');

  useEffect(() => {
    if (loadingPhase !== 'evaluating') {
      setVivaEvalStep('evaluating');
      return;
    }
    const timer = setTimeout(() => setVivaEvalStep('followup'), 1000);
    return () => clearTimeout(timer);
  }, [loadingPhase]);

  // Setup configuration + Cascading Academic Controls (Subject -> Unit -> Topic -> Document)
  const [vivaMode, setVivaMode] = useState<VivaMode>('subject');
  const [examinerStyle, setExaminerStyle] = useState<ExaminerStyle>('standard_university');
  const [subjectId, setSubjectId] = useState<number | ''>('');
  const [unitId, setUnitId] = useState<number | ''>('');
  const [topicId, setTopicId] = useState<number | ''>('');
  const [documentId, setDocumentId] = useState<number | ''>('');
  const [difficulty, setDifficulty] = useState<Exclude<DifficultyLevel, 'adaptive'>>('medium');
  const [language, setLanguage] = useState<'en' | 'hi' | 'ne'>('en');
  const [targetTurnsInput, setTargetTurnsInput] = useState<string>('5');
  const [durationMinutesInput, setDurationMinutesInput] = useState<string>('15');
  const [customTitle, setCustomTitle] = useState('');
  const [launchError, setLaunchError] = useState<{ message: string; code?: string } | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);
  const pendingClientReqIdRef = useRef<string | null>(null);

  // Honest browser speech capability state
  const sttSupported = useMemo(() => Boolean(getSpeechRecognitionCtor()), []);
  const ttsSupported = useMemo(
    () => typeof window !== 'undefined' && 'speechSynthesis' in window,
    []
  );
  const [voiceModeWanted, setVoiceModeWanted] = useState<boolean>(false);
  const [ttsMuted, setTtsMuted] = useState<boolean>(false);
  const [isListening, setIsListening] = useState<boolean>(false);
  const [sttError, setSttError] = useState<string | null>(null);
  const recognitionRef = useRef<any>(null);

  // Live countdown synced from server remaining_seconds / server_expires_at
  const [liveRemainingSeconds, setLiveRemainingSeconds] = useState<number | null>(null);

  // Active response composer + Report quick-action state
  const [answerText, setAnswerText] = useState('');
  const [capturedViaVoice, setCapturedViaVoice] = useState(false);
  const [rawTranscript, setRawTranscript] = useState('');
  const [createdStudyAssetBanner, setCreatedStudyAssetBanner] = useState<{
    kind: 'note' | 'flashcards';
    title: string;
  } | null>(null);

  const selectedSubject = useMemo(
    () => subjects.find((s) => s.id === Number(subjectId)) || null,
    [subjects, subjectId]
  );

  const availableUnits: UnitData[] = useMemo(
    () => selectedSubject?.units || [],
    [selectedSubject]
  );

  const availableTopics: TopicData[] = useMemo(() => {
    if (!selectedSubject) return [];
    if (unitId) {
      return availableUnits.find((u) => u.id === Number(unitId))?.topics || [];
    }
    return availableUnits.flatMap((u) => u.topics || []);
  }, [selectedSubject, availableUnits, unitId]);

  const selectedDocument = useMemo(
    () => documents.find((d) => d.id === Number(documentId)) || null,
    [documents, documentId]
  );

  const setAndPersistActiveSession = (session: VivaSessionData | null) => {
    setActiveSession(session);
    try {
      if (session && session.id) {
        sessionStorage.setItem(ACTIVE_VIVA_STORAGE_KEY, String(session.id));
      } else {
        sessionStorage.removeItem(ACTIVE_VIVA_STORAGE_KEY);
      }
    } catch {
      // ignore storage failure
    }
  };

  const refreshSessionsList = async (showArch = includeArchived) => {
    const sessList = await assessmentsApi.listVivaSessions(showArch).catch(() => []);
    setSessions(sessList);
    return sessList;
  };

  const loadInitial = async () => {
    setLoading(true);
    try {
      const [subs, docs, sessList, prof] = await Promise.all([
        subjectsApi.getSubjects().catch(() => []),
        documentsApi.getDocuments().catch(() => []),
        assessmentsApi.listVivaSessions(includeArchived).catch(() => []),
        profileApi.getProfile().catch(() => null),
      ]);
      setSubjects(subs);
      setDocuments(docs);
      setSessions(sessList);

      // Apply student default language/difficulty from profile gently when unconfigured
      if (prof) {
        if (prof.preferred_language === 'hi' || prof.preferred_language === 'ne' || prof.preferred_language === 'en') {
          setLanguage(prof.preferred_language);
        }
        if (prof.topic_difficulty_preference === 'foundational') setDifficulty('easy');
        else if (prof.topic_difficulty_preference === 'rigorous') setDifficulty('hard');
      }

      // Restore active viva session across browser refresh
      try {
        const savedIdRaw = sessionStorage.getItem(ACTIVE_VIVA_STORAGE_KEY);
        if (savedIdRaw) {
          const savedId = Number(savedIdRaw);
          if (Number.isInteger(savedId) && savedId > 0) {
            const hydrated = await assessmentsApi.getVivaSession(savedId).catch(() => null);
            if (hydrated) {
              setActiveSession(hydrated);
            } else {
              sessionStorage.removeItem(ACTIVE_VIVA_STORAGE_KEY);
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
    void loadInitial();
    return () => {
      if (recognitionRef.current) {
        try {
          recognitionRef.current.stop();
        } catch {
          // ignore
        }
      }
      if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
        window.speechSynthesis.cancel();
      }
    };
  }, []);

  useEffect(() => {
    if (!loading) {
      void refreshSessionsList(includeArchived);
    }
  }, [includeArchived]);

  // Synchronize live countdown timer from server state
  useEffect(() => {
    if (!activeSession) {
      setLiveRemainingSeconds(null);
      return;
    }
    if (
      activeSession.status === 'completed' ||
      activeSession.status === 'expired' ||
      activeSession.status === 'cancelled' ||
      activeSession.status === 'archived'
    ) {
      setLiveRemainingSeconds(0);
      return;
    }

    const computeRemaining = (): number | null => {
      if (activeSession.server_expires_at) {
        const diff = Math.floor(
          (new Date(activeSession.server_expires_at).getTime() - Date.now()) / 1000
        );
        return Math.max(0, diff);
      }
      if (typeof activeSession.remaining_seconds === 'number') {
        return Math.max(0, activeSession.remaining_seconds);
      }
      return null;
    };

    setLiveRemainingSeconds(computeRemaining());
    if (activeSession.status === 'paused') {
      return;
    }

    const timerId = window.setInterval(() => {
      setLiveRemainingSeconds((prev) => {
        if (prev === null) return computeRemaining();
        if (prev <= 1) {
          // Sync expiration state cleanly with server
          void assessmentsApi.getVivaSession(activeSession.id).then((fresh) => {
            setActiveSession(fresh);
            setSessions((curr) => curr.map((s) => (s.id === fresh.id ? fresh : s)));
          });
          return 0;
        }
        return prev - 1;
      });
    }, 1000);

    return () => window.clearInterval(timerId);
  }, [activeSession?.id, activeSession?.status, activeSession?.server_expires_at]);

  const currentPendingTurn = useMemo(() => {
    if (!activeSession) return null;
    return activeSession.turns.find((t) => !t.student_answer_text && !t.is_skipped) || null;
  }, [activeSession]);

  const speakQuestion = (text: string) => {
    if (!ttsSupported || ttsMuted || !text.trim()) return;
    try {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(text);
      utter.lang = SPEECH_LANG_MAP[activeSession?.language || language] || 'en-US';
      window.speechSynthesis.speak(utter);
    } catch {
      // ignore client synthesis failure
    }
  };

  const startVoiceCapture = () => {
    setSttError(null);
    const Ctor = getSpeechRecognitionCtor();
    if (!Ctor) {
      setSttError('Browser SpeechRecognition API is unavailable here. Please type your response below.');
      setIsListening(false);
      return;
    }
    try {
      const rec = new Ctor();
      rec.lang = SPEECH_LANG_MAP[activeSession?.language || language] || 'en-US';
      rec.interimResults = true;
      rec.continuous = true;
      rec.onresult = (event: any) => {
        let transcript = '';
        for (let i = 0; i < event.results.length; i++) {
          transcript += event.results[i][0].transcript + ' ';
        }
        const trimmed = transcript.trim();
        setCapturedViaVoice(true);
        setRawTranscript(trimmed);
        setAnswerText(trimmed);
      };
      rec.onerror = (event: any) => {
        setIsListening(false);
        setSttError(
          `Microphone capture paused (${event?.error || 'permission/network issue'}). You can continue typing or edit below.`
        );
      };
      rec.onend = () => {
        setIsListening(false);
      };
      recognitionRef.current = rec;
      rec.start();
      setIsListening(true);
    } catch {
      setIsListening(false);
      setSttError('Could not start microphone recognition. Written text mode stays active.');
    }
  };

  const stopVoiceCapture = () => {
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        // ignore
      }
    }
    setIsListening(false);
  };

  const handleSubjectChange = (val: string) => {
    setSubjectId(val ? Number(val) : '');
    setUnitId('');
    setTopicId('');
  };

  const handleUnitChange = (val: string) => {
    setUnitId(val ? Number(val) : '');
    setTopicId('');
  };

  const launchVivaRequest = async (isRetry = false) => {
    setLaunchError(null);
    const parsedTurns = Number(targetTurnsInput);
    const parsedDuration = Number(durationMinutesInput);

    if (!Number.isInteger(parsedTurns) || parsedTurns < 2 || parsedTurns > 15) {
      const msg = 'Question count must be a whole number between 2 and 15.';
      setLaunchError({ message: msg, code: 'INVALID_VIVA_CONFIG' });
      showToast('warning', 'Invalid Question Count', msg);
      return;
    }
    if (!Number.isInteger(parsedDuration) || parsedDuration < 5 || parsedDuration > 60) {
      const msg = 'Session duration must be between 5 and 60 minutes.';
      setLaunchError({ message: msg, code: 'INVALID_VIVA_CONFIG' });
      showToast('warning', 'Invalid Duration', msg);
      return;
    }
    if (vivaMode === 'project_viva' && !documentId) {
      const msg = 'Please select an uploaded project report or synopsis document to launch a Final-Year Project Viva.';
      setLaunchError({ message: msg, code: 'PROJECT_DOCUMENT_REQUIRED' });
      showToast('warning', 'Project Document Required', msg);
      return;
    }
    if (
      selectedDocument &&
      (selectedDocument.status === 'failed' || selectedDocument.extracted_char_count === 0)
    ) {
      const msg = `Selected document "${selectedDocument.filename}" has no readable extracted text. Upload or re-process a readable PDF, DOCX, or TXT file first.`;
      setLaunchError({ message: msg, code: 'DOCUMENT_NO_EXTRACTED_TEXT' });
      showToast('warning', 'Document Text Unavailable', msg);
      return;
    }

    if (!isRetry || !pendingClientReqIdRef.current) {
      pendingClientReqIdRef.current =
        typeof crypto !== 'undefined' && crypto.randomUUID
          ? crypto.randomUUID()
          : `viva-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    }

    setSubmitting(true);
    setLoadingPhase('starting');
    try {
      const useVoice = voiceModeWanted && sttSupported;
      const created = await assessmentsApi.startVivaSession({
        title: customTitle.trim() || undefined,
        viva_mode: vivaMode,
        subject_id: subjectId ? Number(subjectId) : null,
        unit_id: unitId ? Number(unitId) : null,
        topic_id: topicId ? Number(topicId) : null,
        document_id: documentId ? Number(documentId) : null,
        examiner_style:
          vivaMode === 'project_viva' && examinerStyle === 'standard_university'
            ? 'project_viva_examiner'
            : examinerStyle,
        difficulty,
        language,
        target_question_count: parsedTurns,
        duration_minutes: parsedDuration,
        voice_mode_enabled: useVoice,
        voice_provider_info: useVoice
          ? 'Browser Web Speech API (Client STT/TTS + Editable Transcript)'
          : 'Written Text Oral Mode',
        client_request_id: pendingClientReqIdRef.current || undefined,
      });
      pendingClientReqIdRef.current = null;
      setLaunchError(null);
      setCreatedStudyAssetBanner(null);
      setAndPersistActiveSession(created);
      setAnswerText('');
      setCapturedViaVoice(false);
      setRawTranscript('');
      setSessions((prev) =>
        prev.some((s) => s.id === created.id)
          ? prev.map((s) => (s.id === created.id ? created : s))
          : [created, ...prev]
      );
      const firstQ = created.turns[0]?.question_text;
      if (useVoice && firstQ) {
        speakQuestion(firstQ);
      }
    } catch (err: any) {
      const msg = err?.message || 'Could not start AI Viva session.';
      const code = err?.code;
      setLaunchError({ message: msg, code });
      showToast('error', 'Viva Launch Failed', msg);
    } finally {
      setSubmitting(false);
      setLoadingPhase(null);
    }
  };

  const handleStartViva = async (e: React.FormEvent) => {
    e.preventDefault();
    await launchVivaRequest(false);
  };

  const handleSubmitAnswer = async (skip = false) => {
    if (!activeSession || !currentPendingTurn) return;
    if (!skip && !answerText.trim()) {
      showToast('warning', 'Answer Required', 'Record a voice transcript or enter a written explanation.');
      return;
    }
    if (isListening) stopVoiceCapture();
    setSubmitting(true);
    setLoadingPhase('evaluating');
    try {
      const edited = capturedViaVoice && answerText.trim() !== rawTranscript.trim();
      const updated = await assessmentsApi.submitVivaAnswer(activeSession.id, {
        turn_id: currentPendingTurn.id,
        answer_text: skip ? '' : answerText.trim(),
        input_mode: capturedViaVoice && !skip ? 'voice_transcript' : 'text',
        was_transcript_edited: edited,
        is_skipped: skip,
      });
      setActiveSession(updated);
      setAnswerText('');
      setCapturedViaVoice(false);
      setRawTranscript('');
      setSessions((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
      const nextTurn = updated.turns.find((t) => !t.student_answer_text && !t.is_skipped);
      if (updated.voice_mode_enabled && nextTurn?.question_text) {
        speakQuestion(nextTurn.question_text);
      }
      if (updated.status === 'completed') {
        showToast('success', 'Viva Completed', 'AI Examiner generated your oral evaluation report.');
      }
    } catch (err: any) {
      showToast('error', 'Submission Failed', err?.message || 'Could not evaluate viva answer.');
    } finally {
      setSubmitting(false);
      setLoadingPhase(null);
    }
  };

  const handlePauseResume = async () => {
    if (!activeSession) return;
    if (isListening) stopVoiceCapture();
    try {
      const updated =
        activeSession.status === 'paused'
          ? await assessmentsApi.resumeVivaSession(activeSession.id)
          : await assessmentsApi.pauseVivaSession(activeSession.id);
      setActiveSession(updated);
      setSessions((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
    } catch (err: any) {
      showToast('error', 'State Change Failed', err?.message || 'Could not update viva session.');
    }
  };

  const handleCompleteEarly = async () => {
    if (!activeSession) return;
    if (isListening) stopVoiceCapture();
    setSubmitting(true);
    setLoadingPhase('finalizing');
    try {
      const updated = await assessmentsApi.completeVivaSession(activeSession.id);
      setActiveSession(updated);
      setSessions((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
      showToast('success', 'Viva Finalized', 'Generated AI-estimated oral performance report.');
    } catch (err: any) {
      showToast('error', 'Finalize Error', err?.message || 'Could not finalize viva.');
    } finally {
      setSubmitting(false);
      setLoadingPhase(null);
    }
  };

  const handleCancelSession = async (sessionId: number) => {
    try {
      const updated = await assessmentsApi.cancelVivaSession(sessionId);
      if (activeSession?.id === sessionId) {
        setActiveSession(updated);
      }
      setSessions((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
      showToast('info', 'Session Cancelled', 'Viva session ended without further evaluation.');
    } catch (err: any) {
      showToast('error', 'Cancel Failed', err?.message || 'Could not cancel viva session.');
    }
  };

  const handleArchiveSession = async (sessionId: number) => {
    try {
      await assessmentsApi.archiveVivaSession(sessionId);
      if (activeSession?.id === sessionId) {
        setAndPersistActiveSession(null);
      }
      await refreshSessionsList(includeArchived);
      showToast('info', 'Viva Archived', 'Session moved out of active viva history.');
    } catch (err: any) {
      showToast('error', 'Archive Failed', err?.message || 'Could not archive viva session.');
    }
  };

  const handleDeleteSession = async (sessionId: number) => {
    try {
      await assessmentsApi.deleteVivaSession(sessionId, true);
      setConfirmDeleteId(null);
      if (activeSession?.id === sessionId) {
        setAndPersistActiveSession(null);
      }
      setSessions((prev) => prev.filter((s) => s.id !== sessionId));
      showToast('success', 'Session Removed', 'Incomplete viva record deleted.');
    } catch (err: any) {
      showToast('error', 'Cannot Delete Viva', err?.message || 'Completed viva sessions are preserved for academic history.');
    }
  };

  const handlePrefillSetupFromSession = (s: VivaSessionData) => {
    setVivaMode((s.viva_mode as VivaMode) || 'subject');
    setExaminerStyle((s.examiner_style as ExaminerStyle) || 'standard_university');
    setSubjectId(s.subject_id || '');
    setUnitId(s.unit_id || '');
    setTopicId(s.topic_id || '');
    setDocumentId(s.document_id || '');
    setDifficulty((s.difficulty as Exclude<DifficultyLevel, 'adaptive'>) || 'medium');
    setLanguage((s.language as 'en' | 'hi' | 'ne') || 'en');
    setTargetTurnsInput(String(s.target_question_count || 5));
    setDurationMinutesInput(String(s.duration_minutes || 15));
    setCustomTitle('');
    setCreatedStudyAssetBanner(null);
    setAndPersistActiveSession(null);
  };

  // Phase 7 & Phase 6 Report Action Reuse (Sections 6 & 14)
  const handleExplainWithTutor = (session: VivaSessionData) => {
    const missing = Array.isArray(session.final_report_json?.missing_concepts)
      ? session.final_report_json.missing_concepts
      : [];
    const promptText = `I just finished "${session.title}" (${session.viva_mode.replace('_', ' ')}). My AI-estimated score was ${session.overall_ai_estimated_score}/${session.max_score}. ${
      missing.length > 0
        ? `Please explain these concepts clearly with examples: ${missing.slice(0, 5).join(', ')}.`
        : 'Please review the core concepts and help me strengthen my oral defense.'
    }`;
    try {
      sessionStorage.setItem('studyorbit_tutor_prefill_prompt', promptText);
    } catch {
      // ignore
    }
    if (onNavigate) onNavigate('tutor');
  };

  const handleGenerateVivaNotes = async (session: VivaSessionData) => {
    setSubmitting(true);
    setLoadingPhase('note');
    try {
      const missing = Array.isArray(session.final_report_json?.missing_concepts)
        ? session.final_report_json.missing_concepts
        : [];
      const customFocus =
        missing.length > 0
          ? `${session.title}: ${missing.slice(0, 4).join(', ')}`
          : session.title;
      const note = await learningApi.generateNote({
        note_type: 'short_revision',
        subject_id: session.subject_id || null,
        unit_id: session.unit_id || null,
        topic_id: session.topic_id || null,
        document_id: session.document_id || null,
        custom_topic: customFocus,
        language: (session.language as any) || 'en',
        note_length: 'standard',
        save_to_notebook: true,
      });
      setCreatedStudyAssetBanner({ kind: 'note', title: note.title });
      showToast('success', 'Revision Notes Generated', `Saved "${note.title}" to Notes & Flashcards Studio.`);
    } catch (err: any) {
      showToast('error', 'Note Generation Failed', err?.message || 'Could not generate revision notes.');
    } finally {
      setSubmitting(false);
      setLoadingPhase(null);
    }
  };

  const handleGenerateVivaFlashcards = async (session: VivaSessionData) => {
    setSubmitting(true);
    setLoadingPhase('flashcards');
    try {
      const deck = await learningApi.generateFlashcards({
        deck_title: `${session.title} Revision Cards`,
        subject_id: session.subject_id || null,
        unit_id: session.unit_id || null,
        document_id: session.document_id || null,
        count: 6,
        language: (session.language as any) || 'en',
      });
      setCreatedStudyAssetBanner({ kind: 'flashcards', title: deck.title });
      showToast('success', 'Flashcards Created', `Generated deck "${deck.title}" in Notes & Flashcards Studio.`);
    } catch (err: any) {
      showToast('error', 'Flashcard Error', err?.message || 'Could not generate flashcards.');
    } finally {
      setSubmitting(false);
      setLoadingPhase(null);
    }
  };

  const handleRecommendRevision = (session: VivaSessionData) => {
    try {
      const missing = Array.isArray(session.final_report_json?.missing_concepts)
        ? session.final_report_json.missing_concepts
        : [];
      sessionStorage.setItem(
        'studyorbit_planner_suggested_topic',
        JSON.stringify({
          title: `Revise: ${missing.slice(0, 2).join(', ') || session.title}`,
          subject_id: session.subject_id || null,
          source: 'viva_report',
        })
      );
    } catch {
      // ignore
    }
    showToast('info', 'Opening Study Planner', 'Schedule a revision block for the viva topics that need practice.');
    if (onNavigate) onNavigate('planner');
  };

  // ============================================================================
  // Active / Completed Viva Room View
  // ============================================================================
  if (activeSession) {
    const isEnded =
      activeSession.status === 'completed' ||
      activeSession.status === 'expired' ||
      activeSession.status === 'cancelled';
    const isPaused = activeSession.status === 'paused';
    const rep = activeSession.final_report_json || {};
    const answeredCount = activeSession.questions_answered ?? activeSession.turns.filter((t) => Boolean(t.student_answer_text)).length;

    return (
      <div className="max-w-5xl mx-auto pt-1 pb-6 space-y-5 scroll-mt-20 animate-in fade-in duration-200">
        {/* Session Header */}
        <Card className="p-4 flex flex-wrap items-center justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant={getStatusBadgeVariant(activeSession.status)} size="sm">
                {getStatusLabel(activeSession)}
              </Badge>
              <Badge variant="outline" size="sm">
                {activeSession.viva_mode === 'project_viva' ? 'Project Viva' : 'Subject Viva'}
              </Badge>
              {activeSession.subject_name && (
                <Badge variant="outline" size="sm">
                  {activeSession.subject_name}
                </Badge>
              )}
              <Badge variant="outline" size="sm">
                {activeSession.examiner_style.replace(/_/g, ' ')}
              </Badge>
              <Badge variant="outline" size="sm">
                Language: {activeSession.language.toUpperCase()}
              </Badge>
              {!isEnded && (
                <span
                  data-testid="viva-countdown-timer"
                  className="inline-flex items-center gap-1 px-2 py-0.5 rounded-lg bg-indigo-50 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-300 text-xs font-mono font-bold"
                >
                  <Clock className="h-3.5 w-3.5" />
                  {isPaused ? 'Paused' : formatDurationClock(liveRemainingSeconds)}
                </span>
              )}
            </div>
            <h2 className="font-heading font-bold text-lg text-slate-900 dark:text-white mt-1.5 break-words">
              {activeSession.title}
            </h2>
            {activeSession.document_filename && (
              <p className="text-[11px] text-slate-500 mt-0.5">
                Grounded Document: {activeSession.document_filename}
              </p>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {ttsSupported && (
              <Button variant="ghost" size="sm" onClick={() => setTtsMuted((m) => !m)}>
                {ttsMuted ? <VolumeX className="h-4 w-4 mr-1" /> : <Volume2 className="h-4 w-4 mr-1" />}
                {ttsMuted ? 'Unmute Voice' : 'Mute Voice'}
              </Button>
            )}
            {!isEnded && (
              <>
                <Button variant="secondary" size="sm" onClick={handlePauseResume}>
                  {isPaused ? <Play className="h-3.5 w-3.5 mr-1" /> : <Pause className="h-3.5 w-3.5 mr-1" />}
                  {isPaused ? 'Resume' : 'Pause'}
                </Button>
                <Button variant="primary" size="sm" onClick={handleCompleteEarly} disabled={submitting}>
                  {loadingPhase === 'finalizing' ? 'Finalizing Report...' : 'End & Generate Report'}
                </Button>
              </>
            )}
            <Button
              variant="secondary"
              size="sm"
              onClick={() => assessmentsApi.exportArtifact('viva_sheet', activeSession.id, 'pdf')}
            >
              <FileDown className="h-3.5 w-3.5 mr-1" /> Viva Sheet PDF
            </Button>
            {isEnded && (
              <Button
                variant="primary"
                size="sm"
                onClick={() => assessmentsApi.exportArtifact('viva_report', activeSession.id, 'pdf')}
              >
                <FileDown className="h-3.5 w-3.5 mr-1" /> Report PDF
              </Button>
            )}
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                if (isListening) stopVoiceCapture();
                setAndPersistActiveSession(null);
              }}
            >
              Back
            </Button>
          </div>
        </Card>

        {/* Honest Capability & Practice Privacy Disclaimer */}
        <div className="px-3.5 py-2.5 rounded-xl bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-[11px] text-slate-600 dark:text-slate-400 flex flex-wrap items-center justify-between gap-2">
          <span>
            {VOICE_PRIVACY_DISCLOSURE} Oral scores reflect AI-Estimated Practice Evaluation of conceptual accuracy only.
          </span>
          <span className="font-medium">Input: {activeSession.voice_provider_info}</span>
        </div>

        {/* Final Performance Report Summary & Next Study Actions */}
        {isEnded && (
          <Card className="p-5 border-emerald-200 dark:border-emerald-900 bg-emerald-50/40 dark:bg-emerald-950/20 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="font-heading font-bold text-base text-slate-900 dark:text-white flex items-center gap-2">
                  <CheckCircle2 className="h-5 w-5 text-emerald-500" />
                  Viva Performance Report (AI-Estimated Practice Evaluation)
                </h3>
                <p className="text-xs text-slate-600 dark:text-slate-300 mt-0.5">
                  {rep.summary_feedback || 'Oral examination summary across recorded viva turns.'}
                </p>
                <p className="text-[11px] text-slate-500 mt-1">
                  Answered {answeredCount} of {activeSession.target_question_count} prompts •{' '}
                  {activeSession.score_status === 'not_evaluated'
                    ? 'Not evaluated yet'
                    : `${rep.percentage ?? 0}% overall estimate`}
                </p>
              </div>
              <div className="text-right">
                {activeSession.score_status === 'not_evaluated' ? (
                  <Badge variant="outline" size="sm">Not evaluated yet</Badge>
                ) : (
                  <>
                    <p className="text-2xl font-extrabold text-emerald-600 dark:text-emerald-400">
                      {activeSession.overall_ai_estimated_score} / {activeSession.max_score}
                    </p>
                    <p className="text-[11px] text-slate-500">{rep.percentage || 0}% overall estimate</p>
                  </>
                )}
              </div>
            </div>

            {Array.isArray(rep.missing_concepts) && rep.missing_concepts.length > 0 && (
              <div className="text-xs">
                <p className="font-semibold text-rose-600 dark:text-rose-400 mb-1">
                  Concepts to Revisit:
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {rep.missing_concepts.map((c: string, i: number) => (
                    <Badge key={i} variant="destructive" size="sm">
                      {c}
                    </Badge>
                  ))}
                </div>
              </div>
            )}

            {/* Real Report Next-Step Actions */}
            <div className="pt-2 border-t border-emerald-200/70 dark:border-emerald-900/50 flex flex-wrap gap-2">
              <Button
                variant="secondary"
                size="sm"
                onClick={() => document.getElementById('viva-transcript-turns')?.scrollIntoView({ behavior: 'smooth' })}
              >
                <Eye className="h-3.5 w-3.5 mr-1" /> Review Answers
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => handleExplainWithTutor(activeSession)}
              >
                <MessageSquare className="h-3.5 w-3.5 mr-1" /> Explain with AI Tutor
              </Button>
              <Button
                variant="secondary"
                size="sm"
                disabled={submitting}
                onClick={() => void handleGenerateVivaNotes(activeSession)}
              >
                <BookOpen className="h-3.5 w-3.5 mr-1" />
                {loadingPhase === 'note' ? 'Generating Notes...' : 'Generate Revision Notes'}
              </Button>
              <Button
                variant="secondary"
                size="sm"
                disabled={submitting}
                onClick={() => void handleGenerateVivaFlashcards(activeSession)}
              >
                <Layers className="h-3.5 w-3.5 mr-1" />
                {loadingPhase === 'flashcards' ? 'Creating Cards...' : 'Create Flashcards'}
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => handleRecommendRevision(activeSession)}
              >
                <CalendarPlus className="h-3.5 w-3.5 mr-1" /> Recommend Revision Session
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => assessmentsApi.exportArtifact('viva_report', activeSession.id, 'pdf')}
              >
                <FileDown className="h-3.5 w-3.5 mr-1" /> Download Viva Report PDF
              </Button>
              <Button
                variant="primary"
                size="sm"
                onClick={() => handlePrefillSetupFromSession(activeSession)}
              >
                <RotateCcw className="h-3.5 w-3.5 mr-1" /> Start Another Viva
              </Button>
            </div>

            {createdStudyAssetBanner && (
              <div className="p-3 rounded-xl bg-white/80 dark:bg-slate-900 border border-emerald-200 dark:border-emerald-800 flex flex-wrap items-center justify-between gap-2 text-xs">
                <span>
                  Saved {createdStudyAssetBanner.kind === 'note' ? 'Revision Note' : 'Flashcard Deck'}:{' '}
                  <strong>{createdStudyAssetBanner.title}</strong>
                </span>
                {onNavigate && (
                  <Button variant="primary" size="sm" onClick={() => onNavigate('learning-studio')}>
                    Open Notes & Flashcards
                  </Button>
                )}
              </div>
            )}
          </Card>
        )}

        {/* Turn Transcript Dialogue */}
        <div id="viva-transcript-turns" className="space-y-4">
          {activeSession.turns.map((turn) => {
            const isActiveTurn = !isEnded && currentPendingTurn?.id === turn.id;
            return (
              <Card
                key={turn.id}
                className={`p-5 space-y-3 ${
                  isActiveTurn ? 'border-indigo-400 dark:border-indigo-700 ring-1 ring-indigo-500/20' : ''
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-bold px-2.5 py-0.5 rounded-lg bg-indigo-50 dark:bg-indigo-950 text-indigo-700 dark:text-indigo-300">
                      Turn {turn.turn_number} / {activeSession.target_question_count}
                    </span>
                    <Badge variant="outline" size="sm">
                      {turn.question_focus}
                    </Badge>
                  </div>
                  <div className="flex items-center gap-2">
                    {ttsSupported && (
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => speakQuestion(turn.question_text)}
                      >
                        <Volume2 className="h-3.5 w-3.5 mr-1" /> Replay
                      </Button>
                    )}
                    {turn.evaluation_status === 'evaluated' ? (
                      <Badge variant="success" size="sm">
                        {turn.ai_estimated_marks} / {turn.max_marks} (AI-Est.)
                      </Badge>
                    ) : turn.is_skipped ? (
                      <Badge variant="warning" size="sm">Skipped</Badge>
                    ) : (
                      <Badge variant="outline" size="sm">Not evaluated yet</Badge>
                    )}
                  </div>
                </div>

                <p className="text-sm font-medium text-slate-900 dark:text-white leading-relaxed">
                  Examiner: {turn.question_text}
                </p>

                {turn.student_answer_text && (
                  <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-1.5 text-xs">
                    <div className="flex items-center justify-between text-slate-500">
                      <span className="font-semibold">
                        Your Answer ({turn.input_mode === 'voice_transcript' ? 'Browser Voice Transcript' : 'Written Text'})
                        {turn.was_transcript_edited ? ' • Edited before submit' : ''}
                      </span>
                    </div>
                    <p className="text-sm text-slate-800 dark:text-slate-100 whitespace-pre-wrap">
                      {turn.student_answer_text}
                    </p>
                  </div>
                )}

                {turn.evaluation_json?.feedback && (
                  <div className="p-3 rounded-xl bg-amber-50/50 dark:bg-amber-950/20 border border-amber-200 dark:border-amber-900/50 text-xs space-y-1">
                    <p className="font-semibold text-amber-800 dark:text-amber-300">
                      Examiner Feedback:
                    </p>
                    <p className="text-slate-700 dark:text-slate-200">{turn.evaluation_json.feedback}</p>
                    {turn.evaluation_json.improvement_tip && (
                      <p className="text-indigo-600 dark:text-indigo-400">
                        Tip: {turn.evaluation_json.improvement_tip}
                      </p>
                    )}
                  </div>
                )}
              </Card>
            );
          })}
        </div>

        {/* Active Answer Input + Browser Web Speech Controls */}
        {!isEnded && currentPendingTurn && (
          <Card className="p-5 space-y-4 border-indigo-200 dark:border-indigo-900/60">
            {isPaused ? (
              <div className="flex items-center justify-between">
                <p className="text-xs text-amber-600 font-semibold">
                  Viva session is paused. Click Resume above to continue your oral examination.
                </p>
                <Button variant="primary" size="sm" onClick={handlePauseResume}>
                  Resume Viva
                </Button>
              </div>
            ) : (
              <>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Button
                      type="button"
                      variant={isListening ? 'primary' : 'secondary'}
                      size="sm"
                      disabled={!sttSupported}
                      onClick={isListening ? stopVoiceCapture : startVoiceCapture}
                    >
                      {isListening ? (
                        <>
                          <Square className="h-3.5 w-3.5 mr-1.5 animate-pulse text-rose-300" />
                          Recording / Listening... (Stop)
                        </>
                      ) : sttSupported ? (
                        <>
                          <Mic className="h-3.5 w-3.5 mr-1.5" /> Speak Answer (Web Speech STT)
                        </>
                      ) : (
                        <>
                          <MicOff className="h-3.5 w-3.5 mr-1.5" /> Mic STT Unavailable in Browser
                        </>
                      )}
                    </Button>
                    {capturedViaVoice && (
                      <Badge variant="outline" size="sm">
                        Transcript ready — review & edit before submitting
                      </Badge>
                    )}
                  </div>
                  <span className="text-[11px] text-slate-400">
                    Written text response is always available
                  </span>
                </div>

                {sttError && (
                  <p className="text-xs text-amber-600 dark:text-amber-400 flex items-center gap-1.5">
                    <AlertCircle className="h-3.5 w-3.5 shrink-0" />
                    {sttError}
                  </p>
                )}

                <textarea
                  rows={4}
                  value={answerText}
                  onChange={(e) => setAnswerText(e.target.value)}
                  placeholder="Speak using your microphone or type your structured viva explanation here..."
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
                />

                <div className="flex flex-wrap items-center justify-between gap-2">
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    disabled={submitting}
                    onClick={() => handleSubmitAnswer(true)}
                  >
                    <SkipForward className="h-3.5 w-3.5 mr-1" /> Skip Question
                  </Button>
                  <Button
                    type="button"
                    variant="primary"
                    size="sm"
                    disabled={submitting}
                    onClick={() => handleSubmitAnswer(false)}
                  >
                    {loadingPhase === 'evaluating' ? (
                      <>
                        <Loader2 className="h-4 w-4 animate-spin mr-1.5" />{' '}
                        {vivaEvalStep === 'evaluating'
                          ? 'Evaluating your answer...'
                          : 'Generating the next question...'}
                      </>
                    ) : (
                      <>
                        <Send className="h-4 w-4 mr-1.5" /> Submit Viva Answer
                      </>
                    )}
                  </Button>
                </div>
              </>
            )}
          </Card>
        )}
      </div>
    );
  }

  // ============================================================================
  // Setup & Viva History Hub View
  // ============================================================================
  return (
    <div className="max-w-6xl mx-auto pt-1 pb-6 space-y-6 scroll-mt-20 animate-in fade-in duration-300">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant={sttSupported ? 'success' : 'outline'} size="sm">
              {sttSupported ? 'Browser Web Speech API Ready' : 'Written Text Fallback Mode'}
            </Badge>
          </div>
          <h1 className="text-xl sm:text-2xl font-heading font-extrabold text-slate-900 dark:text-white mt-2 leading-tight">
            AI Viva Simulator
          </h1>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400">
            Practice Subject Vivas or defend your Final-Year Project against adaptive AI examiners with editable transcripts & rubric feedback.
          </p>
        </div>
        {onNavigate && (
          <Button variant="secondary" size="sm" onClick={() => onNavigate('quiz')}>
            Open Quiz & Mock Exam Studio
          </Button>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Configure Viva Form */}
        <Card className="lg:col-span-2 p-6">
          <form onSubmit={handleStartViva} className="space-y-5">
            <h2 className="font-heading font-bold text-base text-slate-900 dark:text-white">
              Start New Oral Examination Session
            </h2>

            {/* Mode Cards */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <button
                type="button"
                onClick={() => {
                  setVivaMode('subject');
                  setLaunchError(null);
                }}
                className={`p-4 rounded-xl border text-left transition space-y-1 ${
                  vivaMode === 'subject'
                    ? 'border-indigo-500 bg-indigo-50/70 dark:bg-indigo-950/40'
                    : 'border-slate-200 dark:border-slate-800'
                }`}
              >
                <div className="flex items-center gap-2 font-bold text-sm text-slate-900 dark:text-white">
                  <GraduationCap className="h-4 w-4 text-indigo-500" /> Subject Oral Viva
                </div>
                <p className="text-xs text-slate-500">
                  Syllabus concepts, intuition, examples & edge cases.
                </p>
              </button>

              <button
                type="button"
                onClick={() => {
                  setVivaMode('project_viva');
                  setLaunchError(null);
                }}
                className={`p-4 rounded-xl border text-left transition space-y-1 ${
                  vivaMode === 'project_viva'
                    ? 'border-indigo-500 bg-indigo-50/70 dark:bg-indigo-950/40'
                    : 'border-slate-200 dark:border-slate-800'
                }`}
              >
                <div className="flex items-center gap-2 font-bold text-sm text-slate-900 dark:text-white">
                  <FolderGit2 className="h-4 w-4 text-emerald-500" /> Final-Year Project Viva
                </div>
                <p className="text-xs text-slate-500">
                  Jury defense grounded strictly in your uploaded report / synopsis.
                </p>
              </button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold mb-1">Session Title (optional)</label>
                <input
                  type="text"
                  value={customTitle}
                  onChange={(e) => setCustomTitle(e.target.value)}
                  placeholder={vivaMode === 'project_viva' ? 'e.g., StudyOrbit Final Project Defense' : 'e.g., Operating Systems Unit 2 Viva'}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold mb-1">Examiner Style</label>
                <select
                  value={examinerStyle}
                  onChange={(e) => setExaminerStyle(e.target.value as ExaminerStyle)}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
                >
                  {EXAMINER_STYLES.map((st) => (
                    <option key={st.id} value={st.id}>
                      {st.label}
                    </option>
                  ))}
                </select>
                <p className="text-[11px] text-slate-500 mt-1">
                  {EXAMINER_STYLES.find((st) => st.id === examinerStyle)?.desc}
                </p>
              </div>

              {/* Cascading Academic Controls: Subject -> Unit -> Topic */}
              <div>
                <label htmlFor="viva-subject-select" className="block text-xs font-semibold mb-1">
                  Enrolled Subject (optional)
                </label>
                <select
                  id="viva-subject-select"
                  aria-label="Enrolled Subject"
                  value={subjectId}
                  onChange={(e) => handleSubjectChange(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
                >
                  <option value="">General / Cross-Subject</option>
                  {subjects.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.code} - {s.name}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="viva-unit-select" className="block text-xs font-semibold mb-1">
                  Unit / Chapter (optional)
                </label>
                <select
                  id="viva-unit-select"
                  aria-label="Unit or Chapter"
                  disabled={!subjectId || availableUnits.length === 0}
                  value={unitId}
                  onChange={(e) => handleUnitChange(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs disabled:opacity-60"
                >
                  <option value="">
                    {subjectId
                      ? availableUnits.length > 0
                        ? 'All Units (Full Subject Viva)'
                        : 'No units extracted for this subject'
                      : 'Select a subject first'}
                  </option>
                  {availableUnits.map((u) => (
                    <option key={u.id} value={u.id}>
                      Unit {u.unit_number}: {u.title}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="viva-topic-select" className="block text-xs font-semibold mb-1">
                  Specific Topic (optional)
                </label>
                <select
                  id="viva-topic-select"
                  aria-label="Specific Topic"
                  disabled={!subjectId || availableTopics.length === 0}
                  value={topicId}
                  onChange={(e) => setTopicId(e.target.value ? Number(e.target.value) : '')}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs disabled:opacity-60"
                >
                  <option value="">
                    {subjectId
                      ? availableTopics.length > 0
                        ? unitId
                          ? 'All Topics in Selected Unit'
                          : 'All Topics in Subject'
                        : 'No topics available'
                      : 'Select a subject first'}
                  </option>
                  {availableTopics.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.title}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="viva-document-select" className="block text-xs font-semibold mb-1">
                  {vivaMode === 'project_viva'
                    ? 'Project Report / Synopsis Document (Required)'
                    : 'Course Document (optional)'}
                </label>
                <select
                  id="viva-document-select"
                  aria-label="Course or Project Document"
                  value={documentId}
                  onChange={(e) => {
                    setDocumentId(e.target.value ? Number(e.target.value) : '');
                    setLaunchError(null);
                  }}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
                >
                  <option value="">
                    {vivaMode === 'project_viva'
                      ? '-- Select Uploaded Project Report / Synopsis --'
                      : 'Auto-retrieve relevant docs'}
                  </option>
                  {documents.map((d) => (
                    <option key={d.id} value={d.id} title={d.filename}>
                      {truncateFilename(d.filename, 36)} ({d.file_type.toUpperCase()}
                      {d.indexing_status === 'completed' ? ' • Indexed' : ''})
                    </option>
                  ))}
                </select>

                {selectedDocument && (
                  <p
                    className="text-[11px] text-indigo-600 dark:text-indigo-400 mt-1 break-all"
                    title={selectedDocument.filename}
                  >
                    Selected: {selectedDocument.filename}
                    {selectedDocument.indexing_status === 'pending'
                      ? ' (Indexing pending — extracted text will be used)'
                      : ''}
                  </p>
                )}

                {vivaMode === 'project_viva' && !documentId && (
                  <div className="mt-1.5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-amber-700 dark:text-amber-300">
                    <span>
                      {documents.length === 0
                        ? 'No uploaded project documents found yet.'
                        : 'Select your project report PDF, DOCX, or TXT to begin jury defense.'}
                    </span>
                    {onNavigate && (
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        onClick={() => onNavigate('documents')}
                      >
                        <Upload className="h-3 w-3 mr-1" /> Upload Project Document
                      </Button>
                    )}
                  </div>
                )}
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 sm:col-span-2">
                <div>
                  <label className="block text-xs font-semibold mb-1">Language</label>
                  <select
                    value={language}
                    onChange={(e) => setLanguage(e.target.value as any)}
                    className="w-full px-2.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
                  >
                    <option value="en">English</option>
                    <option value="hi">Hindi</option>
                    <option value="ne">Nepali</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Difficulty</label>
                  <select
                    value={difficulty}
                    onChange={(e) => setDifficulty(e.target.value as any)}
                    className="w-full px-2.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
                  >
                    <option value="beginner">Beginner</option>
                    <option value="easy">Easy</option>
                    <option value="medium">Medium</option>
                    <option value="hard">Hard</option>
                    <option value="advanced">Advanced</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Questions (2–15)</label>
                  <input
                    type="number"
                    min={2}
                    max={15}
                    value={targetTurnsInput}
                    onChange={(e) => setTargetTurnsInput(e.target.value)}
                    onBlur={() => {
                      const n = Number(targetTurnsInput);
                      if (!targetTurnsInput.trim() || Number.isNaN(n)) setTargetTurnsInput('5');
                    }}
                    className="w-full px-2.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Duration (5–60m)</label>
                  <input
                    type="number"
                    min={5}
                    max={60}
                    value={durationMinutesInput}
                    onChange={(e) => setDurationMinutesInput(e.target.value)}
                    onBlur={() => {
                      const n = Number(durationMinutesInput);
                      if (!durationMinutesInput.trim() || Number.isNaN(n)) setDurationMinutesInput('15');
                    }}
                    className="w-full px-2.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
                  />
                </div>
              </div>
            </div>

            {/* Honest Voice Option & Exact Privacy Notice */}
            <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-1.5">
              <label className="flex items-center gap-2 text-xs font-semibold cursor-pointer">
                <input
                  type="checkbox"
                  disabled={!sttSupported}
                  checked={voiceModeWanted && sttSupported}
                  onChange={(e) => setVoiceModeWanted(e.target.checked)}
                  className="accent-indigo-600"
                />
                Enable Browser Voice Mode (Speech-to-Text + Spoken Examiner Prompts)
              </label>
              <p className="text-[11px] text-slate-500">
                {VOICE_PRIVACY_DISCLOSURE}{' '}
                {!sttSupported &&
                  'Web SpeechRecognition API was not detected in this browser; written text oral mode is automatically active.'}
              </p>
            </div>

            {launchError && (
              <div
                role="alert"
                className="p-3.5 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900 text-xs flex flex-wrap items-center justify-between gap-2"
              >
                <div className="flex items-start gap-2 text-rose-700 dark:text-rose-300">
                  <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
                  <div>
                    <p className="font-bold">
                      {launchError.code ? `[${launchError.code}] ` : ''}Could not start Viva Session
                    </p>
                    <p>{launchError.message}</p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  {(launchError.code === 'PROJECT_DOCUMENT_REQUIRED' ||
                    launchError.code === 'DOCUMENT_NO_EXTRACTED_TEXT') &&
                    onNavigate && (
                      <Button
                        type="button"
                        variant="secondary"
                        size="sm"
                        onClick={() => onNavigate('documents')}
                      >
                        Go to Documents
                      </Button>
                    )}
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    disabled={submitting}
                    onClick={() => void launchVivaRequest(true)}
                  >
                    Retry Launch
                  </Button>
                </div>
              </div>
            )}

            <div className="flex justify-end">
              <Button variant="primary" type="submit" disabled={submitting}>
                {loadingPhase === 'starting' ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin mr-1.5" /> Preparing your viva...
                  </>
                ) : (
                  <>
                    <Sparkles className="h-4 w-4 mr-1.5" /> Start AI Viva Session
                  </>
                )}
              </Button>
            </div>
          </form>
        </Card>

        {/* Viva History & Session Management */}
        <Card className="p-5 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h3 className="font-heading font-bold text-sm text-slate-900 dark:text-white">
              Previous Viva Sessions
            </h3>
            <label className="flex items-center gap-1.5 text-[11px] text-slate-500 cursor-pointer">
              <input
                type="checkbox"
                checked={includeArchived}
                onChange={(e) => setIncludeArchived(e.target.checked)}
                className="accent-indigo-600"
              />
              Show Archived
            </label>
          </div>

          {loading ? (
            <p className="text-xs text-slate-500">Loading viva history...</p>
          ) : sessions.length === 0 ? (
            <p className="text-xs text-slate-500">
              No viva sessions yet. Launch your first Subject or Final-Year Project Viva!
            </p>
          ) : (
            <div className="space-y-2.5 max-h-[540px] overflow-y-auto pr-1">
              {sessions.map((s) => {
                const answered =
                  s.questions_answered ??
                  s.turns.filter((t) => Boolean(t.student_answer_text)).length;
                const canResume = s.status === 'in_progress' || s.status === 'paused';
                const canDelete = s.status !== 'completed';
                const scoreText =
                  s.score_status === 'not_evaluated'
                    ? 'Not evaluated yet'
                    : s.score_status === 'provisional'
                    ? `Provisional: ${s.overall_ai_estimated_score}/${s.max_score}`
                    : `${s.overall_ai_estimated_score}/${s.max_score}`;

                return (
                  <div
                    key={s.id}
                    className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 space-y-2"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <Badge variant={getStatusBadgeVariant(s.status)} size="sm">
                        {getStatusLabel(s)}
                      </Badge>
                      <span className="text-[11px] font-semibold text-slate-500">
                        {scoreText}
                      </span>
                    </div>

                    <p
                      className="text-xs font-bold text-slate-900 dark:text-white line-clamp-2 break-words"
                      title={s.title}
                    >
                      {s.title}
                    </p>

                    <p className="text-[11px] text-slate-500">
                      {s.subject_name ? `${s.subject_name} • ` : ''}
                      {s.viva_mode === 'project_viva' ? 'Project Viva' : 'Subject Viva'} •{' '}
                      {answered}/{s.target_question_count} answered • {s.duration_minutes}m
                      {s.started_at ? ` • ${formatDisplayDate(s.started_at)}` : ''}
                    </p>

                    <div className="flex flex-wrap gap-1.5">
                      <Button
                        variant="secondary"
                        size="sm"
                        className="flex-1"
                        onClick={async () => {
                          const full = await assessmentsApi.getVivaSession(s.id);
                          setAndPersistActiveSession(full);
                        }}
                      >
                        {canResume
                          ? 'Resume'
                          : s.status === 'completed'
                          ? 'Review Report'
                          : 'View Transcript'}
                      </Button>

                      <Button
                        variant="ghost"
                        size="sm"
                        title="Start another viva with this configuration"
                        onClick={() => handlePrefillSetupFromSession(s)}
                      >
                        <RotateCcw className="h-3.5 w-3.5" />
                      </Button>

                      {canResume && (
                        <Button
                          variant="ghost"
                          size="sm"
                          title="End session"
                          onClick={() => void handleCancelSession(s.id)}
                        >
                          <XCircle className="h-3.5 w-3.5 text-amber-500" />
                        </Button>
                      )}

                      {s.status !== 'archived' && (
                        <Button
                          variant="ghost"
                          size="sm"
                          title="Archive session"
                          onClick={() => void handleArchiveSession(s.id)}
                        >
                          <Archive className="h-3.5 w-3.5" />
                        </Button>
                      )}

                      {canDelete && (
                        confirmDeleteId === s.id ? (
                          <div className="flex items-center gap-1 w-full pt-1">
                            <Button
                              variant="destructive"
                              size="sm"
                              className="flex-1"
                              onClick={() => void handleDeleteSession(s.id)}
                            >
                              Confirm Delete
                            </Button>
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => setConfirmDeleteId(null)}
                            >
                              Cancel
                            </Button>
                          </div>
                        ) : (
                          <Button
                            variant="ghost"
                            size="sm"
                            title="Delete incomplete session"
                            aria-label={`Delete viva session ${s.id}`}
                            onClick={() => setConfirmDeleteId(s.id)}
                          >
                            <Trash2 className="h-3.5 w-3.5 text-rose-500" />
                          </Button>
                        )
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
};
