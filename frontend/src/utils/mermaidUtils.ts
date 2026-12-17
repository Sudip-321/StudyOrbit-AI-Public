/**
 * Shared Mermaid Extraction, Normalization, Bounded Repair, and Security Validation Utility.
 * Ensures AI-generated and previously saved Mermaid diagrams render reliably while maintaining
 * strict security safeguards.
 */

export const SUPPORTED_MERMAID_HEADERS = [
  'flowchart',
  'graph',
  'sequenceDiagram',
  'classDiagram',
  'stateDiagram-v2',
  'stateDiagram',
  'erDiagram',
  'mindmap',
  'timeline',
  'gantt',
  'pie',
] as const;

const DANGEROUS_TOKENS = [
  '<script',
  'javascript:',
  'onerror=',
  'onload=',
  '<iframe',
  'onclick=',
  'onmouseover=',
  '<object',
  '<embed',
  'data:text/html',
  'vbscript:',
  '@import',
];

const HEADER_REGEX =
  /^(flowchart\s+(?:TD|TB|BT|RL|LR)|flowchart|graph\s+(?:TD|TB|BT|RL|LR)|graph|sequenceDiagram|classDiagram|stateDiagram-v2|stateDiagram|erDiagram|mindmap|timeline|gantt|pie)\b(.*)$/i;

const CAPTION_LINE_REGEX =
  /^\s*(?:[*_]{1,2}\s*)?(?:Figure|Fig\.?|Caption|Diagram\s+Caption)\s*\d*\s*[:\-]\s*(.+)$/i;

const MARKDOWN_HEADING_OR_BULLET_REGEX =
  /^\s*(?:#{1,6}\s+\S|[-*+]\s+[A-Za-z0-9*_`(]|\d+[.)]\s+[A-Za-z0-9*_`(])/;

const MERMAID_SYNTAX_LINE_REGEX =
  /(-->|---|-\.-|-\.->|==>|-->>|->>|<-->|<--|x--x|o--o|\|\||\}o|o\{|^\s*subgraph\b|^\s*end\s*$|^\s*participant\b|^\s*actor\b|^\s*classDef\b|^\s*class\s+[A-Za-z0-9_]+|^\s*style\s+[A-Za-z0-9_]+|^\s*linkStyle\b|^\s*direction\s+(?:TB|TD|BT|RL|LR)|^\s*note\s+(?:left|right|over)\b|^\s*loop\b|^\s*alt\b|^\s*else\b|^\s*opt\b|^\s*state\s+(?!is\b|was\b|are\b|gets\b|updates\b)[A-Za-z0-9_"<\[]|^\s*%%|^\s*section\b|^\s*title\s+|^\s*[A-Za-z_][A-Za-z0-9_]*\s*(?:\[|\(|\{|\:\s)|^\s*"[^"]+"\s*:)/i;

export interface ExtractedMermaidResult {
  mermaidSyntax: string;
  extractedCaption: string | null;
  extractedTrailingProse: string;
  headerDetected: string | null;
  securityError: string | null;
}

export function hasDangerousMermaidTokens(text: string): string | null {
  const low = (text || '').toLowerCase();
  for (const token of DANGEROUS_TOKENS) {
    if (low.includes(token)) {
      return `Blocked unsafe content token "${token}" inside diagram.`;
    }
  }
  return null;
}

function normalizeHeaderLine(line: string): string | null {
  const m = HEADER_REGEX.exec(line.trim());
  if (!m) return null;
  const head = m[1].trim();
  const rest = m[2].trim();
  const parts = head.split(/\s+/);
  const canonicalKeywordMap: Record<string, string> = {
    flowchart: 'flowchart',
    graph: 'graph',
    sequencediagram: 'sequenceDiagram',
    classdiagram: 'classDiagram',
    'statediagram-v2': 'stateDiagram-v2',
    statediagram: 'stateDiagram',
    erdiagram: 'erDiagram',
    mindmap: 'mindmap',
    timeline: 'timeline',
    gantt: 'gantt',
    pie: 'pie',
  };
  const kw = canonicalKeywordMap[parts[0].toLowerCase()] || parts[0];
  if (parts.length > 1 && (kw === 'flowchart' || kw === 'graph')) {
    return `${kw} ${parts[1].toUpperCase()}${rest ? ` ${rest}` : ''}`;
  }
  return `${kw}${rest ? ` ${rest}` : ''}`;
}

/**
 * Safely quotes unquoted flowchart/graph node labels containing subscripts, hyphens, math symbols,
 * or punctuation (e.g., H_prev[Hidden State h_t-1] -> H_prev["Hidden State h_t-1"]),
 * while leaving valid Mermaid comments and already-quoted labels untouched.
 */
function sanitizeSmartCharacters(text: string): string {
  return (text || '')
    .replace(/\r\n/g, '\n')
    .replace(/[\u201C\u201D]/g, '"')
    .replace(/[\u2018\u2019]/g, "'");
}

function quoteBalancedRoundNodeLabels(line: string): string {
  let out = '';
  let i = 0;
  let inQuotes = false;
  let inPipeLabel = false;

  while (i < line.length) {
    const ch = line[i];
    if (ch === '"') {
      inQuotes = !inQuotes;
      out += ch;
      i += 1;
      continue;
    }
    if (!inQuotes && ch === '|') {
      inPipeLabel = !inPipeLabel;
      out += ch;
      i += 1;
      continue;
    }
    if (!inQuotes && !inPipeLabel && /[A-Za-z]/.test(ch)) {
      const prevCh = i > 0 ? line[i - 1] : '';
      if (!/[A-Za-z0-9_(\[.]/.test(prevCh)) {
        const idMatch = /^[A-Za-z][A-Za-z0-9_]*/.exec(line.slice(i));
        if (idMatch) {
          const nodeId = idMatch[0];
          const openIdx = i + nodeId.length;
          if (openIdx < line.length && line[openIdx] === '(') {
            const nextAfterOpen = line[openIdx + 1] || '';
            if (nextAfterOpen !== '(' && nextAfterOpen !== '[' && nextAfterOpen !== '"') {
              let depth = 1;
              let j = openIdx + 1;
              while (j < line.length && depth > 0) {
                if (line[j] === '(') depth += 1;
                else if (line[j] === ')') depth -= 1;
                j += 1;
              }
              if (depth === 0) {
                const closeIdx = j - 1;
                const afterClose = line[j] || '';
                if (afterClose !== ')' && afterClose !== ']') {
                  const rawLabel = line.slice(openIdx + 1, closeIdx);
                  const cleaned = rawLabel.trim().replace(/`/g, '');
                  if (cleaned && /[+\-*/:(),=<>'`\\_$?&#]/.test(cleaned)) {
                    const safeLabel = cleaned.replace(/"/g, "'");
                    out += `${nodeId}("${safeLabel}")`;
                    i = j;
                    continue;
                  }
                }
              }
            }
          }
        }
      }
    }
    out += ch;
    i += 1;
  }

  return out;
}

function quoteSpecialNodeLabels(line: string, aggressiveParens = false): string {
  const stripped = line.trimStart();
  if (
    stripped.startsWith('%%') ||
    stripped.startsWith('style ') ||
    stripped.startsWith('classDef ') ||
    stripped.startsWith('linkStyle ')
  ) {
    return line;
  }

  const subMatch = /^(\s*)subgraph\s+(.+)$/i.exec(line);
  if (subMatch) {
    const indent = subMatch[1];
    const subRest = subMatch[2].trim();
    if (
      !subRest.startsWith('"') &&
      !/^[A-Za-z][A-Za-z0-9_]*\s*\[.*\]$/.test(subRest) &&
      (/\s/.test(subRest) || /[+\-*/:(),=<>'`\\_$?&#]/.test(subRest))
    ) {
      return `${indent}subgraph "${subRest.replace(/"/g, "'")}"`;
    }
  }

  let updated = line;

  // Rename reserved lowercase `end` used as a flowchart node ID (never standalone subgraph `end`)
  if (stripped.toLowerCase() !== 'end') {
    updated = updated.replace(/\bend(?=\s*(?:\[|\(|\{|-->|---|\.-|==>))/g, 'EndNode');
    updated = updated.replace(/((?:-->|---|-\.->|==>)\s*(?:\|[^|\n]*\|\s*)?)end\b/g, '$1EndNode');
  }

  // Quote square bracket labels: NodeId[Label] (strip stray inline backticks inside labels)
  updated = updated.replace(
    /\b([A-Za-z][A-Za-z0-9_]*)\[([^\[\]\n]+)\]/g,
    (full, nodeId: string, rawLabel: string) => {
      const cleaned = rawLabel.trim().replace(/`/g, '');
      if (!cleaned) return full;
      if (cleaned.startsWith('"') && cleaned.endsWith('"')) {
        const inner = cleaned.slice(1, -1);
        return inner.includes('"') ? `${nodeId}["${inner.replace(/"/g, "'")}"]` : full;
      }
      if (
        cleaned.startsWith('[') ||
        cleaned.startsWith('(') ||
        cleaned.startsWith('{') ||
        cleaned.startsWith('/')
      ) {
        return full;
      }
      if (/[+\-*/:(),=<>'`\\_$?&#]/.test(cleaned)) {
        const safeLabel = cleaned.replace(/"/g, "'");
        return `${nodeId}["${safeLabel}"]`;
      }
      return cleaned !== rawLabel.trim() ? `${nodeId}[${cleaned}]` : full;
    }
  );

  // Quote diamond/curly brace labels: NodeId{Label}
  updated = updated.replace(
    /\b([A-Za-z][A-Za-z0-9_]*)\{([^{}\n]+)\}/g,
    (full, nodeId: string, rawLabel: string) => {
      const cleaned = rawLabel.trim().replace(/`/g, '');
      if (!cleaned || cleaned.startsWith('{')) return full;
      if (cleaned.startsWith('"') && cleaned.endsWith('"')) {
        const inner = cleaned.slice(1, -1);
        return inner.includes('"') ? `${nodeId}{"${inner.replace(/"/g, "'")}"}` : full;
      }
      if (/[+\-*/:(),=<>'`\\_$?&#]/.test(cleaned)) {
        const safeLabel = cleaned.replace(/"/g, "'");
        return `${nodeId}{"${safeLabel}"}`;
      }
      return full;
    }
  );

  // Quote pipe edge labels -->|Label| when operators/punctuation exist
  updated = updated.replace(
    /(-->|---|-\.->|==>)\|([^|\n]+)\|/g,
    (full, arrow: string, rawLabel: string) => {
      const cleaned = rawLabel.trim().replace(/`/g, '');
      if (!cleaned) return full;
      if (cleaned.startsWith('"') && cleaned.endsWith('"')) {
        const inner = cleaned.slice(1, -1);
        return inner.includes('"') ? `${arrow}|"${inner.replace(/"/g, "'")}"|` : full;
      }
      if (/[+\-*/:(),=<>'`\\_$?&#]/.test(cleaned)) {
        const safeLabel = cleaned.replace(/"/g, "'");
        return `${arrow}|"${safeLabel}"|`;
      }
      return full;
    }
  );

  // Quote round-node labels NodeId(Label) when nested parens or punctuation exist
  // (never inside |edge labels| or ((circle)) / ([stadium]) double-delimiter nodes)
  if (aggressiveParens || updated.includes('(')) {
    updated = quoteBalancedRoundNodeLabels(updated);
  }

  return updated;
}

export function extractAndNormalizeMermaid(rawInput: string): ExtractedMermaidResult {
  const text = sanitizeSmartCharacters(rawInput).trim();
  if (!text) {
    return {
      mermaidSyntax: '',
      extractedCaption: null,
      extractedTrailingProse: '',
      headerDetected: null,
      securityError: null,
    };
  }

  const secErr = hasDangerousMermaidTokens(text);
  if (secErr) {
    return {
      mermaidSyntax: '',
      extractedCaption: null,
      extractedTrailingProse: '',
      headerDetected: null,
      securityError: secErr,
    };
  }

  // Strip stray triple-backtick fences inside block
  const rawLines = text.split('\n').filter((ln) => !ln.trim().startsWith('```'));

  let headerIdx: number | null = null;
  const leadingComments: string[] = [];

  for (let i = 0; i < rawLines.length; i += 1) {
    const trimmed = rawLines[i].trim();
    if (!trimmed) continue;
    if (trimmed.startsWith('%%')) {
      leadingComments.push(rawLines[i]);
      continue;
    }
    if (normalizeHeaderLine(trimmed)) {
      headerIdx = i;
      break;
    }
  }

  if (headerIdx === null) {
    return {
      mermaidSyntax: rawLines.join('\n').trim(),
      extractedCaption: null,
      extractedTrailingProse: '',
      headerDetected: null,
      securityError: null,
    };
  }

  const normalizedHeader = normalizeHeaderLine(rawLines[headerIdx]) || rawLines[headerIdx];
  const isFlowOrGraph = /^(?:flowchart|graph)\b/i.test(normalizedHeader);
  const isFreeTextHierarchyDiagram = /^(?:mindmap|timeline|gantt|pie)\b/i.test(normalizedHeader);
  const bodyLines: string[] = [...leadingComments, normalizedHeader];
  const captionLines: string[] = [];
  const trailingProse: string[] = [];
  let inCaption = false;

  for (let i = headerIdx + 1; i < rawLines.length; i += 1) {
    const line = rawLines[i];
    const trimmed = line.trim();

    if (!trimmed) {
      if (inCaption) {
        inCaption = false;
      } else {
        bodyLines.push('');
      }
      continue;
    }

    // Preserve valid Mermaid comments
    if (trimmed.startsWith('%%')) {
      inCaption = false;
      bodyLines.push(line);
      continue;
    }

    // Extract accidental *Figure: ...* or Figure 1: ... inside Mermaid block
    if (CAPTION_LINE_REGEX.test(line)) {
      inCaption = true;
      const cleanedCap = trimmed.replace(/^[*_]+\s*/, '').replace(/\s*[*_]+$/, '').trim();
      captionLines.push(cleanedCap);
      continue;
    }

    if (inCaption && !MERMAID_SYNTAX_LINE_REGEX.test(trimmed)) {
      captionLines.push(trimmed.replace(/^[*_]+\s*/, '').replace(/\s*[*_]+$/, '').trim());
      continue;
    }
    inCaption = false;

    // Extract accidental Markdown headings or prose bullets inside diagram block
    if (
      !isFreeTextHierarchyDiagram &&
      MARKDOWN_HEADING_OR_BULLET_REGEX.test(line) &&
      !MERMAID_SYNTAX_LINE_REGEX.test(trimmed)
    ) {
      trailingProse.push(line);
      continue;
    }

    // Extract plain-English multi-word paragraphs accidentally left inside flowchart/graph blocks
    const wordCount = trimmed.split(/\s+/).length;
    if (
      !isFreeTextHierarchyDiagram &&
      wordCount >= 5 &&
      !MERMAID_SYNTAX_LINE_REGEX.test(trimmed) &&
      !/[\[\]{}()]|-->|---|==>/.test(trimmed)
    ) {
      trailingProse.push(line);
      continue;
    }

    bodyLines.push(isFlowOrGraph ? quoteSpecialNodeLabels(line, false) : line);
  }

  while (bodyLines.length > 0 && !bodyLines[bodyLines.length - 1].trim()) {
    bodyLines.pop();
  }

  // Close unclosed subgraphs if strictly unambiguous
  const subgraphCount = bodyLines.filter((ln) => /^\s*subgraph\b/i.test(ln)).length;
  let endCount = bodyLines.filter((ln) => /^\s*end\s*$/i.test(ln)).length;
  while (subgraphCount > endCount) {
    bodyLines.push('    end');
    endCount += 1;
  }

  let cleanCaption = captionLines.filter(Boolean).join(' ').trim() || null;
  if (cleanCaption && !/^figure\b/i.test(cleanCaption)) {
    cleanCaption = `Figure: ${cleanCaption}`;
  }

  return {
    mermaidSyntax: bodyLines.join('\n').trim(),
    extractedCaption: cleanCaption,
    extractedTrailingProse: trailingProse.join('\n').trim(),
    headerDetected: normalizedHeader,
    securityError: null,
  };
}

/**
 * Bounded deterministic repair passes (pass 1 / pass 2) when mermaid.parse fails on normalized code.
 */
export function repairMermaidSyntaxDeterministic(syntax: string, pass: 1 | 2): string {
  const extracted = extractAndNormalizeMermaid(syntax);
  const base = extracted.mermaidSyntax || syntax;
  const isFlowOrGraph = /^(?:flowchart|graph)\b/i.test(extracted.headerDetected || base.trim());
  const lines = base.split('\n');
  const repaired = lines.map((ln) => {
    let out = isFlowOrGraph ? quoteSpecialNodeLabels(ln, pass === 2) : ln;
    // Balance unclosed double quotes on a line cleanly
    const quoteMatches = out.match(/"/g);
    if (quoteMatches && quoteMatches.length % 2 === 1) {
      out = `${out}"`;
    }
    // Pass 2: remove invisible trailing semicolons before arrows or stray markdown bold markers
    if (pass === 2) {
      out = out.replace(/^\s*[*_]{1,2}\s*$/, '');
    }
    return out;
  });
  return repaired.filter((ln, idx) => idx === 0 || ln !== '').join('\n').trim();
}

/**
 * Safely sanitizes SVG strings rendered by Mermaid before DOM injection.
 */
export function sanitizeAndFitMermaidSvg(rawSvg: string): string {
  if (!rawSvg) return '';
  // Guard against any script/event handler or Mermaid fallback error SVG slipping into output
  if (hasDangerousMermaidTokens(rawSvg) || /Syntax error in text/i.test(rawSvg)) {
    return '';
  }

  if (typeof window === 'undefined' || typeof DOMParser === 'undefined') {
    return rawSvg;
  }

  try {
    const parser = new DOMParser();
    let doc = parser.parseFromString(rawSvg, 'image/svg+xml');
    let svg = doc.querySelector('svg');
    // Fallback to HTML parser when htmlLabels <foreignObject> contains HTML <br> tags
    if (!svg || doc.querySelector('parsererror')) {
      const htmlDoc = parser.parseFromString(rawSvg, 'text/html');
      const htmlSvg = htmlDoc.body.querySelector('svg');
      if (!htmlSvg) return '';
      doc = htmlDoc;
      svg = htmlSvg;
    }

    // Strip any unsafe scripts, foreignObject events, or javascript: links defensively
    doc.querySelectorAll('script, iframe, object, embed').forEach((el) => el.remove());
    doc.querySelectorAll('*').forEach((el) => {
      Array.from(el.attributes).forEach((attr) => {
        const name = attr.name.toLowerCase();
        const val = attr.value.toLowerCase().trim();
        if (name.startsWith('on') || ((name === 'href' || name === 'xlink:href') && val.startsWith('javascript:'))) {
          el.removeAttribute(attr.name);
        }
      });
    });

    if (!svg.getAttribute('viewBox')) {
      const origW = parseFloat(svg.getAttribute('width') || '');
      const origH = parseFloat(svg.getAttribute('height') || '');
      if (!Number.isNaN(origW) && !Number.isNaN(origH) && origW > 0 && origH > 0) {
        svg.setAttribute('viewBox', `0 0 ${origW} ${origH}`);
      }
    }
    let maxWidthRule = '100%';
    const vbParts = (svg.getAttribute('viewBox') || '')
      .trim()
      .split(/[\s,]+/)
      .map((n) => Number(n));
    if (vbParts.length === 4 && vbParts[2] > 0 && vbParts[3] > 0) {
      const aspect = vbParts[3] / vbParts[2];
      if (aspect > 1.8) {
        maxWidthRule = `min(100%, ${Math.max(420, Math.round(vbParts[2] * 2.1))}px)`;
      }
    }

    svg.removeAttribute('height');
    svg.setAttribute('width', '100%');
    svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');
    svg.setAttribute(
      'style',
      `width: 100%; max-width: ${maxWidthRule}; min-width: 0; height: auto; min-height: 180px; display: block; margin: 0 auto;`
    );
    return new XMLSerializer().serializeToString(svg);
  } catch {
    return rawSvg;
  }
}

/**
 * Pre-processes Markdown text before rendering (safe render-time normalization for previously
 * saved notes as well as fresh notes). Moves accidentally embedded *Figure: ...* captions or
 * trailing prose outside fenced ```mermaid blocks cleanly without modifying stored DB notes.
 */
/**
 * Replaces an unclosed trailing ```mermaid block ONLY during active SSE streaming
 * so partial unclosed tokens do not flash broken diagram errors while typing.
 */
export function maskUnclosedStreamingMermaid(markdown: string): string {
  if (!markdown || !markdown.includes('```')) return markdown || '';
  const lines = markdown.replace(/\r\n/g, '\n').split('\n');
  let openMermaidLine = -1;
  let inMermaid = false;
  for (let i = 0; i < lines.length; i += 1) {
    const trimmed = lines[i].trim();
    if (!inMermaid && /^```\s*mermaid\b/i.test(trimmed)) {
      inMermaid = true;
      openMermaidLine = i;
    } else if (inMermaid && trimmed === '```') {
      inMermaid = false;
      openMermaidLine = -1;
    }
  }
  if (!inMermaid || openMermaidLine < 0) return markdown;
  return [
    ...lines.slice(0, openMermaidLine),
    '> **Generating Diagram:** Rendering visual flowchart once generation finishes...',
  ].join('\n');
}

export function preprocessMarkdownMermaidBlocks(markdown: string): string {
  if (!markdown || !markdown.includes('```')) return markdown || '';

  const lines = markdown.replace(/\r\n/g, '\n').split('\n');
  const out: string[] = [];
  let i = 0;

  while (i < lines.length) {
    const rawLine = lines[i];
    const trimmed = rawLine.trim();

    if (/^```\s*mermaid\b/i.test(trimmed)) {
      const blockLines: string[] = [];
      i += 1;
      while (i < lines.length) {
        const cur = lines[i];
        const curTrim = cur.trim();
        if (curTrim === '```') {
          i += 1;
          break;
        }
        if (/^#{1,3}\s+\S/.test(curTrim)) {
          break;
        }
        blockLines.push(cur);
        i += 1;
      }

      const extracted = extractAndNormalizeMermaid(blockLines.join('\n'));
      if (extracted.securityError) {
        out.push(`> Diagram omitted by security filter: ${extracted.securityError}`);
      } else {
        out.push('```mermaid');
        out.push(extracted.mermaidSyntax || blockLines.join('\n').trim());
        out.push('```');
        if (extracted.extractedCaption) {
          out.push('');
          out.push(`*${extracted.extractedCaption}*`);
        }
        if (extracted.extractedTrailingProse) {
          out.push('');
          out.push(extracted.extractedTrailingProse);
        }
      }
      continue;
    }

    out.push(rawLine);
    i += 1;
  }

  return out.join('\n');
}

/**
 * Replaces a specific Mermaid diagram block in a saved note's Markdown when the student
 * clicks "Save Repaired Diagram".
 */
export function replaceMermaidBlockInMarkdown(
  markdown: string,
  targetSyntax: string,
  repairedSyntax: string
): string {
  if (!markdown) return markdown;
  const normalizedTarget = extractAndNormalizeMermaid(targetSyntax).mermaidSyntax;

  if (markdown.includes(targetSyntax.trim())) {
    return markdown.replace(targetSyntax.trim(), repairedSyntax.trim());
  }

  const lines = markdown.replace(/\r\n/g, '\n').split('\n');
  const out: string[] = [];
  let i = 0;
  let replaced = false;

  while (i < lines.length) {
    const line = lines[i];
    if (!replaced && /^```\s*mermaid\b/i.test(line.trim())) {
      const startLine = line;
      const blockLines: string[] = [];
      i += 1;
      let hadClosing = false;
      while (i < lines.length) {
        if (lines[i].trim() === '```') {
          hadClosing = true;
          i += 1;
          break;
        }
        if (/^#{1,3}\s+\S/.test(lines[i].trim())) break;
        blockLines.push(lines[i]);
        i += 1;
      }
      const rawBlock = blockLines.join('\n').trim();
      const normBlock = extractAndNormalizeMermaid(rawBlock).mermaidSyntax;
      if (rawBlock === targetSyntax.trim() || normBlock === normalizedTarget) {
        replaced = true;
        out.push(startLine);
        out.push(repairedSyntax.trim());
        out.push('```');
        const extracted = extractAndNormalizeMermaid(rawBlock);
        if (extracted.extractedCaption) {
          out.push('');
          out.push(`*${extracted.extractedCaption}*`);
        }
      } else {
        out.push(startLine);
        out.push(...blockLines);
        if (hadClosing) out.push('```');
      }
      continue;
    }
    out.push(line);
    i += 1;
  }

  return out.join('\n');
}
