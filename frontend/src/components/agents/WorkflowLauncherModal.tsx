import React, { useState } from 'react';
import {
  X,
  Play,
  Calendar,
  GraduationCap,
  HelpCircle,
  Target,
  RotateCw,
  Sparkles,
  ShieldCheck,
} from 'lucide-react';
import { Button } from '../ui/Button';
import { WorkflowStartPayload } from '../../api/workflows';

interface WorkflowLauncherModalProps {
  isOpen: boolean;
  onClose: () => void;
  onLaunch: (payload: WorkflowStartPayload) => Promise<void>;
  isLaunching: boolean;
}

const PRESET_WORKFLOWS = [
  {
    id: 'study_plan',
    title: 'Curriculum Study Plan Demo',
    subtitle: 'Supervisor -> Syllabus -> Progress -> Planner -> Revision -> Plan Validator',
    icon: Calendar,
    defaultText: 'Generate a balanced 5-day study plan for Data Structures & Algorithms covering Trees, Graphs, and Dynamic Programming.',
  },
  {
    id: 'tutoring',
    title: 'Concept Tutoring Demo',
    subtitle: 'Supervisor -> Resource Retrieval -> Tutor -> Grounded Explanation',
    icon: GraduationCap,
    defaultText: 'Explain Virtual Memory Paging and LRU Page Replacement with time-complexity comparison.',
  },
  {
    id: 'assessment',
    title: 'Adaptive Assessment & Validation Demo',
    subtitle: 'Supervisor -> Syllabus -> Progress -> Quiz Generator & Validator',
    icon: HelpCircle,
    defaultText: 'Create 3 conceptual exam questions with verified answer keys on CPU Scheduling Algorithms.',
  },
  {
    id: 'exam_strategy',
    title: 'Exam Strategy & Weightage Demo',
    subtitle: 'Supervisor -> Syllabus -> Exam Strategy Agent',
    icon: Target,
    defaultText: 'Summarize high-yield revision priorities for Database Management Systems normalization and transactions.',
  },
  {
    id: 'revision_planning',
    title: 'Spaced Repetition Schedule Demo',
    subtitle: 'Supervisor -> Progress -> Revision Agent',
    icon: RotateCw,
    defaultText: 'Build a 14-day spaced repetition review cadence for Computer Networks routing protocols.',
  },
];

export const WorkflowLauncherModal: React.FC<WorkflowLauncherModalProps> = ({
  isOpen,
  onClose,
  onLaunch,
  isLaunching,
}) => {
  const [selectedType, setSelectedType] = useState('study_plan');
  const [requestText, setRequestText] = useState(PRESET_WORKFLOWS[0].defaultText);
  const [language, setLanguage] = useState('english');
  const [explanationMode, setExplanationMode] = useState('detailed');
  const [difficulty, setDifficulty] = useState('medium');
  const [dailyHours, setDailyHours] = useState('3.0');

  if (!isOpen) return null;

  const handleSelectPreset = (wfId: string) => {
    setSelectedType(wfId);
    const preset = PRESET_WORKFLOWS.find((p) => p.id === wfId);
    if (preset) {
      setRequestText(preset.defaultText);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!requestText.trim()) return;

    const payload: WorkflowStartPayload = {
      workflow_type: selectedType,
      request_text: requestText.trim(),
      parameters: {
        language,
        mode: explanationMode,
        explanation_mode: explanationMode,
        difficulty,
        daily_study_hours: parseFloat(dailyHours) || 3.0,
        is_admin_demo: true,
      },
    };

    await onLaunch(payload);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/75 backdrop-blur-sm animate-in fade-in duration-200">
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700/80 rounded-2xl w-full max-w-2xl max-h-[90vh] overflow-y-auto shadow-2xl flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b border-slate-200 dark:border-slate-800">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-xl bg-indigo-50 dark:bg-indigo-500/20 text-indigo-600 dark:text-indigo-400">
              <Sparkles className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-slate-900 dark:text-white">
                Launch Multi-Agent Demonstration
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Runs live LangGraph multi-agent orchestration on curated non-sensitive evaluation prompts.
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800 transition"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-5">
          <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-900/60 flex items-start gap-2.5 text-xs text-emerald-800 dark:text-emerald-200">
            <ShieldCheck className="w-4 h-4 shrink-0 mt-0.5 text-emerald-600 dark:text-emerald-400" />
            <span>
              Student privacy protected: demonstration runs operate purely on non-sensitive test prompts and do not access private student documents or personal queries.
            </span>
          </div>

          {/* Preset Workflows */}
          <div className="space-y-2">
            <label className="text-xs font-semibold text-slate-700 dark:text-slate-300 uppercase tracking-wider">
              Select Demonstration Architecture
            </label>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              {PRESET_WORKFLOWS.map((wf) => {
                const Icon = wf.icon;
                const isSelected = selectedType === wf.id;
                return (
                  <button
                    key={wf.id}
                    type="button"
                    onClick={() => handleSelectPreset(wf.id)}
                    className={`text-left p-3.5 rounded-xl border transition-all duration-150 flex items-start gap-3 ${
                      isSelected
                        ? 'border-indigo-500 bg-indigo-50 dark:bg-indigo-950/40 text-slate-900 dark:text-white ring-1 ring-indigo-500'
                        : 'border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40 text-slate-600 dark:text-slate-300 hover:border-indigo-300 dark:hover:border-slate-700'
                    }`}
                  >
                    <div
                      className={`p-2 rounded-lg mt-0.5 ${
                        isSelected
                          ? 'bg-indigo-100 dark:bg-indigo-500/20 text-indigo-600 dark:text-indigo-300'
                          : 'bg-slate-200/70 dark:bg-slate-700/50 text-slate-500 dark:text-slate-400'
                      }`}
                    >
                      <Icon className="w-4 h-4" />
                    </div>
                    <div>
                      <div className="text-sm font-semibold text-slate-900 dark:text-slate-100">{wf.title}</div>
                      <div className="text-[11px] text-slate-500 dark:text-slate-400 leading-tight mt-0.5">{wf.subtitle}</div>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Request Query Input */}
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-slate-700 dark:text-slate-300 uppercase tracking-wider">
              Curated Non-Sensitive Evaluation Prompt
            </label>
            <textarea
              rows={3}
              value={requestText}
              onChange={(e) => setRequestText(e.target.value)}
              className="w-full bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-700 rounded-xl p-3 text-sm text-slate-900 dark:text-slate-100 placeholder-slate-400 focus:outline-none focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500"
              placeholder="Enter a non-sensitive academic demonstration topic..."
              required
            />
          </div>

          {/* Contextual Parameters */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-2 border-t border-slate-200 dark:border-slate-800">
            {selectedType === 'tutoring' ? (
              <>
                <div className="space-y-1">
                  <label className="text-xs font-medium text-slate-600 dark:text-slate-400">Language</label>
                  <select
                    value={language}
                    onChange={(e) => setLanguage(e.target.value)}
                    className="w-full bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-700 rounded-lg p-2 text-xs text-slate-800 dark:text-slate-200 focus:border-indigo-500"
                  >
                    <option value="english">English</option>
                    <option value="hindi">Hindi</option>
                    <option value="nepali">Nepali</option>
                  </select>
                </div>
                <div className="space-y-1">
                  <label className="text-xs font-medium text-slate-600 dark:text-slate-400">Explanation Mode</label>
                  <select
                    value={explanationMode}
                    onChange={(e) => setExplanationMode(e.target.value)}
                    className="w-full bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-700 rounded-lg p-2 text-xs text-slate-800 dark:text-slate-200 focus:border-indigo-500"
                  >
                    <option value="detailed">Detailed (University Depth)</option>
                    <option value="beginner">Beginner Friendly</option>
                    <option value="short_exam">Short Exam Answer</option>
                    <option value="diagram">Diagrammatic / Flow</option>
                    <option value="viva">External Viva Prep</option>
                  </select>
                </div>
              </>
            ) : selectedType === 'study_plan' || selectedType === 'exam_strategy' ? (
              <div className="space-y-1">
                <label className="text-xs font-medium text-slate-600 dark:text-slate-400">Daily Study Capacity (Hours)</label>
                <input
                  type="number"
                  step="0.5"
                  min="1"
                  max="12"
                  value={dailyHours}
                  onChange={(e) => setDailyHours(e.target.value)}
                  className="w-full bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-700 rounded-lg p-2 text-xs text-slate-800 dark:text-slate-200 focus:border-indigo-500"
                />
              </div>
            ) : (
              <div className="space-y-1">
                <label className="text-xs font-medium text-slate-600 dark:text-slate-400">Assessment Difficulty</label>
                <select
                  value={difficulty}
                  onChange={(e) => setDifficulty(e.target.value)}
                  className="w-full bg-white dark:bg-slate-950 border border-slate-300 dark:border-slate-700 rounded-lg p-2 text-xs text-slate-800 dark:text-slate-200 focus:border-indigo-500"
                >
                  <option value="easy">Easy (Fundamentals)</option>
                  <option value="medium">Medium (Standard Exam)</option>
                  <option value="hard">Hard (Advanced Synthesis)</option>
                </select>
              </div>
            )}
          </div>

          {/* Action Buttons */}
          <div className="flex items-center justify-end gap-3 pt-4 border-t border-slate-200 dark:border-slate-800">
            <Button type="button" variant="ghost" onClick={onClose} disabled={isLaunching}>
              Cancel
            </Button>
            <Button
              type="submit"
              variant="primary"
              disabled={isLaunching || !requestText.trim()}
              className="bg-indigo-600 hover:bg-indigo-500 text-white gap-2"
            >
              <Play className="w-4 h-4 fill-white" />
              {isLaunching ? 'Running Demonstration...' : 'Execute Live Demonstration'}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
};
