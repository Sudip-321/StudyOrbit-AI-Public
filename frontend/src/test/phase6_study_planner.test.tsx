import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { StudyPlannerPage } from '../pages/StudyPlannerPage';
import { ToastProvider } from '../context/ToastContext';
import { plannerApi } from '../api/planner';
import { subjectsApi } from '../api/subjects';
import { profileApi } from '../api/profile';

const mockSubjects = [
  {
    id: 10,
    user_id: 1,
    profile_id: 1,
    code: 'CS-401',
    name: 'Design & Analysis of Algorithms',
    credits: 4,
    target_grade: 'A',
    priority: 'high',
    difficulty: 'hard',
    color: '#6366F1',
    syllabus_status: 'analyzed',
    units: [],
    total_units: 1,
    total_topics: 2,
    completed_topics: 0,
    progress_percentage: 0,
    created_at: '2026-12-01T00:00:00Z',
    updated_at: '2026-12-01T00:00:00Z',
  },
];

const mockDashboard = {
  today_date: '2026-12-01',
  timezone: 'Asia/Kolkata',
  today_sessions: [
    {
      id: 101,
      user_id: 1,
      subject_id: 10,
      subject_code: 'CS-401',
      subject_name: 'Design & Analysis of Algorithms',
      subject_color: '#6366F1',
      topic_id: 1,
      title: 'Asymptotic Complexity & Recurrences',
      learning_objective: 'Solve Master Theorem recurrences',
      scheduled_date: '2026-12-01',
      start_time: '18:00',
      end_time: '19:00',
      planned_duration_minutes: 60,
      actual_duration_minutes: 0,
      session_type: 'new_topic' as const,
      priority_score: 85,
      priority_label: 'critical' as const,
      priority_explanation: 'Exam in 5 days • Topic weightage 15 marks',
      priority_source_breakdown: {},
      status: 'scheduled' as const,
      is_locked: false,
      is_agent_generated: true,
      notes: '',
    },
  ],
  upcoming_exams: [
    {
      id: 50,
      user_id: 1,
      subject_id: 10,
      subject_code: 'CS-401',
      subject_name: 'Design & Analysis of Algorithms',
      title: 'Midterm Examination',
      exam_type: 'midterm' as const,
      exam_date: '2026-12-06',
      exam_time: '10:00',
      priority: 'critical' as const,
      weightage_percent: 40,
      notes: '',
      is_completed: false,
      days_remaining: 5,
      hours_remaining: 110,
      countdown_label: '5 days remaining',
      timezone: 'Asia/Kolkata',
      created_at: '2026-12-01T00:00:00Z',
      updated_at: '2026-12-01T00:00:00Z',
    },
  ],
  planned_today_minutes: 60,
  actual_today_minutes: 0,
  pending_tasks_count: 1,
  missed_sessions_count: 1,
  due_revisions_count: 1,
  pending_proposals_count: 1,
  feasibility_status: 'feasible' as const,
  active_plan: null,
  prioritized_topics: [
    {
      topic_id: 1,
      title: 'Asymptotic Complexity & Recurrences',
      subject_code: 'CS-401',
      priority_score: 85,
      priority_label: 'critical',
      explanation: 'Exam in 5 days',
    },
  ],
  upcoming_revisions: [],
};

describe('Phase 6 – Smart Study Planner, Calendar, Availability, Exams & Self-Healing UI', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(plannerApi, 'getDashboard').mockResolvedValue(mockDashboard as any);
    vi.spyOn(plannerApi, 'listSessions').mockResolvedValue(mockDashboard.today_sessions as any);
    vi.spyOn(plannerApi, 'listExaminations').mockResolvedValue(mockDashboard.upcoming_exams as any);
    vi.spyOn(plannerApi, 'getAvailability').mockResolvedValue({
      settings: {
        id: 1,
        user_id: 1,
        timezone: 'Asia/Kolkata',
        daily_hours_limit: 4,
        preferred_session_minutes: 60,
        short_break_minutes: 10,
        long_break_minutes: 25,
        max_continuous_study_minutes: 120,
        rest_days: ['Sunday'],
        preferred_periods: ['evening'],
        auto_apply_low_impact_reschedules: false,
        updated_at: '2026-12-01T00:00:00Z',
      },
      windows: [],
      exceptions: [],
    });
    vi.spyOn(plannerApi, 'listRescheduleProposals').mockResolvedValue([
      {
        id: 77,
        user_id: 1,
        study_plan_id: 1,
        trigger_reason: 'missed_session',
        affected_session_ids: [99],
        proposed_changes: [
          {
            action: 'reschedule',
            original_session_id: 99,
            title: 'Graph BFS Traversal',
            original_date: '2026-11-30',
            original_time: '18:00-19:00',
            new_date: '2026-12-02',
            new_start_time: '19:00',
            new_end_time: '20:00',
            duration_minutes: 60,
            reason: 'Recovered from missed session',
          },
        ],
        unscheduled_workload: [],
        validation_summary: { is_valid: true },
        explanation: 'Found conflict-free recovery slot.',
        impact_level: 'low',
        status: 'pending',
        created_at: '2026-12-01T00:00:00Z',
      },
    ] as any);
    vi.spyOn(plannerApi, 'listVersions').mockResolvedValue([]);
    vi.spyOn(plannerApi, 'listRevisions').mockResolvedValue([
      {
        id: 12,
        subject_id: 10,
        subject_code: 'CS-401',
        topic_id: 1,
        topic_title: 'Master Theorem Review',
        interval_days: 1,
        due_date: '2026-12-01',
        status: 'due',
      },
    ]);
    vi.spyOn(subjectsApi, 'getSubjects').mockResolvedValue(mockSubjects as any);
    vi.spyOn(profileApi, 'getProfile').mockResolvedValue({
      id: 1,
      user_id: 1,
      course: 'B.Tech CSE',
      subjects: [],
    } as any);
  });

  const renderPlanner = () =>
    render(
      <ToastProvider>
        <StudyPlannerPage />
      </ToastProvider>
    );

  it('renders genuine KPI metrics, calendar views, exams, priorities, and self-healing banner', async () => {
    renderPlanner();

    await waitFor(() => {
      expect(screen.getByText(/Smart Study Planner & Self-Healing Calendar/i)).toBeInTheDocument();
      expect(screen.getByText(/60m planned/i)).toBeInTheDocument();
      expect(screen.getByText(/0m actual studied/i)).toBeInTheDocument();
      expect(screen.getAllByText(/Asymptotic Complexity & Recurrences/i).length).toBeGreaterThan(0);
      expect(screen.getAllByText(/5 days remaining/i).length).toBeGreaterThan(0);
      expect(screen.getByText(/Self-Healing Attention/i)).toBeInTheDocument();
    });
  });

  it('generates and approves a study plan proposal cleanly', async () => {
    const genSpy = vi.spyOn(plannerApi, 'generatePlan').mockResolvedValue({
      study_plan_id: 5,
      version_id: 9,
      version_number: 1,
      workflow_id: 'wf-123',
      title: 'Weekly Study Plan',
      plan_scope: 'weekly',
      start_date: '2026-12-01',
      end_date: '2026-12-07',
      status: 'pending_approval',
      total_planned_minutes: 60,
      unscheduled_workload_minutes: 0,
      feasible: true,
      proposed_sessions: [
        {
          temp_id: 'prop_1',
          subject_id: 10,
          subject_code: 'CS-401',
          topic_id: 1,
          title: 'Dynamic Programming Intro',
          learning_objective: 'Understand overlapping subproblems',
          scheduled_date: '2026-12-02',
          start_time: '18:00',
          end_time: '19:00',
          planned_duration_minutes: 60,
          session_type: 'new_topic',
          priority_score: 80,
          priority_label: 'high',
          priority_explanation: 'Exam urgency',
          priority_source_breakdown: {},
        },
      ],
      validation: {
        validation_status: 'valid',
        is_valid: true,
        errors: [],
        warnings: [],
        unscheduled_workload: [],
        suggested_corrections: [],
        checks_run: ['session_overlap'],
      },
      prioritized_topics: [],
      revision_recommendations: [],
      execution_trace: [{ step_number: 1, agent_name: 'supervisor', status: 'completed', duration_ms: 12 }],
    });
    const approveSpy = vi.spyOn(plannerApi, 'approvePlan').mockResolvedValue({
      study_plan_id: 5,
      version_id: 9,
      status: 'approved',
      sessions_saved: 1,
      message: 'Timetable approved and 1 study sessions saved.',
    });

    renderPlanner();
    await waitFor(() => expect(screen.getByRole('button', { name: /Generate AI Study Plan/i })).toBeInTheDocument());

    fireEvent.click(screen.getByRole('button', { name: /Generate AI Study Plan/i }));
    await waitFor(() => expect(screen.getByRole('button', { name: /Build Personalized Study Plan/i })).toBeInTheDocument());

    fireEvent.click(screen.getByRole('button', { name: /Build Personalized Study Plan/i }));
    await waitFor(() => {
      expect(genSpy).toHaveBeenCalled();
      expect(screen.getByText(/Dynamic Programming Intro/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Approve & Save Timetable/i }));
    await waitFor(() => expect(approveSpy).toHaveBeenCalledWith(5, expect.objectContaining({ version_id: 9 })));
  });

  it('opens Availability and Examinations modals and triggers proposal review', async () => {
    const approvePropSpy = vi.spyOn(plannerApi, 'approveProposal').mockResolvedValue({
      id: 77,
      status: 'approved',
    } as any);

    renderPlanner();
    await waitFor(() => expect(screen.getByRole('button', { name: /Availability/i })).toBeInTheDocument());

    // Open Availability modal
    fireEvent.click(screen.getByRole('button', { name: /Availability/i }));
    await waitFor(() => expect(screen.getByText(/Study Availability & Scheduling Preferences/i)).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: /Close dialog/i }));

    // Open Exams modal
    fireEvent.click(screen.getByRole('button', { name: /Exams \(1\)/i }));
    await waitFor(() => expect(screen.getByText(/Examination Management & Deadlines/i)).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: /Close dialog/i }));

    // Review & Approve Self-Healing Proposal
    fireEvent.click(screen.getByRole('button', { name: /Review & Approve Proposal/i }));
    await waitFor(() => expect(screen.getByText(/Graph BFS Traversal/i)).toBeInTheDocument());

    fireEvent.click(screen.getByRole('button', { name: /Approve & Apply/i }));
    await waitFor(() => expect(approvePropSpy).toHaveBeenCalledWith(77));
  });

  it('opens session details modal and performs status updates', async () => {
    const actionSpy = vi.spyOn(plannerApi, 'performSessionAction').mockResolvedValue({
      ...mockDashboard.today_sessions[0],
      status: 'completed',
    } as any);

    renderPlanner();
    await waitFor(() => expect(screen.getByRole('button', { name: /18:00–19:00/i })).toBeInTheDocument());

    fireEvent.click(screen.getByRole('button', { name: /18:00–19:00/i }));
    await waitFor(() => expect(screen.getByRole('button', { name: /^Complete$/i })).toBeInTheDocument());

    fireEvent.click(screen.getByRole('button', { name: /^Complete$/i }));
    await waitFor(() =>
      expect(actionSpy).toHaveBeenCalledWith(
        101,
        expect.objectContaining({ action: 'complete', mark_topic_completed: true })
      )
    );
  });
});
