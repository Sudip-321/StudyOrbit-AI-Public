import { apiClient, getStoredTokens } from './client';

export interface KnowledgeGraphNode {
  id: number;
  node_key: string;
  node_type: 'subject' | 'unit' | 'chapter' | 'topic' | 'concept' | 'formula' | 'academic_resource';
  title: string;
  description: string;
  subject_id?: number | null;
  subject_code?: string | null;
  subject_name?: string | null;
  unit_id?: number | null;
  topic_id?: number | null;
  source_document_id?: number | null;
  source_page_ref?: string | null;
  origin: 'confirmed_syllabus' | 'verified_document' | 'student_created' | 'ai_suggested';
  verification_status: 'confirmed' | 'pending_review' | 'approved' | 'rejected';
  metadata: Record<string, any>;
  is_completed?: boolean | null;
  learning_state?: string | null;
  estimated_mastery_percent?: number | null;
  evidence_confidence?: string | null;
  estimated_retention?: number | null;
}

export interface KnowledgeGraphRelationship {
  id: number;
  source_node_id: number;
  target_node_id: number;
  source_title?: string | null;
  target_title?: string | null;
  relationship_type: string;
  direction: 'directed' | 'bidirectional';
  origin: 'confirmed_syllabus' | 'verified_document' | 'student_created' | 'ai_suggested';
  verification_status: 'confirmed' | 'pending_review' | 'approved' | 'rejected';
  source_document_id?: number | null;
  source_document_name?: string | null;
  source_page_ref?: string | null;
  rationale: string;
  created_at: string;
  updated_at: string;
}

export interface KnowledgeGraphData {
  algorithm_version: string;
  total_nodes_in_curriculum: number;
  displayed_nodes_count: number;
  is_truncated_subgraph: boolean;
  nodes: KnowledgeGraphNode[];
  relationships: KnowledgeGraphRelationship[];
  pending_suggestions_count: number;
  subjects_available: Array<{ id: number; code: string; name: string }>;
  empty_state_message?: string | null;
}

export interface KnowledgeGraphNodeDetails {
  node: KnowledgeGraphNode;
  prerequisites: KnowledgeGraphNode[];
  unlocks: KnowledgeGraphNode[];
  related_concepts: KnowledgeGraphNode[];
  relevant_documents: Array<{ id: number; filename: string; file_type: string; page_count: number }>;
  learning_evidence?: Record<string, any> | null;
  revision_recommendations: Array<{ id: number; due_date: string; interval_days: number; status: string }>;
  relationships: KnowledgeGraphRelationship[];
}

export interface LearningPathStep {
  step_order: number;
  node_id: number;
  topic_id: number;
  title: string;
  subject_id?: number | null;
  subject_name: string;
  unit_number: number;
  difficulty: string;
  estimated_minutes: number;
  is_completed: boolean;
  learning_state: string;
  evidence_confidence: string;
  prerequisite_titles: string[];
  incomplete_prerequisite_titles: string[];
  reason: string;
}

export interface LearningPathData {
  id: number;
  goal_title: string;
  subject_id?: number | null;
  target_topic_id?: number | null;
  exam_id?: number | null;
  target_deadline?: string | null;
  total_estimated_minutes: number;
  steps: LearningPathStep[];
  cycles_detected: string[][];
  warnings: string[];
  status: string;
  linked_study_plan_id?: number | null;
  created_at: string;
}

export interface ExamSurvivalConfigData {
  timezone: string;
  default_daily_hours: number;
  default_preferred_periods: string[];
  preferred_language: string;
  academic_system: string;
  today_local: string;
  examinations: Array<{
    id: number;
    subject_id: number;
    title: string;
    exam_type: string;
    exam_date?: string | null;
    exam_time?: string | null;
    days_remaining?: number | null;
    weightage_percent?: number | null;
  }>;
  subjects: Array<{
    id: number;
    code: string;
    name: string;
    exam_date?: string | null;
    units: Array<{
      id: number;
      unit_number: number;
      title: string;
      topics: Array<{ id: number; title: string; is_completed: boolean }>;
    }>;
  }>;
  analyzed_past_papers: Array<{
    id: number;
    document_id: number;
    document_name: string;
    subject_id?: number | null;
    exam_year: string;
    questions_extracted_count: number;
  }>;
}

export interface ExamSurvivalPlanData {
  id: number;
  title: string;
  examination_id?: number | null;
  study_plan_id?: number | null;
  window_type: string;
  is_hypothetical_deadline: boolean;
  exam_date: string;
  exam_time?: string | null;
  hours_remaining: number;
  available_study_hours: number;
  preferred_language: string;
  explanation_depth: string;
  revision_approach: string;
  priority_topics: Array<Record<string, any>>;
  proposed_sessions: Array<Record<string, any>>;
  unscheduled_topics: Array<Record<string, any>>;
  limitations: string[];
  past_paper_summary: Record<string, any>;
  readiness: Record<string, any>;
  status: string;
  disclaimer: string;
  created_at: string;
}

export interface RevisionKitData {
  id: number;
  title: string;
  subject_id?: number | null;
  topic_id?: number | null;
  survival_plan_id?: number | null;
  language: string;
  kit_type: string;
  summary_markdown: string;
  definitions: Array<{ term: string; definition: string }>;
  formulas: Array<{ name: string; latex_formula: string; variables?: string }>;
  short_answers: Array<{ question: string; answer: string; source_type?: string }>;
  long_answers: Array<{ question: string; outline: string; source_type?: string }>;
  worked_examples: Array<Record<string, any>>;
  diagrams: Array<{ title: string; mermaid_code: string }>;
  practice_questions: Array<{ question: string; hint?: string; source_type?: string }>;
  viva_questions: Array<{ question: string; key_points?: string }>;
  checklist: Array<{ item: string; completed: boolean }>;
  citations: Array<{ document_name?: string; page_number?: number; excerpt?: string }>;
  saved_note_id?: number | null;
  created_at: string;
}

export interface PastPaperAnalysisData {
  id: number;
  document_id: number;
  document_name: string;
  subject_id?: number | null;
  paper_classification: string;
  exam_year: string;
  exam_session: string;
  extraction_status: string;
  extraction_note: string;
  questions_extracted_count: number;
  questions: Array<{
    id: number;
    document_id: number;
    document_name?: string;
    subject_id?: number | null;
    topic_id?: number | null;
    question_number: string;
    question_text: string;
    marks?: number | null;
    marks_display: string;
    exam_year: string;
    topic_label: string;
    source_page?: number | null;
  }>;
  created_at: string;
}

export interface RecurringQuestionAnalysisData {
  total_unique_papers: number;
  total_extracted_questions: number;
  limited_evidence_notice?: string | null;
  repeated_questions: Array<{
    question_text: string;
    topic_label: string;
    topic_id?: number | null;
    appeared_in_papers: number;
    total_papers: number;
    evidence_label: string;
    citations: Array<Record<string, any>>;
  }>;
  recurring_topics: Array<{
    topic_label: string;
    topic_id?: number | null;
    appeared_in_papers: number;
    total_papers: number;
    observed_total_marks?: number | null;
    evidence_label: string;
  }>;
  marks_distribution: Array<{ label: string; count: number }>;
  year_wise_coverage: Array<{ exam_year: string; topics: Array<{ topic: string; count: number }> }>;
  disclaimer: string;
}

export interface AdvancedFocusSessionData {
  timer_log_id: number;
  advanced_session_id: number;
  client_session_uuid: string;
  mode: string;
  status: string;
  planned_minutes: number;
  actual_seconds: number;
  paused_total_seconds: number;
  started_at: string;
  ended_at?: string | null;
  study_session_id?: number | null;
  subject_id?: number | null;
  topic_id?: number | null;
  session_objective: string;
  quick_notes: string;
  reflection_text: string;
  linked_document_ids: number[];
  fullscreen_used: boolean;
  saved_note_id?: number | null;
}

export interface FocusWorkspaceData {
  today: string;
  planned_minutes_today: number;
  recorded_active_minutes_today: number;
  focus_history: AdvancedFocusSessionData[];
  daily_tasks: Array<Record<string, any>>;
  revision_reminders: Array<Record<string, any>>;
  upcoming_deadlines: Array<Record<string, any>>;
  recent_notes: Array<{ id: number; title: string; subject_id?: number | null; created_at: string }>;
}

export async function downloadProtectedPdf(downloadPath: string, fallbackFilename: string): Promise<void> {
  const tokens = getStoredTokens();
  const apiBase = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1';
  const baseUrl = apiBase.replace(/\/api\/v1$/, '');
  const url = downloadPath.startsWith('http') ? downloadPath : `${baseUrl}${downloadPath}`;
  const resp = await fetch(url, {
    headers: tokens?.access_token ? { Authorization: `Bearer ${tokens.access_token}` } : {},
  });
  if (!resp.ok) {
    throw new Error('Failed to download exported PDF.');
  }
  const blob = await resp.blob();
  const objUrl = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = objUrl;
  a.download = fallbackFilename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(objUrl);
}

export const knowledgeGraphApi = {
  getGraph: (params?: {
    subject_id?: number;
    unit_id?: number;
    relationship_type?: string;
    search?: string;
    center_node_id?: number;
    max_nodes?: number;
  }) => {
    const q = new URLSearchParams();
    if (params?.subject_id) q.set('subject_id', String(params.subject_id));
    if (params?.unit_id) q.set('unit_id', String(params.unit_id));
    if (params?.relationship_type) q.set('relationship_type', params.relationship_type);
    if (params?.search) q.set('search', params.search);
    if (params?.center_node_id) q.set('center_node_id', String(params.center_node_id));
    if (params?.max_nodes) q.set('max_nodes', String(params.max_nodes));
    const qs = q.toString();
    return apiClient<KnowledgeGraphData>(`/knowledge-graph${qs ? `?${qs}` : ''}`);
  },
  generateGraph: (payload: {
    subject_id?: number | null;
    include_ai_suggestions: boolean;
    regenerate_suggestions?: boolean;
  }) =>
    apiClient<Record<string, any>>('/knowledge-graph/generate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getNodeDetails: (nodeId: number) =>
    apiClient<KnowledgeGraphNodeDetails>(`/knowledge-graph/nodes/${nodeId}`),
  createPersonalNode: (payload: {
    node_type: 'concept' | 'formula' | 'chapter';
    title: string;
    description?: string;
    subject_id?: number | null;
    unit_id?: number | null;
    connect_to_node_id?: number | null;
    relationship_type?: string;
  }) =>
    apiClient<KnowledgeGraphNode>('/knowledge-graph/nodes', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  createRelationship: (payload: {
    source_node_id: number;
    target_node_id: number;
    relationship_type: string;
    direction?: 'directed' | 'bidirectional';
    rationale?: string;
  }) =>
    apiClient<KnowledgeGraphRelationship>('/knowledge-graph/relationships', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  reviewRelationship: (
    relId: number,
    payload: { decision: 'approve' | 'reject'; corrected_relationship_type?: string | null }
  ) =>
    apiClient<KnowledgeGraphRelationship>(`/knowledge-graph/relationships/${relId}/review`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  deleteRelationship: (relId: number) =>
    apiClient<void>(`/knowledge-graph/relationships/${relId}`, { method: 'DELETE' }),
  generateLearningPath: (payload: {
    subject_id?: number | null;
    target_topic_id?: number | null;
    exam_id?: number | null;
    goal_title?: string | null;
    include_completed?: boolean;
    include_approved_ai_suggestions?: boolean;
  }) =>
    apiClient<LearningPathData>('/knowledge-graph/learning-paths/generate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  suggestPathToPlanner: (pathId: number) =>
    apiClient<Record<string, any>>(`/knowledge-graph/learning-paths/${pathId}/suggest-to-planner`, {
      method: 'POST',
    }),
  exportPdf: (reportType: 'concept_map' | 'learning_path', pathId?: number) => {
    const q = new URLSearchParams({ report_type: reportType });
    if (pathId) q.set('path_id', String(pathId));
    return apiClient<{ export_id: number; filename: string; download_url: string }>(
      `/knowledge-graph/export/pdf?${q.toString()}`,
      { method: 'POST' }
    );
  },
};

export const examSurvivalApi = {
  getConfig: () => apiClient<ExamSurvivalConfigData>('/exam-survival/config'),
  listPlans: () => apiClient<ExamSurvivalPlanData[]>('/exam-survival/plans'),
  generatePlan: (payload: Record<string, any>) =>
    apiClient<ExamSurvivalPlanData>('/exam-survival/plans', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  approvePlan: (planId: number) =>
    apiClient<Record<string, any>>(`/exam-survival/plans/${planId}/approve`, { method: 'POST' }),
  selfHealPlan: (planId: number) =>
    apiClient<ExamSurvivalPlanData>(`/exam-survival/plans/${planId}/self-heal`, { method: 'POST' }),
  listRevisionKits: () => apiClient<RevisionKitData[]>('/exam-survival/revision-kits'),
  generateRevisionKit: (payload: Record<string, any>) =>
    apiClient<RevisionKitData>('/exam-survival/revision-kits', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  exportPdf: (
    exportType: 'exam_survival_plan' | 'priority_checklist' | 'revision_kit' | 'formula_sheet' | 'practice_questions',
    targetId: number
  ) =>
    apiClient<{ export_id: number; filename: string; download_url: string }>(
      `/exam-survival/export/pdf?export_type=${exportType}&target_id=${targetId}`,
      { method: 'POST' }
    ),
};

export const pastPapersApi = {
  listAnalyses: (subjectId?: number) =>
    apiClient<PastPaperAnalysisData[]>(
      `/past-papers${subjectId ? `?subject_id=${subjectId}` : ''}`
    ),
  analyzePaper: (payload: {
    document_id: number;
    subject_id?: number | null;
    paper_classification?: string;
    exam_year?: string;
    exam_session?: string;
  }) =>
    apiClient<PastPaperAnalysisData>('/past-papers/analyze', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getRecurring: (subjectId?: number) =>
    apiClient<RecurringQuestionAnalysisData>(
      `/past-papers/recurring${subjectId ? `?subject_id=${subjectId}` : ''}`
    ),
  exportPdf: (subjectId?: number) =>
    apiClient<{ export_id: number; filename: string; download_url: string }>(
      `/past-papers/export/pdf${subjectId ? `?subject_id=${subjectId}` : ''}`,
      { method: 'POST' }
    ),
};

export const focusModeApi = {
  getWorkspace: () => apiClient<FocusWorkspaceData>('/focus-mode/workspace'),
  startSession: (payload: {
    client_session_uuid: string;
    session_id?: number | null;
    subject_id?: number | null;
    topic_id?: number | null;
    mode: string;
    planned_minutes: number;
    session_objective?: string;
    linked_document_ids?: number[];
  }) =>
    apiClient<AdvancedFocusSessionData>('/focus-mode/sessions/start', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateSession: (timerLogId: number, payload: Record<string, any>) =>
    apiClient<AdvancedFocusSessionData>(`/focus-mode/sessions/${timerLogId}/update`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
};
