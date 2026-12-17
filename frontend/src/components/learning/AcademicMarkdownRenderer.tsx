import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import rehypeSanitize, { defaultSchema } from 'rehype-sanitize';
import 'katex/dist/katex.min.css';
import { Copy, Check } from 'lucide-react';
import { MermaidDiagramViewer } from './MermaidDiagramViewer';
import { maskUnclosedStreamingMermaid, preprocessMarkdownMermaidBlocks } from '../../utils/mermaidUtils';

// Extend rehype-sanitize default schema safely so KaTeX spans & MathML render cleanly
const katexSafeSchema = {
  ...defaultSchema,
  tagNames: [
    ...(defaultSchema.tagNames || []),
    'math',
    'semantics',
    'mrow',
    'mi',
    'mo',
    'mn',
    'msup',
    'msub',
    'mfrac',
    'msqrt',
    'mspace',
    'annotation',
    'span',
  ],
  attributes: {
    ...defaultSchema.attributes,
    '*': [...(defaultSchema.attributes?.['*'] || []), 'className', 'style'],
    math: ['xmlns', 'display'],
    annotation: ['encoding'],
  },
};

const CodeBlockWithCopy: React.FC<{ language?: string; code: string }> = ({ language, code }) => {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // ignore clipboard restrictions
    }
  };

  return (
    <div className="my-4 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-950 overflow-hidden shadow-sm">
      <div className="flex items-center justify-between px-3.5 py-2 bg-slate-900 border-b border-slate-800 text-xs text-slate-300">
        <span className="font-mono uppercase tracking-wider text-[11px] font-semibold text-indigo-300">
          {language || 'code'}
        </span>
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-slate-800 hover:bg-slate-700 text-slate-200 transition text-[11px] font-medium"
        >
          {copied ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
          <span>{copied ? 'Copied' : 'Copy Code'}</span>
        </button>
      </div>
      <pre className="p-4 text-xs md:text-sm font-mono text-slate-100 overflow-x-auto leading-relaxed">
        <code>{code}</code>
      </pre>
    </div>
  );
};

interface AcademicMarkdownRendererProps {
  content: string;
  className?: string;
  isStreaming?: boolean;
  onSaveRepairedDiagram?: (originalSyntax: string, repairedSyntax: string) => Promise<void> | void;
}

export const AcademicMarkdownRenderer: React.FC<AcademicMarkdownRendererProps> = ({
  content,
  className = '',
  isStreaming = false,
  onSaveRepairedDiagram,
}) => {
  const normalizedContent = React.useMemo(() => {
    const base = isStreaming ? maskUnclosedStreamingMermaid(content || '') : content || '';
    return preprocessMarkdownMermaidBlocks(base);
  }, [content, isStreaming]);

  return (
    <div
      className={`academic-markdown max-w-none break-words text-slate-800 dark:text-slate-100 text-[15px] leading-7 ${className}`}
    >
      <ReactMarkdown
        remarkPlugins={[remarkGfm, remarkMath]}
        rehypePlugins={[[rehypeSanitize, katexSafeSchema], [rehypeKatex, { trust: false }]]}
        components={{
          h1({ children }) {
            return (
              <h1 className="text-xl md:text-2xl font-bold tracking-tight text-slate-950 dark:text-white mt-2 mb-4 pb-2.5 border-b border-slate-200 dark:border-slate-800 first:mt-0">
                {children}
              </h1>
            );
          },
          h2({ children }) {
            return (
              <h2 className="text-lg md:text-xl font-bold tracking-tight text-indigo-700 dark:text-indigo-300 mt-7 mb-3 pb-1.5 border-b border-slate-200/80 dark:border-slate-800 flex items-center gap-2 first:mt-0">
                {children}
              </h2>
            );
          },
          h3({ children }) {
            return (
              <h3 className="text-base md:text-[17px] font-semibold text-slate-900 dark:text-slate-100 mt-5 mb-2">
                {children}
              </h3>
            );
          },
          h4({ children }) {
            return (
              <h4 className="text-sm md:text-[15px] font-semibold uppercase tracking-wide text-slate-700 dark:text-slate-300 mt-4 mb-1.5">
                {children}
              </h4>
            );
          },
          p({ children }) {
            return (
              <p className="my-3 leading-7 text-slate-700 dark:text-slate-200">
                {children}
              </p>
            );
          },
          strong({ children }) {
            return (
              <strong className="font-semibold text-slate-950 dark:text-white">
                {children}
              </strong>
            );
          },
          em({ children }) {
            return (
              <em className="italic text-slate-700 dark:text-slate-300">
                {children}
              </em>
            );
          },
          ul({ children }) {
            return (
              <ul className="my-3.5 pl-6 list-disc space-y-1.5 text-slate-700 dark:text-slate-200 marker:text-indigo-500">
                {children}
              </ul>
            );
          },
          ol({ children }) {
            return (
              <ol className="my-3.5 pl-6 list-decimal space-y-2 text-slate-700 dark:text-slate-200 marker:font-semibold marker:text-indigo-600 dark:marker:text-indigo-400">
                {children}
              </ol>
            );
          },
          li({ children }) {
            return <li className="leading-7 pl-1">{children}</li>;
          },
          blockquote({ children }) {
            return (
              <blockquote className="my-4 rounded-r-xl border-l-4 border-indigo-500 bg-indigo-50/70 dark:bg-indigo-950/35 px-4 py-3 text-sm md:text-[15px] text-slate-800 dark:text-slate-200 shadow-sm [&>p]:my-1.5">
                {children}
              </blockquote>
            );
          },
          hr() {
            return <hr className="my-6 border-slate-200 dark:border-slate-800" />;
          },
          a({ href, children }) {
            const safeHref = href && /^https?:\/\//i.test(href) ? href : undefined;
            return (
              <a
                href={safeHref}
                target="_blank"
                rel="noopener noreferrer"
                className="text-indigo-600 dark:text-indigo-400 underline underline-offset-2 hover:text-indigo-500"
              >
                {children}
              </a>
            );
          },
          pre({ children }) {
            return <>{children}</>;
          },
          code({ className: codeClass, children, ...props }) {
            const match = /language-(\w+)/.exec(codeClass || '');
            const lang = match?.[1]?.toLowerCase();
            const rawCode = String(children).replace(/\n$/, '');

            if (lang === 'mermaid') {
              return (
                <MermaidDiagramViewer
                  syntax={rawCode}
                  onSaveRepairedDiagram={onSaveRepairedDiagram}
                />
              );
            }
            if (match || rawCode.includes('\n')) {
              return <CodeBlockWithCopy language={lang} code={rawCode} />;
            }
            return (
              <code
                className="px-1.5 py-0.5 rounded-md bg-slate-100 dark:bg-slate-800 text-indigo-700 dark:text-indigo-300 font-mono text-[0.86em] border border-slate-200/70 dark:border-slate-700/70"
                {...props}
              >
                {children}
              </code>
            );
          },
          table({ children }) {
            return (
              <div className="my-4 overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-700 shadow-sm">
                <table className="min-w-full divide-y divide-slate-200 dark:divide-slate-700 text-sm text-left">
                  {children}
                </table>
              </div>
            );
          },
          thead({ children }) {
            return (
              <thead className="bg-slate-100/90 dark:bg-slate-800/90 text-slate-900 dark:text-slate-100">
                {children}
              </thead>
            );
          },
          tbody({ children }) {
            return (
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800 bg-white dark:bg-slate-900/50">
                {children}
              </tbody>
            );
          },
          tr({ children }) {
            return (
              <tr className="hover:bg-slate-50/80 dark:hover:bg-slate-800/40 transition-colors">
                {children}
              </tr>
            );
          },
          th({ children }) {
            return (
              <th className="px-4 py-2.5 text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-200 border-b border-slate-200 dark:border-slate-700">
                {children}
              </th>
            );
          },
          td({ children }) {
            return (
              <td className="px-4 py-2.5 text-sm text-slate-700 dark:text-slate-200 align-top leading-6">
                {children}
              </td>
            );
          },
        }}
      >
        {normalizedContent}
      </ReactMarkdown>
    </div>
  );
};
