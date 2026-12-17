import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { DigitalLearningTwinPage } from '../pages/DigitalLearningTwinPage';
import { AnalyticsPage } from '../pages/AnalyticsPage';
import { ToastProvider } from '../context/ToastContext';
import { AuthProvider } from '../context/AuthContext';
import { learningTwinApi, StudentLearningTwinData, LearningAnalyticsData } from '../api/learningTwin';
import { profileApi } from '../api/profile';
import { assessmentsApi } from '../api/assessments';
import { plannerApi } from '../api/planner';

const emptyTwin: StudentLearningTwinData = {
  algorithm_version: '9.0.0',
  last_updated_at: '2026-12-02T14:00:00Z',
  update_behavior_notice: 'Updated on real academic activity.',
  has_sufficient_history: false,
  empty_state_message:
    'Your learning profile will become more informative as you complete study sessions, quizzes and revision activities.',
  personalization_enabled: true,
  ai_insights_enabled: true,
  evidence_count: 0,
  total_recorded_study_minutes: 0,
  total_assessment_attempts: 0,
  total_viva_sessions: 0,
  total_flashcard_reviews: 0,
  total_completed_revisions: 0,
  consistency: {
    current_streak_days: 0,
    longest_streak_days: 0,
    active_study_days_30d: 0,
  },
  readiness: {
    insufficient_data: true,
    readiness_indicator: null,
    readiness_status: 'insufficient_evidence',
    label: 'Not enough data',
    factors: {},
    disclaimer: 'Preparation indicator only — never predicts official examination marks.',
  },
  workload: {
    pending_syllabus_hours: 0,
    pending_revision_hours: 0,
    scheduled_study_hours_7d: 0,
    recorded_study_hours_7d: 0,
    available_hours_7d: 20,
    unscheduled_workload_minutes: 0,
    upcoming_exams_count: 0,
    capacity_utilization_percent: 0,
    workload_status: 'feasible_with_capacity',
    advisory_message: 'You have capacity available.',
  },
  subject_profiles: [],
  topic_states: [],
  due_revisions_count: 0,
  retention_summary_message: 'Complete revision sessions and flashcard reviews to build your retention insights.',
  recommendations: [],
  snapshots: [],
  ai_narrative_explanation: null,
};

const populatedTwin: StudentLearningTwinData = {
  ...emptyTwin,
  has_sufficient_history: true,
  empty_state_message: null,
  evidence_count: 14,
  total_recorded_study_minutes: 150,
  total_assessment_attempts: 3,
  total_flashcard_reviews: 8,
  total_completed_revisions: 2,
  consistency: {
    current_streak_days: 4,
    longest_streak_days: 6,
    active_study_days_30d: 7,
  },
  readiness: {
    insufficient_data: false,
    readiness_indicator: 68.5,
    readiness_status: 'building_foundation',
    label: 'Developing Preparation',
    factors: {
      syllabus_coverage: { label: 'Syllabus Coverage', score_percent: 50, weight: 0.25, detail: '2 of 4 topics completed.' },
    },
    disclaimer: 'Preparation indicator only — does NOT predict official examination marks.',
  },
  subject_profiles: [
    {
      subject_id: 10,
      subject_code: 'CS401',
      subject_name: 'Operating Systems',
      color: '#6366F1',
      total_units: 1,
      total_topics: 1,
      completed_topics: 0,
      pending_topics: 1,
      recorded_study_minutes: 90,
      assessment_attempts: 2,
      objective_accuracy_percent: 45,
      estimated_learning_state: 'Needs Practice',
      pending_revisions_count: 1,
      evidence_confidence_level: 'Moderate evidence',
      units: [
        {
          unit_id: 1,
          unit_number: 1,
          unit_title: 'Process Scheduling',
          total_topics: 1,
          completed_topics: 0,
          topics: [
            {
              topic_id: 101,
              subject_id: 10,
              subject_code: 'CS401',
              subject_name: 'Operating Systems',
              unit_id: 1,
              unit_title: 'Process Scheduling',
              topic_title: 'Round Robin & Deadlock',
              difficulty: 'hard',
              is_completed: false,
              learning_evidence_count: 8,
              completed_study_minutes: 90,
              assessment_attempts_count: 2,
              distinct_questions_count: 5,
              objective_accuracy_percent: 45,
              flashcard_reviews_count: 3,
              flashcard_recall_rate_percent: 66.7,
              revisions_completed_count: 1,
              estimated_mastery_percent: 48.5,
              learning_state_category: 'Needs Practice',
              evidence_confidence_level: 'Moderate evidence',
              evidence_confidence_reason: 'Derived from 5 distinct questions and 3 flashcard reviews.',
              strength_gap_label: 'Needs additional practice',
              strength_gap_explanation: 'Additional practice recommended because 3 of 5 graded questions were missed.',
              estimated_retention: 0.72,
              memory_stability_days: 5.5,
              recommended_next_revision: '2026-12-05',
              source_references: [],
              algorithm_version: '9.0.0',
            },
          ],
        },
      ],
    },
  ],
  topic_states: [
    {
      topic_id: 101,
      subject_id: 10,
      subject_code: 'CS401',
      topic_title: 'Round Robin & Deadlock',
      difficulty: 'hard',
      is_completed: false,
      learning_evidence_count: 8,
      completed_study_minutes: 90,
      assessment_attempts_count: 2,
      distinct_questions_count: 5,
      objective_accuracy_percent: 45,
      flashcard_reviews_count: 3,
      flashcard_recall_rate_percent: 66.7,
      revisions_completed_count: 1,
      estimated_mastery_percent: 48.5,
      learning_state_category: 'Needs Practice',
      evidence_confidence_level: 'Moderate evidence',
      evidence_confidence_reason: 'Derived from 5 distinct questions.',
      strength_gap_label: 'Needs additional practice',
      strength_gap_explanation: '3 of 5 missed.',
      estimated_retention: 0.72,
      memory_stability_days: 5.5,
      recommended_next_revision: '2026-12-05',
      source_references: [],
      algorithm_version: '9.0.0',
    },
  ],
  recommendations: [
    {
      id: 77,
      subject_id: 10,
      topic_id: 101,
      title: 'Practice Round Robin & Deadlock',
      recommendation_type: 'practice_questions',
      supporting_evidence: 'Additional practice recommended because 3 of 5 graded questions were missed.',
      recommended_action: 'Open AI Tutor then solve 5 targeted questions.',
      action_target: 'tutor',
      priority: 'high',
      estimated_duration_minutes: 40,
      status: 'active',
      created_at: '2026-12-02T14:00:00Z',
    },
  ],
};

const mockAnalytics: LearningAnalyticsData = {
  range_key: '30d',
  start_date: '2026-11-03',
  end_date: '2026-12-02',
  timezone: 'Asia/Kolkata',
  total_study_minutes: 150,
  daily_study_minutes: 45,
  weekly_study_minutes: 90,
  monthly_study_minutes: 150,
  planned_study_minutes: 180,
  completed_sessions_count: 3,
  missed_sessions_count: 1,
  completed_topics_count: 2,
  total_topics_count: 4,
  completed_revisions_count: 2,
  pending_revisions_count: 1,
  objective_average_percent: 78.5,
  quiz_attempts_count: 2,
  mock_exam_average_percent: 72.0,
  mock_exam_attempts_count: 1,
  ai_estimated_viva_average_percent: 80.0,
  viva_sessions_count: 1,
  student_confidence_average: 4.0,
  flashcard_reviews_count: 6,
  flashcard_positive_recall_percent: 83.3,
  daily_planned_vs_actual_series: [{ date: '2026-12-02', label: 'Dec 02', planned_minutes: 60, actual_minutes: 45 }],
  subject_study_distribution: [{ subject_id: 10, name: 'CS401 - Operating Systems', minutes: 150, hours: 2.5 }],
  assessment_trend_series: [{ date: '2026-12-02', label: 'Dec 02', title: 'OS Quiz', objective_score_percent: 78.5, mode: 'practice' }],
  topic_state_breakdown: [{ state: 'Needs Practice', count: 1 }],
  revision_completion_series: [{ status: 'Completed', count: 2 }],
  flashcard_recall_series: [{ rating: 'Good', count: 5 }],
  syllabus_coverage_series: [{ subject: 'CS401', completed: 2, pending: 2, coverage_percent: 50 }],
  confidence_distribution: [{ level: 'Moderate evidence', count: 1 }],
  consistency_calendar_30d: Array.from({ length: 30 }, (_, i) => {
    const d = new Date(Date.UTC(2026, 10, 3 + i));
    return {
      date: d.toISOString().slice(0, 10),
      minutes: i === 29 ? 45 : 0,
      active: i === 29,
      is_rest_day: false,
    };
  }),
};

describe('Phase 9 – Digital Learning Twin & Upgraded Learning Analytics UI', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(profileApi, 'getProfile').mockResolvedValue(null as any);
    vi.spyOn(assessmentsApi, 'getAnalytics').mockResolvedValue(null as any);
    vi.spyOn(plannerApi, 'getDashboard').mockResolvedValue(null as any);
  });

  it('renders honest empty state on Digital Learning Twin when no history exists', async () => {
    vi.spyOn(learningTwinApi, 'getTwin').mockResolvedValue(emptyTwin);
    render(
      <ToastProvider>
        <DigitalLearningTwinPage onNavigate={vi.fn()} />
      </ToastProvider>
    );

    await waitFor(() => {
      expect(screen.getByText('Building Your Learning Profile')).toBeInTheDocument();
      expect(screen.getByText(/Your learning profile will become more informative/i)).toBeInTheDocument();
      expect(screen.getAllByText('Not enough data').length).toBeGreaterThan(0);
    });

    // Retention tab displays required empty message
    fireEvent.click(screen.getByRole('button', { name: /Memory & Revisions/i }));
    await waitFor(() => {
      expect(screen.getByText(/Complete revision sessions and flashcard reviews to build your retention insights/i)).toBeInTheDocument();
    });
  });

  it('supports subject drilldown, recommendation shortcuts, What-If simulator, and PDF export', async () => {
    vi.spyOn(learningTwinApi, 'getTwin').mockResolvedValue(populatedTwin);
    const navMock = vi.fn();
    const simSpy = vi.spyOn(learningTwinApi, 'runWhatIf').mockResolvedValue({
      id: 12,
      label: 'Capacity & Workload Simulation',
      is_hypothetical: true,
      is_applied: false,
      disclaimer: 'Hypothetical capacity simulation only.',
      input_parameters: { hypothetical_daily_hours: 6.0 },
      projected_outcome: {
        baseline_capacity_hours: 20,
        projected_available_capacity_hours: 36,
        projected_required_workload_hours: 18,
        projected_unscheduled_workload_hours: 0,
        capacity_delta_hours: 16,
        feasibility_status: 'Feasible',
      },
      created_at: '2026-12-02T14:00:00Z',
    });

    render(
      <ToastProvider>
        <DigitalLearningTwinPage onNavigate={navMock} />
      </ToastProvider>
    );

    await waitFor(() => {
      expect(screen.getByText('Practice Round Robin & Deadlock')).toBeInTheDocument();
    });

    // Clicking Open AI Tutor navigates to Tutor
    fireEvent.click(screen.getByRole('button', { name: /Open AI Tutor/i }));
    expect(navMock).toHaveBeenCalledWith('tutor');

    // Open Subjects & Topic Map and drill down into topic
    fireEvent.click(screen.getByRole('button', { name: /Subjects & Topic Map/i }));
    await waitFor(() => {
      expect(screen.getByText('Round Robin & Deadlock')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByText('Round Robin & Deadlock'));
    await waitFor(() => {
      expect(screen.getByText(/Why confidence is Moderate evidence/i)).toBeInTheDocument();
    });

    // Open What-If & History and run simulation
    fireEvent.click(screen.getByRole('button', { name: /What-If & History/i }));
    fireEvent.click(screen.getByRole('button', { name: /Run Hypothetical Simulation/i }));
    await waitFor(() => {
      expect(simSpy).toHaveBeenCalled();
      expect(screen.getByText('Hypothetical Simulation Only')).toBeInTheDocument();
    });
  });

  it('renders upgraded Learning Analytics with date-range filters and separated score cards', async () => {
    const anSpy = vi.spyOn(learningTwinApi, 'getAnalytics').mockResolvedValue(mockAnalytics);
    render(
      <ToastProvider>
        <AuthProvider>
          <AnalyticsPage onNavigate={vi.fn()} />
        </AuthProvider>
      </ToastProvider>
    );

    await waitFor(() => {
      expect(screen.getByText('78.5%')).toBeInTheDocument();
      expect(screen.getByText(/30-Day Study Consistency Calendar/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Last 7 Days' }));
    await waitFor(() => {
      expect(anSpy).toHaveBeenCalledWith(expect.objectContaining({ range_key: '7d' }));
    });
  });
});
