import { apiClient } from './client';

export interface TopicData {
  id: number;
  unit_id: number;
  subject_id: number;
  user_id: number;
  title: string;
  description?: string;
  is_completed: boolean;
  completed_at?: string;
  estimated_minutes: number;
  difficulty: string;
  order_index: number;
  learning_objectives: string[];
  marks_weightage: number;
  source_page_ref?: string;
  created_at: string;
  updated_at: string;
}

export interface UnitData {
  id: number;
  subject_id: number;
  user_id: number;
  unit_number: number;
  title: string;
  description?: string;
  estimated_hours: number;
  order_index: number;
  topics: TopicData[];
  total_topics: number;
  completed_topics: number;
  progress_percentage: number;
  created_at: string;
  updated_at: string;
}

export interface SubjectData {
  id: number;
  user_id: number;
  profile_id?: number;
  code: string;
  name: string;
  credits: number;
  exam_date?: string;
  target_grade: string;
  priority: string;
  difficulty: string;
  color?: string;
  description?: string;
  syllabus_status: string;
  units: UnitData[];
  total_units: number;
  total_topics: number;
  completed_topics: number;
  progress_percentage: number;
  created_at: string;
  updated_at: string;
}

export interface SubjectCreatePayload {
  code: string;
  name: string;
  credits?: number;
  exam_date?: string;
  target_grade?: string;
  priority?: string;
  difficulty?: string;
  color?: string;
  description?: string;
}

export interface SubjectUpdatePayload {
  code?: string;
  name?: string;
  credits?: number;
  exam_date?: string;
  target_grade?: string;
  priority?: string;
  difficulty?: string;
  color?: string;
  description?: string;
  syllabus_status?: string;
}

export interface UnitCreatePayload {
  subject_id: number;
  unit_number: number;
  title: string;
  description?: string;
  estimated_hours?: number;
  order_index?: number;
}

export interface TopicCreatePayload {
  unit_id: number;
  title: string;
  description?: string;
  estimated_minutes?: number;
  difficulty?: string;
  marks_weightage?: number;
  order_index?: number;
  learning_objectives?: string[];
}

export const subjectsApi = {
  getSubjects: async (): Promise<SubjectData[]> => {
    return apiClient<SubjectData[]>('/subjects');
  },

  getSubject: async (id: number): Promise<SubjectData> => {
    return apiClient<SubjectData>(`/subjects/${id}`);
  },

  createSubject: async (payload: SubjectCreatePayload): Promise<SubjectData> => {
    return apiClient<SubjectData>('/subjects', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  updateSubject: async (id: number, payload: SubjectUpdatePayload): Promise<SubjectData> => {
    return apiClient<SubjectData>(`/subjects/${id}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
  },

  deleteSubject: async (id: number): Promise<void> => {
    return apiClient<void>(`/subjects/${id}`, {
      method: 'DELETE',
    });
  },

  addUnit: async (subjectId: number, payload: UnitCreatePayload): Promise<UnitData> => {
    return apiClient<UnitData>(`/subjects/${subjectId}/units`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  deleteUnit: async (unitId: number): Promise<void> => {
    return apiClient<void>(`/subjects/units/${unitId}`, {
      method: 'DELETE',
    });
  },

  addTopic: async (unitId: number, payload: TopicCreatePayload): Promise<TopicData> => {
    return apiClient<TopicData>(`/subjects/units/${unitId}/topics`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  toggleTopicComplete: async (topicId: number): Promise<TopicData> => {
    return apiClient<TopicData>(`/subjects/topics/${topicId}/complete`, {
      method: 'PATCH',
    });
  },

  deleteTopic: async (topicId: number): Promise<void> => {
    return apiClient<void>(`/subjects/topics/${topicId}`, {
      method: 'DELETE',
    });
  },
};
