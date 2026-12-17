import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Archive,
  BookOpen,
  Bot,
  Check,
  Copy,
  Download,
  FileSearch,
  FileText,
  Layers,
  Loader2,
  Maximize2,
  MessageSquarePlus,
  Minimize2,
  NotebookPen,
  PanelLeftClose,
  PanelLeftOpen,
  PanelRightClose,
  PanelRightOpen,
  Pin,
  RefreshCw,
  Search,
  Send,
  ShieldCheck,
  Sparkles,
  Square,
  Trash2,
  User as UserIcon,
} from 'lucide-react';
import {
  ConversationData,
  SourceMode,
  TeachingMode,
  TutorLanguage,
  TutorMessageData,
  VerifiedCitation,
  tutorApi,
} from '../api/tutor';
import { DocumentData, DocumentPagePreview, documentsApi } from '../api/documents';
import { SubjectData, subjectsApi } from '../api/subjects';
import { learningApi } from '../api/learning';
import { StudentProfileData, profileApi } from '../api/profile';
import { Button } from '../components/ui/Button';
import { Card } from '../components/ui/Card';
import { Modal } from '../components/ui/Modal';
import { AcademicMarkdownRenderer } from '../components/learning/AcademicMarkdownRenderer';

const TEACHING_MODES: Array<{ value: TeachingMode; label: string }> = [
  { value: 'concept_learning', label: 'Concept Learning' },
  { value: 'beginner', label: 'Beginner Friendly' },
  { value: 'examination', label: 'Examination Answer' },
  { value: 'numerical', label: 'Numerical Solver' },
  { value: 'programming', label: 'Programming / Code' },
  { value: 'revision', label: 'Quick Revision' },
  { value: 'socratic', label: 'Socratic Mentor' },
  { value: 'viva', label: 'Viva Preparation' },
];

const SOURCE_MODES: Array<{ value: SourceMode; label: string }> = [
  { value: 'hybrid', label: 'My Documents + AI Knowledge' },
  { value: 'my_documents', label: 'My Documents Only' },
  { value: 'my_syllabus', label: 'My Syllabus' },
  { value: 'selected_document', label: 'Selected Document' },
  { value: 'general', label: 'General Knowledge' },
];

const LANGUAGES: Array<{ value: TutorLanguage; label: string }> = [
  { value: 'en', label: 'English' },
  { value: 'hi', label: 'Hindi' },
  { value: 'ne', label: 'Nepali' },
  { value: 'en_hi', label: 'English + Hindi' },
  { value: 'en_ne', label: 'English + Nepali' },
];

export const AiTutorPage: React.FC<{ onNavigate?: (page: string) => void }> = ({ onNavigate }) => {
  const [conversations, setConversations] = useState<ConversationData[]>([]);
  const [activeConv, setActiveConv] = useState<ConversationData | null>(null);
  const [messages, setMessages] = useState<TutorMessageData[]>([]);
  const [subjects, setSubjects] = useState<SubjectData[]>([]);
  const [documents, setDocuments] = useState<DocumentData[]>([]);

  // Filters & Controls
  const [convSearch, setConvSearch] = useState('');
  const [showArchived, setShowArchived] = useState(false);
  const [showHistoryPanel, setShowHistoryPanel] = useState(true);
  const [mobileHistoryOpen, setMobileHistoryOpen] = useState(false);
  const [showContextPanel, setShowContextPanel] = useState(true);
  const [mobileContextOpen, setMobileContextOpen] = useState(false);
  const isExpandedChat = !showHistoryPanel && !showContextPanel;
  const toggleExpandChat = () => {
    if (isExpandedChat) {
      setShowHistoryPanel(true);
      setShowContextPanel(true);
    } else {
      setShowHistoryPanel(false);
      setShowContextPanel(false);
      setMobileHistoryOpen(false);
      setMobileContextOpen(false);
    }
  };
  const [subjectId, setSubjectId] = useState<number | null>(null);
  const [selectedDocId, setSelectedDocId] = useState<number | null>(null);
  const [teachingMode, setTeachingMode] = useState<TeachingMode>('concept_learning');
  const [sourceMode, setSourceMode] = useState<SourceMode>('hybrid');
  const [language, setLanguage] = useState<TutorLanguage>('en');
  const [examMarks, setExamMarks] = useState<number>(5);
  const [usePersonalContext, setUsePersonalContext] = useState<boolean>(true);
  const [includeDiagram, setIncludeDiagram] = useState<boolean>(false);
  const [studentProfile, setStudentProfile] = useState<StudentProfileData | null>(null);

  // Composer & Streaming State
  const [input, setInput] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);
  const [tutorStageIdx, setTutorStageIdx] = useState(0);
  const TUTOR_STAGES = [
    'Finding relevant study materials...',
    'Preparing your explanation...',
    'Generating your answer...',
  ];

  useEffect(() => {
    if (!isStreaming) {
      setTutorStageIdx(0);
      return;
    }
    const timer = setInterval(() => {
      setTutorStageIdx((prev) => (prev < TUTOR_STAGES.length - 1 ? prev + 1 : prev));
    }, 900);
    return () => clearInterval(timer);
  }, [isStreaming]);
  const [streamingContent, setStreamingContent] = useState('');
  const [retrievalBadge, setRetrievalBadge] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [toastMsg, setToastMsg] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<number | null>(null);

  // Citation Source Preview Modal
  const [previewModalOpen, setPreviewModalOpen] = useState(false);
  const [previewData, setPreviewData] = useState<DocumentPagePreview | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);

  const abortRef = useRef<AbortController | null>(null);
  const activeReqUuidRef = useRef<string | null>(null);
  const chatEndRef = useRef<HTMLDivElement | null>(null);
  const messagesContainerRef = useRef<HTMLDivElement | null>(null);
  const shouldAutoScrollRef = useRef(true);
  const [showScrollBottomBtn, setShowScrollBottomBtn] = useState(false);

  const handleMessagesScroll = useCallback(() => {
    const el = messagesContainerRef.current;
    if (!el) return;
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    const nearBottom = distanceFromBottom < 120;
    shouldAutoScrollRef.current = nearBottom;
    setShowScrollBottomBtn(!nearBottom);
  }, []);

  const showToast = (msg: string) => {
    setToastMsg(msg);
    setTimeout(() => setToastMsg(null), 3200);
  };

  const loadConversationList = useCallback(async (search = '', includeArch = false) => {
    const list = await tutorApi.listConversations({
      q: search || undefined,
      include_archived: includeArch,
    });
    setConversations(list);
    return list;
  }, []);

  const openConversation = useCallback(async (convId: number, preserveError = false) => {
    if (!preserveError) setErrorMsg(null);
    try {
      const detail = await tutorApi.getConversation(convId);
      setActiveConv(detail.conversation);
      setMessages(detail.messages);
      setSubjectId(detail.conversation.subject_id || null);
      setSelectedDocId(detail.conversation.selected_document_id || null);
      setTeachingMode(detail.conversation.teaching_mode);
      setSourceMode(detail.conversation.source_mode);
      setLanguage(detail.conversation.preferred_language);
      setUsePersonalContext(detail.conversation.use_personal_context);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Unable to load conversation.');
    }
  }, []);

  useEffect(() => {
    const init = async () => {
      try {
        const [subjList, docList, convList] = await Promise.all([
          subjectsApi.getSubjects(),
          documentsApi.getDocuments(),
          loadConversationList('', false),
        ]);
        setSubjects(subjList);
        setDocuments(docList);

        let loadedProf: StudentProfileData | null = null;
        try {
          const profRes = await profileApi.getProfile();
          loadedProf = profRes;
          setStudentProfile(profRes);
        } catch {
          // Non-fatal fallback if profile endpoints unavailable in tests
        }

        const prefs = loadedProf?.ai_learning_preferences;
        const priv = loadedProf?.privacy_preferences;
        const applyStudentDefaults = () => {
          if (prefs?.default_teaching_mode) setTeachingMode(prefs.default_teaching_mode as TeachingMode);
          if (prefs?.default_source_mode) {
            setSourceMode(
              priv?.use_uploaded_documents_in_ai === false ? 'general' : (prefs.default_source_mode as SourceMode)
            );
          } else if (priv?.use_uploaded_documents_in_ai === false) {
            setSourceMode('general');
          }
          if (loadedProf?.preferred_language) setLanguage(loadedProf.preferred_language as TutorLanguage);
          if (typeof prefs?.default_exam_marks === 'number') setExamMarks(prefs.default_exam_marks);
          if (typeof prefs?.include_diagrams === 'boolean') setIncludeDiagram(prefs.include_diagrams);
          const ctxDefault = priv?.use_personal_context_in_tutor ?? prefs?.use_personal_context;
          if (typeof ctxDefault === 'boolean') setUsePersonalContext(ctxDefault);
        };

        // Support deep-link query params from Study Planner session (e.g. #tutor?subjectId=1&topic=Dijkstra&sessionId=4)
        const hashPart = window.location.hash;
        const qIndex = hashPart.indexOf('?');
        if (qIndex >= 0) {
          const sp = new URLSearchParams(hashPart.slice(qIndex + 1));
          const qsSubj = sp.get('subjectId') ? Number(sp.get('subjectId')) : null;
          const qsTopic = sp.get('topic') || '';
          const qsSessionId = sp.get('sessionId') ? Number(sp.get('sessionId')) : null;
          if (qsTopic || qsSubj) {
            applyStudentDefaults();
            const newConv = await tutorApi.createConversation({
              title: qsTopic ? `Study Session: ${qsTopic.slice(0, 60)}` : 'Study Session Tutor',
              subject_id: qsSubj,
              study_session_id: qsSessionId,
            });
            setConversations((prev) => [newConv, ...prev]);
            setActiveConv(newConv);
            setSubjectId(qsSubj);
            if (qsTopic) setInput(`Help me master: ${qsTopic}`);
            return;
          }
        }

        let hasPrefill = false;
        try {
          const prefill = sessionStorage.getItem('studyorbit_tutor_prefill_prompt');
          if (prefill) {
            hasPrefill = true;
            setActiveConv(null);
            setMessages([]);
            applyStudentDefaults();
            setInput(prefill);
            sessionStorage.removeItem('studyorbit_tutor_prefill_prompt');
          }
        } catch {
          // ignore storage access issues
        }

        if (!hasPrefill) {
          if (convList.length > 0) {
            await openConversation(convList[0].id);
          } else {
            applyStudentDefaults();
          }
        }
      } catch (err) {
        setErrorMsg(err instanceof Error ? err.message : 'Failed to initialize AI Tutor.');
      }
    };
    void init();
  }, [loadConversationList, openConversation]);

  useEffect(() => {
    if (!shouldAutoScrollRef.current) return;
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, streamingContent]);

  const handleNewChat = async () => {
    try {
      const prefs = studentProfile?.ai_learning_preferences;
      const priv = studentProfile?.privacy_preferences;
      const defMode = (prefs?.default_teaching_mode as TeachingMode) || teachingMode;
      const defSource =
        priv?.use_uploaded_documents_in_ai === false
          ? 'general'
          : ((prefs?.default_source_mode as SourceMode) || sourceMode);
      const defLang = (studentProfile?.preferred_language as TutorLanguage) || language;
      const defCtx =
        priv?.use_personal_context_in_tutor ?? prefs?.use_personal_context ?? usePersonalContext;

      setTeachingMode(defMode);
      setSourceMode(defSource);
      setLanguage(defLang);
      setUsePersonalContext(Boolean(defCtx));
      if (typeof prefs?.default_exam_marks === 'number') setExamMarks(prefs.default_exam_marks);
      if (typeof prefs?.include_diagrams === 'boolean') setIncludeDiagram(prefs.include_diagrams);

      const conv = await tutorApi.createConversation({
        title: 'New Academic Conversation',
        subject_id: subjectId,
        selected_document_id: selectedDocId,
        teaching_mode: defMode,
        preferred_language: defLang,
        source_mode: defSource,
        use_personal_context: Boolean(defCtx),
      });
      setConversations((prev) => [conv, ...prev]);
      setActiveConv(conv);
      setMessages([]);
      setErrorMsg(null);
    shouldAutoScrollRef.current = true;
    setShowScrollBottomBtn(false);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Could not create conversation.');
    }
  };

  const handleSend = async (overrideText?: string) => {
    const queryText = (overrideText ?? input).trim();
    if (!queryText || isStreaming) return;
    setErrorMsg(null);
    shouldAutoScrollRef.current = true;
    setShowScrollBottomBtn(false);

    const reqUuid = crypto.randomUUID ? crypto.randomUUID() : `req_${Date.now()}`;
    activeReqUuidRef.current = reqUuid;

    const controller = new AbortController();
    abortRef.current = controller;

    let conv = activeConv;
    try {
      if (!conv) {
        conv = await tutorApi.createConversation({
          title: 'New Academic Conversation',
          subject_id: subjectId,
          selected_document_id: selectedDocId,
          teaching_mode: teachingMode,
          preferred_language: language,
          source_mode: sourceMode,
          use_personal_context: usePersonalContext,
        });
        setConversations((prev) => [conv!, ...prev]);
        setActiveConv(conv);
      }

      const optimisticUser: TutorMessageData = {
        id: Date.now(),
        conversation_id: conv.id,
        role: 'user',
        content: queryText,
        status: 'completed',
        prompt_tokens: 0,
        completion_tokens: 0,
        total_tokens: 0,
        duration_ms: 0,
        metadata_json: {},
        citations: [],
        created_at: new Date().toISOString(),
      };

      setMessages((prev) => [...prev, optimisticUser]);
      if (!overrideText) setInput('');
      setIsStreaming(true);
      setStreamingContent('');
      setRetrievalBadge(null);

      await tutorApi.streamMessage(
        conv.id,
        {
          message: queryText,
          subject_id: subjectId,
          selected_document_id: selectedDocId,
          teaching_mode: teachingMode,
          language,
          source_mode: sourceMode,
          use_personal_context: usePersonalContext,
          exam_marks: teachingMode === 'examination' ? examMarks : undefined,
          include_diagram: includeDiagram,
          request_uuid: reqUuid,
        },
        {
          onUserSaved: (d) => {
            if (d.conversation_title && conv) {
              setActiveConv((prev) => (prev ? { ...prev, title: d.conversation_title! } : prev));
              setConversations((prev) =>
                prev.map((c) => (c.id === conv!.id ? { ...c, title: d.conversation_title! } : c))
              );
            }
          },
          onRetrievalDone: (r) => {
            setRetrievalBadge(
              `${r.retrieval_method} • ${r.chunks_found} source excerpt(s)`
            );
          },
          onToken: (delta) => {
            setStreamingContent((prev) => prev + delta);
          },
          onDone: async () => {
            setIsStreaming(false);
            setStreamingContent('');
            await openConversation(conv!.id);
          },
          onCancelled: async () => {
            setIsStreaming(false);
            setStreamingContent('');
            await openConversation(conv!.id);
          },
          onError: async (e) => {
            setIsStreaming(false);
            setStreamingContent('');
            setErrorMsg(e.error || 'AI Tutor failed to generate a response.');
            if (conv) {
              await openConversation(conv.id, true);
            }
          },
        },
        controller.signal
      );
    } catch (err) {
      if ((err as Error).name !== 'AbortError') {
        setErrorMsg(err instanceof Error ? err.message : 'Streaming connection interrupted.');
      }
      setIsStreaming(false);
      setStreamingContent('');
    } finally {
      abortRef.current = null;
      activeReqUuidRef.current = null;
    }
  };

  const handleStopStreaming = async () => {
    if (activeConv && activeReqUuidRef.current) {
      void tutorApi.cancelStream(activeConv.id, activeReqUuidRef.current);
    }
    abortRef.current?.abort();
    setIsStreaming(false);
  };

  const handleOpenCitation = async (cit: VerifiedCitation) => {
    if (!cit.document_id) return;
    setPreviewModalOpen(true);
    setPreviewLoading(true);
    try {
      const pageData = await documentsApi.previewPage(cit.document_id, cit.page_number || 1);
      setPreviewData(pageData);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Unable to open document preview.');
      setPreviewModalOpen(false);
    } finally {
      setPreviewLoading(false);
    }
  };

  const handleSaveAnswerAsNote = async (msg: TutorMessageData) => {
    try {
      await learningApi.createNote({
        title: `Tutor Note: ${activeConv?.title || 'Concept Summary'}`.slice(0, 180),
        content_markdown: msg.content,
        subject_id: subjectId,
        conversation_id: activeConv?.id,
        language,
        note_type: 'topic',
      });
      showToast('Saved assistant explanation to your Personal Notebook!');
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Could not save note.');
    }
  };

  const [retryingMsgId, setRetryingMsgId] = useState<number | null>(null);
  const [isRegenerating, setIsRegenerating] = useState(false);
  const [exportingPdf, setExportingPdf] = useState(false);
  const [indexingDocId, setIndexingDocId] = useState<number | null>(null);

  const hasValidAssistantContent = useMemo(
    () => messages.some((m) => m.role === 'assistant' && m.status === 'completed' && m.content.trim().length > 0),
    [messages]
  );

  const handleRegenerateLast = async () => {
    if (!activeConv || isStreaming || isRegenerating) return;
    setErrorMsg(null);
    shouldAutoScrollRef.current = true;
    setShowScrollBottomBtn(false);
    setIsRegenerating(true);
    try {
      await tutorApi.regenerateLast(activeConv.id);
      await openConversation(activeConv.id);
      showToast('Generated a fresh response.');
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Unable to regenerate response.');
      await openConversation(activeConv.id, true).catch(() => undefined);
    } finally {
      setIsRegenerating(false);
    }
  };

  const handleExportPdf = async () => {
    if (!activeConv || !hasValidAssistantContent || isStreaming || exportingPdf) return;
    setErrorMsg(null);
    shouldAutoScrollRef.current = true;
    setShowScrollBottomBtn(false);
    setExportingPdf(true);
    try {
      await learningApi.createAndDownloadExport('conversation', activeConv.id, 'pdf');
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to export conversation to PDF.');
    } finally {
      setExportingPdf(false);
    }
  };

  const handleRetryFailed = async (failedMsgId?: number) => {
    if (!activeConv || isStreaming || retryingMsgId !== null) return;
    setErrorMsg(null);
    shouldAutoScrollRef.current = true;
    setShowScrollBottomBtn(false);
    setRetryingMsgId(failedMsgId ?? -1);
    try {
      await tutorApi.retryFailed(activeConv.id, failedMsgId);
      await openConversation(activeConv.id);
      showToast('Successfully retried response.');
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Retry failed.');
      await openConversation(activeConv.id, true);
    } finally {
      setRetryingMsgId(null);
    }
  };

  const handleInlineIndexDocument = async (doc: DocumentData, forceReindex = false) => {
    if (indexingDocId !== null) return;
    setIndexingDocId(doc.id);
    setErrorMsg(null);
    shouldAutoScrollRef.current = true;
    setShowScrollBottomBtn(false);
    try {
      const res = await documentsApi.indexDocument(doc.id, forceReindex);
      const updatedDocs = await documentsApi.getDocuments();
      setDocuments(updatedDocs);
      showToast(
        `${doc.filename}: ${res.indexing_status.toUpperCase()} (${res.total_chunks} chunks • ${res.retrieval_method})`
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Could not prepare this document for AI learning.');
    } finally {
      setIndexingDocId(null);
    }
  };

  const handleGenerateCardsFromChat = async () => {
    if (!activeConv || !hasValidAssistantContent) return;
    try {
      const deck = await learningApi.generateFlashcards({
        conversation_id: activeConv.id,
        subject_id: subjectId,
        count: 6,
        language,
      });
      showToast(`Created flashcard deck "${deck.title}" (${deck.cards_count} cards)!`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to generate flashcards from chat.');
    }
  };

  const selectedSubjectObj = useMemo(
    () => subjects.find((s) => s.id === subjectId) || null,
    [subjects, subjectId]
  );

  return (
    <div
      data-testid="tutor-workspace"
      className="relative w-full max-w-none min-w-0 flex-1 h-full min-h-0 flex gap-3 overflow-hidden"
    >
      {/* Mobile History or Context Overlay Drawer */}
      {(mobileHistoryOpen || mobileContextOpen) && (
        <div
          className="fixed inset-0 z-40 bg-slate-950/40 xl:hidden"
          onClick={() => {
            setMobileHistoryOpen(false);
            setMobileContextOpen(false);
          }}
          aria-hidden="true"
        />
      )}

      {/* LEFT PANEL: COLLAPSIBLE PERSISTENT CONVERSATIONS */}
      {(showHistoryPanel || mobileHistoryOpen) && (
        <Card
          className={`${
            mobileHistoryOpen
              ? 'fixed inset-y-3 left-3 z-50 flex w-72 shadow-2xl md:static md:z-auto md:shadow-none'
              : 'hidden md:flex w-56 xl:w-64 2xl:w-72'
          } flex-col shrink-0 p-3.5 gap-3 min-h-0 h-full`}
        >
          <div className="flex items-center gap-2">
            <Button onClick={handleNewChat} className="flex-1 justify-center">
              <MessageSquarePlus className="w-4 h-4 mr-2" />
              New Academic Chat
            </Button>
            <button
              type="button"
              onClick={() => {
                setShowHistoryPanel(false);
                setMobileHistoryOpen(false);
              }}
              className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300 shrink-0"
              title="Collapse conversation history"
              aria-label="Collapse conversation history"
            >
              <PanelLeftClose className="w-4 h-4" />
            </button>
          </div>

        <div className="relative">
          <Search className="w-3.5 h-3.5 absolute left-3 top-2.5 text-slate-400" />
          <input
            type="text"
            value={convSearch}
            onChange={(e) => {
              setConvSearch(e.target.value);
              void loadConversationList(e.target.value, showArchived);
            }}
            placeholder="Search conversations..."
            className="w-full pl-8 pr-2.5 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
          />
        </div>

        <div className="flex items-center justify-between text-[11px] text-slate-500 px-1">
          <span>Conversations ({conversations.length})</span>
          <button
            type="button"
            onClick={() => {
              const next = !showArchived;
              setShowArchived(next);
              void loadConversationList(convSearch, next);
            }}
            className="hover:text-indigo-500 underline"
          >
            {showArchived ? 'Hide Archived' : 'Show Archived'}
          </button>
        </div>

        <div className="flex-1 overflow-y-auto space-y-1.5 pr-1">
          {conversations.map((c) => (
            <div
              key={c.id}
              onClick={() => {
                setMobileHistoryOpen(false);
                void openConversation(c.id);
              }}
              className={`group p-2.5 rounded-xl border cursor-pointer transition ${
                activeConv?.id === c.id
                  ? 'border-indigo-500 bg-indigo-50/70 dark:bg-indigo-950/35'
                  : 'border-slate-200/80 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800/40'
              }`}
            >
              <div className="flex items-start justify-between gap-1.5">
                <span className="text-xs font-semibold text-slate-900 dark:text-white line-clamp-2">
                  {c.title}
                </span>
                <div className="flex items-center gap-1 shrink-0 opacity-80">
                  <button
                    type="button"
                    title={c.is_pinned ? 'Unpin' : 'Pin'}
                    onClick={(e) => {
                      e.stopPropagation();
                      void tutorApi.updateConversation(c.id, { is_pinned: !c.is_pinned }).then(() =>
                        loadConversationList(convSearch, showArchived)
                      );
                    }}
                    className={`p-0.5 rounded ${c.is_pinned ? 'text-amber-500' : 'text-slate-400 hover:text-amber-500'}`}
                  >
                    <Pin className="w-3 h-3" />
                  </button>
                  <button
                    type="button"
                    title={c.is_archived ? 'Unarchive' : 'Archive'}
                    onClick={(e) => {
                      e.stopPropagation();
                      void tutorApi.updateConversation(c.id, { is_archived: !c.is_archived }).then(() =>
                        loadConversationList(convSearch, showArchived)
                      );
                    }}
                    className="p-0.5 rounded text-slate-400 hover:text-indigo-500"
                  >
                    <Archive className="w-3 h-3" />
                  </button>
                  <button
                    type="button"
                    title="Delete"
                    onClick={(e) => {
                      e.stopPropagation();
                      void tutorApi.deleteConversation(c.id).then(() => {
                        setConversations((prev) => prev.filter((x) => x.id !== c.id));
                        if (activeConv?.id === c.id) {
                          setActiveConv(null);
                          setMessages([]);
                        }
                      });
                    }}
                    className="p-0.5 rounded text-slate-400 hover:text-rose-500"
                  >
                    <Trash2 className="w-3 h-3" />
                  </button>
                </div>
              </div>
              <div className="mt-1 text-[10px] text-slate-500 flex items-center gap-1.5">
                <span>{c.teaching_mode}</span>
                <span>•</span>
                <span>{c.preferred_language}</span>
              </div>
            </div>
          ))}
        </div>
      </Card>
      )}

      {/* CENTER PANEL: STREAMING WORKSPACE */}
      <Card className="flex-1 flex flex-col min-w-[260px] min-h-0 w-full p-0 overflow-hidden">
        {/* Top Toolbar */}
        <div className="p-3 sm:p-3.5 border-b border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2 bg-slate-50/70 dark:bg-slate-900/60 shrink-0">
          <div className="flex flex-wrap items-center gap-2 min-w-0">
            <button
              type="button"
              onClick={() => {
                if (typeof window !== 'undefined' && window.innerWidth < 768) {
                  setMobileHistoryOpen((v) => !v);
                } else {
                  setShowHistoryPanel((v) => !v);
                }
              }}
              className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300"
              title={showHistoryPanel ? 'Hide Conversation History' : 'Show Conversation History'}
              aria-label={showHistoryPanel ? 'Hide Conversation History' : 'Show Conversation History'}
            >
              {showHistoryPanel ? <PanelLeftClose className="w-4 h-4" /> : <PanelLeftOpen className="w-4 h-4" />}
            </button>
            <select
              aria-label="Subject"
              value={subjectId ?? ''}
              onChange={(e) => setSubjectId(e.target.value ? Number(e.target.value) : null)}
              className="text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-1.5"
            >
              <option value="">All Subjects</option>
              {subjects.map((s) => (
                <option key={s.id} value={s.id}>{s.code} — {s.name}</option>
              ))}
            </select>

            <select
              aria-label="Teaching Mode"
              value={teachingMode}
              onChange={(e) => setTeachingMode(e.target.value as TeachingMode)}
              className="text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-1.5"
            >
              {TEACHING_MODES.map((m) => (
                <option key={m.value} value={m.value}>{m.label}</option>
              ))}
            </select>

            {teachingMode === 'examination' && (
              <select
                aria-label="Exam Marks"
                value={examMarks}
                onChange={(e) => setExamMarks(Number(e.target.value))}
                className="text-xs rounded-lg border border-amber-300 dark:border-amber-700 bg-amber-50 dark:bg-amber-950/40 px-2 py-1.5 font-semibold"
              >
                {[1, 2, 3, 5, 7, 8, 10, 15].map((m) => (
                  <option key={m} value={m}>{m} Marks</option>
                ))}
              </select>
            )}

            <select
              aria-label="Source Mode"
              value={sourceMode}
              onChange={(e) => setSourceMode(e.target.value as SourceMode)}
              className="text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-1.5"
            >
              {SOURCE_MODES.map((s) => (
                <option key={s.value} value={s.value}>{s.label}</option>
              ))}
            </select>

            {sourceMode === 'selected_document' && (
              <select
                aria-label="Selected Document"
                value={selectedDocId ?? ''}
                onChange={(e) => setSelectedDocId(e.target.value ? Number(e.target.value) : null)}
                className="text-xs rounded-lg border border-indigo-300 dark:border-indigo-700 bg-white dark:bg-slate-900 px-2.5 py-1.5 max-w-[180px]"
              >
                <option value="">Choose document...</option>
                {documents.map((d) => (
                  <option key={d.id} value={d.id}>{d.filename}</option>
                ))}
              </select>
            )}

            <select
              aria-label="Language"
              value={language}
              onChange={(e) => setLanguage(e.target.value as TutorLanguage)}
              className="text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-1.5"
            >
              {LANGUAGES.map((l) => (
                <option key={l.value} value={l.value}>{l.label}</option>
              ))}
            </select>
          </div>

          <div className="flex items-center gap-1.5">
            {activeConv && (
              <>
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={!hasValidAssistantContent || isStreaming || exportingPdf}
                  onClick={() => void handleExportPdf()}
                  title={hasValidAssistantContent ? 'Export conversation to PDF' : 'Requires a completed assistant answer first'}
                >
                  <Download className="w-3.5 h-3.5 mr-1" /> {exportingPdf ? 'Exporting...' : 'PDF'}
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={!hasValidAssistantContent || isStreaming}
                  onClick={handleGenerateCardsFromChat}
                  title={hasValidAssistantContent ? 'Create flashcards from this conversation' : 'Requires a completed assistant answer first'}
                >
                  <Layers className="w-3.5 h-3.5 mr-1" /> Flashcards
                </Button>
              </>
            )}
            <button
              type="button"
              onClick={toggleExpandChat}
              className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border text-xs font-medium transition ${
                isExpandedChat
                  ? 'border-indigo-400 bg-indigo-50 dark:bg-indigo-950/50 text-indigo-700 dark:text-indigo-300'
                  : 'border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800'
              }`}
              title={isExpandedChat ? 'Restore sidebars' : 'Expand chat to full workspace width'}
              aria-label={isExpandedChat ? 'Restore Panels' : 'Expand Chat'}
            >
              {isExpandedChat ? <Minimize2 className="w-3.5 h-3.5" /> : <Maximize2 className="w-3.5 h-3.5" />}
              <span className="hidden sm:inline">{isExpandedChat ? 'Restore Panels' : 'Expand Chat'}</span>
            </button>
            <button
              type="button"
              onClick={() => {
                if (typeof window !== 'undefined' && window.innerWidth < 1280) {
                  setMobileContextOpen((v) => !v);
                } else {
                  setMobileContextOpen(false);
                  setShowContextPanel((v) => !v);
                }
              }}
              className="inline-flex p-1.5 rounded-lg hover:bg-slate-200 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300"
              title="Toggle Academic Context Panel"
              aria-label={showContextPanel ? 'Hide Academic Context Panel' : 'Show Academic Context Panel'}
            >
              {showContextPanel ? <PanelRightClose className="w-4 h-4" /> : <PanelRightOpen className="w-4 h-4" />}
            </button>
          </div>
        </div>

        {/* Notifications */}
        {errorMsg && (
          <div className="mx-4 mt-3 p-3 rounded-xl border border-rose-200 dark:border-rose-800 bg-rose-50 dark:bg-rose-950/40 text-xs text-rose-700 dark:text-rose-300 flex items-center justify-between">
            <span>{errorMsg}</span>
            <button type="button" onClick={() => setErrorMsg(null)} className="underline ml-3">Dismiss</button>
          </div>
        )}
        {toastMsg && (
          <div className="mx-4 mt-3 p-2.5 rounded-xl border border-emerald-200 dark:border-emerald-800 bg-emerald-50 dark:bg-emerald-950/40 text-xs text-emerald-700 dark:text-emerald-300">
            {toastMsg}
          </div>
        )}

        {/* Messages Feed */}
        <div
          ref={messagesContainerRef}
          onScroll={handleMessagesScroll}
          data-testid="tutor-messages-scroll"
          className="relative flex-1 min-h-0 overflow-y-auto overflow-x-hidden p-4 md:p-6 space-y-5"
        >
          {messages.length === 0 && !isStreaming && (
            <div className="h-full flex flex-col items-center justify-center text-center max-w-2xl mx-auto space-y-4">
              <div className="w-12 h-12 rounded-2xl bg-indigo-500/10 text-indigo-500 flex items-center justify-center">
                <Sparkles className="w-6 h-6" />
              </div>
              <h2 className="text-xl font-bold text-slate-900 dark:text-white">
                StudyOrbit AI Personal Tutor Studio
              </h2>
              <p className="text-sm text-slate-500 dark:text-slate-400">
                Ask conceptual questions, solve university numericals, practice 5/10-mark exam answers,
                or ground explanations strictly inside your uploaded syllabus & PDFs with verified page citations.
              </p>
              <div className="flex flex-wrap justify-center gap-2">
                {[
                  'Explain Dijkstra shortest path with a dry run',
                  'Give a 10-mark exam answer on OSI vs TCP/IP',
                  'Quiz me for a Viva on DBMS Normalization',
                ].map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    onClick={() => void handleSend(prompt)}
                    className="text-xs px-3 py-1.5 rounded-full border border-slate-200 dark:border-slate-700 hover:border-indigo-400 hover:text-indigo-600 dark:hover:text-indigo-400 transition"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex gap-3 ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
            >
              {msg.role === 'assistant' && (
                <div className="w-8 h-8 rounded-full bg-indigo-600 text-white flex items-center justify-center shrink-0 mt-1">
                  <Bot className="w-4 h-4" />
                </div>
              )}

              <div
                className={`min-w-0 rounded-2xl px-4 py-3 sm:px-5 sm:py-3.5 ${
                  msg.role === 'user'
                    ? 'max-w-[82%] bg-indigo-600 text-white shadow-sm'
                    : `w-full ${isExpandedChat ? 'max-w-[min(98%,1180px)]' : 'max-w-[min(94%,980px)]'} bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-slate-900 dark:text-slate-100`
                }`}
              >
                {msg.role === 'user' ? (
                  <p className="text-sm whitespace-pre-wrap">{msg.content}</p>
                ) : (
                  <div className="space-y-3">
                    {msg.status === 'failed' ? (
                      <div className="p-3 rounded-xl border border-rose-200 dark:border-rose-800/70 bg-rose-50/70 dark:bg-rose-950/30 space-y-2">
                        <p className="text-xs font-medium text-rose-700 dark:text-rose-300">
                          {msg.error_message || 'Request failed.'}
                        </p>
                        <Button
                          size="sm"
                          variant="secondary"
                          disabled={isStreaming || retryingMsgId !== null}
                          onClick={() => void handleRetryFailed(msg.id)}
                        >
                          <RefreshCw className={`w-3 h-3 mr-1.5 ${retryingMsgId === msg.id ? 'animate-spin' : ''}`} />
                          {retryingMsgId === msg.id ? 'Retrying...' : 'Retry Failed Response'}
                        </Button>
                      </div>
                    ) : (
                      <>
                        {Boolean((msg.metadata_json as Record<string, unknown>)?.no_matching_doc_excerpts) && (
                          <div className="text-[11px] px-2.5 py-1 rounded-lg bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800/60 text-amber-700 dark:text-amber-300">
                            Hybrid Mode: No matching document excerpt found — answered from general curriculum knowledge without document citations.
                          </div>
                        )}
                        <AcademicMarkdownRenderer content={msg.content} />
                      </>
                    )}

                    {/* Verified Citations Pills */}
                    {msg.citations && msg.citations.length > 0 && (
                      <div className="pt-2 border-t border-slate-200 dark:border-slate-800 space-y-1.5">
                        <span className="text-[11px] font-semibold text-emerald-600 dark:text-emerald-400 flex items-center gap-1">
                          <ShieldCheck className="w-3.5 h-3.5" />
                          Verified Source Citations
                        </span>
                        <div className="flex flex-wrap gap-1.5">
                          {msg.citations.map((cit, cIdx) => (
                            <button
                              key={cIdx}
                              type="button"
                              onClick={() => void handleOpenCitation(cit)}
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-[11px] text-slate-700 dark:text-slate-200 hover:border-indigo-400 transition"
                            >
                              <FileSearch className="w-3 h-3 text-indigo-500" />
                              <span>{cit.document_title}</span>
                              {cit.page_number ? <span className="text-slate-400">p.{cit.page_number}</span> : null}
                            </button>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Assistant Actions Bar */}
                    <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-[11px] text-slate-400">
                      <span>
                        StudyOrbit Tutor
                        {msg.duration_ms ? ` • ${msg.duration_ms}ms` : ''}
                      </span>
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => {
                            void navigator.clipboard.writeText(msg.content);
                            setCopiedId(msg.id);
                            setTimeout(() => setCopiedId(null), 1500);
                          }}
                          className="hover:text-slate-700 dark:hover:text-slate-200 inline-flex items-center gap-1"
                        >
                          {copiedId === msg.id ? <Check className="w-3 h-3 text-emerald-500" /> : <Copy className="w-3 h-3" />}
                          <span>Copy</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleSaveAnswerAsNote(msg)}
                          className="hover:text-indigo-500 inline-flex items-center gap-1"
                        >
                          <NotebookPen className="w-3 h-3" /> Save Note
                        </button>
                      </div>
                    </div>
                  </div>
                )}
              </div>

              {msg.role === 'user' && (
                <div className="w-8 h-8 rounded-full bg-slate-200 dark:bg-slate-700 flex items-center justify-center shrink-0 mt-1">
                  <UserIcon className="w-4 h-4 text-slate-700 dark:text-slate-200" />
                </div>
              )}
            </div>
          ))}

          {isStreaming && (
            <div className="flex gap-3 justify-start">
              <div className="w-8 h-8 rounded-full bg-indigo-600 text-white flex items-center justify-center shrink-0 mt-1">
                <Loader2 className="w-4 h-4 animate-spin" />
              </div>
              <div className={`w-full ${isExpandedChat ? 'max-w-[min(98%,1180px)]' : 'max-w-[min(94%,980px)]'} min-w-0 rounded-2xl px-4 py-3 sm:px-5 sm:py-3.5 bg-slate-50 dark:bg-slate-900 border border-indigo-200 dark:border-indigo-800 space-y-2`}>
                {retrievalBadge && (
                  <span className="inline-block text-[11px] px-2 py-0.5 rounded bg-indigo-100 dark:bg-indigo-950 text-indigo-600 dark:text-indigo-300">
                    {retrievalBadge}
                  </span>
                )}
                {streamingContent ? (
                  <AcademicMarkdownRenderer content={streamingContent} isStreaming />
                ) : (
                  <p className="text-xs text-slate-500 animate-pulse">{TUTOR_STAGES[tutorStageIdx]}</p>
                )}
              </div>
            </div>
          )}
          <div ref={chatEndRef} />
          {showScrollBottomBtn && (
            <div className="sticky bottom-2 flex justify-center pointer-events-none">
              <button
                type="button"
                onClick={() => {
                  shouldAutoScrollRef.current = true;
                  setShowScrollBottomBtn(false);
                  chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
                }}
                className="pointer-events-auto px-3 py-1.5 rounded-full text-xs font-semibold bg-indigo-600 text-white shadow-lg hover:bg-indigo-700 transition-colors"
              >
                Jump to latest &darr;
              </button>
            </div>
          )}
        </div>

        {/* Bottom Composer */}
        <div className="shrink-0 p-3.5 border-t border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950/60 space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
            <div className="flex items-center gap-4">
              <label className="inline-flex items-center gap-1.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={usePersonalContext}
                  onChange={(e) => setUsePersonalContext(e.target.checked)}
                />
                <span>Use Personal Academic Context</span>
              </label>
              <label className="inline-flex items-center gap-1.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={includeDiagram}
                  onChange={(e) => setIncludeDiagram(e.target.checked)}
                />
                <span>Include Diagram</span>
              </label>
            </div>
            {activeConv && messages.length > 0 && !isStreaming && (
              <button
                type="button"
                disabled={isRegenerating}
                onClick={() => void handleRegenerateLast()}
                className="inline-flex items-center gap-1 hover:text-indigo-500 disabled:opacity-50"
              >
                <RefreshCw className={`w-3 h-3 ${isRegenerating ? 'animate-spin' : ''}`} />{' '}
                {isRegenerating ? 'Regenerating...' : 'Regenerate Last'}
              </button>
            )}
          </div>

          <div className="flex gap-2 items-end">
            <textarea
              rows={2}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  void handleSend();
                }
              }}
              placeholder="Ask your AI Personal Tutor... (Enter to send, Shift+Enter for newline)"
              className="flex-1 min-w-0 resize-none rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
            {isStreaming ? (
              <Button variant="destructive" onClick={handleStopStreaming}>
                <Square className="w-4 h-4 mr-1.5" /> Stop
              </Button>
            ) : (
              <Button onClick={() => void handleSend()} disabled={!input.trim()}>
                <Send className="w-4 h-4 mr-1.5" /> Ask Tutor
              </Button>
            )}
          </div>
        </div>
      </Card>

      {/* RIGHT PANEL: COLLAPSIBLE ACADEMIC CONTEXT INSPECTOR */}
      {(showContextPanel || mobileContextOpen) && (
        <Card
          className={`${
            mobileContextOpen
              ? 'fixed inset-y-3 right-3 z-50 flex w-72 shadow-2xl xl:static xl:z-auto xl:shadow-none'
              : 'hidden xl:flex w-64 2xl:w-72'
          } flex-col shrink-0 p-4 gap-4 overflow-y-auto min-h-0 h-full`}
        >
          <div className="flex items-center justify-between gap-2 xl:hidden">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-400">Context Panel</span>
            <button
              type="button"
              onClick={() => setMobileContextOpen(false)}
              className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300"
              aria-label="Close context drawer"
            >
              <PanelRightClose className="w-4 h-4" />
            </button>
          </div>
          <div>
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">
              Active Academic Context
            </h3>
            {selectedSubjectObj ? (
              <div className="p-3 rounded-xl bg-indigo-50/70 dark:bg-indigo-950/30 border border-indigo-200 dark:border-indigo-800 space-y-1">
                <p className="text-xs font-bold text-indigo-600 dark:text-indigo-300">{selectedSubjectObj.code}</p>
                <p className="text-sm font-semibold text-slate-900 dark:text-white">{selectedSubjectObj.name}</p>
                <p className="text-[11px] text-slate-500">{selectedSubjectObj.units?.length || 0} syllabus units loaded</p>
              </div>
            ) : (
              <p className="text-xs text-slate-500">All enrolled subjects are active in tutor context.</p>
            )}
          </div>

          <div className="space-y-1.5">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400">
              Study Materials ({documents.length})
            </h3>
            {documents.slice(0, 6).map((d) => {
              const idxStatus = (d.indexing_status || 'pending').toLowerCase();
              const isBusy = indexingDocId === d.id;
              return (
                <div key={d.id} className="p-2.5 rounded-lg border border-slate-200 dark:border-slate-800 text-xs space-y-1.5 min-w-0">
                  <div className="flex items-center justify-between gap-2 min-w-0">
                    <span className="truncate font-medium text-slate-700 dark:text-slate-200 min-w-0" title={d.filename}>
                      {d.filename}
                    </span>
                    <span
                      className={`text-[10px] px-1.5 py-0.5 rounded font-semibold shrink-0 uppercase ${
                        idxStatus === 'completed' || idxStatus === 'indexed'
                          ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300'
                          : idxStatus === 'failed'
                          ? 'bg-rose-100 text-rose-700 dark:bg-rose-950/50 dark:text-rose-300'
                          : 'bg-amber-100 text-amber-700 dark:bg-amber-950/50 dark:text-amber-300'
                      }`}
                    >
                      {isBusy ? 'preparing...' : idxStatus === 'completed' || idxStatus === 'indexed' ? 'ready' : idxStatus}
                    </span>
                  </div>
                  <div className="flex items-center justify-between gap-2 text-[10px] text-slate-500">
                    <span className="truncate">
                      {d.indexed_chunks_count || 0} sections
                    </span>
                    <button
                      type="button"
                      disabled={isBusy || indexingDocId !== null}
                      onClick={() => void handleInlineIndexDocument(d, idxStatus === 'completed' || idxStatus === 'indexed')}
                      className="text-indigo-600 dark:text-indigo-400 hover:underline font-semibold shrink-0 disabled:opacity-50"
                    >
                      {idxStatus === 'completed' || idxStatus === 'indexed' ? 'Refresh' : 'Prepare'}
                    </button>
                  </div>
                </div>
              );
            })}
          </div>

          {onNavigate && (
            <div className="pt-2 border-t border-slate-200 dark:border-slate-800 space-y-2">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                Learning Studio Shortcuts
              </h3>
              <Button variant="secondary" size="sm" className="w-full justify-start" onClick={() => onNavigate('learning-studio')}>
                <BookOpen className="w-3.5 h-3.5 mr-2" /> Notes & Formula Sheets
              </Button>
              <Button variant="secondary" size="sm" className="w-full justify-start" onClick={() => onNavigate('documents')}>
                <FileText className="w-3.5 h-3.5 mr-2" /> Prepare Documents
              </Button>
            </div>
          )}
        </Card>
      )}

      {/* Citation Source Page Preview Modal */}
      <Modal
        isOpen={previewModalOpen}
        onClose={() => setPreviewModalOpen(false)}
        title={previewData ? `${previewData.document_title} — Page ${previewData.page_number} of ${previewData.total_pages}` : 'Document Source Excerpt'}
        maxWidth="xl"
      >
        {previewLoading ? (
          <div className="py-10 flex items-center justify-center gap-2 text-sm text-slate-500">
            <Loader2 className="w-4 h-4 animate-spin" /> Loading source page...
          </div>
        ) : previewData ? (
          <div className="space-y-4">
            <div className="flex items-center justify-between text-xs text-slate-500">
              <span>File type: {previewData.file_type.toUpperCase()}</span>
              <div className="flex gap-2">
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={previewData.page_number <= 1}
                  onClick={() => void handleOpenCitation({
                    document_id: previewData.document_id,
                    document_title: previewData.document_title,
                    page_number: previewData.page_number - 1,
                    excerpt: '',
                    relevance_score: 1,
                    verified: true,
                  })}
                >
                  Prev Page
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={previewData.page_number >= previewData.total_pages}
                  onClick={() => void handleOpenCitation({
                    document_id: previewData.document_id,
                    document_title: previewData.document_title,
                    page_number: previewData.page_number + 1,
                    excerpt: '',
                    relevance_score: 1,
                    verified: true,
                  })}
                >
                  Next Page
                </Button>
              </div>
            </div>
            <pre className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs md:text-sm whitespace-pre-wrap max-h-[55vh] overflow-y-auto text-slate-800 dark:text-slate-200 leading-relaxed">
              {previewData.page_text}
            </pre>
          </div>
        ) : null}
      </Modal>
    </div>
  );
};
