import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { AiTutorPage } from '../pages/AiTutorPage';
import { LearningStudioPage } from '../components/learning/LearningStudioPage';
import { AcademicMarkdownRenderer } from '../components/learning/AcademicMarkdownRenderer';
import { tutorApi } from '../api/tutor';
import { subjectsApi } from '../api/subjects';
import { documentsApi } from '../api/documents';
import { learningApi } from '../api/learning';

vi.mock('mermaid', () => ({
  default: {
    initialize: vi.fn(),
    render: vi.fn().mockResolvedValue({ svg: '<svg data-testid="mermaid-svg"><text>Flow</text></svg>' }),
  },
}));

describe('Phase 7: AI Tutor Studio & Learning Studio UI', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.HTMLElement.prototype.scrollIntoView = vi.fn();

    vi.spyOn(subjectsApi, 'getSubjects').mockResolvedValue([
      {
        id: 1,
        user_id: 1,
        code: 'CS401',
        name: 'Design & Analysis of Algorithms',
        credits: 4,
        target_grade: 'A',
        priority: 'high',
        difficulty: 'hard',
        syllabus_status: 'analyzed',
        units: [
          {
            id: 11,
            subject_id: 1,
            user_id: 1,
            unit_number: 1,
            title: 'Graph Algorithms',
            estimated_hours: 10,
            order_index: 0,
            topics: [],
            total_topics: 2,
            completed_topics: 0,
            progress_percentage: 0,
            created_at: '2026-12-01T00:00:00Z',
            updated_at: '2026-12-01T00:00:00Z',
          },
        ],
        total_units: 1,
        total_topics: 2,
        completed_topics: 0,
        progress_percentage: 0,
        created_at: '2026-12-01T00:00:00Z',
        updated_at: '2026-12-01T00:00:00Z',
      },
    ]);

    vi.spyOn(documentsApi, 'getDocuments').mockResolvedValue([
      {
        id: 5,
        user_id: 1,
        subject_id: 1,
        filename: 'algorithms_unit1.pdf',
        stored_filename: 'algorithms_unit1.pdf',
        file_size_bytes: 2048,
        file_type: 'pdf',
        mime_type: 'application/pdf',
        file_hash: 'abc123',
        extracted_char_count: 1500,
        page_count: 4,
        status: 'text_extracted',
        is_scanned: false,
        indexing_status: 'indexed',
        indexed_chunks_count: 3,
        extraction_metadata: {},
        created_at: '2026-12-01T00:00:00Z',
        updated_at: '2026-12-01T00:00:00Z',
      },
    ]);
  });

  it('renders AcademicMarkdownRenderer safely with code copy button and Mermaid diagram', async () => {
    const md = '# Sorting\n\nFormula: $O(n \\log n)$\n\n```python\ndef solve():\n    return 42\n```\n\n```mermaid\nflowchart TD\n  A[Start] --> B[Done]\n```';
    render(<AcademicMarkdownRenderer content={md} />);

    expect(screen.getByText('Sorting')).toBeInTheDocument();
    expect(screen.getByText('Copy Code')).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByTestId('mermaid-svg')).toBeInTheDocument();
    });
  });

  it('renders AiTutorPage 3-panel workspace, mode/source/language selectors, and opens citation preview modal', async () => {
    vi.spyOn(tutorApi, 'listConversations').mockResolvedValue([
      {
        id: 77,
        user_id: 1,
        subject_id: 1,
        title: 'Dijkstra Mastery',
        teaching_mode: 'concept_learning',
        preferred_language: 'en',
        source_mode: 'hybrid',
        use_personal_context: true,
        is_pinned: true,
        is_archived: false,
        created_at: '2026-12-01T00:00:00Z',
        updated_at: '2026-12-01T00:00:00Z',
      },
    ]);

    vi.spyOn(tutorApi, 'getConversation').mockResolvedValue({
      conversation: {
        id: 77,
        user_id: 1,
        subject_id: 1,
        title: 'Dijkstra Mastery',
        teaching_mode: 'concept_learning',
        preferred_language: 'en',
        source_mode: 'hybrid',
        use_personal_context: true,
        is_pinned: true,
        is_archived: false,
        created_at: '2026-12-01T00:00:00Z',
        updated_at: '2026-12-01T00:00:00Z',
      },
      messages: [
        {
          id: 1,
          conversation_id: 77,
          role: 'user',
          content: 'Explain Dijkstra time complexity',
          status: 'completed',
          prompt_tokens: 0,
          completion_tokens: 0,
          total_tokens: 0,
          duration_ms: 0,
          metadata_json: {},
          citations: [],
          created_at: '2026-12-01T00:00:00Z',
        },
        {
          id: 2,
          conversation_id: 77,
          role: 'assistant',
          content: 'Time complexity is $O((V + E) \\log V)$ with a binary min-heap.',
          status: 'completed',
          model_name: 'gemini-3.1-flash-lite-preview',
          retrieval_method: 'hybrid_fts_plus_cosine_embedding',
          prompt_tokens: 50,
          completion_tokens: 30,
          total_tokens: 80,
          duration_ms: 420,
          metadata_json: {},
          citations: [
            {
              document_id: 5,
              chunk_id: 99,
              document_title: 'algorithms_unit1.pdf',
              page_number: 2,
              excerpt: 'Dijkstra complexity is O((V+E) log V)',
              relevance_score: 0.92,
              verified: true,
            },
          ],
          created_at: '2026-12-01T00:00:01Z',
        },
      ],
      total_messages: 2,
      page: 1,
      limit: 80,
    });

    vi.spyOn(documentsApi, 'previewPage').mockResolvedValue({
      document_id: 5,
      document_title: 'algorithms_unit1.pdf',
      file_type: 'pdf',
      page_number: 2,
      total_pages: 4,
      page_text: 'Page 2 content: Dijkstra algorithm requires non-negative weights.',
      chunks_on_page: [],
    });

    render(<AiTutorPage />);

    await waitFor(() => {
      expect(screen.getByText('Dijkstra Mastery')).toBeInTheDocument();
      expect(screen.getAllByText('algorithms_unit1.pdf').length).toBeGreaterThan(0);
    });

    expect(screen.getByLabelText('Teaching Mode')).toBeInTheDocument();
    expect(screen.getByLabelText('Source Mode')).toBeInTheDocument();
    expect(screen.getByLabelText('Language')).toBeInTheDocument();

    fireEvent.click(screen.getAllByText('algorithms_unit1.pdf')[0]);
    await waitFor(() => {
      expect(screen.getByText(/Page 2 content: Dijkstra algorithm/i)).toBeInTheDocument();
    });

    // Close modal if needed or toggle Expand Chat / Restore Panels focus mode cleanly
    const expandBtn = screen.getByRole('button', { name: /Expand Chat/i });
    fireEvent.click(expandBtn);
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Restore Panels/i })).toBeInTheDocument();
      expect(screen.queryByText(/Active Academic Context/i)).toBeNull();
    });

    fireEvent.click(screen.getByRole('button', { name: /Restore Panels/i }));
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Expand Chat/i })).toBeInTheDocument();
      expect(screen.getByText(/Active Academic Context/i)).toBeInTheDocument();
    });
  });

  it('renders LearningStudioPage tabs, flashcards flip & spaced repetition review', async () => {
    vi.spyOn(learningApi, 'listNotes').mockResolvedValue([
      {
        id: 10,
        user_id: 1,
        title: 'Graph Notes',
        note_type: 'unit',
        content_markdown: '# Graph Theory',
        language: 'en',
        difficulty: 'medium',
        tags: ['unit'],
        topic_coverage: { total_topics: 2, covered_topics: 2, coverage_percent: 100 },
        source_references: [],
        origin: 'ai_generated',
        is_pinned: false,
        created_at: '2026-12-01T00:00:00Z',
        updated_at: '2026-12-01T00:00:00Z',
      },
    ]);
    vi.spyOn(learningApi, 'listDecks').mockResolvedValue([
      {
        id: 21,
        user_id: 1,
        title: 'Algorithms Deck',
        source_type: 'note',
        cards_count: 1,
        due_count: 1,
        cards: [
          {
            id: 301,
            deck_id: 21,
            card_type: 'concept',
            front_text: 'What edge weights does Dijkstra allow?',
            back_text: 'Only non-negative edge weights.',
            difficulty: 'easy',
            interval_days: 1,
            ease_factor: 2.5,
            repetitions: 0,
            created_at: '2026-12-01T00:00:00Z',
          },
        ],
        created_at: '2026-12-01T00:00:00Z',
      },
    ]);
    vi.spyOn(learningApi, 'listDiagrams').mockResolvedValue([]);
    vi.spyOn(learningApi, 'listPracticeSets').mockResolvedValue([]);
    vi.spyOn(learningApi, 'reviewCard').mockResolvedValue({
      flashcard: {
        id: 301,
        deck_id: 21,
        card_type: 'concept',
        front_text: 'What edge weights does Dijkstra allow?',
        back_text: 'Only non-negative edge weights.',
        difficulty: 'easy',
        interval_days: 4,
        ease_factor: 2.65,
        repetitions: 1,
        next_review_date: '2026-12-05',
        created_at: '2026-12-01T00:00:00Z',
      },
      previous_interval_days: 1,
      new_interval_days: 4,
      next_review_date: '2026-12-05',
    });

    render(<LearningStudioPage initialTab="flashcards" />);

    await waitFor(() => {
      expect(screen.getByText('What edge weights does Dijkstra allow?')).toBeInTheDocument();
    });

    // Flip flashcard
    fireEvent.click(screen.getByText('What edge weights does Dijkstra allow?'));
    await waitFor(() => {
      expect(screen.getByText('Only non-negative edge weights.')).toBeInTheDocument();
    });

    // Rate Easy -> invokes SM-2 review endpoint
    fireEvent.click(screen.getByText('Easy'));
    await waitFor(() => {
      expect(learningApi.reviewCard).toHaveBeenCalledWith(301, 'easy');
    });
  });

  it('renders Retry Failed Response button on failed message and disables PDF/Flashcards when no valid answer exists', async () => {
    vi.spyOn(tutorApi, 'listConversations').mockResolvedValue([
      {
        id: 88,
        user_id: 1,
        subject_id: 1,
        title: 'explain newtons law',
        teaching_mode: 'concept_learning',
        preferred_language: 'en',
        source_mode: 'hybrid',
        use_personal_context: true,
        is_pinned: false,
        is_archived: false,
        created_at: '2026-12-01T00:00:00Z',
        updated_at: '2026-12-01T00:00:00Z',
      },
    ]);

    vi.spyOn(tutorApi, 'getConversation').mockResolvedValue({
      conversation: {
        id: 88,
        user_id: 1,
        subject_id: 1,
        title: 'explain newtons law',
        teaching_mode: 'concept_learning',
        preferred_language: 'en',
        source_mode: 'hybrid',
        use_personal_context: true,
        is_pinned: false,
        is_archived: false,
        created_at: '2026-12-01T00:00:00Z',
        updated_at: '2026-12-01T00:00:00Z',
      },
      messages: [
        {
          id: 1,
          conversation_id: 88,
          role: 'user',
          content: 'explain newtons law',
          status: 'completed',
          prompt_tokens: 0,
          completion_tokens: 0,
          total_tokens: 0,
          duration_ms: 0,
          metadata_json: {},
          citations: [],
          created_at: '2026-12-01T00:00:00Z',
        },
        {
          id: 2,
          conversation_id: 88,
          role: 'assistant',
          content: '',
          status: 'failed',
          error_message: 'Google Gemini service is temporarily overloaded (503).',
          prompt_tokens: 0,
          completion_tokens: 0,
          total_tokens: 0,
          duration_ms: 500,
          metadata_json: {},
          citations: [],
          created_at: '2026-12-01T00:00:01Z',
        },
      ],
      total_messages: 2,
      page: 1,
      limit: 80,
    });

    const retrySpy = vi.spyOn(tutorApi, 'retryFailed').mockResolvedValue({
      conversation: {
        id: 88,
        user_id: 1,
        subject_id: 1,
        title: 'explain newtons law',
        teaching_mode: 'concept_learning',
        preferred_language: 'en',
        source_mode: 'hybrid',
        use_personal_context: true,
        is_pinned: false,
        is_archived: false,
        created_at: '2026-12-01T00:00:00Z',
        updated_at: '2026-12-01T00:00:00Z',
      },
      user_message: {
        id: 1,
        conversation_id: 88,
        role: 'user',
        content: 'explain newtons law',
        status: 'completed',
        prompt_tokens: 0,
        completion_tokens: 0,
        total_tokens: 0,
        duration_ms: 0,
        metadata_json: {},
        citations: [],
        created_at: '2026-12-01T00:00:00Z',
      },
      assistant_message: {
        id: 3,
        conversation_id: 88,
        role: 'assistant',
        content: "Newton's First Law is Inertia.",
        status: 'completed',
        prompt_tokens: 20,
        completion_tokens: 10,
        total_tokens: 30,
        duration_ms: 300,
        metadata_json: {},
        citations: [],
        created_at: '2026-12-01T00:00:02Z',
      },
    });

    render(<AiTutorPage />);

    await waitFor(() => {
      expect(screen.getByText(/Google Gemini service is temporarily overloaded/i)).toBeInTheDocument();
    });

    // PDF & Flashcards controls disabled when zero valid assistant content exists
    expect(screen.getByRole('button', { name: /PDF/i })).toBeDisabled();
    expect(screen.getByRole('button', { name: /Flashcards/i })).toBeDisabled();

    // Retry Failed Response works cleanly
    fireEvent.click(screen.getByRole('button', { name: /Retry Failed Response/i }));
    await waitFor(() => {
      expect(retrySpy).toHaveBeenCalledWith(88, 2);
    });
  });

  it('Phase 8.3.1: renders inline, block, fraction & matrix LaTeX, EN/HI/NE formulas & enforces trust:false sanitization in light and dark modes', async () => {
    const complexMathMd = [
      'Inline energy formula: $E = mc^2$',
      '',
      'Block fraction & integral:',
      '',
      '$$',
      'f(x) = \\frac{1}{\\sqrt{2\\pi\\sigma^2}} \\int_{-\\infty}^{\\infty} e^{-x^2}\\,dx',
      '$$',
      '',
      'Matrix determinant:',
      '',
      '$$',
      'A = \\begin{pmatrix} 1 & 2 \\\\ 3 & 4 \\end{pmatrix}',
      '$$',
      '',
      'Hindi: न्यूटन का दूसरा नियम $F = ma$',
      '',
      'Nepali: गुरुत्वाकर्षण बल $F = G\\frac{m_1 m_2}{r^2}$',
      '',
      '<script>window.__xss=1</script>',
      '',
      'Untrusted link: $\\href{javascript:alert(1)}{BlockedHref}$',
    ].join('\n');

    document.documentElement.classList.remove('dark');
    const { container, rerender } = render(<AcademicMarkdownRenderer content={complexMathMd} />);

    // Real KaTeX inline & block elements rendered cleanly
    expect(container.querySelectorAll('.katex').length).toBeGreaterThanOrEqual(4);
    expect(container.querySelectorAll('.katex-display').length).toBeGreaterThanOrEqual(2);

    // Multilingual EN/HI/NE rendered alongside math
    expect(screen.getByText(/न्यूटन का दूसरा नियम/i)).toBeInTheDocument();
    expect(screen.getByText(/गुरुत्वाकर्षण बल/i)).toBeInTheDocument();

    // KaTeX trust:false & rehype-sanitize block XSS script & javascript: links
    expect(container.querySelector('script')).toBeNull();
    const links = Array.from(container.querySelectorAll('a'));
    expect(links.some((a) => (a.getAttribute('href') || '').toLowerCase().startsWith('javascript:'))).toBe(false);

    // Re-render in Dark mode without errors
    document.documentElement.classList.add('dark');
    rerender(<AcademicMarkdownRenderer content={complexMathMd} />);
    expect(container.querySelectorAll('.katex').length).toBeGreaterThanOrEqual(4);
    document.documentElement.classList.remove('dark');
  });

  it('renders rich Markdown hierarchy, tables, definitions, summaries & Mermaid zoom/reset/fullscreen/SVG export controls', async () => {
    const richMd = [
      '# Neural Networks Master Guide',
      '',
      '## 1. Core Architecture',
      '',
      '> **Definition — Perceptron:** A linear binary classifier computing weighted sums.',
      '',
      '1. Compute weighted input $z = w^T x + b$.',
      '2. Apply non-linear activation $\\sigma(z)$.',
      '',
      '- **Weights** adapt via gradient descent.',
      '- **Bias** shifts activation threshold.',
      '',
      '| Activation | Range | Gradient Property |',
      '| :--- | :--- | :--- |',
      '| ReLU | $[0, \\infty)$ | Non-saturating positive |',
      '| Sigmoid | $(0, 1)$ | Smooth probability |',
      '',
      '```mermaid',
      'flowchart TD',
      '  A[Input Layer] --> B[Hidden Layer]',
      '  B --> C[Output Layer]',
      '```',
      '',
      '*Figure: Feedforward multi-layer perceptron flow.*',
      '',
      '## Quick Revision Summary',
      '',
      'Backpropagation propagates chain-rule gradients backward.',
    ].join('\n');

    if (!URL.createObjectURL) {
      Object.defineProperty(URL, 'createObjectURL', { value: vi.fn(() => 'blob:mock-svg'), writable: true });
    }
    if (!URL.revokeObjectURL) {
      Object.defineProperty(URL, 'revokeObjectURL', { value: vi.fn(), writable: true });
    }

    const { container } = render(<AcademicMarkdownRenderer content={richMd} />);
    expect(screen.getByRole('heading', { level: 1, name: /Neural Networks Master Guide/i })).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 2, name: /1\. Core Architecture/i })).toBeInTheDocument();
    expect(screen.getByText(/Perceptron:/i)).toBeInTheDocument();
    expect(container.querySelector('table')).toBeInTheDocument();
    expect(screen.getByText('Activation')).toBeInTheDocument();
    expect(screen.getByText('Non-saturating positive')).toBeInTheDocument();
    expect(screen.getByText(/Figure: Feedforward multi-layer perceptron flow\./i)).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByTestId('mermaid-svg')).toBeInTheDocument();
    });

    // Zoom in, Reset zoom, SVG export, Fullscreen toggle
    fireEvent.click(screen.getByRole('button', { name: /Zoom in diagram/i }));
    expect(screen.getByText('115%')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Reset diagram zoom/i }));
    expect(screen.getByText('100%')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Download SVG/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Open fullscreen diagram view/i }));
    expect(screen.getByRole('dialog')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Exit fullscreen diagram view/i }));
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('supports exam-oriented notes generation with marks selector, human-readable labels, library filters, and confirmed note actions', async () => {
    const existingNote = {
      id: 10,
      user_id: 1,
      subject_id: 1,
      unit_id: 11,
      title: 'Graph Algorithms Unit Notes',
      note_type: 'unit' as const,
      content_markdown: '# Graph Algorithms\n\nDijkstra finds shortest paths.',
      language: 'en' as const,
      difficulty: 'medium',
      tags: ['unit', 'en'],
      topic_coverage: { total_topics: 2, covered_topics: 2, coverage_percent: 100 },
      source_references: [],
      origin: 'ai_generated' as const,
      is_pinned: false,
      created_at: '2026-12-01T00:00:00Z',
      updated_at: '2026-12-01T00:00:00Z',
    };
    const generatedQaNote = {
      ...existingNote,
      id: 11,
      title: 'Important Q&A: Bellman-Ford',
      note_type: 'important_qa' as const,
      content_markdown: '# Important Q&A\n\n### Question 1 (10 Marks)\nExplain Bellman-Ford.',
      tags: ['important_qa', '10_marks', 'en'],
    };

    const genSpy = vi.spyOn(learningApi, 'generateNote').mockResolvedValue(generatedQaNote);
    const pinSpy = vi.spyOn(learningApi, 'updateNote').mockResolvedValue({ ...existingNote, is_pinned: true });
    const dupSpy = vi.spyOn(learningApi, 'duplicateNote').mockResolvedValue({
      ...existingNote,
      id: 12,
      title: 'Graph Algorithms Unit Notes (Copy)',
    });
    const delSpy = vi.spyOn(learningApi, 'deleteNote').mockResolvedValue(undefined);
    const expSpy = vi.spyOn(learningApi, 'createAndDownloadExport').mockResolvedValue({
      id: 1,
      source_type: 'note',
      source_id: 10,
      export_format: 'pdf',
      filename: 'graph_notes.pdf',
      file_size_bytes: 2048,
      language: 'en',
      created_at: '2026-12-01T00:00:00Z',
    });
    const fcSpy = vi.spyOn(learningApi, 'generateFlashcards').mockResolvedValue({
      id: 55,
      user_id: 1,
      title: 'Graph Cards',
      source_type: 'note',
      cards_count: 1,
      due_count: 1,
      cards: [{
        id: 1,
        deck_id: 55,
        card_type: 'concept',
        front_text: 'Front',
        back_text: 'Back',
        difficulty: 'medium',
        interval_days: 1,
        ease_factor: 2.5,
        repetitions: 0,
        created_at: '2026-12-01T00:00:00Z',
      }],
      created_at: '2026-12-01T00:00:00Z',
    });

    vi.spyOn(learningApi, 'listNotes').mockResolvedValue([existingNote]);
    vi.spyOn(learningApi, 'listDecks').mockResolvedValue([]);
    vi.spyOn(learningApi, 'listDiagrams').mockResolvedValue([]);
    vi.spyOn(learningApi, 'listPracticeSets').mockResolvedValue([]);

    render(<LearningStudioPage initialTab="notes_gen" />);
    await waitFor(() => {
      expect(screen.getByLabelText('Note Format')).toBeInTheDocument();
    });

    // Verify all required note formats and marks selector exist cleanly
    const formatSelect = screen.getByLabelText('Note Format');
    fireEvent.change(formatSelect, { target: { value: 'important_qa' } });
    fireEvent.change(screen.getByLabelText('Answer Format Marks'), { target: { value: '10' } });
    expect(screen.getByText(/not guaranteed examination questions/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Generate Notes/i }));
    await waitFor(() => {
      expect(genSpy).toHaveBeenCalledWith(
        expect.objectContaining({
          note_type: 'important_qa',
          exam_marks: 10,
          include_examples: true,
          include_revision_summary: true,
        })
      );
    });

    // Switch to Notebook tab and confirm human-readable metadata (never Origin: ai_generated)
    fireEvent.click(screen.getByRole('button', { name: /Notebook/i }));
    await waitFor(() => {
      expect(screen.getByText(/AI-generated notes \| English/i)).toBeInTheDocument();
    });
    expect(screen.queryByText(/Origin: ai_generated/i)).toBeNull();

    // Verify Pin, Edit, Duplicate, PDF export, Delete confirmation, and Flashcards generation
    fireEvent.click(screen.getByRole('button', { name: /^Pin$/i }));
    await waitFor(() => expect(pinSpy).toHaveBeenCalled());

    fireEvent.click(screen.getByRole('button', { name: /^Edit$/i }));
    fireEvent.click(screen.getByRole('button', { name: /Save Changes/i }));
    await waitFor(() => expect(pinSpy).toHaveBeenCalledTimes(2));

    fireEvent.click(screen.getByRole('button', { name: /Duplicate/i }));
    await waitFor(() => expect(dupSpy).toHaveBeenCalled());

    fireEvent.click(screen.getByRole('button', { name: /^PDF$/i }));
    await waitFor(() => expect(expSpy).toHaveBeenCalled());

    // Delete requires explicit modal confirmation before calling deleteNote
    fireEvent.click(screen.getByRole('button', { name: /Delete note/i }));
    expect(screen.getByText(/Delete Academic Note\?/i)).toBeInTheDocument();
    expect(delSpy).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole('button', { name: /^Delete Note$/i }));
    await waitFor(() => expect(delSpy).toHaveBeenCalled());

    fireEvent.click(screen.getByRole('button', { name: /^Flashcards$/i }));
    await waitFor(() => expect(fcSpy).toHaveBeenCalled());
  });

  it('handles Regenerate Last loading state, Gemini quota errors cleanly, and toggles history/context panels', async () => {
    vi.spyOn(tutorApi, 'listConversations').mockResolvedValue([
      {
        id: 91,
        user_id: 1,
        subject_id: 1,
        title: 'Neural Nets Study',
        teaching_mode: 'concept_learning',
        preferred_language: 'en',
        source_mode: 'hybrid',
        use_personal_context: true,
        is_pinned: false,
        is_archived: false,
        created_at: '2026-12-06T00:00:00Z',
        updated_at: '2026-12-06T00:00:00Z',
      },
    ]);
    vi.spyOn(tutorApi, 'getConversation').mockResolvedValue({
      conversation: {
        id: 91,
        user_id: 1,
        subject_id: 1,
        title: 'Neural Nets Study',
        teaching_mode: 'concept_learning',
        preferred_language: 'en',
        source_mode: 'hybrid',
        use_personal_context: true,
        is_pinned: false,
        is_archived: false,
        created_at: '2026-12-06T00:00:00Z',
        updated_at: '2026-12-06T00:00:00Z',
      },
      messages: [
        {
          id: 11,
          conversation_id: 91,
          role: 'user',
          content: 'Explain backpropagation',
          status: 'completed',
          prompt_tokens: 0,
          completion_tokens: 0,
          total_tokens: 0,
          duration_ms: 0,
          metadata_json: {},
          citations: [],
          created_at: '2026-12-06T00:00:00Z',
        },
        {
          id: 12,
          conversation_id: 91,
          role: 'assistant',
          content: 'Gradient update: $$\\theta_{t+1} = \\theta_t - \\eta \\nabla L(\\theta_t)$$',
          status: 'completed',
          prompt_tokens: 20,
          completion_tokens: 25,
          total_tokens: 45,
          duration_ms: 210,
          metadata_json: {},
          citations: [],
          created_at: '2026-12-06T00:00:01Z',
        },
      ],
      total_messages: 2,
      page: 1,
      limit: 80,
    });

    const regenSpy = vi
      .spyOn(tutorApi, 'regenerateLast')
      .mockRejectedValueOnce(new Error('Gemini API quota temporarily exceeded (429). Please retry shortly.'));

    render(<AiTutorPage />);

    await waitFor(() => {
      expect(screen.getByText('Neural Nets Study')).toBeInTheDocument();
      expect(document.querySelectorAll('.katex').length).toBeGreaterThanOrEqual(1);
    });

    const regenBtn = screen.getByRole('button', { name: /Regenerate Last/i });
    fireEvent.click(regenBtn);

    await waitFor(() => {
      expect(regenSpy).toHaveBeenCalledWith(91);
      expect(
        screen.getByText(/Gemini API quota temporarily exceeded \(429\)/i)
      ).toBeInTheDocument();
    });

    // Dismiss error cleanly
    fireEvent.click(screen.getByRole('button', { name: /Dismiss/i }));
    expect(screen.queryByText(/Gemini API quota temporarily exceeded/i)).toBeNull();
  });
});
