import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Network,
  ZoomIn,
  ZoomOut,
  RotateCcw,
  Maximize2,
  Minimize2,
  Scan,
  Search,
  Sparkles,
  GitBranch,
  Plus,
  CheckCircle2,
  XCircle,
  Trash2,
  FileText,
  Brain,
  Award,
  Mic,
  Layers,
  Calendar,
  FileDown,
  ListTree,
  RefreshCw,
  AlertTriangle,
} from 'lucide-react';
import { Card, CardDescription, CardHeader, CardTitle } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { useToast } from '../context/ToastContext';
import {
  downloadProtectedPdf,
  knowledgeGraphApi,
  KnowledgeGraphData,
  KnowledgeGraphNode,
  KnowledgeGraphNodeDetails,
  LearningPathData,
} from '../api/phase10';
import type { NavPageId } from '../components/layout/CollapsibleSidebar';

interface KnowledgeGraphPageProps {
  onNavigate?: (page: NavPageId) => void;
}

const NODE_COLORS: Record<string, string> = {
  subject: 'border-indigo-500 bg-indigo-50/90 dark:bg-indigo-950/60 text-indigo-900 dark:text-indigo-100',
  unit: 'border-violet-400 bg-violet-50/90 dark:bg-violet-950/50 text-violet-900 dark:text-violet-100',
  chapter: 'border-violet-400 bg-violet-50/90 dark:bg-violet-950/50 text-violet-900 dark:text-violet-100',
  topic: 'border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-900 dark:text-white',
  concept: 'border-cyan-400 bg-cyan-50/90 dark:bg-cyan-950/50 text-cyan-900 dark:text-cyan-100',
  formula: 'border-teal-400 bg-teal-50/90 dark:bg-teal-950/50 text-teal-900 dark:text-teal-100',
  academic_resource: 'border-emerald-400 bg-emerald-50/90 dark:bg-emerald-950/40 text-emerald-900 dark:text-emerald-100',
};

export const KnowledgeGraphPage: React.FC<KnowledgeGraphPageProps> = ({ onNavigate }) => {
  const { showToast } = useToast();
  const [activeTab, setActiveTab] = useState<'graph' | 'learning-path' | 'review'>('graph');
  const [viewMode, setViewMode] = useState<'canvas' | 'tree'>('canvas');
  const [graph, setGraph] = useState<KnowledgeGraphData | null>(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);

  // Filters & Canvas Controls
  const [subjectFilter, setSubjectFilter] = useState<string>('');
  const [relFilter, setRelFilter] = useState<string>('');
  const [searchQuery, setSearchQuery] = useState('');
  const [centerNodeId, setCenterNodeId] = useState<number | undefined>(undefined);
  const [collapsedNodes, setCollapsedNodes] = useState<Set<number>>(new Set());

  const [selectedNodeId, setSelectedNodeId] = useState<number | null>(null);
  const [nodeDetails, setNodeDetails] = useState<KnowledgeGraphNodeDetails | null>(null);
  const [loadingDetails, setLoadingDetails] = useState(false);

  // Zoom / Pan / Fullscreen
  const [zoom, setZoom] = useState(0.9);
  const [pan, setPan] = useState({ x: 20, y: 20 });
  const [isPanning, setIsPanning] = useState(false);
  const [startPan, setStartPan] = useState({ x: 0, y: 0 });
  const [isFullscreen, setIsFullscreen] = useState(false);

  // Personal Node & Relationship Creation
  const [showAddConnModal, setShowAddConnModal] = useState(false);
  const [newSourceId, setNewSourceId] = useState<string>('');
  const [newTargetId, setNewTargetId] = useState<string>('');
  const [newRelType, setNewRelType] = useState<string>('prerequisite_of');
  const [newRelRationale, setNewRelRationale] = useState<string>('');
  const [newConceptTitle, setNewConceptTitle] = useState<string>('');
  const [newConceptType, setNewConceptType] = useState<'concept' | 'formula' | 'chapter'>('concept');
  const [savingEdit, setSavingEdit] = useState(false);

  // Learning Path
  const [learningPath, setLearningPath] = useState<LearningPathData | null>(null);
  const [pathSubjectId, setPathSubjectId] = useState<string>('');
  const [pathTargetTopicId, setPathTargetTopicId] = useState<string>('');
  const [includeCompleted, setIncludeCompleted] = useState(false);
  const [generatingPath, setGeneratingPath] = useState(false);

  const loadGraph = useCallback(async () => {
    setLoading(true);
    try {
      const data = await knowledgeGraphApi.getGraph({
        subject_id: subjectFilter ? Number(subjectFilter) : undefined,
        relationship_type: relFilter || undefined,
        search: searchQuery.trim() || undefined,
        center_node_id: centerNodeId,
        max_nodes: 75,
      });
      setGraph(data);
      if (data.nodes.length > 0 && selectedNodeId === null) {
        const firstTopic = data.nodes.find((n) => n.node_type === 'topic') || data.nodes[0];
        setSelectedNodeId(firstTopic.id);
      }
    } catch (err: any) {
      showToast('error', 'Graph Load Failed', err?.message || 'Unable to load Knowledge Graph.');
    } finally {
      setLoading(false);
    }
  }, [subjectFilter, relFilter, searchQuery, centerNodeId]);

  useEffect(() => {
    void loadGraph();
  }, [loadGraph]);

  useEffect(() => {
    if (selectedNodeId === null) {
      setNodeDetails(null);
      return;
    }
    let mounted = true;
    setLoadingDetails(true);
    knowledgeGraphApi
      .getNodeDetails(selectedNodeId)
      .then((d) => {
        if (mounted) setNodeDetails(d);
      })
      .catch(() => {
        if (mounted) setNodeDetails(null);
      })
      .finally(() => {
        if (mounted) setLoadingDetails(false);
      });
    return () => {
      mounted = false;
    };
  }, [selectedNodeId]);

  // Progressive visibility respecting collapsed subtrees
  const visibleData = useMemo(() => {
    if (!graph) return { nodes: [], rels: [] };
    const hidden = new Set<number>();
    collapsedNodes.forEach((cid) => {
      graph.relationships.forEach((r) => {
        if (r.source_node_id === cid && r.relationship_type === 'contains') {
          hidden.add(r.target_node_id);
        }
      });
    });
    const nodes = graph.nodes.filter((n) => !hidden.has(n.id));
    const nodeIds = new Set(nodes.map((n) => n.id));
    const rels = graph.relationships.filter(
      (r) => nodeIds.has(r.source_node_id) && nodeIds.has(r.target_node_id)
    );
    return { nodes, rels };
  }, [graph, collapsedNodes]);

  // Deterministic hierarchical layout coordinates by node_type tier
  const nodePositions = useMemo(() => {
    const pos = new Map<number, { x: number; y: number }>();
    const tiers: Record<string, KnowledgeGraphNode[]> = {
      subject: [],
      unit: [],
      topic: [],
      other: [],
    };
    visibleData.nodes.forEach((n) => {
      if (n.node_type === 'subject') tiers.subject.push(n);
      else if (n.node_type === 'unit' || n.node_type === 'chapter') tiers.unit.push(n);
      else if (n.node_type === 'topic') tiers.topic.push(n);
      else tiers.other.push(n);
    });

    const placeRow = (items: KnowledgeGraphNode[], y: number) => {
      const colCount = Math.max(1, Math.min(5, items.length));
      items.forEach((n, idx) => {
        const row = Math.floor(idx / colCount);
        const col = idx % colCount;
        pos.set(n.id, { x: 48 + col * 245, y: y + row * 120 });
      });
    };
    placeRow(tiers.subject, 36);
    const unitY = tiers.subject.length ? 36 + Math.ceil(tiers.subject.length / 5) * 130 : 36;
    placeRow(tiers.unit, unitY);
    const topicY = unitY + Math.max(1, Math.ceil(tiers.unit.length / 5)) * 135;
    placeRow(tiers.topic, topicY);
    const otherY = topicY + Math.max(1, Math.ceil(tiers.topic.length / 5)) * 140;
    placeRow(tiers.other, otherY);

    return pos;
  }, [visibleData.nodes]);

  const handleGenerateAiSuggestions = async (regenerate = false) => {
    setGenerating(true);
    try {
      const res = await knowledgeGraphApi.generateGraph({
        subject_id: subjectFilter ? Number(subjectFilter) : null,
        include_ai_suggestions: true,
        regenerate_suggestions: regenerate,
      });
      showToast(
        'success',
        'Knowledge Graph Updated',
        `Synchronized syllabus (${res.nodes_created} nodes, ${res.ai_suggestions_created} AI suggestion(s) pending review).`
      );
      await loadGraph();
    } catch (err: any) {
      showToast('error', 'Generation Failed', err?.message || 'Could not update knowledge graph.');
    } finally {
      setGenerating(false);
    }
  };

  const handleReviewRel = async (relId: number, decision: 'approve' | 'reject') => {
    try {
      await knowledgeGraphApi.reviewRelationship(relId, { decision });
      showToast(
        'success',
        decision === 'approve' ? 'Relationship Approved' : 'Suggestion Rejected',
        decision === 'approve'
          ? 'Validated and promoted to active Knowledge Graph.'
          : 'Suggestion removed from active view.'
      );
      await loadGraph();
      if (selectedNodeId) {
        const d = await knowledgeGraphApi.getNodeDetails(selectedNodeId);
        setNodeDetails(d);
      }
    } catch (err: any) {
      showToast('error', 'Review Rejected', err?.message || 'Relationship update failed.');
    }
  };

  const handleDeleteRel = async (relId: number) => {
    try {
      await knowledgeGraphApi.deleteRelationship(relId);
      showToast('info', 'Connection Removed', 'Personal graph connection deleted.');
      await loadGraph();
      if (selectedNodeId) {
        const d = await knowledgeGraphApi.getNodeDetails(selectedNodeId);
        setNodeDetails(d);
      }
    } catch (err: any) {
      showToast('error', 'Delete Restricted', err?.message || 'Confirmed syllabus edges are protected.');
    }
  };

  const handleCreatePersonalConnection = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingEdit(true);
    try {
      if (newConceptTitle.trim()) {
        await knowledgeGraphApi.createPersonalNode({
          node_type: newConceptType,
          title: newConceptTitle.trim(),
          subject_id: subjectFilter ? Number(subjectFilter) : selectedNodeId ? nodeDetails?.node.subject_id : null,
          connect_to_node_id: newTargetId ? Number(newTargetId) : selectedNodeId,
          relationship_type: newRelType,
        });
        showToast('success', 'Concept Added', `Added '${newConceptTitle.trim()}' to your graph.`);
      } else if (newSourceId && newTargetId) {
        await knowledgeGraphApi.createRelationship({
          source_node_id: Number(newSourceId),
          target_node_id: Number(newTargetId),
          relationship_type: newRelType,
          rationale: newRelRationale.trim() || undefined,
        });
        showToast('success', 'Relationship Added', 'Validated and saved personal connection.');
      }
      setShowAddConnModal(false);
      setNewConceptTitle('');
      setNewRelRationale('');
      await loadGraph();
    } catch (err: any) {
      showToast('error', 'Validation Rejected', err?.message || 'Invalid or cyclic prerequisite edge.');
    } finally {
      setSavingEdit(false);
    }
  };

  const handleGeneratePath = async () => {
    setGeneratingPath(true);
    try {
      const p = await knowledgeGraphApi.generateLearningPath({
        subject_id: pathSubjectId ? Number(pathSubjectId) : undefined,
        target_topic_id: pathTargetTopicId ? Number(pathTargetTopicId) : undefined,
        include_completed: includeCompleted,
        include_approved_ai_suggestions: true,
      });
      setLearningPath(p);
      showToast('success', 'Learning Path Ready', `Ordered ${p.steps.length} curriculum step(s) deterministically.`);
    } catch (err: any) {
      showToast('error', 'Learning Path Error', err?.message || 'Unable to generate learning path.');
    } finally {
      setGeneratingPath(false);
    }
  };

  const handleSuggestToPlanner = async () => {
    if (!learningPath) return;
    try {
      const res = await knowledgeGraphApi.suggestPathToPlanner(learningPath.id);
      showToast('success', 'Queued for Planner Review', res.message);
      setLearningPath((prev) => (prev ? { ...prev, status: 'suggested_to_planner', linked_study_plan_id: res.study_plan_id } : prev));
    } catch (err: any) {
      showToast('error', 'Planner Suggestion Failed', err?.message || 'Could not queue schedule proposal.');
    }
  };

  const handleExportPdf = async (type: 'concept_map' | 'learning_path') => {
    try {
      const res = await knowledgeGraphApi.exportPdf(type, type === 'learning_path' ? learningPath?.id : undefined);
      await downloadProtectedPdf(res.download_url, res.filename);
      showToast('success', 'PDF Exported', `Downloaded ${res.filename}`);
    } catch (err: any) {
      showToast('error', 'Export Failed', err?.message || 'Could not generate PDF export.');
    }
  };

  const jumpWithTopicContext = (targetPage: NavPageId, node?: KnowledgeGraphNode) => {
    if (node) {
      try {
        localStorage.setItem(
          'studyorbit_topic_action_context',
          JSON.stringify({
            subject_id: node.subject_id,
            topic_id: node.topic_id,
            title: node.title,
            source: 'knowledge_graph',
          })
        );
      } catch {
        // ignore
      }
    }
    if (onNavigate) onNavigate(targetPage);
  };

  const pendingSuggestions = useMemo(
    () => (graph?.relationships || []).filter((r) => r.verification_status === 'pending_review'),
    [graph?.relationships]
  );

  const topicNodesOnly = useMemo(
    () => (graph?.nodes || []).filter((n) => n.node_type === 'topic' && n.topic_id),
    [graph?.nodes]
  );

  return (
    <div className="space-y-6 animate-in fade-in duration-300">
      {/* Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <h1 className="font-heading text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white flex items-center gap-2.5">
            <Network className="h-7 w-7 text-indigo-600 dark:text-indigo-400" />
            Academic Knowledge Graph
          </h1>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
            Explore confirmed curriculum concepts, validated prerequisite chains, learning evidence, and prerequisite-ordered study paths.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => handleGenerateAiSuggestions(false)}
            isLoading={generating}
            className="gap-1.5"
          >
            <Sparkles className="h-3.5 w-3.5 text-indigo-500" />
            Suggest Concept Links
          </Button>
          <Button variant="outline" size="sm" onClick={() => setShowAddConnModal(true)} className="gap-1.5">
            <Plus className="h-3.5 w-3.5" />
            Add Connection
          </Button>
          <Button variant="primary" size="sm" onClick={() => handleExportPdf('concept_map')} className="gap-1.5">
            <FileDown className="h-3.5 w-3.5" />
            Export Concept Map PDF
          </Button>
        </div>
      </div>

      {/* Mode Tabs */}
      <div className="flex flex-wrap items-center gap-2 border-b border-slate-200 dark:border-slate-800 pb-3">
        {[
          { id: 'graph', label: 'Interactive Knowledge Graph', icon: Network },
          { id: 'learning-path', label: 'Intelligent Learning Path', icon: GitBranch },
          {
            id: 'review',
            label: `Relationship Review${pendingSuggestions.length > 0 ? ` (${pendingSuggestions.length})` : ''}`,
            icon: CheckCircle2,
          },
        ].map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id as any)}
              className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-bold transition-all ${
                active
                  ? 'bg-indigo-600 text-white shadow-md shadow-indigo-500/20'
                  : 'bg-slate-100 dark:bg-slate-800/70 text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-800'
              }`}
            >
              <Icon className="h-4 w-4" />
              {tab.label}
            </button>
          );
        })}
      </div>

      {activeTab === 'graph' && (
        <div className="space-y-4">
          {/* Filter Toolbar */}
          <Card className="p-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 items-center">
              <div className="relative lg:col-span-2">
                <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search topics, concepts, formulas..."
                  className="w-full pl-9 pr-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-900 dark:text-white"
                />
              </div>

              <select
                value={subjectFilter}
                onChange={(e) => {
                  setSubjectFilter(e.target.value);
                  setCenterNodeId(undefined);
                }}
                aria-label="Filter by subject"
                className="text-xs rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-slate-800 dark:text-slate-200"
              >
                <option value="">All Subjects</option>
                {(graph?.subjects_available || []).map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.code}: {s.name}
                  </option>
                ))}
              </select>

              <select
                value={relFilter}
                onChange={(e) => setRelFilter(e.target.value)}
                aria-label="Filter by relationship type"
                className="text-xs rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-slate-800 dark:text-slate-200"
              >
                <option value="">All Relationships</option>
                <option value="prerequisite_of">Prerequisite Of</option>
                <option value="builds_upon">Builds Upon</option>
                <option value="related_to">Related To</option>
                <option value="applies_to">Applies To</option>
                <option value="explained_by">Explained By</option>
                <option value="supported_by_document">Supported by Document</option>
                <option value="contains">Curriculum Hierarchy</option>
              </select>

              <div className="flex items-center justify-end gap-1.5">
                <Button
                  variant={viewMode === 'canvas' ? 'primary' : 'outline'}
                  size="sm"
                  onClick={() => setViewMode('canvas')}
                >
                  Graph
                </Button>
                <Button
                  variant={viewMode === 'tree' ? 'primary' : 'outline'}
                  size="sm"
                  onClick={() => setViewMode('tree')}
                  className="gap-1"
                >
                  <ListTree className="h-3.5 w-3.5" />
                  Tree View
                </Button>
              </div>
            </div>
          </Card>

          {graph?.empty_state_message ? (
            <Card className="p-8 text-center space-y-3 border-dashed">
              <Network className="h-10 w-10 text-indigo-400 mx-auto" />
              <h3 className="font-heading font-bold text-base text-slate-900 dark:text-white">
                No Confirmed Curriculum Nodes Yet
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400 max-w-md mx-auto">
                {graph.empty_state_message}
              </p>
              {onNavigate && (
                <Button variant="primary" size="sm" onClick={() => onNavigate('subjects')}>
                  Go to My Subjects
                </Button>
              )}
            </Card>
          ) : (
            <div className="grid grid-cols-1 xl:grid-cols-3 gap-5 items-start">
              {/* Interactive Canvas or Accessible Tree */}
              <div className="xl:col-span-2">
                {viewMode === 'canvas' ? (
                  <Card
                    className={`relative overflow-hidden border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-[#0B1120] ${
                      isFullscreen ? 'fixed inset-4 z-50' : 'h-[580px]'
                    }`}
                  >
                    {/* Canvas Controls Toolbar */}
                    <div className="absolute top-3 left-3 right-3 z-20 flex flex-wrap items-center justify-between gap-2 pointer-events-none">
                      <div className="flex items-center gap-1.5 bg-white/95 dark:bg-slate-900/95 border border-slate-200 dark:border-slate-800 rounded-xl p-1 shadow-sm pointer-events-auto">
                        <button
                          type="button"
                          onClick={() => setZoom((z) => Math.min(1.5, Number((z + 0.1).toFixed(2))))}
                          aria-label="Zoom in"
                          className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-200"
                        >
                          <ZoomIn className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => setZoom((z) => Math.max(0.45, Number((z - 0.1).toFixed(2))))}
                          aria-label="Zoom out"
                          className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-200"
                        >
                          <ZoomOut className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setZoom(0.85);
                            setPan({ x: 16, y: 16 });
                          }}
                          aria-label="Fit to screen"
                          className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-200"
                        >
                          <Scan className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setZoom(0.9);
                            setPan({ x: 20, y: 20 });
                            setCenterNodeId(undefined);
                            setCollapsedNodes(new Set());
                          }}
                          aria-label="Reset view"
                          className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-200"
                        >
                          <RotateCcw className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => setIsFullscreen((f) => !f)}
                          aria-label="Toggle fullscreen"
                          className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-200"
                        >
                          {isFullscreen ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
                        </button>
                      </div>

                      <div className="flex flex-wrap items-center gap-1.5 bg-white/95 dark:bg-slate-900/95 border border-slate-200 dark:border-slate-800 rounded-xl px-2.5 py-1.5 text-[10px] font-semibold text-slate-600 dark:text-slate-300 shadow-sm pointer-events-auto">
                        <span>{visibleData.nodes.length} nodes</span>
                        <span>•</span>
                        <span>Solid: Confirmed Prerequisite</span>
                        <span>•</span>
                        <span>Dashed: AI Suggestion</span>
                      </div>
                    </div>

                    {/* Draggable Pan/Zoom Viewport */}
                    <div
                      className="w-full h-full cursor-grab active:cursor-grabbing select-none"
                      onMouseDown={(e) => {
                        if ((e.target as HTMLElement).closest('.kg-node-card')) return;
                        setIsPanning(true);
                        setStartPan({ x: e.clientX - pan.x, y: e.clientY - pan.y });
                      }}
                      onMouseMove={(e) => {
                        if (!isPanning) return;
                        setPan({ x: e.clientX - startPan.x, y: e.clientY - startPan.y });
                      }}
                      onMouseUp={() => setIsPanning(false)}
                      onMouseLeave={() => setIsPanning(false)}
                    >
                      <div
                        style={{
                          transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
                          transformOrigin: '0 0',
                          width: '1320px',
                          height: '960px',
                          position: 'relative',
                        }}
                      >
                        <svg className="absolute inset-0 w-full h-full pointer-events-none">
                          <defs>
                            <marker id="kg-arrow" markerWidth="8" markerHeight="8" refX="7" refY="3.5" orient="auto">
                              <polygon points="0 0, 8 3.5, 0 7" fill="#6366f1" />
                            </marker>
                            <marker id="kg-arrow-ai" markerWidth="8" markerHeight="8" refX="7" refY="3.5" orient="auto">
                              <polygon points="0 0, 8 3.5, 0 7" fill="#f59e0b" />
                            </marker>
                          </defs>
                          {visibleData.rels.map((rel) => {
                            const p1 = nodePositions.get(rel.source_node_id);
                            const p2 = nodePositions.get(rel.target_node_id);
                            if (!p1 || !p2) return null;
                            const isAi = rel.origin === 'ai_suggested';
                            const isPrereq =
                              rel.relationship_type === 'prerequisite_of' ||
                              rel.relationship_type === 'builds_upon';
                            return (
                              <line
                                key={rel.id}
                                x1={p1.x + 105}
                                y1={p1.y + 38}
                                x2={p2.x + 105}
                                y2={p2.y + 38}
                                stroke={isAi ? '#f59e0b' : isPrereq ? '#6366f1' : '#94a3b8'}
                                strokeWidth={isPrereq ? 2.2 : 1.4}
                                strokeDasharray={isAi ? '6 4' : undefined}
                                markerEnd={isPrereq ? (isAi ? 'url(#kg-arrow-ai)' : 'url(#kg-arrow)') : undefined}
                                opacity={0.8}
                              />
                            );
                          })}
                        </svg>

                        {visibleData.nodes.map((node) => {
                          const coords = nodePositions.get(node.id) || { x: 40, y: 40 };
                          const isSelected = selectedNodeId === node.id;
                          return (
                            <button
                              key={node.id}
                              type="button"
                              onClick={() => setSelectedNodeId(node.id)}
                              style={{ left: `${coords.x}px`, top: `${coords.y}px`, width: '215px' }}
                              className={`kg-node-card absolute text-left p-2.5 rounded-xl border-2 shadow-sm transition-all ${
                                NODE_COLORS[node.node_type] || NODE_COLORS.topic
                              } ${isSelected ? 'ring-2 ring-indigo-500 ring-offset-2 dark:ring-offset-slate-950 scale-[1.02] z-10' : 'hover:shadow-md'}`}
                            >
                              <div className="flex items-center justify-between gap-1 text-[10px] font-bold uppercase tracking-wider opacity-75">
                                <span>{node.node_type.replace('_', ' ')}</span>
                                {node.learning_state && (
                                  <span className="truncate max-w-[100px]">{node.learning_state}</span>
                                )}
                              </div>
                              <p className="text-xs font-bold mt-1 line-clamp-2">{node.title}</p>
                              <div className="flex items-center justify-between mt-1.5 text-[10px] opacity-75">
                                <span>
                                  {node.estimated_mastery_percent !== null && node.estimated_mastery_percent !== undefined
                                    ? `${node.estimated_mastery_percent}% est.`
                                    : node.origin === 'ai_suggested'
                                    ? 'AI link'
                                    : node.subject_code || 'Curriculum'}
                                </span>
                                {(node.node_type === 'subject' || node.node_type === 'unit') && (
                                  <span
                                    onClick={(ev) => {
                                      ev.stopPropagation();
                                      setCollapsedNodes((prev) => {
                                        const nxt = new Set(prev);
                                        if (nxt.has(node.id)) nxt.delete(node.id);
                                        else nxt.add(node.id);
                                        return nxt;
                                      });
                                    }}
                                    className="underline cursor-pointer"
                                  >
                                    {collapsedNodes.has(node.id) ? 'Expand' : 'Collapse'}
                                  </span>
                                )}
                              </div>
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  </Card>
                ) : (
                  /* Accessible Tree / List Alternative */
                  <Card className="p-4 space-y-2 max-h-[580px] overflow-y-auto">
                    {visibleData.nodes.map((node) => (
                      <button
                        key={node.id}
                        type="button"
                        onClick={() => setSelectedNodeId(node.id)}
                        className={`w-full text-left p-3 rounded-xl border flex items-center justify-between gap-3 transition-colors ${
                          selectedNodeId === node.id
                            ? 'border-indigo-500 bg-indigo-50/70 dark:bg-indigo-950/40'
                            : 'border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-900'
                        }`}
                      >
                        <div className="min-w-0">
                          <div className="flex items-center gap-2">
                            <Badge variant="outline" size="sm">{node.node_type}</Badge>
                            <span className="text-xs font-bold text-slate-900 dark:text-white truncate">
                              {node.title}
                            </span>
                          </div>
                          <p className="text-[11px] text-slate-500 mt-0.5 truncate">
                            {node.subject_code ? `${node.subject_code} • ` : ''}
                            Origin: {node.origin.replace('_', ' ')}
                          </p>
                        </div>
                        <span className="text-xs font-semibold text-indigo-600 dark:text-indigo-400 shrink-0">
                          {node.learning_state || node.verification_status}
                        </span>
                      </button>
                    ))}
                  </Card>
                )}
              </div>

              {/* Right Node Details & Actions Panel (Module 6) */}
              <Card className="p-5 space-y-4">
                {loadingDetails || loading ? (
                  <p className="text-xs text-slate-400 py-8 text-center">Loading topic details...</p>
                ) : nodeDetails ? (
                  <>
                    <div className="space-y-1">
                      <div className="flex items-center justify-between gap-2">
                        <Badge variant="outline" size="sm">
                          {nodeDetails.node.node_type.replace('_', ' ')}
                        </Badge>
                        <Badge
                          variant={
                            nodeDetails.node.origin === 'confirmed_syllabus' ? 'success' : 'secondary'
                          }
                          size="sm"
                        >
                          {nodeDetails.node.origin.replace('_', ' ')}
                        </Badge>
                      </div>
                      <h3 className="font-heading text-lg font-extrabold text-slate-900 dark:text-white pt-1">
                        {nodeDetails.node.title}
                      </h3>
                      {nodeDetails.node.subject_name && (
                        <p className="text-xs text-indigo-600 dark:text-indigo-400 font-semibold">
                          {nodeDetails.node.subject_code}: {nodeDetails.node.subject_name}
                        </p>
                      )}
                      {nodeDetails.node.description && (
                        <p className="text-xs text-slate-600 dark:text-slate-300 pt-1">
                          {nodeDetails.node.description}
                        </p>
                      )}
                    </div>

                    {/* Digital Learning Twin Evidence (Honest, Zero Fake Mastery) */}
                    {nodeDetails.learning_evidence && (
                      <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800 space-y-1.5 text-xs">
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-slate-700 dark:text-slate-200">
                            Learning Evidence
                          </span>
                          <Badge variant="outline" size="sm">
                            {nodeDetails.learning_evidence.evidence_confidence}
                          </Badge>
                        </div>
                        <p className="text-slate-600 dark:text-slate-300">
                          State: <strong>{nodeDetails.learning_evidence.learning_state}</strong>
                          {nodeDetails.learning_evidence.estimated_mastery_percent !== null &&
                          nodeDetails.learning_evidence.estimated_mastery_percent !== undefined
                            ? ` • Mastery est.: ${nodeDetails.learning_evidence.estimated_mastery_percent}%`
                            : ' • Insufficient evidence for numeric mastery'}
                        </p>
                        <p className="text-[11px] text-slate-500">
                          {nodeDetails.learning_evidence.evidence_reason}
                        </p>
                      </div>
                    )}

                    {/* Prerequisites & Related */}
                    <div className="space-y-2 text-xs">
                      <div>
                        <span className="font-bold text-slate-500 uppercase text-[10px]">
                          Prerequisite Concepts ({nodeDetails.prerequisites.length})
                        </span>
                        <div className="flex flex-wrap gap-1.5 mt-1">
                          {nodeDetails.prerequisites.length === 0 ? (
                            <span className="text-slate-400">None declared</span>
                          ) : (
                            nodeDetails.prerequisites.map((pr) => (
                              <button
                                key={pr.id}
                                type="button"
                                onClick={() => setSelectedNodeId(pr.id)}
                                className="px-2 py-1 rounded-lg bg-indigo-50 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-300 font-semibold hover:underline"
                              >
                                {pr.title}
                              </button>
                            ))
                          )}
                        </div>
                      </div>

                      <div>
                        <span className="font-bold text-slate-500 uppercase text-[10px]">
                          Related & Unlocks ({nodeDetails.related_concepts.length + nodeDetails.unlocks.length})
                        </span>
                        <div className="flex flex-wrap gap-1.5 mt-1">
                          {[...nodeDetails.unlocks, ...nodeDetails.related_concepts].map((rc) => (
                            <button
                              key={rc.id}
                              type="button"
                              onClick={() => setSelectedNodeId(rc.id)}
                              className="px-2 py-1 rounded-lg bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-200 font-medium hover:underline"
                            >
                              {rc.title}
                            </button>
                          ))}
                        </div>
                      </div>

                      <div>
                        <span className="font-bold text-slate-500 uppercase text-[10px]">
                          Academic Documents ({nodeDetails.relevant_documents.length})
                        </span>
                        {nodeDetails.relevant_documents.length === 0 ? (
                          <p className="text-slate-400 mt-0.5">No uploaded documents linked to this subject.</p>
                        ) : (
                          <ul className="mt-1 space-y-1">
                            {nodeDetails.relevant_documents.map((doc) => (
                              <li key={doc.id} className="text-slate-600 dark:text-slate-300 truncate">
                                • {doc.filename} ({doc.file_type.toUpperCase()})
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>
                    </div>

                    {/* Action Shortcuts (Reusing Phase 6/7/8/9 Modules) */}
                    <div className="pt-2 border-t border-slate-200 dark:border-slate-800 space-y-2">
                      <span className="text-[10px] font-bold uppercase text-slate-400">
                        Study & Practice Actions
                      </span>
                      <div className="grid grid-cols-2 gap-2">
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => jumpWithTopicContext('tutor', nodeDetails.node)}
                          className="justify-start gap-1.5 text-[11px]"
                        >
                          <Brain className="h-3.5 w-3.5 text-indigo-500" />
                          Explain with AI Tutor
                        </Button>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => jumpWithTopicContext('learning-studio', nodeDetails.node)}
                          className="justify-start gap-1.5 text-[11px]"
                        >
                          <FileText className="h-3.5 w-3.5 text-violet-500" />
                          Generate Notes
                        </Button>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => jumpWithTopicContext('learning-studio', nodeDetails.node)}
                          className="justify-start gap-1.5 text-[11px]"
                        >
                          <Layers className="h-3.5 w-3.5 text-emerald-500" />
                          Create Flashcards
                        </Button>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => jumpWithTopicContext('quiz', nodeDetails.node)}
                          className="justify-start gap-1.5 text-[11px]"
                        >
                          <Award className="h-3.5 w-3.5 text-amber-500" />
                          Practice Questions
                        </Button>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => jumpWithTopicContext('viva', nodeDetails.node)}
                          className="justify-start gap-1.5 text-[11px]"
                        >
                          <Mic className="h-3.5 w-3.5 text-rose-500" />
                          Start Topic Viva
                        </Button>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => jumpWithTopicContext('planner', nodeDetails.node)}
                          className="justify-start gap-1.5 text-[11px]"
                        >
                          <Calendar className="h-3.5 w-3.5 text-indigo-500" />
                          Add Study Session
                        </Button>
                      </div>
                      <Button
                        variant="secondary"
                        size="sm"
                        className="w-full"
                        onClick={() => setCenterNodeId(nodeDetails.node.id)}
                      >
                        Explore Neighborhood Subgraph
                      </Button>
                    </div>
                  </>
                ) : (
                  <p className="text-xs text-slate-500 py-8 text-center">
                    Select any subject, unit, topic, or concept node to inspect details and actions.
                  </p>
                )}
              </Card>
            </div>
          )}
        </div>
      )}

      {activeTab === 'learning-path' && (
        <div className="space-y-5">
          <Card className="p-5 space-y-4">
            <CardHeader className="p-0">
              <CardTitle className="text-base">Generate Prerequisite-Ordered Learning Path</CardTitle>
              <CardDescription className="text-xs">
                Deterministic topological sequence built from confirmed prerequisites, topic difficulty, Learning Twin evidence, and exam priority.
              </CardDescription>
            </CardHeader>
            <div className="grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
              <div>
                <label className="text-[11px] font-bold text-slate-500 uppercase">Subject Scope</label>
                <select
                  value={pathSubjectId}
                  onChange={(e) => setPathSubjectId(e.target.value)}
                  className="mt-1 w-full text-xs rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2"
                >
                  <option value="">All Enrolled Subjects</option>
                  {(graph?.subjects_available || []).map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.code}: {s.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-[11px] font-bold text-slate-500 uppercase">Target Topic (Optional)</label>
                <select
                  value={pathTargetTopicId}
                  onChange={(e) => setPathTargetTopicId(e.target.value)}
                  className="mt-1 w-full text-xs rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2"
                >
                  <option value="">Full Curriculum Scope</option>
                  {topicNodesOnly.map((t) => (
                    <option key={t.topic_id!} value={t.topic_id!}>
                      {t.title}
                    </option>
                  ))}
                </select>
              </div>
              <label className="flex items-center gap-2 text-xs text-slate-700 dark:text-slate-300 pb-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={includeCompleted}
                  onChange={(e) => setIncludeCompleted(e.target.checked)}
                />
                Include completed topics
              </label>
              <Button variant="primary" size="md" onClick={handleGeneratePath} isLoading={generatingPath}>
                Generate Learning Path
              </Button>
            </div>
          </Card>

          {learningPath && (
            <Card className="p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="font-heading font-bold text-base text-slate-900 dark:text-white">
                    {learningPath.goal_title}
                  </h3>
                  <p className="text-xs text-slate-500">
                    {learningPath.steps.length} step(s) • Total est.{' '}
                    {(learningPath.total_estimated_minutes / 60).toFixed(1)}h
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button variant="outline" size="sm" onClick={() => handleExportPdf('learning_path')}>
                    <FileDown className="h-3.5 w-3.5 mr-1" /> Export Path PDF
                  </Button>
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={handleSuggestToPlanner}
                    disabled={learningPath.steps.length === 0 || learningPath.status === 'suggested_to_planner'}
                  >
                    {learningPath.status === 'suggested_to_planner'
                      ? 'Queued in Smart Planner'
                      : 'Suggest Study Sessions'}
                  </Button>
                </div>
              </div>

              {learningPath.warnings.length > 0 && (
                <div className="p-3 rounded-xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900 text-xs text-amber-800 dark:text-amber-300 space-y-1">
                  {learningPath.warnings.map((w, i) => (
                    <p key={i} className="flex items-center gap-1.5">
                      <AlertTriangle className="h-3.5 w-3.5 shrink-0" /> {w}
                    </p>
                  ))}
                </div>
              )}

              <div className="space-y-2.5">
                {learningPath.steps.map((st) => (
                  <div
                    key={st.node_id}
                    className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-900/40 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                  >
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant="info" size="sm">Step {st.step_order}</Badge>
                        <span className="font-bold text-sm text-slate-900 dark:text-white">{st.title}</span>
                        <Badge variant="outline" size="sm">{st.difficulty}</Badge>
                      </div>
                      <p className="text-xs text-slate-600 dark:text-slate-300">{st.reason}</p>
                      <p className="text-[11px] text-slate-400">
                        {st.subject_name} • Unit {st.unit_number} • Twin State: {st.learning_state}
                      </p>
                    </div>
                    <Badge variant="secondary" size="sm">{st.estimated_minutes} min</Badge>
                  </div>
                ))}
              </div>
            </Card>
          )}
        </div>
      )}

      {activeTab === 'review' && (
        <Card className="p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="font-heading font-bold text-base text-slate-900 dark:text-white">
                AI-Suggested & Personal Relationships
              </h3>
              <p className="text-xs text-slate-500">
                AI suggestions never overwrite confirmed syllabus edges and require your explicit review before entering prerequisites.
              </p>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => handleGenerateAiSuggestions(true)}
              isLoading={generating}
              className="gap-1.5"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Regenerate Suggestions
            </Button>
          </div>

          {(graph?.relationships || []).filter((r) => r.origin !== 'confirmed_syllabus').length === 0 ? (
            <p className="text-xs text-slate-400 py-8 text-center">
              No pending AI suggestions or personal connections yet. Click "Suggest Concept Links" or "Add Connection".
            </p>
          ) : (
            <div className="space-y-2.5">
              {(graph?.relationships || [])
                .filter((r) => r.origin !== 'confirmed_syllabus')
                .map((rel) => (
                  <div
                    key={rel.id}
                    className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                  >
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2 text-xs">
                        <span className="font-bold text-slate-900 dark:text-white">{rel.source_title}</span>
                        <Badge variant="outline" size="sm">{rel.relationship_type.replace(/_/g, ' ')}</Badge>
                        <span className="font-bold text-slate-900 dark:text-white">{rel.target_title}</span>
                        <Badge
                          variant={
                            rel.verification_status === 'pending_review'
                              ? 'warning'
                              : rel.verification_status === 'approved' || rel.verification_status === 'confirmed'
                              ? 'success'
                              : 'destructive'
                          }
                          size="sm"
                        >
                          {rel.verification_status.replace('_', ' ')}
                        </Badge>
                      </div>
                      <p className="text-[11px] text-slate-500">{rel.rationale}</p>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      {rel.verification_status === 'pending_review' && (
                        <>
                          <Button variant="primary" size="sm" onClick={() => handleReviewRel(rel.id, 'approve')}>
                            <CheckCircle2 className="h-3.5 w-3.5 mr-1" /> Approve
                          </Button>
                          <Button variant="outline" size="sm" onClick={() => handleReviewRel(rel.id, 'reject')}>
                            <XCircle className="h-3.5 w-3.5 mr-1" /> Reject
                          </Button>
                        </>
                      )}
                      {rel.origin !== 'verified_document' && (
                        <Button variant="outline" size="sm" onClick={() => handleDeleteRel(rel.id)}>
                          <Trash2 className="h-3.5 w-3.5 text-rose-500" />
                        </Button>
                      )}
                    </div>
                  </div>
                ))}
            </div>
          )}
        </Card>
      )}

      {/* Personal Concept / Relationship Modal */}
      {showAddConnModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/70 backdrop-blur-sm">
          <Card className="w-full max-w-md p-6 bg-white dark:bg-slate-900 space-y-4">
            <h3 className="font-heading font-bold text-base text-slate-900 dark:text-white">
              Add Concept or Relationship
            </h3>
            <form onSubmit={handleCreatePersonalConnection} className="space-y-3 text-xs">
              <div>
                <label className="font-bold text-slate-500 uppercase">New Concept / Formula Title (optional)</label>
                <input
                  type="text"
                  value={newConceptTitle}
                  onChange={(e) => setNewConceptTitle(e.target.value)}
                  placeholder="e.g., Dijkstra Relaxation Formula"
                  className="mt-1 w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2"
                />
              </div>
              {newConceptTitle.trim() ? (
                <div>
                  <label className="font-bold text-slate-500 uppercase">Node Type</label>
                  <select
                    value={newConceptType}
                    onChange={(e) => setNewConceptType(e.target.value as any)}
                    className="mt-1 w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2"
                  >
                    <option value="concept">Concept</option>
                    <option value="formula">Formula</option>
                    <option value="chapter">Chapter</option>
                  </select>
                </div>
              ) : (
                <div>
                  <label className="font-bold text-slate-500 uppercase">Source Node</label>
                  <select
                    value={newSourceId}
                    onChange={(e) => setNewSourceId(e.target.value)}
                    required
                    className="mt-1 w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2"
                  >
                    <option value="">Select source node...</option>
                    {(graph?.nodes || []).map((n) => (
                      <option key={n.id} value={n.id}>
                        [{n.node_type}] {n.title}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <div>
                <label className="font-bold text-slate-500 uppercase">Relationship Type</label>
                <select
                  value={newRelType}
                  onChange={(e) => setNewRelType(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2"
                >
                  <option value="prerequisite_of">Prerequisite Of (cycles rejected)</option>
                  <option value="builds_upon">Builds Upon (cycles rejected)</option>
                  <option value="related_to">Related To</option>
                  <option value="applies_to">Applies To</option>
                  <option value="explained_by">Explained By</option>
                </select>
              </div>

              <div>
                <label className="font-bold text-slate-500 uppercase">Target Node</label>
                <select
                  value={newTargetId}
                  onChange={(e) => setNewTargetId(e.target.value)}
                  required={!newConceptTitle.trim()}
                  className="mt-1 w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2"
                >
                  <option value="">Select target node...</option>
                  {(graph?.nodes || []).map((n) => (
                    <option key={n.id} value={n.id}>
                      [{n.node_type}] {n.title}
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <Button type="button" variant="outline" size="sm" onClick={() => setShowAddConnModal(false)}>
                  Cancel
                </Button>
                <Button type="submit" variant="primary" size="sm" isLoading={savingEdit}>
                  Save Connection
                </Button>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
};
