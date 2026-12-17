import { apiClient, getStoredTokens } from './client';

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1';

export type TeachingMode =
  | 'beginner'
  | 'concept_learning'
  | 'examination'
  | 'numerical'
  | 'programming'
  | 'revision'
  | 'socratic'
  | 'viva';

export type SourceMode =
  | 'hybrid'
  | 'my_documents'
  | 'my_syllabus'
  | 'general'
  | 'selected_document';

export type TutorLanguage = 'en' | 'hi' | 'ne' | 'en_hi' | 'en_ne';

export interface VerifiedCitation {
  id?: number;
  document_id?: number | null;
  chunk_id?: number | null;
  document_title: string;
  page_number?: number | null;
  section_heading?: string | null;
  excerpt: string;
  relevance_score: number;
  verified: boolean;
}

export interface TutorMessageData {
  id: number;
  conversation_id: number;
  role: 'user' | 'assistant' | 'system';
  content: string;
  status: 'streaming' | 'completed' | 'failed' | 'cancelled' | 'incomplete';
  teaching_mode?: TeachingMode | null;
  language?: TutorLanguage | null;
  source_mode?: SourceMode | null;
  retrieval_method?: string | null;
  model_name?: string | null;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  duration_ms: number;
  error_message?: string | null;
  workflow_id?: string | null;
  metadata_json: Record<string, unknown>;
  citations: VerifiedCitation[];
  created_at: string;
}

export interface ConversationData {
  id: number;
  user_id: number;
  subject_id?: number | null;
  unit_id?: number | null;
  study_session_id?: number | null;
  selected_document_id?: number | null;
  title: string;
  teaching_mode: TeachingMode;
  preferred_language: TutorLanguage;
  source_mode: SourceMode;
  use_personal_context: boolean;
  is_pinned: boolean;
  is_archived: boolean;
  running_summary?: string | null;
  last_message_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetailResponse {
  conversation: ConversationData;
  messages: TutorMessageData[];
  total_messages: number;
  page: number;
  limit: number;
}

export interface TutorMessageRequestPayload {
  message: string;
  subject_id?: number | null;
  unit_id?: number | null;
  selected_document_id?: number | null;
  teaching_mode?: TeachingMode;
  language?: TutorLanguage;
  source_mode?: SourceMode;
  use_personal_context?: boolean;
  exam_marks?: number;
  include_diagram?: boolean;
  request_uuid?: string;
}

export interface TutorSendResponse {
  conversation: ConversationData;
  user_message: TutorMessageData;
  assistant_message: TutorMessageData;
}

export interface ExamAnswerResponse {
  question: string;
  marks: number;
  language: TutorLanguage;
  answer_markdown: string;
  retrieval_method: string;
  citations: VerifiedCitation[];
  total_tokens: number;
  duration_ms: number;
  model_name: string;
}

export interface StreamCallbacks {
  onUserSaved?: (data: { user_message_id: number; request_uuid: string; conversation_title?: string }) => void;
  onRetrievalDone?: (data: { retrieval_method: string; chunks_found: number; pgvector_available: boolean }) => void;
  onToken?: (delta: string) => void;
  onDone?: (data: {
    message_id: number;
    content: string;
    retrieval_method: string;
    citations: VerifiedCitation[];
    duration_ms: number;
    total_tokens?: number;
    model_name: string;
  }) => void;
  onCancelled?: (data: { message_id: number; status: string; partial_content: string }) => void;
  onError?: (err: { message_id?: number; error: string; code?: string }) => void;
}

export const tutorApi = {
  listConversations: async (params?: {
    q?: string;
    subject_id?: number;
    include_archived?: boolean;
  }): Promise<ConversationData[]> => {
    const sp = new URLSearchParams();
    if (params?.q) sp.set('q', params.q);
    if (params?.subject_id) sp.set('subject_id', String(params.subject_id));
    if (params?.include_archived) sp.set('include_archived', 'true');
    const qs = sp.toString();
    return apiClient<ConversationData[]>(`/tutor/conversations${qs ? `?${qs}` : ''}`);
  },

  createConversation: async (payload: {
    title?: string;
    subject_id?: number | null;
    unit_id?: number | null;
    study_session_id?: number | null;
    selected_document_id?: number | null;
    teaching_mode?: TeachingMode;
    preferred_language?: TutorLanguage;
    source_mode?: SourceMode;
    use_personal_context?: boolean;
  }): Promise<ConversationData> => {
    return apiClient<ConversationData>('/tutor/conversations', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  getConversation: async (conversationId: number, page = 1, limit = 80): Promise<ConversationDetailResponse> => {
    return apiClient<ConversationDetailResponse>(
      `/tutor/conversations/${conversationId}?page=${page}&limit=${limit}`
    );
  },

  updateConversation: async (
    conversationId: number,
    payload: Partial<{
      title: string;
      subject_id: number | null;
      unit_id: number | null;
      selected_document_id: number | null;
      teaching_mode: TeachingMode;
      preferred_language: TutorLanguage;
      source_mode: SourceMode;
      use_personal_context: boolean;
      is_pinned: boolean;
      is_archived: boolean;
    }>
  ): Promise<ConversationData> => {
    return apiClient<ConversationData>(`/tutor/conversations/${conversationId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  },

  deleteConversation: async (conversationId: number): Promise<void> => {
    return apiClient<void>(`/tutor/conversations/${conversationId}`, {
      method: 'DELETE',
    });
  },

  sendMessage: async (
    conversationId: number,
    payload: TutorMessageRequestPayload
  ): Promise<TutorSendResponse> => {
    return apiClient<TutorSendResponse>(`/tutor/conversations/${conversationId}/messages`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  regenerateLast: async (conversationId: number): Promise<TutorSendResponse> => {
    return apiClient<TutorSendResponse>(`/tutor/conversations/${conversationId}/regenerate`, {
      method: 'POST',
    });
  },

  retryFailed: async (conversationId: number, messageId?: number): Promise<TutorSendResponse> => {
    const qs = messageId ? `?message_id=${messageId}` : '';
    return apiClient<TutorSendResponse>(`/tutor/conversations/${conversationId}/retry${qs}`, {
      method: 'POST',
    });
  },

  cancelStream: async (conversationId: number, requestUuid: string): Promise<void> => {
    await apiClient(`/tutor/conversations/${conversationId}/cancel?request_uuid=${encodeURIComponent(requestUuid)}`, {
      method: 'POST',
    });
  },

  generateExamAnswer: async (payload: {
    question: string;
    subject_id?: number | null;
    unit_id?: number | null;
    marks: number;
    language: TutorLanguage;
    include_diagram?: boolean;
    source_mode?: SourceMode;
    selected_document_id?: number | null;
  }): Promise<ExamAnswerResponse> => {
    return apiClient<ExamAnswerResponse>('/tutor/exam-answer', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  streamMessage: async (
    conversationId: number,
    payload: TutorMessageRequestPayload,
    callbacks: StreamCallbacks,
    signal?: AbortSignal
  ): Promise<void> => {
    const tokens = getStoredTokens();
    const resp = await fetch(`${API_BASE_URL}/tutor/conversations/${conversationId}/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(tokens?.access_token ? { Authorization: `Bearer ${tokens.access_token}` } : {}),
      },
      body: JSON.stringify(payload),
      signal,
    });

    if (!resp.ok || !resp.body) {
      let msg = `Stream request failed (${resp.status})`;
      try {
        const j = await resp.json();
        msg = j?.error?.message || j?.detail || j?.message || msg;
      } catch {
        // ignore parse failure
      }
      callbacks.onError?.({ error: msg, code: 'HTTP_ERROR' });
      return;
    }

    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const frames = buffer.split('\n\n');
      buffer = frames.pop() || '';

      for (const frame of frames) {
        if (!frame.trim()) continue;
        let eventName = 'message';
        let dataLine = '';
        for (const line of frame.split('\n')) {
          if (line.startsWith('event:')) {
            eventName = line.slice(6).trim();
          } else if (line.startsWith('data:')) {
            dataLine += line.slice(5).trim();
          }
        }
        if (!dataLine) continue;
        try {
          const parsed = JSON.parse(dataLine);
          if (eventName === 'user_saved') callbacks.onUserSaved?.(parsed);
          else if (eventName === 'retrieval_done') callbacks.onRetrievalDone?.(parsed);
          else if (eventName === 'token') callbacks.onToken?.(parsed.delta || '');
          else if (eventName === 'done') callbacks.onDone?.(parsed);
          else if (eventName === 'cancelled') callbacks.onCancelled?.(parsed);
          else if (eventName === 'error') callbacks.onError?.(parsed);
        } catch {
          // skip malformed SSE chunk
        }
      }
    }
  },
};
