import { beforeAll, describe, expect, it } from 'vitest';
import mermaid from 'mermaid';
import {
  extractAndNormalizeMermaid,
  preprocessMarkdownMermaidBlocks,
  repairMermaidSyntaxDeterministic,
} from '../utils/mermaidUtils';

describe('Real Mermaid 12.4.0 Parser Verification (Unmocked)', () => {
  beforeAll(() => {
    mermaid.initialize({
      startOnLoad: false,
      securityLevel: 'strict',
      suppressErrorRendering: true,
    });
  });

  it('parses repaired CNN, RNN, Neural Network, and System Architecture diagrams without syntax errors', async () => {
    const samples = {
      cnn: [
        '```mermaid',
        'flowchart TD',
        '  I[Input Image (28x28x1)] --> C1[Conv2D (3x3, ReLU)]',
        '  C1 --> P1[MaxPool (2x2)]',
        '  P1 --> F[Flatten Layer]',
        '  F --> D[Dense Softmax (10 classes)]',
        '  *Figure: Convolutional Neural Network feature extraction pipeline.*',
        '```',
      ].join('\n'),
      rnn: [
        '```mermaid',
        'flowchart TD',
        '  X[Input x_t] --> H[Hidden State h_t]',
        '  H_prev[Hidden State h_t-1] --> H',
        '  H --> Y[Output y_t]',
        '  H --> H_next[Hidden State h_t+1]',
        '  *Figure: Recurrent feedback loop.*',
        '```',
      ].join('\n'),
      neuralNetwork: [
        'flowchart LR',
        '  x1((x1)) -->|w1, b1| h1(Hidden Neuron a=f(z))',
        '  x2((x2)) -->|w2| h1',
        '  h1 -->|w_out| y([Output y_hat])',
      ].join('\n'),
      systemArchitecture: [
        'flowchart TB',
        '  subgraph Client Layer (React + TypeScript)',
        '    UI[AI Tutor UI] --> MD[Markdown + Mermaid]',
        '  end',
        '  subgraph Backend Layer (FastAPI + LangGraph)',
        '    API[FastAPI Endpoints] --> RAG[Hybrid FTS + Embeddings]',
        '    API --> LLM[Gemini 3.1 Adapter]',
        '  end',
        '  UI -->|JWT + SSE| API',
      ].join('\n'),
    };

    for (const [name, raw] of Object.entries(samples)) {
      const processedMd = raw.includes('```') ? preprocessMarkdownMermaidBlocks(raw) : raw;
      const cleanBlock = processedMd.includes('```mermaid')
        ? processedMd.split('```mermaid')[1].split('```')[0].trim()
        : extractAndNormalizeMermaid(processedMd).mermaidSyntax;

      const candidate =
        name === 'neuralNetwork'
          ? repairMermaidSyntaxDeterministic(cleanBlock, 2)
          : cleanBlock;

      const parsed = await mermaid.parse(candidate, { suppressErrors: true });
      expect(parsed, `Expected ${name} diagram to parse cleanly:\n${candidate}`).toBeTruthy();
    }
  });
});
