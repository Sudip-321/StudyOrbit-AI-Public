import React from 'react';
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '../ui/Card';
import { Badge } from '../ui/Badge';
import {
  FileText,
  Calendar,
  Scale,
  GraduationCap,
  Sparkles,
  Layers,
  CheckCircle,
  Clock,
} from 'lucide-react';

export const AgentsRoadmap: React.FC = () => {
  const agents = [
    {
      name: 'Syllabus Parser Agent',
      icon: FileText,
      color: 'text-sky-400 bg-sky-500/10 border-sky-500/20',
      description: 'Ingests academic PDFs/docs, extracts modules, topics, credits, and knowledge taxonomy.',
      state: 'Phase 3 Contract Ready',
    },
    {
      name: 'Schedule Optimizer Agent',
      icon: Calendar,
      color: 'text-indigo-400 bg-indigo-500/10 border-indigo-500/20',
      description: 'Synthesizes student weekly availability, course urgency, and difficulty weights into study slots.',
      state: 'Phase 4 Engine Staged',
    },
    {
      name: 'Workload Balancer Agent',
      icon: Scale,
      color: 'text-amber-400 bg-amber-500/10 border-amber-500/20',
      description: 'Prevents burnout by analyzing cognitive load distribution across exam weeks.',
      state: 'Phase 4 Engine Staged',
    },
    {
      name: 'Exam Predictor Agent',
      icon: GraduationCap,
      color: 'text-emerald-400 bg-emerald-500/10 border-emerald-500/20',
      description: 'Projects mastery curves, identifies knowledge gaps, and recommends targeted spaced revisions.',
      state: 'Phase 5 Ready',
    },
  ];

  const phases = [
    { phase: 'Phase 1', title: 'Architecture & Foundation', status: 'Completed', active: true },
    { phase: 'Phase 2', title: 'User & Academic Profile', status: 'Next Up', active: false },
    { phase: 'Phase 3', title: 'Syllabus Parser Agent', status: 'Planned', active: false },
    { phase: 'Phase 4', title: 'LangGraph Scheduling Engine', status: 'Planned', active: false },
    { phase: 'Phase 5', title: 'Interactive Calendar & Dashboard', status: 'Planned', active: false },
    { phase: 'Phase 6', title: 'Production Polish & Deployment', status: 'Planned', active: false },
  ];

  return (
    <section className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-white flex items-center gap-2">
          <Layers className="h-5 w-5 text-indigo-400" />
          Multi-Agent Architecture & Roadmap
        </h2>
        <p className="text-sm text-slate-400">
          Orchestrating specialized AI agents via LangGraph and FastAPI to construct personalized, adaptive academic schedules.
        </p>
      </div>

      {/* Agents Architecture Pipeline */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {agents.map((agent, index) => {
          const Icon = agent.icon;
          return (
            <Card
              key={agent.name}
              className="border-slate-800 bg-slate-900/40 relative overflow-hidden flex flex-col justify-between"
            >
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <div className={`p-2.5 rounded-lg border ${agent.color}`}>
                    <Icon className="h-5 w-5" />
                  </div>
                  <Badge variant="outline" className="text-[10px]">
                    Agent 0{index + 1}
                  </Badge>
                </div>
                <div>
                  <h3 className="font-semibold text-sm text-slate-200">{agent.name}</h3>
                  <p className="text-xs text-slate-400 mt-1 leading-relaxed">{agent.description}</p>
                </div>
              </div>
              <div className="mt-4 pt-3 border-t border-slate-800/60 flex items-center justify-between text-[11px] text-slate-400">
                <span>Status:</span>
                <span className="font-medium text-indigo-300">{agent.state}</span>
              </div>
            </Card>
          );
        })}
      </div>

      {/* Project Roadmap Matrix */}
      <Card className="border-slate-800 bg-slate-900/40">
        <CardHeader>
          <CardTitle className="text-base flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-amber-400" />
            Project Development Lifecycle (MAAS)
          </CardTitle>
          <CardDescription className="text-xs">
            Tracking execution phases from Foundation Setup to Final Production Delivery.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
            {phases.map((p) => (
              <div
                key={p.phase}
                className={`p-3 rounded-lg border text-xs flex flex-col justify-between transition-all ${
                  p.active
                    ? 'border-indigo-500/50 bg-indigo-500/10 text-indigo-200 shadow-md shadow-indigo-500/10'
                    : 'border-slate-800/80 bg-slate-950/40 text-slate-400'
                }`}
              >
                <div>
                  <div className="flex items-center justify-between mb-1">
                    <span className="font-bold text-[11px]">{p.phase}</span>
                    {p.active ? (
                      <CheckCircle className="h-3.5 w-3.5 text-emerald-400" />
                    ) : (
                      <Clock className="h-3.5 w-3.5 text-slate-600" />
                    )}
                  </div>
                  <p className="font-medium text-slate-300 leading-snug">{p.title}</p>
                </div>
                <div className="mt-2 text-[10px]">
                  <span
                    className={`font-semibold ${
                      p.active ? 'text-emerald-400' : 'text-slate-500'
                    }`}
                  >
                    {p.status}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </section>
  );
};
