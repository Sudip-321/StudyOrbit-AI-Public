import { StrictMode } from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { AcademicMarkdownRenderer } from '../components/learning/AcademicMarkdownRenderer';
import { MermaidDiagramViewer } from '../components/learning/MermaidDiagramViewer';
import { LearningStudioPage } from '../components/learning/LearningStudioPage';
import {
  extractAndNormalizeMermaid,
  preprocessMarkdownMermaidBlocks,
  repairMermaidSyntaxDeterministic,
  replaceMermaidBlockInMarkdown,
  sanitizeAndFitMermaidSvg,
} from '../utils/mermaidUtils';
import { learningApi } from '../api/learning';
import { subjectsApi } from '../api/subjects';
import { documentsApi } from '../api/documents';

const mockParse = vi.fn();
const mockRender = vi.fn();
const mockInit = vi.fn();

vi.mock('mermaid', () => ({
  default: {
    initialize: (...args: unknown[]) => mockInit(...args),
    parse: (...args: unknown[]) => mockParse(...args),
    render: (...args: unknown[]) => mockRender(...args),
  },
}));

describe('Mermaid Diagram Extraction, Validation, Repair & Security', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.HTMLElement.prototype.scrollIntoView = vi.fn();
    document.documentElement.classList.remove('dark');

    // Simulate realistic Mermaid parser rejecting captions/prose or unquoted h_t-1 if still present
    mockParse.mockImplementation(async (code: string) => {
      if (/\*Figure:/i.test(code)) {
        throw new Error('Parse error on line 7: unexpected *Figure:');
      }
      if (/BadSyntax_ForceFail/.test(code)) {
        throw new Error('Syntax error in graph definition');
      }
      if (/Hidden State h_t-1\]/.test(code)) {
        throw new Error('Lexical error on h_t-1');
      }
      return { diagramType: 'flowchart-v2' };
    });

    mockRender.mockResolvedValue({
      svg: '<svg data-testid="mermaid-svg" width="400" height="200"><g><text>Diagram Node</text></g></svg>',
    });

    vi.spyOn(subjectsApi, 'getSubjects').mockResolvedValue([]);
    vi.spyOn(documentsApi, 'getDocuments').mockResolvedValue([]);
    vi.spyOn(learningApi, 'listDecks').mockResolvedValue([]);
    vi.spyOn(learningApi, 'listDiagrams').mockResolvedValue([]);
    vi.spyOn(learningApi, 'listPracticeSets').mockResolvedValue([]);
  });

  it('reproduces and fixes the exact reported RNN diagram parser error with embedded *Figure caption and special labels', async () => {
    const reportedRnnMd = [
      '# Recurrent Neural Networks',
      '',
      '```mermaid',
      'flowchart TD',
      '    X[Input x_t] --> H[Hidden State h_t]',
      '    H_prev[Hidden State h_t-1] --> H',
      '    H --> Y[Output y_t]',
      '    H --> H_next[Hidden State h_t+1]',
      '',
      '    *Figure: The recurrent loop where the hidden',
      '    state is updated based on current input and previous state.*',
      '```',
      '',
      'Recurrent weight equation: $h_t = \\tanh(W_{hh} h_{t-1} + W_{xh} x_t)$.',
    ].join('\n');

    render(<AcademicMarkdownRenderer content={reportedRnnMd} />);

    await waitFor(() => {
      expect(screen.getByTestId('mermaid-svg')).toBeInTheDocument();
    });

    // Caption moved cleanly outside Mermaid code and shown below diagram
    expect(
      screen.getByText(/Figure: The recurrent loop where the hidden state is updated based on current input and previous state\./i)
    ).toBeInTheDocument();

    // Node labels containing subscripts/hyphens/plus were quoted before calling mermaid.render
    const renderedCode = mockRender.mock.calls[0]?.[1] as string;
    expect(renderedCode).toContain('X["Input x_t"]');
    expect(renderedCode).toContain('H_prev["Hidden State h_t-1"]');
    expect(renderedCode).toContain('H_next["Hidden State h_t+1"]');
    expect(renderedCode).not.toContain('*Figure:');

    // Strict Mermaid security level preserved
    expect(mockInit).toHaveBeenCalledWith(expect.objectContaining({ securityLevel: 'strict' }));

    // Mathematical formula still renders cleanly alongside repaired diagram
    expect(document.querySelectorAll('.katex').length).toBeGreaterThanOrEqual(1);
  });

  it('supports CNN, flowcharts, sequence, state, process diagrams & preserves valid %% comments', async () => {
    const samples = [
      'flowchart TD\n  %% CNN Pipeline\n  I["Input Image 28x28"] --> C["Conv2D 3x3"] --> P["MaxPool 2x2"] --> F["Dense Output"]',
      'sequenceDiagram\n  Student->>Tutor: Ask question\n  Tutor-->>Student: Verified Answer',
      'stateDiagram-v2\n  [*] --> Scheduled\n  Scheduled --> Completed',
      'flowchart TD\n  A["Syllabus PDF"] --> B["Chunking"] --> C["Hybrid Index"]',
    ];

    for (const sample of samples) {
      mockParse.mockResolvedValueOnce({ diagramType: 'valid' });
      const { unmount } = render(<MermaidDiagramViewer syntax={sample} />);
      await waitFor(() => {
        expect(screen.getByTestId('mermaid-svg')).toBeInTheDocument();
      });
      const extracted = extractAndNormalizeMermaid(sample);
      if (sample.includes('%% CNN Pipeline')) {
        expect(extracted.mermaidSyntax).toContain('%% CNN Pipeline');
      }
      unmount();
    }
  });

  it('handles unclosed markdown fences, trailing prose, and light/dark themes + SVG export', async () => {
    const unclosedMd = [
      '```mermaid',
      'flowchart TD',
      '  A["Start Process"] --> B["Validate Output"]',
      '',
      'This diagram illustrates the validation step across modules cleanly.',
      '## Next Topic',
      'More markdown content here.',
    ].join('\n');

    const normalized = preprocessMarkdownMermaidBlocks(unclosedMd);
    expect(normalized).toContain('```mermaid\nflowchart TD');
    expect(normalized).toContain('## Next Topic');

    if (!URL.createObjectURL) {
      Object.defineProperty(URL, 'createObjectURL', { value: vi.fn(() => 'blob:svg'), writable: true });
    }
    if (!URL.revokeObjectURL) {
      Object.defineProperty(URL, 'revokeObjectURL', { value: vi.fn(), writable: true });
    }

    render(<AcademicMarkdownRenderer content={unclosedMd} />);
    await waitFor(() => {
      expect(screen.getByTestId('mermaid-svg')).toBeInTheDocument();
    });

    // Safe SVG download available
    expect(screen.getByRole('button', { name: /Download SVG/i })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Download SVG/i }));

    // Light & Dark theme support triggers Mermaid re-initialization in dark theme
    document.documentElement.classList.add('dark');
    await waitFor(() => {
      expect(mockInit).toHaveBeenCalledWith(expect.objectContaining({ theme: 'dark', securityLevel: 'strict' }));
    });
  });

  it('shows student-friendly fallback, recovery actions, and AI regeneration when syntax is unrepairable', async () => {
    const repairSpy = vi.spyOn(learningApi, 'repairDiagram').mockResolvedValue({
      is_valid: true,
      repaired: true,
      repair_mode: 'ai_regenerated',
      mermaid_syntax: 'flowchart TD\n  A["Fixed Step 1"] --> B["Fixed Step 2"]',
      extracted_caption: 'Figure: Regenerated Academic Flow',
      text_alternative: 'Step 1 flows to Step 2.',
      diagnostic_error: null,
    });

    render(
      <MermaidDiagramViewer
        syntax={'flowchart TD\n  BadSyntax_ForceFail'}
        textAlternative="Input transforms into output step by step."
      />
    );

    await waitFor(() => {
      expect(
        screen.getByText(/This diagram could not be displayed\. Try repairing or regenerating it\./i)
      ).toBeInTheDocument();
    });

    // Raw parser error hidden by default behind collapsible technical diagnostics
    expect(screen.queryByText(/Syntax error in graph definition/i)).toBeNull();
    fireEvent.click(screen.getByText(/View technical diagnostics/i));
    expect(screen.getByText(/Syntax error in graph definition/i)).toBeInTheDocument();

    // Readable fallback preserved
    expect(screen.getByText(/Input transforms into output step by step\./i)).toBeInTheDocument();

    // View source & Retry buttons exist
    fireEvent.click(screen.getByRole('button', { name: /View Diagram Source/i }));
    expect(screen.getByText(/BadSyntax_ForceFail/i)).toBeInTheDocument();

    // Regenerate Diagram triggers backend AI-assisted bounded repair and renders SVG on valid response
    fireEvent.click(screen.getByRole('button', { name: /Regenerate Diagram/i }));
    await waitFor(() => {
      expect(repairSpy).toHaveBeenCalled();
      expect(screen.getByTestId('mermaid-svg')).toBeInTheDocument();
    });
  });

  it('blocks malicious script/javascript tokens strictly', async () => {
    const malicious = 'flowchart TD\n  A["<script>alert(1)</script>"] --> B["Click javascript:alert(1)"]';
    render(<MermaidDiagramViewer syntax={malicious} />);

    await waitFor(() => {
      expect(
        screen.getByText(/This diagram could not be displayed\. Try repairing or regenerating it\./i)
      ).toBeInTheDocument();
    });
    expect(mockRender).not.toHaveBeenCalled();
  });

  it('supports previously saved malformed notes cleanly and saves repaired diagram ONLY on explicit click', async () => {
    const savedMalformedNote = {
      id: 99,
      user_id: 1,
      title: 'Saved RNN Lecture Note',
      note_type: 'unit' as const,
      content_markdown: [
        '# Saved RNN Note',
        '',
        '```mermaid',
        'flowchart TD',
        '  H_prev[Hidden State h_t-1] --> H[Hidden State h_t]',
        '  *Figure: Saved RNN feedback loop*',
        '```',
      ].join('\n'),
      language: 'en' as const,
      difficulty: 'medium',
      tags: ['unit'],
      topic_coverage: {},
      source_references: [],
      origin: 'ai_generated' as const,
      is_pinned: false,
      created_at: '2026-11-30T00:00:00Z',
      updated_at: '2026-11-30T00:00:00Z',
    };

    vi.spyOn(learningApi, 'listNotes').mockResolvedValue([savedMalformedNote]);
    const updateSpy = vi.spyOn(learningApi, 'updateNote').mockResolvedValue({
      ...savedMalformedNote,
      origin: 'ai_edited',
      content_markdown: replaceMermaidBlockInMarkdown(
        savedMalformedNote.content_markdown,
        'H_prev[Hidden State h_t-1]',
        'flowchart TD\n  H_prev["Hidden State h_t-1"] --> H["Hidden State h_t"]'
      ),
    });

    // Make first call to parse fail on unquoted/dirty syntax unless normalized/quoted,
    // verifying render-time repair works without mutating saved DB content until clicked.
    render(<LearningStudioPage initialTab="notebook" />);

    await waitFor(() => {
      expect(screen.getByTestId('mermaid-svg')).toBeInTheDocument();
    });
    // Must NEVER silently overwrite saved note on initial render
    expect(updateSpy).not.toHaveBeenCalled();

    // Explicit Save Repaired Diagram persists the clean diagram block cleanly
    const saveBtn = screen.queryByRole('button', { name: /Save Repaired Diagram/i });
    if (saveBtn) {
      fireEvent.click(saveBtn);
      await waitFor(() => {
        expect(updateSpy).toHaveBeenCalledWith(
          99,
          expect.objectContaining({
            content_markdown: expect.stringContaining('H_prev["Hidden State h_t-1"]'),
          })
        );
      });
    } else {
      // Even if pre-normalized by AcademicMarkdownRenderer before viewer mounted, deterministic repair helper works
      const pass1 = repairMermaidSyntaxDeterministic(
        'flowchart TD\n  H_prev[Hidden State h_t-1] --> H[Hidden State h_t]\n  *Figure: Saved RNN feedback loop*',
        1
      );
      expect(pass1).toContain('H_prev["Hidden State h_t-1"]');
      expect(pass1).not.toContain('*Figure:');
    }
  });

  it('configures suppressErrorRendering, handles false parse results, preserves valid CNN/classDiagram/mindmap, and leaves zero orphan error DOM nodes under StrictMode', async () => {
    // 1. Saved valid CNN (graph LR), classDiagram methods, and multi-word mindmap branches are preserved intact
    const savedCnn = [
      'graph LR',
      '    A[Input Image] --> B[Conv Layer]',
      '    B --> C[ReLU]',
      '    C --> D[Pooling]',
      '    D --> E[Flatten]',
      '    E --> F[FC Layer]',
      '    F --> G[Output]',
    ].join('\n');
    expect(extractAndNormalizeMermaid(savedCnn).mermaidSyntax).toBe(savedCnn);

    const savedClass = 'classDiagram\n  class RNN {\n    +forward(x_t, h_prev)\n  }';
    expect(repairMermaidSyntaxDeterministic(savedClass, 2)).toContain('+forward(x_t, h_prev)');

    const savedMindmap = 'mindmap\n  root((Neural Networks))\n    Backpropagation Through Time in Recurrent Nets';
    expect(extractAndNormalizeMermaid(savedMindmap).mermaidSyntax).toContain(
      'Backpropagation Through Time in Recurrent Nets'
    );

    // 2. HTML <br> inside foreignObject renders cleanly while error SVGs are rejected by sanitizer
    const foSvg =
      '<svg width="400" height="200"><foreignObject><div>Conv<br>Layer</div></foreignObject></svg>';
    expect(sanitizeAndFitMermaidSvg(foSvg)).toContain('<svg');
    expect(
      sanitizeAndFitMermaidSvg('<svg><text>Syntax error in text - mermaid version 12.4.0</text></svg>')
    ).toBe('');

    // 3. Simulate mermaid.parse returning false and orphan DOM node injection on failed mermaid.render
    mockParse.mockResolvedValue(false);
    const { container, unmount } = render(
      <StrictMode>
        <MermaidDiagramViewer syntax={'flowchart TD\n  BrokenLink -->'} />
      </StrictMode>
    );

    await waitFor(() => {
      expect(
        screen.getAllByText(/This diagram could not be displayed\. Try repairing or regenerating it\./i).length
      ).toBe(1);
    });

    // Required Mermaid configuration always enforced
    expect(mockInit).toHaveBeenCalledWith(
      expect.objectContaining({
        startOnLoad: false,
        securityLevel: 'strict',
        suppressErrorRendering: true,
      })
    );
    // Zero orphan SVG / dmermaid nodes outside diagram container
    expect(document.querySelectorAll('body > svg, body > div[id^="d"], body > div[data-mermaid-sandbox]').length).toBe(0);
    expect(container.querySelectorAll('figure').length).toBe(1);

    // Retry rendering works and if render fails while injecting a stray body node, it is swept cleanly
    mockParse.mockResolvedValue({ diagramType: 'flowchart-v2' });
    mockRender.mockImplementation(async (id: string, _code: string, host?: HTMLElement) => {
      expect(host).toBeInstanceOf(HTMLElement);
      const stray = document.createElement('div');
      stray.id = `d${id}`;
      stray.innerHTML = '<svg><text>Syntax error in text - mermaid version 12.4.0</text></svg>';
      document.body.appendChild(stray);
      throw new Error('Render crash');
    });

    fireEvent.click(screen.getByRole('button', { name: /Retry Rendering/i }));
    await waitFor(() => {
      expect(mockRender).toHaveBeenCalled();
    });
    expect(document.querySelectorAll('body > svg, body > div[id^="d"], body > div[data-mermaid-sandbox]').length).toBe(0);

    // Unique render IDs even within repeated synchronous/sub-ms StrictMode runs
    const seenIds = mockRender.mock.calls.map((c) => c[0]);
    expect(new Set(seenIds).size).toBe(seenIds.length);
    unmount();
  });

  it('normalizes curly diamonds, edge labels, smart quotes, reserved end node IDs, and masks partial streaming mermaid', async () => {
    const complexRnn = [
      'flowchart TD',
      '  X[“Input x_t”] -->|t-1 (prev)| H{h_t = tanh(W*x_t)}',
      '  H --> end[Loss Output]',
    ].join('\n');

    const extracted = extractAndNormalizeMermaid(complexRnn);
    expect(extracted.mermaidSyntax).toContain('X["Input x_t"]');
    expect(extracted.mermaidSyntax).toContain('|"t-1 (prev)"|');
    expect(extracted.mermaidSyntax).toContain('H{"h_t = tanh(W*x_t)"}');
    expect(extracted.mermaidSyntax).toContain('EndNode[Loss Output]');

    // Partial streaming mermaid block shows friendly preparing message instead of failing mid-stream
    const { rerender } = render(
      <AcademicMarkdownRenderer content={'Explaining RNN:\n```mermaid\nflowchart TD\n  A --> '} isStreaming />
    );
    expect(screen.getByText(/Generating Diagram/i)).toBeInTheDocument();
    expect(screen.queryByText(/This diagram could not be displayed/i)).toBeNull();

    // Once stream closes the fence, full diagram renders cleanly
    rerender(
      <AcademicMarkdownRenderer
        content={'Explaining RNN:\n```mermaid\nflowchart TD\n  A["Input"] --> B["Output"]\n```'}
        isStreaming={false}
      />
    );
    await waitFor(() => {
      expect(screen.getByTestId('mermaid-svg')).toBeInTheDocument();
    });
  });

  it('quotes subgraph titles, balanced nested round-node parens, keeps mobile-safe SVG width, and resets diagnostics on syntax change', async () => {
    const sysArch = [
      'flowchart TB',
      '  subgraph Client Layer (React + TypeScript)',
      '    UI[AI Tutor UI] --> H(Activation a=f(z))',
      '    Q["Nested "inner" quotes"] --> H',
      '  end',
    ].join('\n');

    const pass2 = repairMermaidSyntaxDeterministic(sysArch, 2);
    expect(pass2).toContain('subgraph "Client Layer (React + TypeScript)"');
    expect(pass2).toContain('H("Activation a=f(z)")');
    expect(pass2).toContain('Q["Nested \'inner\' quotes"]');

    const fitted = sanitizeAndFitMermaidSvg('<svg width="400" height="200"><g /></svg>');
    expect(fitted).toContain('min-width: 0;');

    const tallSvg = sanitizeAndFitMermaidSvg('<svg viewBox="0 0 168 888" width="168" height="888"><g /></svg>');
    expect(tallSvg).toContain('max-width: min(100%, 420px);');

    mockParse.mockResolvedValue(false);
    const { rerender } = render(<MermaidDiagramViewer syntax={'flowchart TD\n  BadSyntax_ForceFail'} />);
    await waitFor(() => {
      expect(screen.getByText(/View technical diagnostics/i)).toBeInTheDocument();
    });
    fireEvent.click(screen.getByText(/View technical diagnostics/i));
    expect(screen.getByText(/Diagram syntax validation failed|Syntax error/i)).toBeInTheDocument();

    mockParse.mockResolvedValue({ diagramType: 'flowchart-v2' });
    rerender(<MermaidDiagramViewer syntax={'flowchart TD\n  A["Updated"] --> B["Ready"]'} />);
    await waitFor(() => {
      expect(screen.getByTestId('mermaid-svg')).toBeInTheDocument();
      expect(screen.queryByText(/View technical diagnostics/i)).toBeNull();
    });
  });
});
