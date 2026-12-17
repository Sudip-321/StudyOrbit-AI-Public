import { apiClient, getStoredTokens } from './client';
import { TutorLanguage } from './tutor';

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1';

export type NoteType =
  | 'subject'
  | 'unit'
  | 'chapter'
  | 'topic'
  | 'short_revision'
  | 'detailed_exam'
  | 'important_qa'
  | 'formula_sheet'
  | 'definitions'
  | 'last_minute'
  | 'personal';

export interface AcademicNoteData {
  id: number;
  user_id: number;
  subject_id?: number | null;
  unit_id?: number | null;
  topic_id?: number | null;
  document_id?: number | null;
  conversation_id?: number | null;
  title: string;
  note_type: NoteType;
  content_markdown: string;
  language: TutorLanguage;
  difficulty: string;
  tags: string[];
  topic_coverage: {
    total_topics?: number;
    covered_topics?: number;
    coverage_percent?: number;
    retrieval_method?: string;
    items?: Array<{ topic: string; covered: boolean }>;
  };
  source_references: Array<{
    document_id?: number;
    document_title: string;
    page_number?: number | null;
    excerpt?: string;
  }>;
  origin: 'ai_generated' | 'student_created' | 'ai_edited';
  is_pinned: boolean;
  created_at: string;
  updated_at: string;
}

export interface AcademicDiagramData {
  id: number;
  user_id: number;
  subject_id?: number | null;
  unit_id?: number | null;
  conversation_id?: number | null;
  note_id?: number | null;
  title: string;
  diagram_type: string;
  mermaid_syntax: string;
  is_syntax_valid: boolean;
  validation_error?: string | null;
  explanation: string;
  text_alternative: string;
  created_at: string;
}

export interface FlashcardData {
  id: number;
  deck_id: number;
  subject_id?: number | null;
  topic_id?: number | null;
  card_type: string;
  front_text: string;
  back_text: string;
  difficulty: string;
  source_reference?: string | null;
  next_review_date?: string | null;
  interval_days: number;
  ease_factor: number;
  repetitions: number;
  created_at: string;
}

export interface FlashcardDeckData {
  id: number;
  user_id: number;
  subject_id?: number | null;
  unit_id?: number | null;
  note_id?: number | null;
  title: string;
  description?: string | null;
  source_type: string;
  cards_count: number;
  due_count: number;
  cards: FlashcardData[];
  created_at: string;
}

export interface PracticeQuestionItem {
  question: string;
  question_type: string;
  difficulty: string;
  suggested_marks: number;
  source_classification: 'extracted_from_past_paper' | 'ai_generated_practice' | string;
  marking_scheme_points?: string[];
  model_answer_outline?: string;
}

export interface PracticeQuestionSetData {
  id: number;
  subject_id?: number | null;
  unit_id?: number | null;
  document_id?: number | null;
  title: string;
  difficulty: string;
  question_types: string[];
  questions: PracticeQuestionItem[];
  created_at: string;
}

export interface AcademicExportData {
  id: number;
  source_type: string;
  source_id: number;
  export_format: 'pdf' | 'md';
  filename: string;
  file_size_bytes: number;
  language: string;
  created_at: string;
}

export const learningApi = {
  // Academic Notes & Personal Notebook
  generateNote: async (payload: {
    note_type: NoteType;
    subject_id?: number | null;
    unit_id?: number | null;
    topic_id?: number | null;
    document_id?: number | null;
    custom_topic?: string;
    language: TutorLanguage;
    note_length?: 'concise' | 'standard' | 'comprehensive';
    difficulty?: string;
    exam_marks?: number | null;
    include_diagrams?: boolean;
    include_examples?: boolean;
    include_formulas?: boolean;
    include_practice_questions?: boolean;
    include_revision_summary?: boolean;
    save_to_notebook?: boolean;
  }): Promise<AcademicNoteData> => {
    return apiClient<AcademicNoteData>('/learning/notes/generate', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  listNotes: async (params?: { subject_id?: number; unit_id?: number; note_type?: string; q?: string }): Promise<AcademicNoteData[]> => {
    const sp = new URLSearchParams();
    if (params?.subject_id) sp.set('subject_id', String(params.subject_id));
    if (params?.unit_id) sp.set('unit_id', String(params.unit_id));
    if (params?.note_type) sp.set('note_type', params.note_type);
    if (params?.q) sp.set('q', params.q);
    const qs = sp.toString();
    return apiClient<AcademicNoteData[]>(`/learning/notes${qs ? `?${qs}` : ''}`);
  },

  createNote: async (payload: {
    title: string;
    note_type?: string;
    subject_id?: number | null;
    unit_id?: number | null;
    conversation_id?: number | null;
    content_markdown: string;
    language?: TutorLanguage;
    tags?: string[];
    is_pinned?: boolean;
  }): Promise<AcademicNoteData> => {
    return apiClient<AcademicNoteData>('/learning/notes', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  updateNote: async (
    noteId: number,
    payload: Partial<{ title: string; content_markdown: string; is_pinned: boolean; tags: string[] }>
  ): Promise<AcademicNoteData> => {
    return apiClient<AcademicNoteData>(`/learning/notes/${noteId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  },

  duplicateNote: async (noteId: number): Promise<AcademicNoteData> => {
    return apiClient<AcademicNoteData>(`/learning/notes/${noteId}/duplicate`, {
      method: 'POST',
    });
  },

  deleteNote: async (noteId: number): Promise<void> => {
    return apiClient<void>(`/learning/notes/${noteId}`, {
      method: 'DELETE',
    });
  },

  // Diagrams
  generateDiagram: async (payload: {
    prompt: string;
    diagram_type: string;
    subject_id?: number | null;
    unit_id?: number | null;
    conversation_id?: number | null;
    note_id?: number | null;
    language?: TutorLanguage;
  }): Promise<AcademicDiagramData> => {
    return apiClient<AcademicDiagramData>('/learning/diagrams/generate', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  listDiagrams: async (): Promise<AcademicDiagramData[]> => {
    return apiClient<AcademicDiagramData[]>('/learning/diagrams');
  },

  repairDiagram: async (payload: {
    mermaid_syntax: string;
    context_hint?: string;
    allow_ai_regeneration?: boolean;
    force_regenerate?: boolean;
    language?: TutorLanguage;
  }): Promise<{
    is_valid: boolean;
    repaired: boolean;
    repair_mode: string;
    mermaid_syntax: string;
    extracted_caption?: string | null;
    text_alternative: string;
    diagnostic_error?: string | null;
  }> => {
    return apiClient('/learning/diagrams/repair', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  deleteDiagram: async (diagramId: number): Promise<void> => {
    return apiClient<void>(`/learning/diagrams/${diagramId}`, {
      method: 'DELETE',
    });
  },

  // Flashcards
  listDecks: async (subjectId?: number): Promise<FlashcardDeckData[]> => {
    const qs = subjectId ? `?subject_id=${subjectId}` : '';
    return apiClient<FlashcardDeckData[]>(`/learning/flashcards/decks${qs}`);
  },

  createDeck: async (payload: {
    title: string;
    description?: string;
    subject_id?: number | null;
    unit_id?: number | null;
  }): Promise<FlashcardDeckData> => {
    return apiClient<FlashcardDeckData>('/learning/flashcards/decks', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  deleteDeck: async (deckId: number): Promise<void> => {
    return apiClient<void>(`/learning/flashcards/decks/${deckId}`, {
      method: 'DELETE',
    });
  },

  generateFlashcards: async (payload: {
    deck_id?: number | null;
    deck_title?: string;
    subject_id?: number | null;
    unit_id?: number | null;
    note_id?: number | null;
    document_id?: number | null;
    conversation_id?: number | null;
    count?: number;
    card_types?: string[];
    language?: TutorLanguage;
  }): Promise<FlashcardDeckData> => {
    return apiClient<FlashcardDeckData>('/learning/flashcards/generate', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  createCard: async (payload: {
    deck_id: number;
    card_type?: string;
    front_text: string;
    back_text: string;
    difficulty?: string;
  }): Promise<FlashcardData> => {
    return apiClient<FlashcardData>('/learning/flashcards/cards', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  deleteCard: async (cardId: number): Promise<void> => {
    return apiClient<void>(`/learning/flashcards/cards/${cardId}`, {
      method: 'DELETE',
    });
  },

  reviewCard: async (
    cardId: number,
    rating: 'again' | 'hard' | 'good' | 'easy'
  ): Promise<{ flashcard: FlashcardData; previous_interval_days: number; new_interval_days: number; next_review_date: string }> => {
    return apiClient(`/learning/flashcards/cards/${cardId}/review`, {
      method: 'POST',
      body: JSON.stringify({ rating }),
    });
  },

  // Practice Questions
  generatePracticeQuestions: async (payload: {
    subject_id?: number | null;
    unit_id?: number | null;
    document_id?: number | null;
    topic_focus?: string;
    difficulty?: string;
    question_types?: string[];
    count?: number;
    language?: TutorLanguage;
  }): Promise<PracticeQuestionSetData> => {
    return apiClient<PracticeQuestionSetData>('/learning/practice-questions/generate', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  listPracticeSets: async (): Promise<PracticeQuestionSetData[]> => {
    return apiClient<PracticeQuestionSetData[]>('/learning/practice-questions');
  },

  deletePracticeSet: async (setId: number): Promise<void> => {
    return apiClient<void>(`/learning/practice-questions/${setId}`, {
      method: 'DELETE',
    });
  },

  // Exports
  createAndDownloadExport: async (
    sourceType: 'note' | 'flashcard_deck' | 'conversation' | 'practice_questions',
    sourceId: number,
    format: 'pdf' | 'md'
  ): Promise<AcademicExportData> => {
    const rec = await apiClient<AcademicExportData>('/learning/exports', {
      method: 'POST',
      body: JSON.stringify({
        source_type: sourceType,
        source_id: sourceId,
        export_format: format,
      }),
    });
    const tokens = getStoredTokens();
    const dlResp = await fetch(`${API_BASE_URL}/learning/exports/${rec.id}/download`, {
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
};
