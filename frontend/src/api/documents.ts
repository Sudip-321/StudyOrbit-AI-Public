import { apiClient } from './client';
import { SubjectData } from './subjects';

export interface DocumentData {
  id: number;
  user_id: number;
  subject_id?: number;
  filename: string;
  stored_filename: string;
  file_size_bytes: number;
  file_type: string;
  mime_type: string;
  file_hash: string;
  extracted_char_count: number;
  page_count: number;
  status: string;
  error_message?: string;
  is_scanned: boolean;
  indexing_status?: string;
  indexed_chunks_count?: number;
  last_indexed_at?: string | null;
  retrieval_mode?: string | null;
  extraction_metadata: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface DocumentIndexResult {
  document_id: number;
  indexing_status: string;
  retrieval_method: string;
  total_chunks: number;
  embedded_chunks: number;
  embedding_model?: string | null;
  dimensions?: number | null;
  pgvector_available: boolean;
  is_scanned_warning: boolean;
  message: string;
}

export interface DocumentPagePreview {
  document_id: number;
  document_title: string;
  file_type: string;
  page_number: number;
  total_pages: number;
  page_text: string;
  chunks_on_page: Array<{ chunk_id: number; section_title?: string; content: string }>;
}

export interface HybridSearchResponse {
  query: string;
  retrieval_method: string;
  pgvector_available: boolean;
  results: Array<{
    chunk_id: number;
    document_id: number;
    document_name: string;
    subject_id?: number;
    page_number?: number;
    section_heading?: string;
    chapter_heading?: string;
    content: string;
    fts_rank: number;
    vector_similarity?: number;
    hybrid_score: number;
  }>;
}

export interface DocumentChunkData {
  id: number;
  document_id: number;
  document_name: string;
  subject_id?: number;
  page_number?: number;
  section_title?: string;
  content: string;
  rank: number;
}

export interface ExtractedTopicItem {
  title: string;
  description?: string;
  estimated_minutes: number;
  difficulty: string;
  marks_weightage: number;
  learning_objectives: string[];
  prerequisites: string[];
  source_page_ref?: string;
}

export interface ExtractedUnitItem {
  unit_number: number;
  title: string;
  description?: string;
  estimated_hours: number;
  topics: ExtractedTopicItem[];
}

export interface ExtractedSyllabus {
  course?: string;
  subject_name: string;
  subject_code?: string;
  semester?: string;
  academic_year?: string;
  total_credits: number;
  exam_date?: string;
  overall_difficulty: string;
  estimated_total_study_hours: number;
  units: ExtractedUnitItem[];
  prerequisites_summary: string[];
  recommended_textbooks: string[];
  confidence_score: number;
  is_ai_estimate: boolean;
}

export interface SyllabusReviewPayload {
  subject_id?: number;
  code: string;
  name: string;
  credits: number;
  exam_date?: string;
  target_grade?: string;
  priority?: string;
  difficulty?: string;
  color?: string;
  description?: string;
  units: ExtractedUnitItem[];
}

export interface AdminDocumentTelemetry {
  total_documents_uploaded: number;
  total_subjects_managed: number;
  total_units_extracted: number;
  total_topics_extracted: number;
  total_storage_bytes: number;
  documents_by_type: Record<string, number>;
  documents_by_status: Record<string, number>;
  scanned_documents_count: number;
  total_extraction_jobs: number;
  successful_extraction_jobs: number;
}

export const documentsApi = {
  uploadDocument: async (file: File, subjectId?: number): Promise<DocumentData> => {
    const formData = new FormData();
    formData.append('file', file);
    if (subjectId !== undefined && subjectId !== null) {
      formData.append('subject_id', subjectId.toString());
    }

    return apiClient<DocumentData>('/documents/upload', {
      method: 'POST',
      body: formData,
    });
  },

  getDocuments: async (params?: {
    subject_id?: number;
    file_type?: string;
    status?: string;
  }): Promise<DocumentData[]> => {
    const searchParams = new URLSearchParams();
    if (params?.subject_id) searchParams.append('subject_id', params.subject_id.toString());
    if (params?.file_type) searchParams.append('file_type', params.file_type);
    if (params?.status) searchParams.append('status', params.status);

    const query = searchParams.toString();
    return apiClient<DocumentData[]>(`/documents${query ? `?${query}` : ''}`);
  },

  getDocument: async (id: number): Promise<DocumentData> => {
    return apiClient<DocumentData>(`/documents/${id}`);
  },

  deleteDocument: async (id: number): Promise<void> => {
    return apiClient<void>(`/documents/${id}`, {
      method: 'DELETE',
    });
  },

  getDownloadUrl: (id: number): string => {
    const baseUrl = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1';
    return `${baseUrl}/documents/${id}/download`;
  },

  analyzeSyllabus: async (documentId: number): Promise<ExtractedSyllabus> => {
    return apiClient<ExtractedSyllabus>(`/documents/${documentId}/analyze-syllabus`, {
      method: 'POST',
    });
  },

  getSyllabusReview: async (documentId: number): Promise<ExtractedSyllabus> => {
    return apiClient<ExtractedSyllabus>(`/documents/${documentId}/syllabus-review`);
  },

  confirmSyllabus: async (
    documentId: number,
    payload: SyllabusReviewPayload
  ): Promise<SubjectData> => {
    return apiClient<SubjectData>(`/documents/${documentId}/syllabus-confirm`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  searchDocuments: async (query: string, limit = 10): Promise<DocumentChunkData[]> => {
    return apiClient<DocumentChunkData[]>(
      `/documents/search?q=${encodeURIComponent(query)}&limit=${limit}`
    );
  },

  hybridSearch: async (params: {
    q: string;
    limit?: number;
    subject_id?: number;
    document_id?: number;
  }): Promise<HybridSearchResponse> => {
    const sp = new URLSearchParams();
    sp.set('q', params.q);
    if (params.limit) sp.set('limit', String(params.limit));
    if (params.subject_id) sp.set('subject_id', String(params.subject_id));
    if (params.document_id) sp.set('document_id', String(params.document_id));
    return apiClient<HybridSearchResponse>(`/documents/hybrid-search?${sp.toString()}`);
  },

  indexDocument: async (documentId: number, forceReindex = false): Promise<DocumentIndexResult> => {
    return apiClient<DocumentIndexResult>(
      `/documents/${documentId}/index?force_reindex=${forceReindex}`,
      { method: 'POST' }
    );
  },

  previewPage: async (documentId: number, page = 1): Promise<DocumentPagePreview> => {
    return apiClient<DocumentPagePreview>(`/documents/${documentId}/preview?page=${page}`);
  },

  getAdminTelemetry: async (): Promise<AdminDocumentTelemetry> => {
    return apiClient<AdminDocumentTelemetry>('/admin/document-telemetry');
  },
};
