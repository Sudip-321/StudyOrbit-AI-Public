import React, { useState } from 'react';
import {
  Orbit,
  ArrowRight,
  Calendar,
  MessageSquare,
  FileText,
  RotateCcw,
  Sparkles,
  Clock,
  Mic,
  BarChart3,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  BookOpen,
} from 'lucide-react';
import { Button } from '../components/ui/Button';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { Footer } from '../components/layout/Footer';
import { useTheme } from '../context/ThemeContext';
import type { NavPageId } from '../components/layout/CollapsibleSidebar';

interface LandingPageProps {
  onNavigate: (page: NavPageId) => void;
}

const FEATURES = [
  {
    icon: Calendar,
    title: 'AI Study Planner',
    description:
      'Turns your enrolled subjects, weekly availability, and exam dates into conflict-free daily schedules with smart rescheduling when plans change.',
  },
  {
    icon: MessageSquare,
    title: 'Personalized AI Tutor',
    description:
      'Step-by-step explanations, worked examples, formulas, and concept breakdowns adapted to your teaching style, exam marks, and preferred language.',
  },
  {
    icon: FileText,
    title: 'Academic Document Library',
    description:
      'Upload lecture PDFs, DOCX notes, and course syllabi so StudyOrbit can organize chapters, extract topics, and ground answers in your own files.',
  },
  {
    icon: RotateCcw,
    title: 'Smart Revision',
    description:
      'Convert tutor answers and weak assessment topics into concise revision notes, spaced-repetition flashcards, and scheduled review blocks.',
  },
  {
    icon: Sparkles,
    title: 'AI Quiz Generator',
    description:
      'Create quick practice checks, adaptive drills, and custom topic quizzes across 11 academic question formats with source citations.',
  },
  {
    icon: Clock,
    title: 'Mock Examinations',
    description:
      'Practice under realistic section-wise university blueprints with server-enforced timers, negative marking rules, and protected answer keys.',
  },
  {
    icon: Mic,
    title: 'Interactive AI Viva',
    description:
      'Rehearse subject vivas and Final-Year Project report defenses with adaptive follow-up probing and editable speech or written transcripts.',
  },
  {
    icon: BarChart3,
    title: 'Learning Analytics',
    description:
      'Track completed quizzes, mock exams, study sessions, and weak topic evidence over time without fabricated metrics.',
  },
];

const HOW_IT_WORKS = [
  {
    step: '1',
    title: 'Set Your Academic Profile',
    desc: 'Choose your degree system, enrolled courses, grading scale, and weekly study hours in a guided onboarding flow.',
  },
  {
    step: '2',
    title: 'Add Syllabi & Study Files',
    desc: 'Upload PDFs, DOCX files, or text notes so StudyOrbit can structure units, extract topics, and prepare files for AI learning.',
  },
  {
    step: '3',
    title: 'Follow an Adaptive Plan',
    desc: 'Review your generated daily timetable on an interactive calendar, track focus sessions, and adjust easily if you miss a block.',
  },
  {
    step: '4',
    title: 'Master Topics & Exams',
    desc: 'Study with the AI Tutor, flashcards, timed mock tests, and Interactive AI Viva before exporting PDF study materials.',
  },
];

const PREVIEW_TABS = [
  {
    id: 'planner',
    label: 'Study Planner',
    title: 'Structured Daily & Weekly Timetable',
    summary:
      'Organizes syllabus topics before upcoming exam dates, highlights conflicts, and proposes catch-up blocks when a session is missed.',
    highlights: [
      'Semester, Annual & Trimester calendar support',
      'Day, Week, Month & Agenda views',
      'Protected locked sessions during schedule updates',
    ],
  },
  {
    id: 'tutor',
    label: 'AI Tutor & Studio',
    title: 'Grounded Tutoring, Notes & Flashcards',
    summary:
      'Learn from your uploaded course documents with cited answers, mathematical formatting, structured diagrams, and spaced-repetition decks.',
    highlights: [
      'Multiple teaching styles & multilingual support',
      'My Documents + AI Knowledge citation grounding',
      'One-click export to revision PDFs',
    ],
  },
  {
    id: 'assessment',
    label: 'Quizzes & Viva',
    title: 'Practice Quizzes, Mocks & Oral Defense',
    summary:
      'Prepare thoroughly for written papers and oral examinations with objective auto-grading, rubric practice feedback, and topic evidence.',
    highlights: [
      'Subject & Project Viva modes with follow-up questions',
      'Timed mock exams with hidden keys until submit',
      'Targeted incorrect-answer revision drills',
    ],
  },
];

const FAQS = [
  {
    q: 'How does StudyOrbit AI personalize my study schedule?',
    a: 'StudyOrbit builds schedules from your actual enrolled subjects, syllabus units, exam dates, and weekly study availability settings. You review and approve every plan before it is saved to your calendar.',
  },
  {
    q: 'Can the AI Tutor use my own lecture PDFs and notes?',
    a: 'Yes. Upload PDF, DOCX, or TXT files in Document Library and prepare them for AI learning. StudyOrbit searches relevant passages from your materials and includes document references alongside explanations.',
  },
  {
    q: 'Does the AI Viva Simulator store my microphone audio?',
    a: 'StudyOrbit does not store raw audio by default. Voice recognition uses your browser speech capability to produce an editable text transcript that you can review before submitting your answer.',
  },
  {
    q: 'Which academic grading and calendar systems are supported?',
    a: 'StudyOrbit supports Semester, Annual, and Trimester systems along with GPA (4.0), CGPA (10.0), Percentage, and custom grading goals.',
  },
];

export const LandingPage: React.FC<LandingPageProps> = ({ onNavigate }) => {
  const { theme, toggleTheme } = useTheme();
  const [activePreview, setActivePreview] = useState(0);
  const [openFaq, setOpenFaq] = useState<number | null>(0);

  const goToRegister = () => {
    try {
      sessionStorage.setItem('studyorbit_auth_initial_mode', 'signup');
    } catch {
      // ignore storage failure
    }
    onNavigate('login');
  };

  const goToSignIn = () => {
    try {
      sessionStorage.setItem('studyorbit_auth_initial_mode', 'signin');
    } catch {
      // ignore storage failure
    }
    onNavigate('login');
  };

  return (
    <div className="min-h-screen bg-[#F8FAFC] dark:bg-[#0F172A] text-slate-900 dark:text-slate-100 flex flex-col">
      {/* Sticky Commercial Header */}
      <header className="sticky top-0 z-40 border-b border-slate-200 dark:border-slate-800 bg-white/95 dark:bg-[#0F172A]/95 backdrop-blur-md">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-tr from-indigo-600 to-violet-500 text-white shadow-md">
              <Orbit className="h-5 w-5" />
            </div>
            <div>
              <span className="font-heading font-extrabold text-base tracking-tight text-slate-900 dark:text-white">
                StudyOrbit <span className="text-indigo-500">AI</span>
              </span>
              <p className="hidden sm:block text-[10px] text-slate-500 dark:text-slate-400 leading-none mt-0.5">
                Your Intelligent Learning Companion
              </p>
            </div>
          </div>

          <nav aria-label="Landing Navigation" className="hidden md:flex items-center gap-6 text-xs font-semibold text-slate-600 dark:text-slate-300">
            <a href="#features" className="hover:text-indigo-600 dark:hover:text-indigo-400 transition-colors">
              Features
            </a>
            <a href="#how-it-works" className="hover:text-indigo-600 dark:hover:text-indigo-400 transition-colors">
              How It Works
            </a>
            <a href="#previews" className="hover:text-indigo-600 dark:hover:text-indigo-400 transition-colors">
              Workspace
            </a>
            <a href="#faq" className="hover:text-indigo-600 dark:hover:text-indigo-400 transition-colors">
              FAQ
            </a>
          </nav>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={toggleTheme}
              className="hidden sm:inline-flex px-2.5 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-medium text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              {theme === 'dark' ? 'Light' : 'Dark'}
            </button>
            <Button variant="ghost" size="sm" onClick={goToSignIn}>
              Sign In
            </Button>
            <Button variant="primary" size="sm" onClick={goToRegister}>
              Get Started
            </Button>
          </div>
        </div>
      </header>

      <main className="flex-1">
        {/* Hero Section */}
        <section className="pt-16 pb-20 px-4 sm:px-6 lg:px-8 max-w-6xl mx-auto text-center space-y-6">
          <Badge variant="secondary" className="px-3.5 py-1 text-xs">
            <Orbit className="h-3.5 w-3.5 text-indigo-500 mr-1.5" />
            Learn Smarter. Plan Better. Achieve More.
          </Badge>

          <h1 className="font-heading text-3xl sm:text-5xl lg:text-6xl font-extrabold tracking-tight text-slate-900 dark:text-white leading-[1.15] max-w-4xl mx-auto">
            Your Entire Academic Journey,{' '}
            <span className="text-indigo-600 dark:text-indigo-400">
              Powered by Intelligent AI.
            </span>
          </h1>

          <p className="text-base sm:text-lg text-slate-600 dark:text-slate-300 max-w-2xl mx-auto leading-relaxed">
            Plan your studies, understand difficult concepts, practice examinations and improve your learning with one intelligent academic platform.
          </p>

          <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
            <Button variant="primary" size="lg" onClick={goToRegister}>
              Get Started <ArrowRight className="h-4 w-4 ml-2" />
            </Button>
            <Button variant="outline" size="lg" onClick={goToSignIn}>
              Sign In
            </Button>
          </div>
        </section>

        {/* Genuine Feature Overview */}
        <section
          id="features"
          className="py-16 px-4 sm:px-6 lg:px-8 max-w-7xl mx-auto border-t border-slate-200 dark:border-slate-800"
        >
          <div className="text-center max-w-2xl mx-auto mb-12 space-y-2">
            <h2 className="font-heading text-2xl sm:text-3xl font-bold text-slate-900 dark:text-white">
              Everything Students Need in One Workspace
            </h2>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Purpose-built tools connecting your syllabus, course documents, daily calendar, tutoring, quizzes, and viva preparation.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
            {FEATURES.map((f) => {
              const Icon = f.icon;
              return (
                <Card
                  key={f.title}
                  className="p-5 bg-white dark:bg-[#1E293B] border-slate-200 dark:border-slate-800 space-y-3"
                >
                  <div className="p-2.5 w-fit rounded-xl bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400">
                    <Icon className="h-5 w-5" />
                  </div>
                  <h3 className="font-heading font-bold text-sm text-slate-900 dark:text-white">
                    {f.title}
                  </h3>
                  <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
                    {f.description}
                  </p>
                </Card>
              );
            })}
          </div>
        </section>

        {/* How It Works */}
        <section
          id="how-it-works"
          className="py-16 px-4 sm:px-6 lg:px-8 max-w-7xl mx-auto border-t border-slate-200 dark:border-slate-800"
        >
          <div className="text-center max-w-2xl mx-auto mb-12 space-y-2">
            <h2 className="font-heading text-2xl sm:text-3xl font-bold text-slate-900 dark:text-white">
              How StudyOrbit AI Works
            </h2>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Four clear steps from syllabus upload to confident exam readiness.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
            {HOW_IT_WORKS.map((item) => (
              <Card key={item.step} className="p-5 space-y-3 bg-white dark:bg-[#1E293B]">
                <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white font-bold text-sm">
                  {item.step}
                </span>
                <h3 className="font-heading font-bold text-sm text-slate-900 dark:text-white">
                  {item.title}
                </h3>
                <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
                  {item.desc}
                </p>
              </Card>
            ))}
          </div>
        </section>

        {/* Interactive Application Previews */}
        <section
          id="previews"
          className="py-16 px-4 sm:px-6 lg:px-8 max-w-5xl mx-auto border-t border-slate-200 dark:border-slate-800"
        >
          <div className="text-center max-w-2xl mx-auto mb-8 space-y-2">
            <h2 className="font-heading text-2xl sm:text-3xl font-bold text-slate-900 dark:text-white">
              Built for Focused Academic Workflows
            </h2>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Explore how each workspace helps you organize, learn, and test your knowledge.
            </p>
          </div>

          <div className="flex flex-wrap justify-center gap-2 mb-6">
            {PREVIEW_TABS.map((tab, idx) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActivePreview(idx)}
                className={`px-4 py-2 rounded-xl text-xs font-semibold border transition ${
                  activePreview === idx
                    ? 'bg-indigo-600 text-white border-indigo-600'
                    : 'bg-white dark:bg-[#1E293B] border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-300'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          <Card className="p-6 sm:p-8 bg-white dark:bg-[#1E293B] border-slate-200 dark:border-slate-800 space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 dark:border-slate-800 pb-4">
              <div>
                <h3 className="font-heading text-lg font-bold text-slate-900 dark:text-white">
                  {PREVIEW_TABS[activePreview].title}
                </h3>
                <p className="text-xs sm:text-sm text-slate-600 dark:text-slate-300 mt-1">
                  {PREVIEW_TABS[activePreview].summary}
                </p>
              </div>
              <BookOpen className="h-6 w-6 text-indigo-500 shrink-0" />
            </div>
            <ul className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs text-slate-700 dark:text-slate-200">
              {PREVIEW_TABS[activePreview].highlights.map((h) => (
                <li
                  key={h}
                  className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 flex items-start gap-2"
                >
                  <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0 mt-0.5" />
                  <span>{h}</span>
                </li>
              ))}
            </ul>
          </Card>
        </section>

        {/* Frequently Asked Questions */}
        <section
          id="faq"
          className="py-16 px-4 sm:px-6 lg:px-8 max-w-4xl mx-auto border-t border-slate-200 dark:border-slate-800"
        >
          <div className="text-center mb-10 space-y-2">
            <h2 className="font-heading text-2xl sm:text-3xl font-bold text-slate-900 dark:text-white">
              Frequently Asked Questions
            </h2>
          </div>
          <Card className="p-5 sm:p-6 divide-y divide-slate-200 dark:divide-slate-800 bg-white dark:bg-[#1E293B]">
            {FAQS.map((item, idx) => {
              const isOpen = openFaq === idx;
              return (
                <div key={item.q} className="py-3">
                  <button
                    type="button"
                    onClick={() => setOpenFaq(isOpen ? null : idx)}
                    aria-expanded={isOpen}
                    className="w-full flex items-center justify-between gap-3 text-left text-sm font-semibold text-slate-900 dark:text-white py-1"
                  >
                    <span>{item.q}</span>
                    {isOpen ? (
                      <ChevronUp className="h-4 w-4 text-slate-400 shrink-0" />
                    ) : (
                      <ChevronDown className="h-4 w-4 text-slate-400 shrink-0" />
                    )}
                  </button>
                  {isOpen && (
                    <p className="text-xs sm:text-sm text-slate-600 dark:text-slate-300 mt-2 leading-relaxed">
                      {item.a}
                    </p>
                  )}
                </div>
              );
            })}
          </Card>
        </section>

        {/* Final CTA */}
        <section className="py-16 px-4 sm:px-6 lg:px-8 max-w-5xl mx-auto">
          <Card className="p-8 sm:p-12 text-center bg-indigo-600 text-white border-indigo-500 space-y-4">
            <h2 className="font-heading text-2xl sm:text-3xl font-extrabold">
              Start Organizing Your Semester Today
            </h2>
            <p className="text-sm text-indigo-100 max-w-xl mx-auto">
              Create your student account to configure your subjects, study availability, and AI learning studio.
            </p>
            <div className="flex flex-wrap justify-center gap-3 pt-2">
              <Button
                variant="secondary"
                size="lg"
                onClick={goToRegister}
                className="bg-white text-indigo-700 hover:bg-indigo-50 border-white"
              >
                Get Started <ArrowRight className="h-4 w-4 ml-2" />
              </Button>
              <Button
                variant="outline"
                size="lg"
                onClick={goToSignIn}
                className="border-white/50 text-white hover:bg-indigo-500"
              >
                Sign In
              </Button>
            </div>
          </Card>
        </section>
      </main>

      <Footer />
    </div>
  );
};
