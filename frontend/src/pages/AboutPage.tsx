import React from 'react';
import {
  Orbit,
  Bot,
  Calendar,
  MessageSquare,
  Award,
  Mic,
  ShieldCheck,
  AlertCircle,
  BookOpen,
} from 'lucide-react';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import type { NavPageId } from '../components/layout/CollapsibleSidebar';

interface AboutPageProps {
  onNavigate: (page: NavPageId) => void;
}

export const AboutPage: React.FC<AboutPageProps> = ({ onNavigate }) => {
  return (
    <div className="max-w-5xl mx-auto space-y-6 pb-8 animate-in fade-in duration-300">
      <Card className="p-6 sm:p-8 border-indigo-200 dark:border-indigo-900/60 bg-white dark:bg-[#1E293B]">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-2 max-w-2xl">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400 text-xs font-semibold">
              <Orbit className="h-3.5 w-3.5" />
              About StudyOrbit AI
            </div>
            <h1 className="text-2xl sm:text-3xl font-heading font-extrabold text-slate-900 dark:text-white">
              StudyOrbit AI – Multi-Agent AI Study Planner (MAAS)
            </h1>
            <p className="text-sm text-slate-600 dark:text-slate-300 leading-relaxed">
              Your Intelligent Learning Companion — built to help students organize courses, build realistic schedules around examinations, learn complex topics with document-grounded explanations, and practice quizzes, mock tests, and oral vivas in one cohesive platform.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button variant="primary" size="sm" onClick={() => onNavigate('help')}>
              View Help Guides
            </Button>
            <Button variant="secondary" size="sm" onClick={() => onNavigate('dashboard')}>
              Back to Dashboard
            </Button>
          </div>
        </div>
      </Card>

      {/* Core Implemented Learning Capabilities */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {[
          {
            icon: Calendar,
            title: 'Smart Study Planner',
            desc: 'Creates balanced daily study blocks based on your subject units, availability windows, and exam dates, with reschedule proposals when sessions are missed.',
          },
          {
            icon: MessageSquare,
            title: 'AI Personal Tutor',
            desc: 'Explains concepts in multiple teaching modes and languages using both AI reasoning and excerpts from your uploaded course documents.',
          },
          {
            icon: BookOpen,
            title: 'Learning Studio & Library',
            desc: 'Organizes uploaded PDFs, DOCX, and TXT files, extracts units and topics from syllabi, generates revision notes, and builds spaced-repetition flashcards.',
          },
          {
            icon: Award,
            title: 'Quiz & Mock Exams',
            desc: 'Generates validated practice quizzes, timed mock examinations with server-enforced countdowns, adaptive drills, and downloadable PDF reports.',
          },
          {
            icon: Mic,
            title: 'Interactive AI Viva',
            desc: 'Simulates subject oral examinations and project report defenses with follow-up probing, editable browser speech transcripts, and turn-by-turn feedback.',
          },
          {
            icon: ShieldCheck,
            title: 'Privacy & Control',
            desc: 'Keeps your academic records scoped to your account, protects active exam keys, avoids saving raw microphone audio by default, and exports personal data cleanly.',
          },
        ].map((item) => {
          const Icon = item.icon;
          return (
            <Card key={item.title} className="p-5 space-y-2.5">
              <div className="p-2 w-fit rounded-xl bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400">
                <Icon className="h-4 w-4" />
              </div>
              <h2 className="font-heading font-bold text-sm text-slate-900 dark:text-white">
                {item.title}
              </h2>
              <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
                {item.desc}
              </p>
            </Card>
          );
        })}
      </div>

      {/* Understandable Architecture & Honest AI Limitations */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <Card className="p-6 space-y-3">
          <div className="flex items-center gap-2">
            <Bot className="h-5 w-5 text-indigo-500" />
            <h2 className="font-heading font-bold text-base text-slate-900 dark:text-white">
              How the Multi-Agent System Works
            </h2>
          </div>
          <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
            Instead of relying on a single generic chat box, StudyOrbit AI coordinates specialized academic reasoning across syllabus structuring, schedule planning, document lookup, question validation, and oral examination follow-ups directly inside the Study Planner, AI Tutor, Learning Studio, and Assessment modules.
          </p>
        </Card>

        <Card className="p-6 space-y-3 border-amber-200 dark:border-amber-900/50">
          <div className="flex items-center gap-2">
            <AlertCircle className="h-5 w-5 text-amber-500" />
            <h2 className="font-heading font-bold text-base text-slate-900 dark:text-white">
              Responsible AI-Assisted Learning Notice
            </h2>
          </div>
          <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
            AI explanations, generated practice questions, subjective answer rubrics, and oral viva marks are intended as study aids rather than official institutional grading. Always verify critical formulas, citations, and syllabus requirements against your course textbooks and university guidelines.
          </p>
        </Card>
      </div>
    </div>
  );
};
