import React, { useState } from 'react';
import {
  HelpCircle,
  BookOpen,
  FileText,
  Calendar,
  MessageSquare,
  Award,
  Mic,
  Settings,
  AlertTriangle,
  ChevronDown,
  ChevronUp,
  ArrowRight,
  Info,
} from 'lucide-react';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import type { NavPageId } from '../components/layout/CollapsibleSidebar';

interface HelpSupportPageProps {
  onNavigate: (page: NavPageId) => void;
}

interface GuideTopic {
  id: string;
  title: string;
  icon: React.FC<{ className?: string }>;
  actionLabel?: string;
  actionPage?: NavPageId;
  steps: string[];
}

const GUIDE_TOPICS: GuideTopic[] = [
  {
    id: 'getting-started',
    title: 'Getting Started & Academic Setup',
    icon: BookOpen,
    actionLabel: 'Open My Subjects',
    actionPage: 'subjects',
    steps: [
      'Complete the 5-step onboarding setup with your degree program, academic system (Semester, Annual, or Trimester), study availability, and initial courses.',
      'Open My Subjects anytime to add new courses, manage units and topics, or upload a syllabus PDF/DOCX for automatic unit extraction.',
      'Review your weekly study hours and preferred language inside Settings to keep plans and quizzes aligned with your schedule.',
    ],
  },
  {
    id: 'documents',
    title: 'Uploading Academic Documents',
    icon: FileText,
    actionLabel: 'Open Document Library',
    actionPage: 'documents',
    steps: [
      'Go to Document Library and upload your PDF, DOCX, or TXT lecture notes, syllabi, or project reports (up to 20 MB per file).',
      'Wait for text extraction to complete, then select Prepare Documents so StudyOrbit can search and cite your uploaded course files.',
      'You can search across all uploaded study materials directly from the Document Library search bar.',
    ],
  },
  {
    id: 'study-planner',
    title: 'Generating & Updating Study Plans',
    icon: Calendar,
    actionLabel: 'Open Smart Study Planner',
    actionPage: 'planner',
    steps: [
      'Open Smart Study Planner and verify your weekly study availability and upcoming examination dates.',
      'Select Generate AI Study Plan to review proposed daily study blocks across your subjects before saving.',
      'If you miss a scheduled session, use the Reschedule Suggestions tool to rebalance upcoming free slots without disturbing locked sessions.',
    ],
  },
  {
    id: 'ai-tutor',
    title: 'Using the AI Tutor & Learning Studio',
    icon: MessageSquare,
    actionLabel: 'Open AI Tutor Studio',
    actionPage: 'tutor',
    steps: [
      'Choose a subject, teaching mode (Conceptual, Exam-Focused, Step-by-Step, Socratic, or Revision), and answer language in AI Tutor Studio.',
      'Select My Documents + AI Knowledge when you want answers grounded in your uploaded PDFs and lecture notes with source citations.',
      'Turn helpful explanations directly into saved Revision Notes or spaced-repetition Flashcard decks inside Learning Studio.',
    ],
  },
  {
    id: 'quizzes-mocks',
    title: 'Creating Quizzes & Timed Mock Examinations',
    icon: Award,
    actionLabel: 'Open Quiz and Mock Exams',
    actionPage: 'quiz',
    steps: [
      'Use Quick Practice Quiz to launch a 5-question check scoped to a Subject, Unit, Topic, or uploaded document.',
      'Open Custom Quiz Generator or Mock Exam & Paper Blueprint to customize question types, difficulty, negative marking, and timed sections.',
      'During active Timed Mock Exams, answer keys stay hidden until submission. Export PDF Question Papers, Answer Keys, or Evaluation Reports anytime.',
    ],
  },
  {
    id: 'ai-viva',
    title: 'Practicing with the AI Viva Simulator',
    icon: Mic,
    actionLabel: 'Open AI Viva Simulator',
    actionPage: 'viva',
    steps: [
      'Pick Subject Oral Viva (with optional Subject, Unit, Topic, and Document) or Final-Year Project Viva (requires selecting an uploaded project report or synopsis).',
      'Choose an examiner style, question count, duration, and spoken or written input mode. StudyOrbit does not store raw audio by default, and you can edit voice transcripts before submitting.',
      'After completing a viva session, review turn-by-turn rubric feedback, generate revision notes or flashcards, or download your Viva Report PDF.',
    ],
  },
  {
    id: 'preferences',
    title: 'Managing Academic & Account Preferences',
    icon: Settings,
    actionLabel: 'Open Settings',
    actionPage: 'settings',
    steps: [
      'Open Settings to manage Personal Profile, Academic Preferences, Study Availability, AI Learning Preferences, Notifications, Account Security, Appearance, and Privacy & Data.',
      'Select Light, Dark, or System theme under Appearance to match your device.',
      'In Account & Security or Privacy & Data, change your password, inspect active sign-in sessions, or download a JSON copy of your personal academic data.',
    ],
  },
];

const TROUBLESHOOTING_ITEMS = [
  {
    q: 'Why can’t I start a Final-Year Project Viva?',
    a: 'Final-Year Project Vivas ask defense questions directly from your report or synopsis. Upload a readable PDF, DOCX, or TXT file in Document Library and select it before starting.',
  },
  {
    q: 'Why is the Incorrect Revision quiz option disabled?',
    a: 'Incorrect Revision draws from questions you have previously missed. Complete at least one practice quiz first to unlock targeted incorrect-answer drills.',
  },
  {
    q: 'Why is voice input unavailable in my browser?',
    a: 'Browser Speech-to-Text relies on Web SpeechRecognition support, which varies across browsers and privacy settings. You can always type or edit answers cleanly in written mode.',
  },
  {
    q: 'What should I do if an AI request fails or times out?',
    a: 'Use the inline Retry button on the response card. If you hit temporary AI usage limits, wait briefly and try again or review saved notes and offline flashcards.',
  },
  {
    q: 'How are subjective quiz answers and oral viva turns scored?',
    a: 'Objective formats (MCQ, Multi-Select, True/False, Numerical, Matching) are graded deterministically. Subjective written answers and oral viva responses are marked clearly as AI-Estimated Practice Evaluation for study guidance.',
  },
];

export const HelpSupportPage: React.FC<HelpSupportPageProps> = ({ onNavigate }) => {
  const [openFaqIdx, setOpenFaqIdx] = useState<number | null>(0);

  return (
    <div className="max-w-5xl mx-auto space-y-6 pb-8 animate-in fade-in duration-300">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-200 dark:border-slate-800 pb-4">
        <div>
          <h1 className="text-2xl font-heading font-extrabold text-slate-900 dark:text-white flex items-center gap-2.5">
            <HelpCircle className="h-6 w-6 text-indigo-500" />
            Help and Support
          </h1>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
            Step-by-step product guides and troubleshooting help for every StudyOrbit AI study tool.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={() => onNavigate('about')}>
          <Info className="h-4 w-4 mr-1.5" /> About StudyOrbit AI
        </Button>
      </div>

      {/* Product Guides Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {GUIDE_TOPICS.map((guide) => {
          const Icon = guide.icon;
          return (
            <Card key={guide.id} className="p-5 flex flex-col justify-between gap-4">
              <div className="space-y-3">
                <div className="flex items-center gap-2.5">
                  <div className="p-2 rounded-xl bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400">
                    <Icon className="h-4 w-4" />
                  </div>
                  <h2 className="font-heading font-bold text-sm sm:text-base text-slate-900 dark:text-white">
                    {guide.title}
                  </h2>
                </div>
                <ol className="space-y-2 text-xs text-slate-600 dark:text-slate-300 list-decimal pl-4 leading-relaxed">
                  {guide.steps.map((step, i) => (
                    <li key={i}>{step}</li>
                  ))}
                </ol>
              </div>
              {guide.actionPage && guide.actionLabel && (
                <div>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => onNavigate(guide.actionPage!)}
                  >
                    {guide.actionLabel} <ArrowRight className="h-3.5 w-3.5 ml-1.5" />
                  </Button>
                </div>
              )}
            </Card>
          );
        })}
      </div>

      {/* Troubleshooting FAQ */}
      <Card className="p-6 space-y-4">
        <div className="flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 text-amber-500" />
          <h2 className="font-heading font-bold text-base text-slate-900 dark:text-white">
            Troubleshooting Common Questions
          </h2>
        </div>
        <div className="divide-y divide-slate-200 dark:divide-slate-800">
          {TROUBLESHOOTING_ITEMS.map((item, idx) => {
            const isOpen = openFaqIdx === idx;
            return (
              <div key={item.q} className="py-3">
                <button
                  type="button"
                  onClick={() => setOpenFaqIdx(isOpen ? null : idx)}
                  aria-expanded={isOpen}
                  className="w-full flex items-center justify-between gap-3 text-left text-xs sm:text-sm font-semibold text-slate-900 dark:text-white py-1"
                >
                  <span>{item.q}</span>
                  {isOpen ? (
                    <ChevronUp className="h-4 w-4 text-slate-400 shrink-0" />
                  ) : (
                    <ChevronDown className="h-4 w-4 text-slate-400 shrink-0" />
                  )}
                </button>
                {isOpen && (
                  <p className="text-xs text-slate-600 dark:text-slate-300 mt-2 leading-relaxed pr-6">
                    {item.a}
                  </p>
                )}
              </div>
            );
          })}
        </div>
      </Card>
    </div>
  );
};
