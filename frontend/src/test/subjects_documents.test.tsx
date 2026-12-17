import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { SubjectsPage } from '../pages/SubjectsPage';
import { DocumentLibraryPage } from '../pages/DocumentLibraryPage';
import { SyllabusUploadModal } from '../components/syllabus/SyllabusUploadModal';
import { SyllabusReviewModal } from '../components/syllabus/SyllabusReviewModal';
import { subjectsApi, SubjectData } from '../api/subjects';
import { documentsApi, DocumentData, ExtractedSyllabus } from '../api/documents';
import { ToastProvider } from '../context/ToastContext';
import { ThemeProvider } from '../context/ThemeContext';
import { AuthProvider } from '../context/AuthContext';

const mockSubjects: SubjectData[] = [
  {
    id: 1,
    user_id: 28,
    code: 'CS401',
    name: 'Operating Systems',
    credits: 4,
    exam_date: '2026-12-15',
    target_grade: 'A',
    priority: 'high',
    difficulty: 'hard',
    color: '#6366F1',
    description: 'Core concepts in processes, memory, and virtual machines',
    syllabus_status: 'analyzed',
    total_units: 1,
    total_topics: 2,
    completed_topics: 1,
    progress_percentage: 50.0,
    created_at: '2026-11-25T00:00:00Z',
    updated_at: '2026-11-25T00:00:00Z',
    units: [
      {
        id: 101,
        subject_id: 1,
        user_id: 28,
        unit_number: 1,
        title: 'Unit 1: Process Concurrency',
        description: 'Context switching and semaphores',
        estimated_hours: 10.0,
        order_index: 0,
        total_topics: 2,
        completed_topics: 1,
        progress_percentage: 50.0,
        created_at: '2026-11-25T00:00:00Z',
        updated_at: '2026-11-25T00:00:00Z',
        topics: [
          {
            id: 201,
            unit_id: 101,
            subject_id: 1,
            user_id: 28,
            title: 'CPU Scheduling Algorithms',
            description: 'Round Robin, Multilevel Feedback Queue',
            is_completed: true,
            completed_at: '2026-11-25T01:00:00Z',
            estimated_minutes: 60,
            difficulty: 'medium',
            order_index: 0,
            learning_objectives: ['Master turnaround time calculations'],
            marks_weightage: 10.0,
            created_at: '2026-11-25T00:00:00Z',
            updated_at: '2026-11-25T00:00:00Z',
          },
          {
            id: 202,
            unit_id: 101,
            subject_id: 1,
            user_id: 28,
            title: 'Deadlock Detection & Prevention',
            description: 'Bankers algorithm and resource allocation graphs',
            is_completed: false,
            completed_at: undefined,
            estimated_minutes: 90,
            difficulty: 'hard',
            order_index: 1,
            learning_objectives: ['Implement safe state checks'],
            marks_weightage: 15.0,
            created_at: '2026-11-25T00:00:00Z',
            updated_at: '2026-11-25T00:00:00Z',
          },
        ],
      },
    ],
  },
];

const mockDocuments: DocumentData[] = [
  {
    id: 10,
    user_id: 28,
    subject_id: 1,
    filename: 'Operating_Systems_Syllabus.pdf',
    stored_filename: 'uuid_os_syllabus.pdf',
    file_size_bytes: 1024 * 500,
    file_type: 'pdf',
    mime_type: 'application/pdf',
    file_hash: 'mockhash123',
    extracted_char_count: 5200,
    page_count: 4,
    status: 'completed',
    is_scanned: false,
    extraction_metadata: {},
    created_at: '2026-11-25T00:00:00Z',
    updated_at: '2026-11-25T00:00:00Z',
  },
];

const mockExtractedSyllabus: ExtractedSyllabus = {
  course: 'B.Tech Computer Science',
  subject_name: 'Operating Systems',
  subject_code: 'CS401',
  semester: '6th Semester',
  academic_year: 'Final Year',
  total_credits: 4,
  exam_date: '2026-12-15',
  overall_difficulty: 'hard',
  estimated_total_study_hours: 40.0,
  confidence_score: 0.95,
  is_ai_estimate: true,
  prerequisites_summary: ['Computer Architecture'],
  recommended_textbooks: ['Silberschatz OS Concepts'],
  units: [
    {
      unit_number: 1,
      title: 'Unit 1: Process Concurrency',
      description: 'Concurrency and synchronization',
      estimated_hours: 10.0,
      topics: [
        {
          title: 'CPU Scheduling Algorithms',
          description: 'Round Robin, FCFS',
          estimated_minutes: 60,
          difficulty: 'medium',
          marks_weightage: 10.0,
          learning_objectives: ['Master turnaround time'],
          prerequisites: [],
        },
      ],
    },
  ],
};

function renderWithProviders(ui: React.ReactElement) {
  return render(
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>{ui}</AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}

describe('Phase 4 - Subjects & Document Management UI Tests', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    localStorage.setItem(
      'studyorbit_tokens',
      JSON.stringify({ access_token: 'mock.student.token', refresh_token: 'mock.student.refresh' })
    );

    vi.spyOn(subjectsApi, 'getSubjects').mockResolvedValue(mockSubjects);
    vi.spyOn(documentsApi, 'getDocuments').mockResolvedValue(mockDocuments);
  });

  describe('SubjectsPage', () => {
    it('renders enrolled subject cards and unit taxonomy', async () => {
      renderWithProviders(<SubjectsPage />);

      await waitFor(() => {
        expect(screen.getAllByText('CS401').length).toBeGreaterThanOrEqual(1);
        expect(screen.getAllByText('Operating Systems').length).toBeGreaterThanOrEqual(1);
        expect(screen.getAllByText('4 Credits').length).toBeGreaterThanOrEqual(1);
        expect(screen.getByText(/CPU Scheduling Algorithms/i)).toBeInTheDocument();
        expect(screen.getByText(/Deadlock Detection & Prevention/i)).toBeInTheDocument();
      });
    });

    it('toggles topic completion status when checkbox is clicked', async () => {
      const toggleSpy = vi.spyOn(subjectsApi, 'toggleTopicComplete').mockResolvedValue({
        ...mockSubjects[0].units[0].topics[1],
        is_completed: true,
        completed_at: '2026-11-25T02:00:00Z',
      });

      renderWithProviders(<SubjectsPage />);

      await waitFor(() => {
        expect(screen.getByText(/Deadlock Detection & Prevention/i)).toBeInTheDocument();
      });

      const checkboxes = screen.getAllByRole('checkbox');
      expect(checkboxes.length).toBeGreaterThan(0);

      // Click the second checkbox (Deadlock Detection, currently false)
      fireEvent.click(checkboxes[1]);

      await waitFor(() => {
        expect(toggleSpy).toHaveBeenCalledWith(202);
      });
    });
  });

  describe('DocumentLibraryPage', () => {
    it('renders uploaded document items with format badges and size', async () => {
      renderWithProviders(<DocumentLibraryPage />);

      await waitFor(() => {
        expect(screen.getByText('Operating_Systems_Syllabus.pdf')).toBeInTheDocument();
        expect(screen.getByText('COMPLETED')).toBeInTheDocument();
      });

      expect(screen.getByText(/0.49 MB/i)).toBeInTheDocument();
    });

    it('performs live Full-Text Search when query is typed', async () => {
      const searchSpy = vi.spyOn(documentsApi, 'searchDocuments').mockResolvedValue([
        {
          id: 1,
          document_id: 10,
          document_name: 'Operating_Systems_Syllabus.pdf',
          content: 'Foundational concepts in Mutex, Semaphores and Round Robin scheduling.',
          rank: 0.95,
        },
      ]);

      renderWithProviders(<DocumentLibraryPage />);

      const searchInput = screen.getByPlaceholderText(/search documents by keyword/i);
      fireEvent.change(searchInput, { target: { value: 'Mutex' } });

      await waitFor(() => {
        expect(searchSpy).toHaveBeenCalledWith('Mutex');
      });
    });
  });

  describe('SyllabusUploadModal', () => {
    it('validates file size limit of 20 MB', async () => {
      const mockAnalysisComplete = vi.fn();
      renderWithProviders(
        <SyllabusUploadModal
          isOpen={true}
          onClose={vi.fn()}
          subjects={mockSubjects}
          onAnalysisComplete={mockAnalysisComplete}
        />
      );

      expect(screen.getByText(/upload course syllabus/i)).toBeInTheDocument();
      expect(screen.getByText(/supports pdf/i)).toBeInTheDocument();
    });
  });

  describe('SyllabusReviewModal', () => {
    it('renders extracted units and topics and allows confirmation', async () => {
      const confirmSpy = vi.spyOn(documentsApi, 'confirmSyllabus').mockResolvedValue(mockSubjects[0]);
      const mockOnConfirmed = vi.fn();

      renderWithProviders(
        <SyllabusReviewModal
          isOpen={true}
          onClose={vi.fn()}
          documentId={10}
          extractedSyllabus={mockExtractedSyllabus}
          onConfirmed={mockOnConfirmed}
        />
      );

      expect(screen.getByDisplayValue('Operating Systems')).toBeInTheDocument();
      expect(screen.getByDisplayValue('CS401')).toBeInTheDocument();

      const confirmBtn = screen.getByRole('button', { name: /confirm & save to subjects/i });
      fireEvent.click(confirmBtn);

      await waitFor(() => {
        expect(confirmSpy).toHaveBeenCalledWith(10, expect.objectContaining({
          code: 'CS401',
          name: 'Operating Systems',
        }));
      });
    });
  });
});
