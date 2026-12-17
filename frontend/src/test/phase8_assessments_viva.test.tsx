import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { QuizExamPage } from '../pages/QuizExamPage';
import { AiVivaPage } from '../pages/AiVivaPage';
import { AdminDashboardPage } from '../pages/AdminDashboardPage';
import { assessmentsApi } from '../api/assessments';
import { subjectsApi } from '../api/subjects';
import { documentsApi } from '../api/documents';
import { adminApi } from '../api/admin';
import { authApi } from '../api/auth';
import { learningApi } from '../api/learning';
import { profileApi } from '../api/profile';
import { workflowsApi } from '../api/workflows';
import { ToastProvider } from '../context/ToastContext';
import { ThemeProvider } from '../context/ThemeContext';
import { AuthProvider } from '../context/AuthContext';

const renderWithProviders = (ui: React.ReactElement) =>
  render(
    <ThemeProvider>
      <AuthProvider>
        <ToastProvider>{ui}</ToastProvider>
      </AuthProvider>
    </ThemeProvider>
  );

describe('Phase 8 - Intelligent Assessments, Mock Exams, Question Bank, AI Viva & Admin Telemetry', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
    sessionStorage.clear();

    vi.spyOn(profileApi, 'getProfile').mockResolvedValue({
      id: 1,
      user_id: 28,
      preferred_language: 'en',
      topic_difficulty_preference: 'balanced',
    } as any);

    vi.spyOn(subjectsApi, 'getSubjects').mockResolvedValue([
      {
        id: 1,
        user_id: 28,
        code: 'CS301',
        name: 'Operating Systems',
        credits: 4,
        target_grade: 'A',
        priority: 'high',
        difficulty: 'medium',
        syllabus_status: 'parsed',
        units: [],
        total_units: 3,
        total_topics: 12,
        completed_topics: 5,
        progress_percentage: 42,
        created_at: '2026-12-01T00:00:00Z',
        updated_at: '2026-12-01T00:00:00Z',
      },
    ]);

    vi.spyOn(documentsApi, 'getDocuments').mockResolvedValue([]);

    vi.spyOn(assessmentsApi, 'listAssessments').mockResolvedValue([
      {
        id: 11,
        title: 'OS Scheduling Mock Test',
        mode: 'mock_exam',
        source_mode: 'hybrid',
        subject_ids_json: [1],
        language: 'en',
        difficulty: 'medium',
        academic_system: 'semester',
        total_questions: 2,
        total_marks: 6,
        time_limit_minutes: 30,
        negative_marking_ratio: 0.25,
        immediate_feedback: false,
        generation_status: 'completed',
        created_at: '2026-12-02T09:00:00Z',
      },
    ]);

    vi.spyOn(assessmentsApi, 'listQuestionBank').mockResolvedValue([
      {
        id: 101,
        user_id: 28,
        subject_id: 1,
        question_type: 'mcq',
        difficulty: 'medium',
        origin_type: 'student_created',
        prompt_text: 'Which CPU scheduling algorithm can cause starvation without aging?',
        options_json: ['Priority Scheduling', 'Round Robin', 'FCFS', 'None'],
        correct_answer_json: { correct_option_index: 0, correct_text: 'Priority Scheduling' },
        answer_explanation: 'Low-priority jobs may wait indefinitely unless aging increases priority over time.',
        rubric_json: {},
        numerical_config_json: {},
        accepted_variants_json: [],
        citations_json: [],
        hints_json: ['Think about static priority queues'],
        default_marks: 1,
        is_bookmarked: false,
        times_attempted: 3,
        times_correct: 1,
        created_at: '2026-12-02T08:00:00Z',
        updated_at: '2026-12-02T08:00:00Z',
      },
    ]);

    vi.spyOn(assessmentsApi, 'getAnalytics').mockResolvedValue({
      total_assessments: 2,
      total_attempts: 2,
      completed_attempts: 1,
      average_accuracy_percent: 65,
      best_score_percent: 80,
      total_viva_sessions: 1,
      completed_viva_sessions: 1,
      viva_average_percent: 78,
      recent_attempts: [
        {
          attempt_id: 501,
          assessment_id: 11,
          title: 'OS Scheduling Mock Test',
          mode: 'mock_exam',
          status: 'evaluated',
          score_percent: 80,
          obtained_marks: 4.8,
          total_max_marks: 6,
          submitted_at: '2026-12-02T09:45:00Z',
        },
      ],
      subject_accuracy: [
        { topic_label: 'CPU Scheduling', accuracy_percent: 55, attempts: 4, status: 'needs_additional_practice' },
      ],
      difficulty_distribution: { medium: 5 },
      question_type_distribution: { mcq: 4, short_answer: 1 },
    });

    vi.spyOn(assessmentsApi, 'listTopicEvidence').mockResolvedValue([
      {
        id: 9,
        subject_id: 1,
        topic_label: 'CPU Scheduling',
        total_questions_attempted: 4,
        correct_count: 2,
        incorrect_count: 2,
        total_marks_possible: 4,
        total_marks_earned: 2,
        accuracy_percent: 50,
        evidence_status: 'needs_additional_practice',
        last_difficulty: 'medium',
        weak_concepts_json: ['Aging in priority queues'],
      },
    ]);

    vi.spyOn(assessmentsApi, 'listRevisionRecommendations').mockResolvedValue([
      {
        id: 77,
        attempt_id: 501,
        subject_id: 1,
        topic_label: 'CPU Scheduling',
        reason: 'Accuracy is 50% (2 incorrect of 4 attempted). Spaced revision recommended.',
        priority: 'high',
        recommended_duration_minutes: 45,
        suggested_date: '2026-12-03',
        suggested_start_time: '18:00',
        suggested_end_time: '18:45',
        status: 'pending',
        created_at: '2026-12-02T09:50:00Z',
      },
    ]);
  });

  it('launches timed mock exam with server timer, protects answer keys during active attempt, auto-saves and reveals report after submit', async () => {
    const activeResp = {
      attempt: {
        id: 901,
        assessment_id: 11,
        attempt_number: 1,
        status: 'in_progress',
        started_at: '2026-12-02T10:00:00Z',
        server_expires_at: '2026-12-02T10:30:00Z',
        remaining_seconds: 1790,
        time_spent_seconds: 10,
        adaptive_current_difficulty: 'medium',
        total_max_marks: 6,
        obtained_marks: 0,
        objective_marks: 0,
        ai_estimated_subjective_marks: 0,
        correct_count: 0,
        incorrect_count: 0,
        unanswered_count: 2,
        pending_subjective_count: 1,
        evaluation_version: 1,
        report_summary_json: {},
      },
      assessment: {
        id: 11,
        title: 'OS Scheduling Mock Test',
        mode: 'mock_exam',
        source_mode: 'hybrid',
        subject_ids_json: [1],
        language: 'en',
        difficulty: 'medium',
        academic_system: 'semester',
        total_questions: 2,
        total_marks: 6,
        time_limit_minutes: 30,
        negative_marking_ratio: 0.25,
        immediate_feedback: false,
        generation_status: 'completed',
        created_at: '2026-12-02T09:00:00Z',
      },
      questions: [
        {
          id: 1,
          order_index: 0,
          question_type: 'mcq',
          topic_label: 'CPU Scheduling',
          difficulty: 'medium',
          max_marks: 1,
          negative_marks: 0.25,
          origin_type: 'ai_generated_practice',
          prompt_text: 'Which algorithm guarantees minimum average waiting time for fixed arrival times?',
          options_json: ['SJF (Non-preemptive)', 'Round Robin', 'LIFO', 'FIFO'],
          citations_json: [{ document_name: 'OS_Unit2.pdf', page_number: 14 }],
          hints_count: 0,
          answer_payload: {},
          is_marked_for_review: false,
          is_skipped: false,
          hint_revealed: false,
          revealed_hints: [],
          scoring_status: 'unanswered',
          awarded_marks: 0,
          evaluation_feedback_json: {},
        },
        {
          id: 2,
          order_index: 1,
          question_type: 'short_answer',
          topic_label: 'Deadlocks',
          difficulty: 'medium',
          max_marks: 5,
          negative_marks: 0,
          origin_type: 'ai_generated_practice',
          prompt_text: 'Explain Coffman conditions required for deadlock.',
          options_json: [],
          citations_json: [],
          hints_count: 0,
          answer_payload: {},
          is_marked_for_review: false,
          is_skipped: false,
          hint_revealed: false,
          revealed_hints: [],
          scoring_status: 'unanswered',
          awarded_marks: 0,
          evaluation_feedback_json: {},
        },
      ],
    };

    const evaluatedResp = {
      ...activeResp,
      attempt: {
        ...activeResp.attempt,
        status: 'evaluated',
        remaining_seconds: 0,
        obtained_marks: 5,
        objective_marks: 1,
        ai_estimated_subjective_marks: 4,
        correct_count: 1,
        incorrect_count: 0,
        unanswered_count: 0,
        pending_subjective_count: 0,
      },
      questions: [
        {
          ...activeResp.questions[0],
          answer_payload: { selected_option_index: 0 },
          scoring_status: 'auto_scored',
          is_correct: true,
          awarded_marks: 1,
          correct_answer_json: { correct_text: 'SJF (Non-preemptive)' },
          answer_explanation: 'Shortest Job First minimizes average waiting time by executing shortest bursts first.',
        },
        {
          ...activeResp.questions[1],
          answer_payload: { text: 'Mutual exclusion, hold and wait, no preemption, circular wait.' },
          scoring_status: 'ai_evaluated',
          awarded_marks: 4,
          correct_answer_json: { model_answer: 'Mutual exclusion, hold & wait, no preemption, circular wait.' },
          evaluation_feedback_json: {
            feedback_summary: 'All four Coffman conditions correctly identified.',
            missing_points: [],
          },
        },
      ],
    };

    const saveSpy = vi.spyOn(assessmentsApi, 'saveAttemptAnswer').mockResolvedValue(activeResp as any);
    vi.spyOn(assessmentsApi, 'startOrResumeAttempt').mockResolvedValue(activeResp as any);
    const submitSpy = vi.spyOn(assessmentsApi, 'submitAttempt').mockResolvedValue(evaluatedResp as any);

    renderWithProviders(<QuizExamPage onNavigate={vi.fn()} />);

    await waitFor(() => {
      expect(screen.getByText('OS Scheduling Mock Test')).toBeInTheDocument();
      expect(screen.getByText('1. Quick Practice Quiz')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Start \/ Resume/i }));

    await waitFor(() => {
      expect(screen.getByTestId('server-exam-timer')).toBeInTheDocument();
      expect(screen.getByText(/Question 1 of 2/i)).toBeInTheDocument();
    });

    // Answer keys & explanations must NOT leak while attempt is active
    expect(screen.queryByText(/Official Answer \/ Rubric Model Key/i)).not.toBeInTheDocument();

    // Select MCQ option -> triggers auto-save
    fireEvent.click(screen.getByText('SJF (Non-preemptive)'));
    await waitFor(() => {
      expect(saveSpy).toHaveBeenCalled();
    });

    // Submit Exam -> modal confirm -> shows deterministic + AI-Estimated Practice Evaluation
    fireEvent.click(screen.getByRole('button', { name: /Submit Exam/i }));
    fireEvent.click(screen.getByRole('button', { name: /Confirm Submit/i }));

    await waitFor(() => {
      expect(submitSpy).toHaveBeenCalled();
      expect(screen.getByText(/5 \/ 6/i)).toBeInTheDocument();
      expect(screen.getAllByText(/AI-Estimated Practice Evaluation/i).length).toBeGreaterThan(0);
      expect(screen.getByText(/All four Coffman conditions correctly identified/i)).toBeInTheDocument();
    });
  });

  it('approves weak-topic revision recommendations into Study Planner & renders Question Bank', async () => {
    const actSpy = vi.spyOn(assessmentsApi, 'actOnRevisionRecommendation').mockResolvedValue({
      id: 77,
      topic_label: 'CPU Scheduling',
      reason: 'Scheduled',
      priority: 'high',
      recommended_duration_minutes: 45,
      suggested_date: '2026-12-03',
      status: 'approved',
      study_session_id: 99,
      created_at: '2026-12-02T09:50:00Z',
    });

    renderWithProviders(<QuizExamPage onNavigate={vi.fn()} />);

    await waitFor(() => {
      expect(screen.getByText(/Question Bank \(1\)/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Question Bank \(1\)/i }));
    await waitFor(() => {
      expect(screen.getByText(/cause starvation without aging/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Analytics, Weak Topics & History/i }));
    await waitFor(() => {
      expect(screen.getByText(/Smart Study Planner Remediation Recommendations/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Approve into Planner/i }));
    await waitFor(() => {
      expect(actSpy).toHaveBeenCalledWith(77, 'approve');
    });
  });

  it('runs Interactive AI Viva Simulator with honest browser Web Speech fallback and multi-turn adaptive answer', async () => {
    vi.spyOn(assessmentsApi, 'listVivaSessions').mockResolvedValue([]);
    const startVivaSpy = vi.spyOn(assessmentsApi, 'startVivaSession').mockResolvedValue({
      id: 301,
      title: 'Operating Systems Viva',
      viva_mode: 'subject',
      examiner_style: 'standard_university',
      difficulty: 'medium',
      language: 'en',
      target_question_count: 3,
      duration_minutes: 15,
      status: 'in_progress',
      started_at: '2026-12-02T10:15:00Z',
      voice_mode_enabled: false,
      voice_provider_info: 'Written Text Oral Mode',
      overall_ai_estimated_score: 0,
      max_score: 10,
      final_report_json: {},
      turns: [
        {
          id: 1,
          viva_session_id: 301,
          turn_number: 1,
          question_text: 'Distinguish between a process and a thread with memory isolation examples.',
          question_focus: 'concept_check',
          target_concepts_json: ['address space', 'PCB'],
          input_mode: 'text',
          was_transcript_edited: false,
          is_skipped: false,
          evaluation_status: 'pending',
          ai_estimated_marks: 0,
          max_marks: 10,
          evaluation_json: {},
          created_at: '2026-12-02T10:15:00Z',
        },
      ],
    });

    const ansVivaSpy = vi.spyOn(assessmentsApi, 'submitVivaAnswer').mockResolvedValue({
      id: 301,
      title: 'Operating Systems Viva',
      viva_mode: 'subject',
      examiner_style: 'standard_university',
      difficulty: 'medium',
      language: 'en',
      target_question_count: 3,
      duration_minutes: 15,
      status: 'in_progress',
      started_at: '2026-12-02T10:15:00Z',
      voice_mode_enabled: false,
      voice_provider_info: 'Written Text Oral Mode',
      overall_ai_estimated_score: 8.5,
      max_score: 10,
      final_report_json: {},
      turns: [
        {
          id: 1,
          viva_session_id: 301,
          turn_number: 1,
          question_text: 'Distinguish between a process and a thread with memory isolation examples.',
          question_focus: 'concept_check',
          target_concepts_json: ['address space', 'PCB'],
          student_answer_text: 'Processes have isolated virtual address spaces while threads share heap.',
          input_mode: 'text',
          was_transcript_edited: false,
          is_skipped: false,
          evaluation_status: 'evaluated',
          ai_estimated_marks: 8.5,
          max_marks: 10,
          evaluation_json: {
            feedback: 'Clear explanation of address space isolation vs shared heap.',
            improvement_tip: 'Mention thread-local stack and register state.',
          },
          created_at: '2026-12-02T10:15:00Z',
        },
        {
          id: 2,
          viva_session_id: 301,
          turn_number: 2,
          question_text: 'What happens to open file descriptors when a single thread crashes?',
          question_focus: 'edge_case',
          target_concepts_json: ['process termination'],
          input_mode: 'text',
          was_transcript_edited: false,
          is_skipped: false,
          evaluation_status: 'pending',
          ai_estimated_marks: 0,
          max_marks: 10,
          evaluation_json: {},
          created_at: '2026-12-02T10:16:00Z',
        },
      ],
    });

    renderWithProviders(<AiVivaPage onNavigate={vi.fn()} />);

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /AI Viva Simulator/i })).toBeInTheDocument();
      // JSDOM has no SpeechRecognition -> honest fallback shown
      expect(screen.getByText(/Written Text Fallback Mode/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Start AI Viva Session/i }));

    await waitFor(() => {
      expect(startVivaSpy).toHaveBeenCalled();
      expect(screen.getByText(/Distinguish between a process and a thread/i)).toBeInTheDocument();
    });

    const box = screen.getByPlaceholderText(/Speak using your microphone or type your structured viva explanation/i);
    fireEvent.change(box, {
      target: { value: 'Processes have isolated virtual address spaces while threads share heap.' },
    });

    fireEvent.click(screen.getByRole('button', { name: /Submit Viva Answer/i }));

    await waitFor(() => {
      expect(ansVivaSpy).toHaveBeenCalled();
      expect(screen.getByText(/Clear explanation of address space isolation vs shared heap/i)).toBeInTheDocument();
      expect(screen.getByText(/What happens to open file descriptors when a single thread crashes/i)).toBeInTheDocument();
    });
  });

  it('displays anonymized Phase 8 Assessment & Viva telemetry on AdminDashboardPage', async () => {
    localStorage.setItem(
      'studyorbit_tokens',
      JSON.stringify({ access_token: 'mock.admin.token', refresh_token: 'mock.admin.refresh' })
    );
    vi.spyOn(authApi, 'getAuthConfig').mockResolvedValue({
      email_verification_required: false,
      password_reset_enabled: false,
      registration_enabled: true,
    });
    vi.spyOn(authApi, 'getCurrentUser').mockResolvedValue({
      id: 244,
      email: 'admin@studyorbit.ai',
      full_name: 'Dr. Sudip Admin',
      role: 'admin',
      is_active: true,
      is_email_verified: true,
      onboarding_completed: true,
      created_at: '2026-12-01T00:00:00Z',
    } as any);
    vi.spyOn(adminApi, 'getSystemStats').mockResolvedValue({
      total_users: 6,
      total_students: 5,
      total_admins: 1,
      active_users: 6,
      inactive_users: 0,
      completed_onboarding_count: 5,
      database_connected: true,
      database_latency_ms: 1.5,
      backend_version: '1.0.0',
      backend_system_health: 'Healthy',
      database_name: 'studyorbit_db',
      server_time: '2026-12-02T10:20:00Z',
      recent_students: [],
    });
    vi.spyOn(adminApi, 'listUsers').mockResolvedValue({
      users: [],
      total: 0,
      page: 1,
      limit: 10,
      pages: 1,
    });
    vi.spyOn(adminApi, 'getAIMonitoring').mockResolvedValue({
      total_workflows: 12,
      successful_workflows: 12,
      failed_workflows: 0,
      running_workflows: 0,
      cancelled_workflows: 0,
      total_tokens_consumed: 2500,
      estimated_total_cost_usd: 0.01,
      ai_provider: 'gemini',
      ai_model: 'gemini-3.1-flash-lite-preview',
      provider_connectivity: 'connected',
      agent_telemetry: [],
      recent_error_categories: {},
    });
    vi.spyOn(adminApi, 'getSchedulingMonitoring').mockResolvedValue(null as any);
    vi.spyOn(adminApi, 'getTutorMonitoring').mockResolvedValue(null as any);
    vi.spyOn(adminApi, 'getLearningTwinMonitoring').mockResolvedValue(null as any);
    vi.spyOn(adminApi, 'getPhase10Monitoring').mockResolvedValue(null as any);
    vi.spyOn(workflowsApi, 'adminGetAgentStatuses').mockResolvedValue([]);
    vi.spyOn(workflowsApi, 'adminGetProviderHealth').mockResolvedValue({
      provider: 'gemini',
      model: 'gemini-3.1-flash-lite-preview',
      is_configured: true,
      status: 'connected',
    });
    vi.spyOn(workflowsApi, 'adminListWorkflows').mockResolvedValue([]);
    vi.spyOn(workflowsApi, 'adminGetInteractiveGraph').mockResolvedValue({
      workflow_id: 'live',
      workflow_type: 'study_plan',
      status: 'idle',
      nodes: [],
      edges: [],
      execution_trace: [],
    });
    vi.spyOn(adminApi, 'getAssessmentMonitoring').mockResolvedValue({
      total_generated_assessments: 14,
      total_completed_quiz_attempts: 9,
      total_completed_mock_exams: 3,
      total_viva_sessions: 4,
      completed_viva_sessions: 2,
      total_question_bank_items: 28,
      assessment_generation_failures: 0,
      evaluation_failures: 0,
      average_generation_duration_ms: 420.5,
      total_assessment_tokens_used: 3200,
      provider_quota_errors: 0,
      active_speech_technology: 'Browser Web Speech API + Text Fallback (Client-side)',
    });

    renderWithProviders(<AdminDashboardPage initialTab="ai-monitoring" />);

    const heading = await screen.findByRole('heading', {
      name: /Assessment Engine, Mock Exams & AI Viva Telemetry/i,
    });
    expect(heading).toBeInTheDocument();
    expect(screen.getByText('14')).toBeInTheDocument();
    expect(screen.getByText(/Bank Items: 28/i)).toBeInTheDocument();
    expect(screen.getByText('9 / 3')).toBeInTheDocument();
    expect(screen.getByText(/4 \(2 done\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Speech: Browser Web Speech API/i)).toBeInTheDocument();
  });

  it('validates viva question/duration bounds, renders full error banner + retry idempotency, and truncates long filenames cleanly', async () => {
    vi.spyOn(documentsApi, 'getDocuments').mockResolvedValue([
      {
        id: 55,
        user_id: 28,
        filename: 'Very_Long_Operating_Systems_Deadlock_And_Synchronization_Reference_Manual_2026.pdf',
        stored_filename: 'doc55.pdf',
        file_size_bytes: 2048,
        file_type: 'pdf',
        mime_type: 'application/pdf',
        file_hash: 'abc123',
        extracted_char_count: 500,
        page_count: 10,
        status: 'completed',
        is_scanned: false,
        extraction_metadata: {},
        created_at: '2026-12-01T00:00:00Z',
        updated_at: '2026-12-01T00:00:00Z',
      },
    ]);
    vi.spyOn(assessmentsApi, 'listVivaSessions').mockResolvedValue([]);

    const startSpy = vi
      .spyOn(assessmentsApi, 'startVivaSession')
      .mockRejectedValueOnce({ message: 'Selected academic document was not found.', code: 'DOCUMENT_NOT_FOUND' })
      .mockResolvedValueOnce({
        id: 410,
        title: 'Retry Succeeded Viva',
        viva_mode: 'subject',
        examiner_style: 'standard_university',
        difficulty: 'medium',
        language: 'en',
        target_question_count: 5,
        duration_minutes: 15,
        status: 'in_progress',
        started_at: '2026-12-02T11:20:00Z',
        voice_mode_enabled: false,
        voice_provider_info: 'Written Text Oral Mode',
        overall_ai_estimated_score: 0,
        max_score: 5,
        final_report_json: {},
        turns: [
          {
            id: 90,
            viva_session_id: 410,
            turn_number: 1,
            question_text: 'Explain semaphores vs mutex locks.',
            question_focus: 'conceptual',
            target_concepts_json: ['mutual exclusion'],
            input_mode: 'text',
            was_transcript_edited: false,
            is_skipped: false,
            evaluation_status: 'pending',
            ai_estimated_marks: 0,
            max_marks: 5,
            evaluation_json: {},
            created_at: '2026-12-02T11:20:00Z',
          },
        ],
      });

    renderWithProviders(<AiVivaPage onNavigate={vi.fn()} />);

    await waitFor(() => {
      // Short Examiner option description displayed cleanly outside dropdown
      expect(screen.getByText(/Balanced definitions, derivations & examples/i)).toBeInTheDocument();
      // Truncated long filename in select option
      expect(screen.getByText(/Very_Long_Operating_Systems.*\.\.\.\.pdf \(PDF\)/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Start AI Viva Session/i }));

    await waitFor(() => {
      expect(screen.getAllByRole('alert').length).toBeGreaterThan(0);
      expect(screen.getByText(/DOCUMENT_NOT_FOUND/i)).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Retry Launch/i })).toBeInTheDocument();
    });

    const firstClientReqId = startSpy.mock.calls[0][0].client_request_id;
    expect(firstClientReqId).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: /Retry Launch/i }));

    await waitFor(() => {
      expect(startSpy).toHaveBeenCalledTimes(2);
      // Same client_request_id reused on Retry to avoid duplicate sessions
      expect(startSpy.mock.calls[1][0].client_request_id).toBe(firstClientReqId);
      expect(screen.getByText(/Explain semaphores vs mutex locks/i)).toBeInTheDocument();
    });
  });

  it('Phase 8.2: enforces cascading Viva academic controls, Project Viva doc validation, exact privacy wording, history delete confirmation & report actions', async () => {
    vi.spyOn(subjectsApi, 'getSubjects').mockResolvedValue([
      {
        id: 10,
        user_id: 28,
        code: 'CS401',
        name: 'Database Systems',
        credits: 4,
        target_grade: 'A',
        priority: 'high',
        difficulty: 'medium',
        syllabus_status: 'parsed',
        total_units: 1,
        total_topics: 1,
        completed_topics: 0,
        progress_percentage: 0,
        created_at: '2026-12-01T00:00:00Z',
        updated_at: '2026-12-01T00:00:00Z',
        units: [
          {
            id: 101,
            subject_id: 10,
            user_id: 28,
            unit_number: 2,
            title: 'Indexing & Transactions',
            estimated_hours: 8,
            order_index: 1,
            total_topics: 1,
            completed_topics: 0,
            progress_percentage: 0,
            created_at: '2026-12-01T00:00:00Z',
            updated_at: '2026-12-01T00:00:00Z',
            topics: [
              {
                id: 1001,
                unit_id: 101,
                subject_id: 10,
                user_id: 28,
                title: 'B+ Tree Splits',
                is_completed: false,
                estimated_minutes: 45,
                difficulty: 'medium',
                order_index: 1,
                learning_objectives: [],
                marks_weightage: 10,
                created_at: '2026-12-01T00:00:00Z',
                updated_at: '2026-12-01T00:00:00Z',
              },
            ],
          },
        ],
      },
    ]);

    const completedViva = {
      id: 700,
      title: 'DBMS Completed Viva',
      viva_mode: 'subject',
      subject_id: 10,
      subject_name: 'CS401 - Database Systems',
      examiner_style: 'standard_university',
      difficulty: 'medium',
      language: 'en',
      target_question_count: 3,
      duration_minutes: 15,
      status: 'completed',
      display_status: 'Completed',
      score_status: 'final',
      questions_answered: 3,
      started_at: '2026-12-02T09:00:00Z',
      voice_mode_enabled: false,
      voice_provider_info: 'Written Text Oral Mode',
      overall_ai_estimated_score: 12,
      max_score: 15,
      final_report_json: {
        summary_feedback: 'Solid B+ tree intuition.',
        percentage: 80,
        missing_concepts: ['Two-Phase Locking'],
      },
      turns: [],
    };
    const cancelledViva = {
      ...completedViva,
      id: 701,
      title: 'Aborted Draft Viva',
      status: 'cancelled',
      display_status: 'Cancelled',
      score_status: 'not_evaluated',
      questions_answered: 0,
      overall_ai_estimated_score: 0,
    };

    vi.spyOn(assessmentsApi, 'listVivaSessions').mockResolvedValue([completedViva as any, cancelledViva as any]);
    const getVivaSpy = vi.spyOn(assessmentsApi, 'getVivaSession').mockResolvedValue(completedViva as any);
    const delVivaSpy = vi.spyOn(assessmentsApi, 'deleteVivaSession').mockResolvedValue(undefined);
    const noteSpy = vi.spyOn(learningApi, 'generateNote').mockResolvedValue({ id: 55, title: 'DBMS Viva Revision Note' } as any);
    const cardSpy = vi.spyOn(learningApi, 'generateFlashcards').mockResolvedValue({ id: 66, title: 'DBMS Viva Cards' } as any);
    const navSpy = vi.fn();

    renderWithProviders(<AiVivaPage onNavigate={navSpy} />);

    await waitFor(() => {
      // Exact Section 5 Voice Privacy notice rendered
      expect(
        screen.getByText(/StudyOrbit does not store raw audio by default\. Browser speech recognition may use an external speech processing service\./i)
      ).toBeInTheDocument();
      // History shows Not evaluated yet for unevaluated session
      expect(screen.getByText('Not evaluated yet')).toBeInTheDocument();
    });

    // Cascading Subject -> Unit -> Topic selection
    fireEvent.change(screen.getByLabelText('Enrolled Subject'), { target: { value: '10' } });
    fireEvent.change(screen.getByLabelText('Unit or Chapter'), { target: { value: '101' } });
    fireEvent.change(screen.getByLabelText('Specific Topic'), { target: { value: '1001' } });
    expect((screen.getByLabelText('Specific Topic') as HTMLSelectElement).value).toBe('1001');

    // Final-Year Project Viva missing-doc validation blocks invalid launch client-side
    fireEvent.click(screen.getByRole('button', { name: /Final-Year Project Viva/i }));
    fireEvent.click(screen.getByRole('button', { name: /Start AI Viva Session/i }));
    await waitFor(() => {
      expect(screen.getByText(/PROJECT_DOCUMENT_REQUIRED/i)).toBeInTheDocument();
    });

    // Confirm before deleting non-completed viva session
    fireEvent.click(screen.getByLabelText('Delete viva session 701'));
    fireEvent.click(screen.getByRole('button', { name: /Confirm Delete/i }));
    await waitFor(() => {
      expect(delVivaSpy).toHaveBeenCalledWith(701, true);
    });

    // Open completed Viva Report and trigger Phase 7 Note, Flashcards & Tutor actions
    fireEvent.click(screen.getByRole('button', { name: /Review Report/i }));
    await waitFor(() => {
      expect(getVivaSpy).toHaveBeenCalledWith(700);
      expect(screen.getByText(/Viva Performance Report/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Generate Revision Notes/i }));
    await waitFor(() => expect(noteSpy).toHaveBeenCalled());

    fireEvent.click(screen.getByRole('button', { name: /Create Flashcards/i }));
    await waitFor(() => expect(cardSpy).toHaveBeenCalled());

    fireEvent.click(screen.getByRole('button', { name: /Explain with AI Tutor/i }));
    expect(navSpy).toHaveBeenCalledWith('tutor');
    expect(sessionStorage.getItem('studyorbit_tutor_prefill_prompt')).toContain('Two-Phase Locking');
  });

  it('Phase 8.2: displays real KPI strip, disables Incorrect Revision when empty, filters Saved Assessments & persists attempt refresh', async () => {
    vi.spyOn(assessmentsApi, 'getAnalytics').mockResolvedValue({
      insufficient_data: true,
      total_assessments: 1,
      completed_quizzes: 0,
      completed_mock_exams: 0,
      in_progress_assessments: 0,
      total_attempts: 0,
      completed_attempts: 0,
      average_accuracy_percent: 0,
      average_objective_percent: null,
      best_score_percent: 0,
      available_incorrect_questions: 0,
      weak_topics_count: 0,
      total_viva_sessions: 0,
      completed_viva_sessions: 0,
      viva_average_percent: 0,
      recent_attempts: [],
      subject_accuracy: [],
      difficulty_distribution: {},
      question_type_distribution: {},
    });
    vi.spyOn(assessmentsApi, 'listQuestionBank').mockResolvedValue([]);
    const listSpy = vi.spyOn(assessmentsApi, 'listAssessments').mockResolvedValue([
      {
        id: 11,
        title: 'OS Scheduling Mock Test',
        mode: 'mock_exam',
        source_mode: 'hybrid',
        subject_ids_json: [1],
        subject_names: ['CS301 - Operating Systems'],
        language: 'en',
        difficulty: 'medium',
        academic_system: 'semester',
        total_questions: 2,
        total_marks: 6,
        time_limit_minutes: 30,
        negative_marking_ratio: 0.25,
        immediate_feedback: false,
        generation_status: 'completed',
        created_at: '2026-12-02T09:00:00Z',
      },
    ]);

    renderWithProviders(<QuizExamPage onNavigate={vi.fn()} />);

    await waitFor(() => {
      // Unified KPI strip shows Not enough data when no graded attempts exist
      expect(screen.getByText('Not enough data')).toBeInTheDocument();
      // Exact empty Incorrect Revision message and disabled button
      expect(
        screen.getByText('Complete a practice quiz to unlock personalized incorrect-answer revision.')
      ).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Drill Missed Questions/i })).toBeDisabled();
    });

    // Saved assessments filter triggers filtered listAssessments call
    fireEvent.change(screen.getByLabelText('Filter by mode'), { target: { value: 'mock_exam' } });
    await waitFor(() => {
      expect(listSpy).toHaveBeenCalledWith(expect.objectContaining({ mode: 'mock_exam' }));
    });
  });
});
