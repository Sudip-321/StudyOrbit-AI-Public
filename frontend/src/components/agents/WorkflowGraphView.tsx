import React, { useState, useRef, useEffect, useCallback } from 'react';
import {
  Cpu,
  BookOpen,
  TrendingUp,
  Calendar,
  RotateCw,
  CheckCircle2,
  FileText,
  GraduationCap,
  HelpCircle,
  Target,
  Flag,
  ZoomIn,
  ZoomOut,
  RotateCcw,
  Maximize2,
  Minimize2,
  Move,
  Scan,
} from 'lucide-react';
import { InteractiveGraphNode, InteractiveGraphEdge } from '../../api/workflows';

const ICON_MAP: Record<string, React.FC<{ className?: string }>> = {
  Cpu,
  BookOpen,
  TrendingUp,
  Calendar,
  RotateCw,
  CheckCircle2,
  FileText,
  GraduationCap,
  HelpCircle,
  Target,
  Flag,
};

interface WorkflowGraphViewProps {
  nodes: InteractiveGraphNode[];
  edges: InteractiveGraphEdge[];
  selectedNodeId: string | null;
  onSelectNode: (nodeId: string) => void;
  workflowStatus: string;
}

const CANVAS_WIDTH = 1220;
const CANVAS_HEIGHT = 990;
const NODE_WIDTH = 230;
const HALF_WIDTH = NODE_WIDTH / 2;

export const WorkflowGraphView: React.FC<WorkflowGraphViewProps> = ({
  nodes,
  edges,
  selectedNodeId,
  onSelectNode,
  workflowStatus,
}) => {
  const containerRef = useRef<HTMLDivElement>(null);

  // Zoom and Pan State
  const [zoom, setZoom] = useState(0.85);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [isPanning, setIsPanning] = useState(false);
  const [startPan, setStartPan] = useState({ x: 0, y: 0 });
  const [isFullscreen, setIsFullscreen] = useState(false);

  const nodeMap = React.useMemo(() => {
    const map = new Map<string, InteractiveGraphNode>();
    nodes.forEach((n) => map.set(n.id, n));
    return map;
  }, [nodes]);

  const handleFitToScreen = useCallback(() => {
    const el = containerRef.current;
    if (!el) {
      setZoom(0.8);
      setPan({ x: 0, y: 0 });
      return;
    }
    const availW = Math.max(320, el.clientWidth - 48);
    const availH = Math.max(420, el.clientHeight - 48);
    const fitScale = Math.min(availW / CANVAS_WIDTH, availH / CANVAS_HEIGHT, 1.0);
    const clampedZoom = Math.max(0.45, Number(fitScale.toFixed(2)));
    const centeredX = Math.max(0, Math.round((el.clientWidth - CANVAS_WIDTH * clampedZoom) / 2));
    setZoom(clampedZoom);
    setPan({ x: centeredX, y: 8 });
  }, []);

  useEffect(() => {
    handleFitToScreen();
  }, [handleFitToScreen, isFullscreen]);

  const handleZoomIn = () => {
    setZoom((prev) => Math.min(1.5, Number((prev + 0.1).toFixed(2))));
  };

  const handleZoomOut = () => {
    setZoom((prev) => Math.max(0.45, Number((prev - 0.1).toFixed(2))));
  };

  const handleResetZoom = () => {
    setZoom(1.0);
    setPan({ x: 0, y: 0 });
  };

  const toggleFullscreen = () => {
    setIsFullscreen((prev) => !prev);
  };

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && isFullscreen) {
        setIsFullscreen(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isFullscreen]);

  const handleMouseDown = (e: React.MouseEvent) => {
    if (e.button !== 0) return;
    const target = e.target as HTMLElement;
    if (target.closest('.agent-node-card') || target.closest('.graph-controls-toolbar')) {
      return;
    }
    setIsPanning(true);
    setStartPan({ x: e.clientX - pan.x, y: e.clientY - pan.y });
  };

  const handleMouseMove = useCallback(
    (e: React.MouseEvent) => {
      if (!isPanning) return;
      setPan({
        x: e.clientX - startPan.x,
        y: e.clientY - startPan.y,
      });
    },
    [isPanning, startPan]
  );

  const handleMouseUp = () => {
    setIsPanning(false);
  };

  return (
    <div
      ref={containerRef}
      onMouseDown={handleMouseDown}
      onMouseMove={handleMouseMove}
      onMouseUp={handleMouseUp}
      onMouseLeave={handleMouseUp}
      className={`relative w-full overflow-hidden bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 select-none transition-all duration-300 ${
        isFullscreen
          ? 'fixed inset-0 z-50 rounded-none h-screen w-screen p-6'
          : 'rounded-2xl p-4 min-h-[620px] h-[640px]'
      }`}
      style={{ cursor: isPanning ? 'grabbing' : 'grab' }}
    >
      {/* Subtle Theme-Aware Background Grid */}
      <div
        className="absolute inset-0 opacity-20 dark:opacity-15 pointer-events-none"
        style={{
          backgroundImage: 'radial-gradient(#6366F1 1.3px, transparent 1.3px)',
          backgroundSize: '24px 24px',
          transform: `translate(${pan.x % 24}px, ${pan.y % 24}px)`,
        }}
      />

      {/* Interactive Zoom / Fit / Fullscreen Controls Toolbar */}
      <div className="graph-controls-toolbar absolute top-4 right-4 z-20 flex items-center gap-1 bg-white/95 dark:bg-slate-900/95 border border-slate-200 dark:border-slate-700 rounded-xl p-1.5 shadow-lg backdrop-blur-md text-xs">
        <button
          type="button"
          onClick={handleZoomIn}
          className="p-1.5 text-slate-600 dark:text-slate-300 hover:text-indigo-600 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800 rounded-lg transition-colors"
          title="Zoom In (+10%)"
        >
          <ZoomIn className="h-4 w-4" />
        </button>

        <span className="font-mono text-[11px] font-bold text-indigo-600 dark:text-indigo-400 px-1.5 min-w-[44px] text-center">
          {Math.round(zoom * 100)}%
        </span>

        <button
          type="button"
          onClick={handleZoomOut}
          className="p-1.5 text-slate-600 dark:text-slate-300 hover:text-indigo-600 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800 rounded-lg transition-colors"
          title="Zoom Out (-10%)"
        >
          <ZoomOut className="h-4 w-4" />
        </button>

        <div className="h-4 w-[1px] bg-slate-200 dark:bg-slate-700 mx-0.5" />

        <button
          type="button"
          onClick={handleFitToScreen}
          className="inline-flex items-center gap-1 px-2 py-1 text-slate-700 dark:text-slate-200 hover:text-indigo-600 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800 rounded-lg transition-colors font-semibold text-[11px]"
          title="Fit Graph to Screen"
        >
          <Scan className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Fit</span>
        </button>

        <button
          type="button"
          onClick={handleResetZoom}
          className="p-1.5 text-slate-600 dark:text-slate-300 hover:text-indigo-600 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800 rounded-lg transition-colors"
          title="Reset Zoom (100%)"
        >
          <RotateCcw className="h-4 w-4" />
        </button>

        <button
          type="button"
          onClick={toggleFullscreen}
          className="p-1.5 text-slate-600 dark:text-slate-300 hover:text-indigo-600 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800 rounded-lg transition-colors"
          title={isFullscreen ? 'Exit Fullscreen (Esc)' : 'Expand Fullscreen'}
        >
          {isFullscreen ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
        </button>
      </div>

      {/* Helper Navigation Hint */}
      <div className="absolute top-4 left-4 z-20 hidden sm:flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white/90 dark:bg-slate-900/90 border border-slate-200 dark:border-slate-700 text-[11px] text-slate-600 dark:text-slate-300 shadow-sm pointer-events-none">
        <Move className="h-3 w-3 text-indigo-500" />
        <span>Drag canvas to pan • Click node to inspect step</span>
      </div>

      {/* Zoomable & Pannable Graph Canvas */}
      <div
        className="relative transition-transform duration-75 origin-top-left"
        style={{
          transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
          width: CANVAS_WIDTH,
          height: CANVAS_HEIGHT,
        }}
      >
        {/* SVG Edges Layer */}
        <svg
          width={CANVAS_WIDTH}
          height={CANVAS_HEIGHT}
          className="absolute inset-0 pointer-events-none overflow-visible"
        >
          <defs>
            <marker
              id="arrow-active"
              viewBox="0 0 10 10"
              refX="8"
              refY="5"
              markerWidth="6.5"
              markerHeight="6.5"
              orient="auto-start-reverse"
            >
              <path d="M 0 1.2 L 10 5 L 0 8.8 z" fill="#4F46E5" />
            </marker>
            <marker
              id="arrow-muted"
              viewBox="0 0 10 10"
              refX="8"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto-start-reverse"
            >
              <path d="M 0 1.2 L 10 5 L 0 8.8 z" fill="#94A3B8" />
            </marker>
            <marker
              id="arrow-conditional"
              viewBox="0 0 10 10"
              refX="8"
              refY="5"
              markerWidth="6.5"
              markerHeight="6.5"
              orient="auto-start-reverse"
            >
              <path d="M 0 1.2 L 10 5 L 0 8.8 z" fill="#D97706" />
            </marker>
          </defs>

          {edges.map((edge) => {
            const source = nodeMap.get(edge.source);
            const target = nodeMap.get(edge.target);
            if (!source || !target) return null;

            const isConditional = Boolean(edge.is_conditional);
            const isCompleted = source.status === 'completed';

            // Connect from bottom/side center of source toward top/side center of target
            const sourceCenterY = source.position.y + 46;
            const targetCenterY = target.position.y + 46;
            const movingDown = targetCenterY >= sourceCenterY;

            const sx = source.position.x + HALF_WIDTH + (isConditional ? -24 : 0);
            const sy = movingDown ? source.position.y + 92 : source.position.y;
            const tx = target.position.x + HALF_WIDTH + (isConditional ? -24 : 0);
            const ty = movingDown ? target.position.y - 4 : target.position.y + 96;

            const strokeColor = isConditional
              ? '#D97706'
              : isCompleted
              ? '#4F46E5'
              : '#94A3B8';

            const dx = tx - sx;
            const dy = ty - sy;
            const curveOffset = Math.max(36, Math.abs(dy) * 0.45);
            const c1x = sx + dx * 0.15;
            const c1y = movingDown ? sy + curveOffset : sy - curveOffset;
            const c2x = tx - dx * 0.15;
            const c2y = movingDown ? ty - curveOffset : ty + curveOffset;

            const d = `M ${sx} ${sy} C ${c1x} ${c1y}, ${c2x} ${c2y}, ${tx} ${ty}`;
            const midX = (sx + tx) / 2 + (isConditional ? -34 : 0);
            const midY = (sy + ty) / 2;
            const labelText = edge.label || '';
            const pillW = Math.max(54, labelText.length * 6.5 + 14);

            return (
              <g key={edge.id}>
                <path
                  d={d}
                  fill="none"
                  stroke={strokeColor}
                  strokeWidth={isConditional ? 2.2 : isCompleted ? 2.5 : 1.75}
                  strokeDasharray={isConditional ? '6,4' : edge.animated ? '5,4' : undefined}
                  markerEnd={
                    isConditional
                      ? 'url(#arrow-conditional)'
                      : isCompleted
                      ? 'url(#arrow-active)'
                      : 'url(#arrow-muted)'
                  }
                  opacity={isCompleted || isConditional ? 0.95 : 0.65}
                />
                {labelText && (
                  <g transform={`translate(${midX}, ${midY})`}>
                    <rect
                      x={-pillW / 2}
                      y={-10}
                      width={pillW}
                      height={18}
                      rx={6}
                      className="fill-white/95 dark:fill-slate-900/95 stroke-slate-200 dark:stroke-slate-700"
                      strokeWidth={1}
                    />
                    <text
                      x={0}
                      y={2}
                      fill={isConditional ? '#B45309' : isCompleted ? '#4338CA' : '#475569'}
                      fontSize="9.5"
                      fontWeight={600}
                      textAnchor="middle"
                      className="font-mono uppercase tracking-wide dark:fill-slate-300"
                    >
                      {labelText}
                    </text>
                  </g>
                )}
              </g>
            );
          })}
        </svg>

        {/* Agent Node Cards (230px wide, untruncated labels, full Light/Dark SaaS parity) */}
        <div className="relative" style={{ width: CANVAS_WIDTH, height: CANVAS_HEIGHT }}>
          {nodes.map((node) => {
            const IconComponent = ICON_MAP[node.icon] || Cpu;
            const isSelected = selectedNodeId === node.id;
            const isCompleted = node.status === 'completed';
            const isRunning = node.status === 'running';

            let borderClass =
              'border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-200 shadow-sm';

            if (isSelected) {
              borderClass =
                'border-indigo-500 bg-indigo-50/90 dark:bg-indigo-950/85 text-slate-900 dark:text-white shadow-lg ring-2 ring-indigo-500/40';
            } else if (isCompleted) {
              borderClass =
                'border-emerald-500/70 bg-white dark:bg-slate-900 text-slate-900 dark:text-emerald-200 shadow-md shadow-emerald-500/10';
            } else if (isRunning) {
              borderClass =
                'border-amber-500 bg-amber-50 dark:bg-amber-950/70 text-amber-900 dark:text-amber-200 animate-pulse ring-2 ring-amber-400/40';
            }

            return (
              <div
                key={node.id}
                onClick={() => onSelectNode(node.id)}
                style={{
                  left: `${node.position.x}px`,
                  top: `${node.position.y}px`,
                  position: 'absolute',
                  width: `${NODE_WIDTH}px`,
                }}
                className={`agent-node-card cursor-pointer rounded-xl border p-3.5 transition-all duration-150 hover:shadow-lg hover:border-indigo-500 z-10 ${borderClass}`}
              >
                <div className="flex items-start justify-between gap-2 mb-2">
                  <div className="flex items-start gap-2.5 min-w-0">
                    <div
                      className={`p-1.5 rounded-lg shrink-0 mt-0.5 ${
                        isCompleted
                          ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400'
                          : isRunning
                          ? 'bg-amber-500/15 text-amber-600 dark:text-amber-400'
                          : 'bg-indigo-500/15 text-indigo-600 dark:text-indigo-400'
                      }`}
                    >
                      <IconComponent className="w-4 h-4" />
                    </div>
                    <span className="text-xs font-bold leading-snug break-words text-slate-900 dark:text-slate-100">
                      {node.label}
                    </span>
                  </div>
                  {isCompleted && (
                    <CheckCircle2 className="w-4 h-4 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5" />
                  )}
                </div>

                <div className="flex items-center justify-between text-[11px] text-slate-500 dark:text-slate-400 mt-2 border-t border-slate-100 dark:border-slate-800 pt-2">
                  <span className="capitalize font-mono text-[10px] font-semibold">
                    {node.status === 'idle' ? 'Ready' : node.status}
                  </span>
                  {node.duration_ms > 0 ? (
                    <span className="text-[10px] font-mono text-indigo-600 dark:text-indigo-400 font-bold">
                      {node.duration_ms}ms
                    </span>
                  ) : (
                    <span className="text-[10px] font-mono text-slate-400">—</span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Bottom Workflow Status Overlay */}
      <div className="absolute bottom-4 right-4 z-20 flex items-center gap-2.5 bg-white/95 dark:bg-slate-900/95 border border-slate-200 dark:border-slate-700 rounded-xl px-3.5 py-2 text-xs backdrop-blur-md shadow-md pointer-events-none">
        <span className="text-slate-500 dark:text-slate-400 font-medium">Graph Run State:</span>
        <span
          className={`font-semibold capitalize px-2.5 py-0.5 rounded-full ${
            workflowStatus === 'completed'
              ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-500/30'
              : workflowStatus === 'running'
              ? 'bg-amber-500/15 text-amber-700 dark:text-amber-300 border border-amber-500/30 animate-pulse'
              : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border border-slate-200 dark:border-slate-700'
          }`}
        >
          {workflowStatus}
        </span>
      </div>
    </div>
  );
};
