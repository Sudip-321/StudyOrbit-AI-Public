import { apiClient, getStoredTokens } from './client';

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1';

export type QuestionType =
  | 'mcq'
  | 'multi_select'
  | 'true_false'
  | 'fill_blank'
  | 'match_following'
  | 'short_answer'
  | 'long_answer'
  | 'numerical'
  | 'conceptual'
  | 'programming'
  | 'diagram';

export type AssessmentMode =
  | 'practice'
  | 'mock_exam'
  | 'adaptive'
  | 'incorrect_revision'
  | 'paper';

export type AssessmentSourceMode =
  | 'syllabus'
  | 'documents'
  | 'notes'
  | 'past_paper'
  | 'weak_topics'
  | 'question_bank'
  | 'hybrid';

export type DifficultyLevel =
  | 'beginner'
  | 'easy'
  | 'medium'
  | 'hard'
  | 'advanced'
  | 'adaptive';

export type AssessmentLanguage = 'en' | 'hi' | 'ne' | 'en_hi' | 'en_ne';

export interface QuestionBankItemData {
  id: number;
  user_id: number;
  subject_id?: number | null;
  unit_id?: number | null;
  topic_id?: number | null;
  document_id?: number | null;
  question_type: QuestionType | string;
  difficulty: string;
  origin_type: string;
  prompt_text: string;
  code_snippet?: string | null;
  diagram_mermaid?: string | null;
  options_json: any;
  correct_answer_json: any;
  answer_explanation: string;
  rubric_json: Record<string, any>;
  numerical_config_json: Record<string, any>;
  accepted_variants_json: string[];
  citations_json: Array<Record<string, any>>;
  hints_json: string[];
  default_marks: number;
  is_bookmarked: boolean;
  times_attempted: number;
  times_correct: number;
  created_at: string;
  updated_at: string;
}

export interface BlueprintSectionSpec {
  section_label: string;
  title: string;
  question_type: QuestionType | string;
  difficulty: Exclude<DifficultyLevel, 'adaptive'>;
  question_count: number;
  required_count?: number;
  marks_per_question: number;
  negative_marks_per_wrong: number;
}

export interface AssessmentGeneratePayload {
  title?: string;
  mode: AssessmentMode;
  source_mode: AssessmentSourceMode;
  subject_ids?: number[];
  unit_ids?: number[];
  topic_ids?: number[];
  document_ids?: number[];
  note_ids?: number[];
  question_bank_item_ids?: number[];
  question_count?: number;
  question_types?: string[];
  difficulty?: DifficultyLevel;
  language?: AssessmentLanguage;
  time_limit_minutes?: number | null;
  negative_marking_ratio?: number;
  partial_marking_enabled?: boolean;
  immediate_feedback?: boolean | null;
  show_explanations?: boolean;
  academic_system?: 'semester' | 'annual' | 'trimester' | 'other';
  instructions?: string;
  sections?: BlueprintSectionSpec[];
  client_request_id?: string;
}

export interface SafeAssessmentQuestion {
  id: number;
  section_id?: number | null;
  order_index: number;
  question_type: QuestionType | string;
  subject_id?: number | null;
  unit_id?: number | null;
  topic_id?: number | null;
  topic_label?: string | null;
  difficulty: string;
  max_marks: number;
  negative_marks: number;
  origin_type: string;
  prompt_text: string;
  code_snippet?: string | null;
  diagram_mermaid?: string | null;
  options_json: any;
  citations_json: Array<Record<string, any>>;
  hints_count: number;
}

export interface AssessmentSectionData {
  id: number;
  section_label: string;
  title: string;
  section_order: number;
  question_type: string;
  difficulty: string;
  question_count: number;
  required_count: number;
  marks_per_question: number;
  total_section_marks: number;
  negative_marks_per_wrong: number;
}

export interface AssessmentSummaryData {
  id: number;
  title: string;
  description?: string | null;
  mode: AssessmentMode | string;
  source_mode: string;
  subject_ids_json: number[];
  language: string;
  difficulty: string;
  academic_system: string;
  total_questions: number;
  total_marks: number;
  time_limit_minutes?: number | null;
  negative_marking_ratio: number;
  immediate_feedback: boolean;
  generation_status: string;
  generation_notes?: string | null;
  created_at: string;
  subject_names?: string[];
  attempts_count?: number;
  latest_attempt_id?: number | null;
  latest_attempt_status?: string | null;
  latest_score_percent?: number | null;
  is_archived?: boolean;
}

export interface AssessmentDetailData extends AssessmentSummaryData {
  instructions: string;
  blueprint_json: Record<string, any>;
  sections: AssessmentSectionData[];
  questions: SafeAssessmentQuestion[];
}

export interface AttemptStatusData {
  id: number;
  assessment_id: number;
  attempt_number: number;
  status: 'in_progress' | 'submitted' | 'evaluated' | 'expired' | string;
  started_at: string;
  server_expires_at?: string | null;
  remaining_seconds?: number | null;
  submitted_at?: string | null;
  last_saved_at?: string | null;
  time_spent_seconds: number;
  adaptive_current_difficulty: string;
  total_max_marks: number;
  obtained_marks: number;
  objective_marks: number;
  ai_estimated_subjective_marks: number;
  correct_count: number;
  incorrect_count: number;
  unanswered_count: number;
  pending_subjective_count: number;
  evaluation_version: number;
  report_summary_json: Record<string, any>;
}

export interface AttemptQuestionItem extends SafeAssessmentQuestion {
  answer_payload: any;
  is_marked_for_review: boolean;
  is_skipped: boolean;
  hint_revealed: boolean;
  revealed_hints: string[];
  scoring_status: string;
  is_correct?: boolean | null;
  awarded_marks: number;
  evaluation_feedback_json: Record<string, any>;
  // Only populated after attempt finalization (never during in_progress)
  correct_answer_json?: any;
  answer_explanation?: string;
  rubric_json?: Record<string, any>;
}

export interface AttemptDetailResponse {
  attempt: AttemptStatusData;
  assessment: AssessmentSummaryData & {
    instructions?: string;
    sections?: AssessmentSectionData[];
  };
  questions: AttemptQuestionItem[];
  adaptive_current_difficulty?: string;
  revealed_hints?: string[];
  immediate_feedback?: {
    scoring_status: string;
    is_correct?: boolean | null;
    awarded_marks: number;
    feedback?: Record<string, any>;
    correct_answer_json?: any;
    answer_explanation?: string;
  } | null;
}

export interface TopicEvidenceData {
  id: number;
  subject_id?: number | null;
  unit_id?: number | null;
  topic_id?: number | null;
  topic_label: string;
  total_questions_attempted: number;
  correct_count: number;
  incorrect_count: number;
  total_marks_possible: number;
  total_marks_earned: number;
  accuracy_percent: number;
  evidence_status: 'strong_evidence' | 'developing' | 'needs_additional_practice' | 'insufficient_evidence' | string;
  last_difficulty: string;
  weak_concepts_json: string[];
  last_assessed_at?: string | null;
}

export interface RevisionRecommendationData {
  id: number;
  attempt_id?: number | null;
  viva_session_id?: number | null;
  subject_id?: number | null;
  topic_id?: number | null;
  topic_label: string;
  reason: string;
  priority: string;
  recommended_duration_minutes: number;
  suggested_date?: string | null;
  suggested_start_time?: string | null;
  suggested_end_time?: string | null;
  status: 'pending' | 'approved' | 'dismissed' | string;
  revision_schedule_id?: number | null;
  study_session_id?: number | null;
  created_at: string;
}

export interface AssessmentAnalyticsData {
  insufficient_data?: boolean;
  total_assessments: number;
  completed_quizzes?: number;
  completed_mock_exams?: number;
  in_progress_assessments?: number;
  total_attempts: number;
  completed_attempts: number;
  average_percentage?: number;
  average_accuracy_percent: number;
  average_objective_percent?: number | null;
  best_score_percent: number;
  available_incorrect_questions?: number;
  weak_topics_count?: number;
  total_viva_sessions: number;
  completed_viva_sessions: number;
  viva_average_percent: number;
  recent_attempts: Array<{
    attempt_id: number;
    assessment_id: number;
    title: string;
    mode: string;
    status: string;
    score_percent: number;
    obtained_marks: number;
    total_max_marks: number;
    submitted_at?: string | null;
  }>;
  history?: Array<Record<string, any>>;
  score_trend?: Array<{ label: string; score_percent: number; mode: string; date: string }>;
  subject_accuracy: Array<{
    topic_label: string;
    accuracy_percent: number;
    attempts: number;
    status: string;
  }>;
  subject_performance?: Array<{
    subject_id?: number | null;
    subject_name: string;
    average_score: number;
    attempts_count: number;
  }>;
  difficulty_distribution: Record<string, number>;
  question_type_distribution: Record<string, number>;
}

export type VivaMode = 'subject' | 'project_viva';
export type ExaminerStyle =
  | 'friendly_professor'
  | 'standard_university'
  | 'strict_academic'
  | 'conceptual_interviewer'
  | 'project_viva_examiner';

export interface VivaTurnData {
  id: number;
  viva_session_id: number;
  turn_number: number;
  question_text: string;
  question_focus: string;
  target_concepts_json: string[];
  student_answer_text?: string | null;
  input_mode: 'text' | 'voice_transcript' | string;
  was_transcript_edited: boolean;
  is_skipped: boolean;
  evaluation_status: string;
  ai_estimated_marks: number;
  max_marks: number;
  evaluation_json: Record<string, any>;
  created_at: string;
}

export interface VivaSessionData {
  id: number;
  title: string;
  viva_mode: VivaMode | string;
  subject_id?: number | null;
  unit_id?: number | null;
  topic_id?: number | null;
  document_id?: number | null;
  examiner_style: ExaminerStyle | string;
  difficulty: string;
  language: 'en' | 'hi' | 'ne' | string;
  target_question_count: number;
  duration_minutes: number;
  status: 'in_progress' | 'paused' | 'completed' | 'expired' | 'cancelled' | 'archived' | string;
  started_at: string;
  server_expires_at?: string | null;
  completed_at?: string | null;
  voice_mode_enabled: boolean;
  voice_provider_info: string;
  overall_ai_estimated_score: number;
  max_score: number;
  workflow_id?: string | null;
  final_report_json: Record<string, any>;
  turns: VivaTurnData[];
  remaining_seconds?: number | null;
  subject_name?: string | null;
  document_filename?: string | null;
  document_indexing_status?: string | null;
  questions_answered?: number;
  evaluated_count?: number;
  display_status?: string;
  score_status?: 'not_evaluated' | 'provisional' | 'final' | string;
  evaluation_state?: string;
}

export const assessmentsApi = {
  // Question Bank
  listQuestionBank: async (params?: {
    subject_id?: number;
    difficulty?: string;
    question_type?: string;
    bookmarked_only?: boolean;
    incorrect_only?: boolean;
    q?: string;
  }): Promise<QuestionBankItemData[]> => {
    const sp = new URLSearchParams();
    if (params?.subject_id) sp.append('subject_id', String(params.subject_id));
    if (params?.difficulty) sp.append('difficulty', params.difficulty);
    if (params?.question_type) sp.append('question_type', params.question_type);
    if (params?.bookmarked_only) sp.append('bookmarked_only', 'true');
    if (params?.incorrect_only) sp.append('incorrect_only', 'true');
    if (params?.q) sp.append('q', params.q);
    const qs = sp.toString();
    return apiClient<QuestionBankItemData[]>(`/assessments/question-bank${qs ? `?${qs}` : ''}`);
  },

  createBankQuestion: async (payload: {
    subject_id?: number | null;
    unit_id?: number | null;
    topic_id?: number | null;
    question_type: string;
    difficulty: string;
    prompt_text: string;
    options_json?: any;
    correct_answer_json?: any;
    answer_explanation?: string;
    default_marks?: number;
    origin_type?: string;
  }): Promise<QuestionBankItemData> => {
    return apiClient<QuestionBankItemData>('/assessments/question-bank', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  updateBankQuestion: async (
    itemId: number,
    payload: {
      prompt_text?: string;
      difficulty?: string;
      answer_explanation?: string;
      is_bookmarked?: boolean;
    }
  ): Promise<QuestionBankItemData> => {
    return apiClient<QuestionBankItemData>(`/assessments/question-bank/${itemId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  },

  deleteBankQuestion: async (itemId: number): Promise<void> => {
    return apiClient<void>(`/assessments/question-bank/${itemId}`, {
      method: 'DELETE',
    });
  },

  // Assessment & Paper Generation
  generateAssessment: async (payload: AssessmentGeneratePayload): Promise<AssessmentDetailData> => {
    return apiClient<AssessmentDetailData>('/assessments/generate', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  listAssessments: async (
    params?:
      | string
      | {
          mode?: string;
          subject_id?: number;
          difficulty?: string;
          status_filter?: string;
          q?: string;
          sort_order?: 'newest' | 'oldest' | string;
          include_archived?: boolean;
        }
  ): Promise<AssessmentSummaryData[]> => {
    if (typeof params === 'string') {
      return apiClient<AssessmentSummaryData[]>(`/assessments?mode=${encodeURIComponent(params)}`);
    }
    const sp = new URLSearchParams();
    if (params?.mode) sp.append('mode', params.mode);
    if (params?.subject_id) sp.append('subject_id', String(params.subject_id));
    if (params?.difficulty) sp.append('difficulty', params.difficulty);
    if (params?.status_filter) sp.append('status_filter', params.status_filter);
    if (params?.q) sp.append('q', params.q);
    if (params?.sort_order) sp.append('sort_order', params.sort_order);
    if (params?.include_archived) sp.append('include_archived', 'true');
    const qs = sp.toString();
    return apiClient<AssessmentSummaryData[]>(`/assessments${qs ? `?${qs}` : ''}`);
  },

  archiveAssessment: async (assessmentId: number, archived = true): Promise<AssessmentSummaryData> => {
    return apiClient<AssessmentSummaryData>(
      `/assessments/${assessmentId}/archive?archived=${archived ? 'true' : 'false'}`,
      { method: 'POST' }
    );
  },

  getAssessmentSafe: async (assessmentId: number): Promise<AssessmentDetailData> => {
    return apiClient<AssessmentDetailData>(`/assessments/${assessmentId}`);
  },

  // Attempt Execution, Auto-Save, Server Timer & Submission
  startOrResumeAttempt: async (assessmentId: number, forceNew = false): Promise<AttemptDetailResponse> => {
    return apiClient<AttemptDetailResponse>(
      `/assessments/${assessmentId}/attempts/start?force_new=${forceNew ? 'true' : 'false'}`,
      { method: 'POST' }
    );
  },

  getAttempt: async (attemptId: number): Promise<AttemptDetailResponse> => {
    return apiClient<AttemptDetailResponse>(`/assessments/attempts/${attemptId}`);
  },

  saveAttemptAnswer: async (
    attemptId: number,
    payload: {
      question_id: number;
      answer_payload: any;
      is_marked_for_review?: boolean;
      is_skipped?: boolean;
      request_hint?: boolean;
    }
  ): Promise<AttemptDetailResponse & { remaining_seconds?: number | null }> => {
    return apiClient(`/assessments/attempts/${attemptId}/answer`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
  },

  submitAttempt: async (
    attemptId: number,
    payload?: { idempotency_key?: string; answers?: Array<{ question_id: number; answer_payload: any }> }
  ): Promise<AttemptDetailResponse> => {
    return apiClient<AttemptDetailResponse>(`/assessments/attempts/${attemptId}/submit`, {
      method: 'POST',
      body: JSON.stringify(payload || {}),
    });
  },

  reevaluateSubjective: async (attemptId: number, questionId: number): Promise<AttemptDetailResponse> => {
    return apiClient<AttemptDetailResponse>(`/assessments/attempts/${attemptId}/reevaluate`, {
      method: 'POST',
      body: JSON.stringify({ question_id: questionId }),
    });
  },

  // Analytics, Evidence & Planner Integration
  getAnalytics: async (): Promise<AssessmentAnalyticsData> => {
    return apiClient<AssessmentAnalyticsData>('/assessments/analytics');
  },

  listTopicEvidence: async (): Promise<TopicEvidenceData[]> => {
    return apiClient<TopicEvidenceData[]>('/assessments/topic-evidence');
  },

  listRevisionRecommendations: async (): Promise<RevisionRecommendationData[]> => {
    return apiClient<RevisionRecommendationData[]>('/assessments/revision-recommendations');
  },

  actOnRevisionRecommendation: async (
    recId: number,
    action: 'approve' | 'dismiss',
    overrideDate?: string
  ): Promise<RevisionRecommendationData> => {
    return apiClient<RevisionRecommendationData>(`/assessments/revision-recommendations/${recId}/action`, {
      method: 'POST',
      body: JSON.stringify({ action, override_date: overrideDate || null }),
    });
  },

  // Protected PDF / Markdown Exports
  exportArtifact: async (
    sourceType:
      | 'assessment_question_paper'
      | 'assessment_answer_key'
      | 'assessment_report'
      | 'viva_sheet'
      | 'viva_report',
    sourceId: number,
    format: 'pdf' | 'md' = 'pdf'
  ): Promise<{ export_id: number; filename: string; download_url: string }> => {
    const rec = await apiClient<{ export_id: number; filename: string; download_url: string }>(
      `/assessments/export/${sourceType}/${sourceId}?export_format=${format}`,
      { method: 'POST' }
    );
    const tokens = getStoredTokens();
    const dlResp = await fetch(`${API_BASE_URL}/learning/exports/${rec.export_id}/download`, {
      headers: tokens?.access_token ? { Authorization: `Bearer ${tokens.access_token}` } : {},
    });
    if (dlResp.ok) {
      const blob = await dlResp.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = rec.filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    }
    return rec;
  },

  // Interactive AI Viva Simulator
  startVivaSession: async (payload: {
    title?: string;
    viva_mode: VivaMode;
    subject_id?: number | null;
    unit_id?: number | null;
    topic_id?: number | null;
    document_id?: number | null;
    examiner_style: ExaminerStyle;
    difficulty: Exclude<DifficultyLevel, 'adaptive'>;
    language: 'en' | 'hi' | 'ne';
    target_question_count: number;
    duration_minutes: number;
    voice_mode_enabled: boolean;
    voice_provider_info: string;
    client_request_id?: string;
  }): Promise<VivaSessionData> => {
    return apiClient<VivaSessionData>('/assessments/viva/sessions', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  listVivaSessions: async (includeArchived = false): Promise<VivaSessionData[]> => {
    const qs = includeArchived ? '?include_archived=true' : '';
    return apiClient<VivaSessionData[]>(`/assessments/viva/sessions${qs}`);
  },

  getVivaSession: async (sessionId: number): Promise<VivaSessionData> => {
    return apiClient<VivaSessionData>(`/assessments/viva/sessions/${sessionId}`);
  },

  submitVivaAnswer: async (
    sessionId: number,
    payload: {
      turn_id?: number;
      answer_text: string;
      input_mode: 'text' | 'voice_transcript';
      was_transcript_edited: boolean;
      is_skipped?: boolean;
    }
  ): Promise<VivaSessionData> => {
    return apiClient<VivaSessionData>(`/assessments/viva/sessions/${sessionId}/answer`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  pauseVivaSession: async (sessionId: number): Promise<VivaSessionData> => {
    return apiClient<VivaSessionData>(`/assessments/viva/sessions/${sessionId}/pause`, {
      method: 'POST',
    });
  },

  resumeVivaSession: async (sessionId: number): Promise<VivaSessionData> => {
    return apiClient<VivaSessionData>(`/assessments/viva/sessions/${sessionId}/resume`, {
      method: 'POST',
    });
  },

  completeVivaSession: async (sessionId: number): Promise<VivaSessionData> => {
    return apiClient<VivaSessionData>(`/assessments/viva/sessions/${sessionId}/complete`, {
      method: 'POST',
    });
  },

  cancelVivaSession: async (sessionId: number): Promise<VivaSessionData> => {
    return apiClient<VivaSessionData>(`/assessments/viva/sessions/${sessionId}/cancel`, {
      method: 'POST',
    });
  },

  archiveVivaSession: async (sessionId: number): Promise<VivaSessionData> => {
    return apiClient<VivaSessionData>(`/assessments/viva/sessions/${sessionId}/archive`, {
      method: 'POST',
    });
  },

  deleteVivaSession: async (sessionId: number, confirm = true): Promise<void> => {
    return apiClient<void>(`/assessments/viva/sessions/${sessionId}?confirm=${confirm ? 'true' : 'false'}`, {
      method: 'DELETE',
    });
  },
};
