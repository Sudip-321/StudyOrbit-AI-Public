import React, { useCallback, useEffect, useId, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle,
  Check,
  Code2,
  Copy,
  Download,
  Maximize2,
  Minimize2,
  RefreshCw,
  RotateCcw,
  Save,
  Sparkles,
  Wrench,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import { learningApi } from '../../api/learning';
import {
  extractAndNormalizeMermaid,
  hasDangerousMermaidTokens,
  repairMermaidSyntaxDeterministic,
  sanitizeAndFitMermaidSvg,
} from '../../utils/mermaidUtils';

interface MermaidDiagramViewerProps {
  syntax: string;
  title?: string;
  caption?: string;
  textAlternative?: string;
  isSyntaxValid?: boolean;
  validationError?: string | null;
  onSaveRepairedDiagram?: (originalSyntax: string, repairedSyntax: string) => Promise<void> | void;
}

// Lazy module loader for Mermaid so heavy diagram engines load only when a diagram is rendered
type MermaidApi = typeof import('mermaid').default;
let cachedMermaidPromise: Promise<MermaidApi> | null = null;

async function getMermaid(): Promise<MermaidApi> {
  if (!cachedMermaidPromise) {
    cachedMermaidPromise = import('mermaid').then((mod) => mod.default);
  }
  return cachedMermaidPromise;
}

// Monotonic render ID counter & serialized queue to avoid React StrictMode / multi-diagram Mermaid races
let mermaidRenderSeq = 0;
let mermaidTaskQueue: Promise<unknown> = Promise.resolve();

function enqueueMermaidTask<T>(task: () => Promise<T>): Promise<T> {
  const next = mermaidTaskQueue.then(task, task);
  mermaidTaskQueue = next.then(
    () => undefined,
    () => undefined
  );
  return next;
}

function cleanupMermaidTempDom(renderId?: string, sandboxHost?: HTMLElement | null): void {
  if (sandboxHost) {
    sandboxHost.innerHTML = '';
    sandboxHost.remove();
  }
  if (typeof document === 'undefined') return;

  if (renderId) {
    for (const selId of [renderId, `d${renderId}`, `i${renderId}`]) {
      const el = document.getElementById(selId);
      if (el) el.remove();
    }
  }

  // Sweep any stray Mermaid error containers or orphan temporary divs injected outside component containers
  document.querySelectorAll('body > div[id^="dmermaid-"], body > div[id^="dmmd_"], body > svg[id^="mermaid-"]').forEach((el) => {
    el.remove();
  });
  document.querySelectorAll('body > svg, body > div[id^="d"]').forEach((el) => {
    const txt = el.textContent || '';
    if (/Syntax error in text/i.test(txt) || /mermaid version/i.test(txt)) {
      el.remove();
    }
  });
}

async function parseWithMermaid(candidate: string): Promise<{ ok: boolean; error: string | null }> {
  if (!candidate.trim()) {
    return { ok: false, error: 'Empty Mermaid syntax.' };
  }
  const secErr = hasDangerousMermaidTokens(candidate);
  if (secErr) {
    return { ok: false, error: secErr };
  }
  const mermaid = await getMermaid();
  const parser = (mermaid as unknown as { parse?: (txt: string, opts?: unknown) => Promise<unknown> }).parse;
  if (typeof parser === 'function') {
    try {
      const res = await parser(candidate, { suppressErrors: true });
      if (!res || res === false) {
        try {
          await parser(candidate);
        } catch (detailErr) {
          return {
            ok: false,
            error: detailErr instanceof Error ? detailErr.message : 'Diagram syntax validation failed.',
          };
        } finally {
          cleanupMermaidTempDom();
        }
        return { ok: false, error: 'Diagram syntax validation failed.' };
      }
      return { ok: true, error: null };
    } catch (err) {
      return {
        ok: false,
        error: err instanceof Error ? err.message : 'Diagram parse error.',
      };
    }
  }
  return { ok: true, error: null };
}

export const MermaidDiagramViewer: React.FC<MermaidDiagramViewerProps> = ({
  syntax,
  title,
  caption,
  textAlternative,
  isSyntaxValid = true,
  validationError,
  onSaveRepairedDiagram,
}) => {
  const uniqueId = useId().replace(/:/g, '_');
  const isMountedRef = useRef<boolean>(true);
  const activeRunIdRef = useRef<number>(0);
  const [svgHtml, setSvgHtml] = useState<string>('');
  const [activeSyntax, setActiveSyntax] = useState<string>(syntax);
  const [extractedCaption, setExtractedCaption] = useState<string | null>(null);
  const [diagnosticError, setDiagnosticError] = useState<string | null>(
    isSyntaxValid ? null : validationError || 'Invalid Mermaid syntax'
  );
  const [renderFailed, setRenderFailed] = useState<boolean>(!isSyntaxValid);
  const [wasRepaired, setWasRepaired] = useState<boolean>(false);
  const [repairBadge, setRepairBadge] = useState<string | null>(null);
  const [savingRepair, setSavingRepair] = useState<boolean>(false);
  const [savedRepair, setSavedRepair] = useState<boolean>(false);
  const [regenerating, setRegenerating] = useState<boolean>(false);
  const [showSource, setShowSource] = useState<boolean>(false);
  const [showDiagnostics, setShowDiagnostics] = useState<boolean>(false);
  const [retryCounter, setRetryCounter] = useState<number>(0);

  const [zoom, setZoom] = useState<number>(1);
  const [fullscreen, setFullscreen] = useState<boolean>(false);
  const [copied, setCopied] = useState<boolean>(false);
  const [isDarkTheme, setIsDarkTheme] = useState<boolean>(() =>
    typeof document !== 'undefined' && document.documentElement.classList.contains('dark')
  );

  // Sync theme changes live
  useEffect(() => {
    if (typeof document === 'undefined' || typeof MutationObserver === 'undefined') return;
    const obs = new MutationObserver(() => {
      setIsDarkTheme(document.documentElement.classList.contains('dark'));
    });
    obs.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
    return () => obs.disconnect();
  }, []);

  useEffect(() => {
    if (!fullscreen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setFullscreen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [fullscreen]);

  const validateAndRenderPipeline = useCallback(
    async (rawInput: string, forceRepairPasses = true): Promise<boolean> => {
      const runId = ++activeRunIdRef.current;
      const isStale = () => !isMountedRef.current || activeRunIdRef.current !== runId;

      if (!rawInput?.trim()) {
        if (!isStale()) {
          setRenderFailed(true);
          setDiagnosticError('No diagram definition provided.');
          setSvgHtml('');
        }
        return false;
      }

      const secErr = hasDangerousMermaidTokens(rawInput);
      if (secErr) {
        if (!isStale()) {
          setRenderFailed(true);
          setDiagnosticError(secErr);
          setSvgHtml('');
        }
        return false;
      }

      // Step 1: Extract & normalize diagram source (separates accidental captions/prose safely)
      const extracted = extractAndNormalizeMermaid(rawInput);
      if (extracted.securityError) {
        if (!isStale()) {
          setRenderFailed(true);
          setDiagnosticError(extracted.securityError);
          setSvgHtml('');
        }
        return false;
      }
      if (extracted.extractedCaption && !isStale()) {
        setExtractedCaption(extracted.extractedCaption);
      }

      const normalizedCode = (extracted.mermaidSyntax || rawInput.trim()).trim();
      const candidates: Array<{ code: string; mode: string | null }> = [
        {
          code: normalizedCode,
          mode:
            extracted.extractedCaption ||
            extracted.extractedTrailingProse ||
            normalizedCode !== rawInput.trim()
              ? 'Normalized syntax'
              : null,
        },
      ];

      if (forceRepairPasses) {
        const p1 = repairMermaidSyntaxDeterministic(rawInput, 1);
        if (p1 && p1 !== candidates[0].code) {
          candidates.push({ code: p1, mode: 'Auto-repaired syntax' });
        }
        const p2 = repairMermaidSyntaxDeterministic(rawInput, 2);
        if (p2 && !candidates.some((c) => c.code === p2)) {
          candidates.push({ code: p2, mode: 'Auto-repaired syntax' });
        }
      }

      return enqueueMermaidTask(async () => {
        if (isStale()) return false;

        const mermaid = await getMermaid();
        if (isStale()) return false;

        mermaid.initialize({
          startOnLoad: false,
          securityLevel: 'strict',
          suppressErrorRendering: true,
          theme: isDarkTheme ? 'dark' : 'neutral',
          flowchart: {
            useMaxWidth: true,
            htmlLabels: true,
            curve: 'basis',
            padding: 16,
            nodeSpacing: 44,
            rankSpacing: 52,
          },
          sequence: {
            useMaxWidth: true,
          },
          themeVariables: {
            fontFamily: 'Inter, system-ui, sans-serif',
            fontSize: '14px',
          },
        });

        let lastErr: string | null = null;
        for (const candidate of candidates) {
          if (isStale()) return false;

          const parsedCheck = await parseWithMermaid(candidate.code);
          if (isStale()) return false;
          if (!parsedCheck.ok) {
            lastErr = parsedCheck.error;
            continue;
          }

          const renderId = `mmd_${uniqueId}_${++mermaidRenderSeq}`;
          let sandboxHost: HTMLDivElement | null = null;
          try {
            if (typeof document !== 'undefined') {
              sandboxHost = document.createElement('div');
              sandboxHost.setAttribute('data-mermaid-sandbox', renderId);
              sandboxHost.setAttribute('aria-hidden', 'true');
              sandboxHost.style.cssText =
                'position:fixed;left:-99999px;top:0;width:1200px;min-height:400px;visibility:hidden;pointer-events:none;z-index:-1;';
              document.body.appendChild(sandboxHost);
            }

            const { svg } = await mermaid.render(
              renderId,
              candidate.code,
              sandboxHost ?? undefined
            );
            if (isStale()) return false;

            const safeSvg = sanitizeAndFitMermaidSvg(svg);
            if (!safeSvg) {
              lastErr = 'Rendered SVG rejected by strict security or error filter.';
              continue;
            }

            setSvgHtml(safeSvg);
            setActiveSyntax(candidate.code);
            setRenderFailed(false);
            setDiagnosticError(null);
            const modified = candidate.code.trim() !== rawInput.trim();
            setWasRepaired(modified);
            setRepairBadge(modified ? candidate.mode || 'Repaired' : null);
            return true;
          } catch (renderErr) {
            lastErr =
              renderErr instanceof Error ? renderErr.message : 'Unable to render diagram preview.';
          } finally {
            cleanupMermaidTempDom(renderId, sandboxHost);
          }
        }

        if (!isStale()) {
          setRenderFailed(true);
          setSvgHtml('');
          setDiagnosticError(lastErr || 'Diagram parsing failed.');
        }
        return false;
      });
    },
    [isDarkTheme, uniqueId]
  );

  useEffect(() => {
    isMountedRef.current = true;
    setActiveSyntax(syntax);
    setShowDiagnostics(false);
    setSavedRepair(false);
    setWasRepaired(false);
    setRepairBadge(null);
    setExtractedCaption(null);
    setDiagnosticError(isSyntaxValid ? null : validationError || 'Invalid Mermaid syntax');
    setRenderFailed(false);

    void validateAndRenderPipeline(syntax, true);

    return () => {
      isMountedRef.current = false;
      activeRunIdRef.current += 1;
      cleanupMermaidTempDom();
    };
  }, [syntax, retryCounter, validateAndRenderPipeline, isSyntaxValid, validationError]);

  const inferredTitle = useMemo(() => {
    if (title) return title;
    const trimmed = (activeSyntax || syntax || '').trim();
    if (/^sequenceDiagram/i.test(trimmed)) return 'Sequence Diagram';
    if (/^classDiagram/i.test(trimmed)) return 'Class Diagram';
    if (/^stateDiagram/i.test(trimmed)) return 'State Transition Diagram';
    if (/^erDiagram/i.test(trimmed)) return 'Entity-Relationship Diagram';
    if (/^mindmap/i.test(trimmed)) return 'Concept Mindmap';
    return 'Academic Concept Diagram';
  }, [title, activeSyntax, syntax]);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(activeSyntax || syntax);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // clipboard blocked
    }
  };

  const handleDownloadSvg = () => {
    if (!svgHtml) return;
    const blob = new Blob([svgHtml], { type: 'image/svg+xml;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${(inferredTitle || 'diagram').replace(/[^a-z0-9_-]+/gi, '_').toLowerCase()}.svg`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  };

  const handleManualRepair = async () => {
    const localOk = await validateAndRenderPipeline(activeSyntax || syntax, true);
    if (!localOk && isMountedRef.current) {
      await handleRegenerateDiagram();
    }
  };

  const handleRegenerateDiagram = async () => {
    if (regenerating) return;
    setRegenerating(true);
    try {
      const res = await learningApi.repairDiagram({
        mermaid_syntax: activeSyntax || syntax,
        context_hint: caption || title || inferredTitle,
        allow_ai_regeneration: true,
        force_regenerate: true,
      });
      if (!isMountedRef.current) return;
      if (res.extracted_caption) {
        setExtractedCaption(res.extracted_caption);
      }
      if (res.is_valid && res.mermaid_syntax) {
        const ok = await validateAndRenderPipeline(res.mermaid_syntax, true);
        if (ok && isMountedRef.current) {
          setWasRepaired(true);
          setRepairBadge(
            res.repair_mode === 'ai_regenerated' ? 'AI-regenerated diagram' : 'Repaired diagram'
          );
          setSavedRepair(false);
        }
      } else if (isMountedRef.current) {
        setRenderFailed(true);
        setDiagnosticError(res.diagnostic_error || 'AI regeneration could not produce valid syntax.');
      }
    } catch (err) {
      if (isMountedRef.current) {
        setRenderFailed(true);
        setDiagnosticError(err instanceof Error ? err.message : 'Diagram regeneration request failed.');
      }
    } finally {
      if (isMountedRef.current) {
        setRegenerating(false);
      }
    }
  };

  const handleSaveRepairClick = async () => {
    if (!onSaveRepairedDiagram || savingRepair) return;
    setSavingRepair(true);
    try {
      await onSaveRepairedDiagram(syntax, activeSyntax);
      setSavedRepair(true);
    } finally {
      setSavingRepair(false);
    }
  };

  const displayCaption = caption || extractedCaption;

  const viewerContent = (
    <figure className="rounded-2xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900/80 overflow-hidden my-5 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 border-b border-slate-200 dark:border-slate-700 bg-slate-50/90 dark:bg-slate-800/90">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold text-slate-800 dark:text-slate-100">
            {inferredTitle}
          </span>
          {wasRepaired && !renderFailed && repairBadge && (
            <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-100 dark:bg-emerald-950/70 text-emerald-700 dark:text-emerald-300">
              {repairBadge}
            </span>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          {!renderFailed && (
            <>
              <button
                type="button"
                onClick={() => setZoom((z) => Math.max(0.6, +(z - 0.15).toFixed(2)))}
                className="p-1.5 rounded-lg hover:bg-slate-200/70 dark:hover:bg-slate-700 text-slate-600 dark:text-slate-300 transition"
                title="Zoom out"
                aria-label="Zoom out diagram"
              >
                <ZoomOut className="w-3.5 h-3.5" />
              </button>
              <span className="text-[11px] font-medium text-slate-600 dark:text-slate-300 min-w-[42px] text-center">
                {Math.round(zoom * 100)}%
              </span>
              <button
                type="button"
                onClick={() => setZoom((z) => Math.min(2.2, +(z + 0.15).toFixed(2)))}
                className="p-1.5 rounded-lg hover:bg-slate-200/70 dark:hover:bg-slate-700 text-slate-600 dark:text-slate-300 transition"
                title="Zoom in"
                aria-label="Zoom in diagram"
              >
                <ZoomIn className="w-3.5 h-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setZoom(1)}
                className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] font-medium bg-white dark:bg-slate-700 border border-slate-200 dark:border-slate-600 text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-600 transition"
                title="Reset zoom to fit container"
                aria-label="Reset diagram zoom"
              >
                <RotateCcw className="w-3 h-3" />
                <span>Reset</span>
              </button>
            </>
          )}

          {wasRepaired && !renderFailed && onSaveRepairedDiagram && !savedRepair && (
            <button
              type="button"
              disabled={savingRepair}
              onClick={handleSaveRepairClick}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-emerald-600 hover:bg-emerald-700 text-white transition disabled:opacity-60"
            >
              <Save className="w-3 h-3" />
              <span>{savingRepair ? 'Saving...' : 'Save Repaired Diagram'}</span>
            </button>
          )}
          {savedRepair && (
            <span className="inline-flex items-center gap-1 px-2 py-1 text-[11px] font-medium text-emerald-700 dark:text-emerald-300">
              <Check className="w-3 h-3" />
              Saved
            </span>
          )}

          <button
            type="button"
            onClick={() => setShowSource((s) => !s)}
            className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] font-medium bg-white dark:bg-slate-700 border border-slate-200 dark:border-slate-600 text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-600 transition"
            title="View diagram source"
          >
            <Code2 className="w-3 h-3" />
            <span>{showSource ? 'Hide Source' : 'View Diagram Source'}</span>
          </button>

          <button
            type="button"
            onClick={handleCopy}
            className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] font-medium bg-white dark:bg-slate-700 border border-slate-200 dark:border-slate-600 text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-600 transition"
            title="Copy diagram source"
          >
            {copied ? <Check className="w-3 h-3 text-emerald-500" /> : <Copy className="w-3 h-3" />}
            <span>{copied ? 'Copied' : 'Copy Source'}</span>
          </button>

          {svgHtml && !renderFailed && (
            <button
              type="button"
              onClick={handleDownloadSvg}
              className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] font-medium bg-indigo-50 dark:bg-indigo-950/60 border border-indigo-200 dark:border-indigo-800 text-indigo-700 dark:text-indigo-300 hover:bg-indigo-100 dark:hover:bg-indigo-900/60 transition"
              title="Export diagram as SVG"
              aria-label="Download SVG"
            >
              <Download className="w-3 h-3" />
              <span>SVG</span>
            </button>
          )}
          <button
            type="button"
            onClick={() => setFullscreen((f) => !f)}
            className="p-1.5 rounded-lg hover:bg-slate-200/70 dark:hover:bg-slate-700 text-slate-600 dark:text-slate-300 transition"
            title={fullscreen ? 'Exit fullscreen' : 'Open fullscreen view'}
            aria-label={fullscreen ? 'Exit fullscreen diagram view' : 'Open fullscreen diagram view'}
          >
            {fullscreen ? <Minimize2 className="w-3.5 h-3.5" /> : <Maximize2 className="w-3.5 h-3.5" />}
          </button>
        </div>
      </div>

      {renderFailed ? (
        <div className="p-5 space-y-3 bg-amber-50/40 dark:bg-amber-950/15">
          <div className="flex items-start gap-2.5 text-amber-800 dark:text-amber-300 text-sm font-medium">
            <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-amber-600 dark:text-amber-400" />
            <div>
              <p>This diagram could not be displayed. Try repairing or regenerating it.</p>
              {diagnosticError && (
                <button
                  type="button"
                  onClick={() => setShowDiagnostics((d) => !d)}
                  className="text-[11px] underline text-slate-500 dark:text-slate-400 mt-1"
                >
                  {showDiagnostics ? 'Hide technical diagnostics' : 'View technical diagnostics'}
                </button>
              )}
              {showDiagnostics && diagnosticError && (
                <p className="mt-1 text-xs font-mono text-slate-600 dark:text-slate-400 bg-white/80 dark:bg-slate-900 px-2.5 py-1.5 rounded border border-slate-200 dark:border-slate-800">
                  {diagnosticError}
                </p>
              )}
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={handleManualRepair}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-indigo-600 hover:bg-indigo-700 text-white transition"
            >
              <Wrench className="w-3.5 h-3.5" />
              <span>Repair Diagram</span>
            </button>
            <button
              type="button"
              disabled={regenerating}
              onClick={handleRegenerateDiagram}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-800 dark:text-slate-100 hover:bg-slate-100 dark:hover:bg-slate-700 transition disabled:opacity-60"
            >
              <Sparkles className="w-3.5 h-3.5 text-indigo-500" />
              <span>{regenerating ? 'Regenerating...' : 'Regenerate Diagram'}</span>
            </button>
            <button
              type="button"
              onClick={() => setRetryCounter((c) => c + 1)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-700 transition"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              <span>Retry Rendering</span>
            </button>
          </div>

          {textAlternative && (
            <div className="p-3 rounded-xl bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-xs text-slate-700 dark:text-slate-300 leading-6 whitespace-pre-wrap">
              <p className="font-semibold text-slate-800 dark:text-slate-200 mb-1">Readable Diagram Summary</p>
              {textAlternative}
            </div>
          )}
        </div>
      ) : (
        <div
          className={`p-4 md:p-6 overflow-auto flex justify-center items-start bg-slate-50/40 dark:bg-slate-950/40 ${
            fullscreen ? 'min-h-[68vh] max-h-[78vh]' : 'min-h-[260px] max-h-[560px]'
          }`}
        >
          <div
            style={{
              width: zoom === 1 ? '100%' : `${Math.round(zoom * 100)}%`,
              minWidth: zoom > 1 ? `${Math.round(zoom * 100)}%` : '100%',
            }}
            className="transition-all duration-200 flex justify-center [&>svg]:w-full [&>svg]:h-auto [&>svg]:max-w-full"
            dangerouslySetInnerHTML={{ __html: svgHtml }}
          />
        </div>
      )}

      {showSource && (
        <div className="px-4 py-3 border-t border-slate-200 dark:border-slate-800 bg-slate-950 text-slate-100">
          <pre className="text-xs font-mono overflow-x-auto leading-relaxed">
            <code>{activeSyntax || syntax}</code>
          </pre>
        </div>
      )}

      {(displayCaption || (textAlternative && !renderFailed)) && (
        <figcaption className="px-4 py-2 border-t border-slate-100 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-900/60 text-xs text-slate-600 dark:text-slate-400 italic text-center">
          {displayCaption || textAlternative}
        </figcaption>
      )}
    </figure>
  );

  if (fullscreen) {
    return (
      <div
        className="fixed inset-0 z-50 bg-slate-950/75 backdrop-blur-sm p-4 md:p-8 flex items-center justify-center"
        role="dialog"
        aria-modal="true"
        aria-label={inferredTitle}
      >
        <div className="w-full max-w-6xl max-h-[92vh] overflow-auto bg-white dark:bg-slate-900 rounded-2xl p-4 md:p-6 shadow-2xl border border-slate-200 dark:border-slate-700">
          {viewerContent}
        </div>
      </div>
    );
  }

  return viewerContent;
};
