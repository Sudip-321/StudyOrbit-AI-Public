import React, { useState, useEffect } from 'react';
import {
  GraduationCap,
  Clock,
  CheckCircle2,
  ChevronRight,
  ChevronLeft,
  Plus,
  Trash2,
  BookOpen,
  Globe,
  Rocket,
  BrainCircuit,
} from 'lucide-react';
import { Card, CardHeader, CardTitle, CardDescription } from '../ui/Card';
import { Button } from '../ui/Button';
import { Input } from '../ui/Input';
import { Badge } from '../ui/Badge';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { onboardingApi } from '../../api/onboarding';
import type { SubjectEnrollment } from '../../api/profile';

interface OnboardingWizardProps {
  onComplete: () => void;
}

export const OnboardingWizard: React.FC<OnboardingWizardProps> = ({ onComplete }) => {
  const { user, updateProfile, markOnboardingCompleted } = useAuth();
  const { showToast } = useToast();

  const [currentStep, setCurrentStep] = useState(user?.onboardingCurrentStep || 1);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Resume step on mount if saved
  useEffect(() => {
    let isMounted = true;
    async function checkSavedStep() {
      try {
        const status = await onboardingApi.getStatus();
        if (isMounted && status.onboarding_current_step && status.onboarding_current_step > 1) {
          setCurrentStep(status.onboarding_current_step);
        }
      } catch {
        // Use initial state from user context
      }
    }
    if (!user?.onboardingCompleted) {
      checkSavedStep();
    }
    return () => {
      isMounted = false;
    };
  }, [user?.onboardingCompleted]);

  // Step 1: Academic Standing & Systems
  const [name, setName] = useState(user?.name || 'Sudip Kumar Yadav');
  const [course, setCourse] = useState(user?.major || 'B.Tech Computer Science & Engineering');
  const [university, setUniversity] = useState(user?.university || 'Tribhuvan University / IOE');
  const [academicSystem, setAcademicSystem] = useState<string>(user?.academicSystem || 'semester');
  const [semester, setSemester] = useState(user?.semester || '7th Semester');
  const [trimester, setTrimester] = useState(user?.trimester || '1st Trimester');
  const [academicYear, setAcademicYear] = useState(user?.academicYear || 'Final Year');
  const [gradingSystem, setGradingSystem] = useState<string>(user?.gradingSystem || 'gpa_4');
  const [targetScore, setTargetScore] = useState<string>(() => {
    if (user?.targetScore) return user.targetScore.toString();
    if (user?.gradingSystem === 'percentage') return '85';
    if (user?.gradingSystem === 'cgpa_10') return '8.5';
    return user?.targetGpa?.toString() || '3.85';
  });

  // Step 2: Subjects & Exams
  const [subjects, setSubjects] = useState<SubjectEnrollment[]>([
    {
      code: 'CS-301',
      name: 'Data Structures & Algorithms',
      credits: 4,
      exam_date: '2026-12-15',
      target_grade: 'A+',
    },
    {
      code: 'CS-302',
      name: 'Database Management Systems',
      credits: 4,
      exam_date: '2026-12-22',
      target_grade: 'A',
    },
    {
      code: 'CS-303',
      name: 'Computer Networks & Security',
      credits: 3,
      exam_date: '2026-12-29',
      target_grade: 'A',
    },
  ]);

  // Step 3: Availability & Rhythm
  const [dailyHours, setDailyHours] = useState(user?.dailyAvailabilityHours || 4);
  const [preferredTimes, setPreferredTimes] = useState<string[]>([
    'early_morning',
    'evening',
  ]);

  // Step 4: AI Pacing & Multilingual Language (English, Hindi, Nepali)
  const [difficulty, setDifficulty] = useState<'foundational' | 'balanced' | 'rigorous'>(
    'balanced'
  );
  const [preferredLanguage, setPreferredLanguage] = useState<'en' | 'hi' | 'ne'>('en');
  const [learningGoals, setLearningGoals] = useState<string[]>([
    'Ace Semester Final Exams',
    'Master Core Technical Foundations',
  ]);

  // Switch grading system defaults
  const handleGradingSystemChange = (newSystem: string) => {
    setGradingSystem(newSystem);
    if (newSystem === 'percentage') {
      setTargetScore('85');
    } else if (newSystem === 'cgpa_10') {
      setTargetScore('8.50');
    } else if (newSystem === 'gpa_4') {
      setTargetScore('3.85');
    } else {
      setTargetScore('90');
    }
  };

  // Step saving navigation helper
  const handleNextStep = async () => {
    if (currentStep < 5) {
      const next = currentStep + 1;
      setCurrentStep(next);
      try {
        await onboardingApi.saveStep(next);
      } catch {
        // Silently preserve client state
      }
    }
  };

  // Subject modification helpers
  const handleAddSubject = () => {
    setSubjects((prev) => [
      ...prev,
      {
        code: `CS-${prev.length + 301}`,
        name: 'New Academic Subject',
        credits: 4,
        exam_date: '2026-12-30',
        target_grade: 'A',
      },
    ]);
  };

  const handleRemoveSubject = (index: number) => {
    if (subjects.length <= 1) {
      showToast('error', 'Subject Required', 'You must maintain at least one enrolled subject.');
      return;
    }
    setSubjects((prev) => prev.filter((_, i) => i !== index));
  };

  const handleSubjectChange = (index: number, field: keyof SubjectEnrollment, value: any) => {
    setSubjects((prev) =>
      prev.map((s, i) => (i === index ? { ...s, [field]: value } : s))
    );
  };

  const toggleStudyTime = (timeId: string) => {
    setPreferredTimes((prev) =>
      prev.includes(timeId) ? prev.filter((t) => t !== timeId) : [...prev, timeId]
    );
  };

  const toggleGoal = (goal: string) => {
    setLearningGoals((prev) =>
      prev.includes(goal) ? prev.filter((g) => g !== goal) : [...prev, goal]
    );
  };

  // Submit complete onboarding payload
  const handleSubmitOnboarding = async () => {
    setIsSubmitting(true);
    try {
      const numTargetScore = parseFloat(targetScore) || (gradingSystem === 'percentage' ? 85.0 : 3.85);
      const normalizedGpa = gradingSystem === 'percentage'
        ? Math.min(4.0, (numTargetScore / 100) * 4.0)
        : gradingSystem === 'cgpa_10'
        ? Math.min(4.0, (numTargetScore / 10) * 4.0)
        : Math.min(4.0, numTargetScore);

      // 1. Submit to PostgreSQL backend
      await onboardingApi.submitOnboarding({
        course,
        university,
        academic_system: academicSystem,
        semester: academicSystem === 'semester' ? semester : '',
        trimester: academicSystem === 'trimester' ? trimester : '',
        academic_year: academicYear,
        grading_system: gradingSystem,
        target_score: numTargetScore,
        target_gpa: normalizedGpa,
        daily_available_hours: Number(dailyHours),
        preferred_study_times: preferredTimes,
        topic_difficulty_preference: difficulty,
        learning_goals: learningGoals,
        preferred_language: preferredLanguage,
        subjects,
      });

      // 2. Update local state
      updateProfile({
        name,
        major: course,
        university,
        academicSystem,
        semester: academicSystem === 'semester' ? semester : '',
        trimester: academicSystem === 'trimester' ? trimester : '',
        academicYear,
        gradingSystem,
        targetScore: numTargetScore,
        targetGpa: normalizedGpa,
        gradingScale: gradingSystem === 'cgpa_10' ? '10.0' : gradingSystem === 'percentage' ? '100%' : '4.0',
        dailyAvailabilityHours: Number(dailyHours),
        preferredLanguage:
          preferredLanguage === 'ne' ? 'Nepali' : preferredLanguage === 'hi' ? 'Hindi' : 'English',
        onboardingCompleted: true,
      });

      markOnboardingCompleted();

      showToast(
        'success',
        'Onboarding Complete!',
        `Welcome ${name}! Your autonomous study schedule is now generated.`
      );

      onComplete();
    } catch (err: any) {
      showToast('error', 'Onboarding Submission Failed', err.message || 'Please check your inputs.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const STEPS = [
    { num: 1, title: 'Step 1: Academic Profile' },
    { num: 2, title: 'Step 2: Subjects and Exams' },
    { num: 3, title: 'Step 3: Study Availability' },
    { num: 4, title: 'Step 4: Learning Preferences' },
    { num: 5, title: 'Step 5: Get Started' },
  ];

  return (
    <div className="max-w-3xl mx-auto py-6 px-4 animate-in fade-in duration-300">
      {/* Wizard Header */}
      <div className="text-center mb-8 space-y-2">
        <div className="inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-tr from-indigo-600 via-indigo-500 to-violet-500 shadow-xl shadow-indigo-500/25 mx-auto">
          <BrainCircuit className="h-6 w-6 text-white" />
        </div>
        <h1 className="font-heading text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white">
          Welcome to StudyOrbit AI
        </h1>
        <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 max-w-lg mx-auto">
          Personalize your academic profile, enrolled courses, and weekly schedule to get started.
        </p>

        {/* Progress Stepper Bar */}
        <div className="flex items-start justify-between max-w-2xl mx-auto pt-6 gap-2">
          {STEPS.map((step) => (
            <div key={step.num} className="flex-1 flex flex-col items-center text-center">
              <div
                className={`h-8 w-8 rounded-full flex items-center justify-center font-bold text-xs transition-all ${
                  currentStep === step.num
                    ? 'bg-indigo-600 text-white ring-4 ring-indigo-500/20 shadow-md shadow-indigo-500/25'
                    : currentStep > step.num
                    ? 'bg-emerald-500 text-white'
                    : 'bg-slate-200 dark:bg-slate-800 text-slate-500'
                }`}
              >
                {currentStep > step.num ? <CheckCircle2 className="h-4 w-4" /> : step.num}
              </div>
              <span className="text-[10px] font-semibold text-slate-500 dark:text-slate-400 mt-1.5 hidden sm:block leading-tight">
                {step.title}
              </span>
            </div>
          ))}
        </div>
      </div>

      {/* Step Content */}
      <Card className="p-6 sm:p-8 border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/90 shadow-xl">
        {/* STEP 1: Academic Standing & Systems */}
        {currentStep === 1 && (
          <div className="space-y-4 animate-in fade-in">
            <CardHeader className="p-0 pb-3">
              <CardTitle className="text-lg flex items-center gap-2">
                <GraduationCap className="h-5 w-5 text-indigo-500" />
                Step 1: Student Identity & Course Details
              </CardTitle>
              <CardDescription>
                Identifies your academic institution, academic calendar system, grading model, and target score.
              </CardDescription>
            </CardHeader>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2">
              <Input
                label="Full Name *"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. Sudip Kumar Yadav"
              />
              <Input
                label="Course / Degree Program *"
                value={course}
                onChange={(e) => setCourse(e.target.value)}
                placeholder="e.g. B.Tech Computer Science & Engineering"
              />
              <Input
                label="University / Institution"
                value={university}
                onChange={(e) => setUniversity(e.target.value)}
                placeholder="e.g. Tribhuvan University / IOE"
              />

              {/* Academic System Selector */}
              <div className="space-y-1.5">
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                  Academic System *
                </label>
                <select
                  value={academicSystem}
                  onChange={(e) => setAcademicSystem(e.target.value)}
                  className="w-full h-10 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 text-sm text-slate-800 dark:text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  <option value="semester">Semester System (2 Terms / Year)</option>
                  <option value="annual">Annual / Year System (1 Exam / Year)</option>
                  <option value="trimester">Trimester System (3 Terms / Year)</option>
                  <option value="other">Other / Flexible Modular</option>
                </select>
              </div>

              {/* Conditional Academic Term Controls */}
              {academicSystem === 'semester' && (
                <div className="space-y-1.5">
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                    Current Semester *
                  </label>
                  <select
                    value={semester}
                    onChange={(e) => setSemester(e.target.value)}
                    className="w-full h-10 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 text-sm text-slate-800 dark:text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  >
                    <option value="1st Semester">1st Semester</option>
                    <option value="2nd Semester">2nd Semester</option>
                    <option value="3rd Semester">3rd Semester</option>
                    <option value="4th Semester">4th Semester</option>
                    <option value="5th Semester">5th Semester</option>
                    <option value="6th Semester">6th Semester</option>
                    <option value="7th Semester">7th Semester</option>
                    <option value="8th Semester">8th Semester</option>
                    <option value="9th Semester">9th Semester</option>
                    <option value="10th Semester">10th Semester</option>
                  </select>
                </div>
              )}

              {academicSystem === 'trimester' && (
                <div className="space-y-1.5">
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                    Current Trimester *
                  </label>
                  <select
                    value={trimester}
                    onChange={(e) => setTrimester(e.target.value)}
                    className="w-full h-10 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 text-sm text-slate-800 dark:text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  >
                    <option value="1st Trimester">1st Trimester</option>
                    <option value="2nd Trimester">2nd Trimester</option>
                    <option value="3rd Trimester">3rd Trimester</option>
                  </select>
                </div>
              )}

              {/* Academic Year Selection */}
              <div className="space-y-1.5">
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                  {academicSystem === 'annual' ? 'Current Year of Study *' : 'Academic Year'}
                </label>
                <select
                  value={academicYear}
                  onChange={(e) => setAcademicYear(e.target.value)}
                  className="w-full h-10 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 text-sm text-slate-800 dark:text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  <option value="1st Year">1st Year (Freshman)</option>
                  <option value="2nd Year">2nd Year (Sophomore)</option>
                  <option value="3rd Year">3rd Year (Junior)</option>
                  <option value="4th Year">4th Year (Senior)</option>
                  <option value="Final Year">Final Year</option>
                  <option value="Postgraduate">Postgraduate / Masters</option>
                </select>
              </div>

              {/* Grading System Selector */}
              <div className="space-y-1.5">
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                  Grading Scale System *
                </label>
                <select
                  value={gradingSystem}
                  onChange={(e) => handleGradingSystemChange(e.target.value)}
                  className="w-full h-10 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 text-sm text-slate-800 dark:text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  <option value="gpa_4">4.0 GPA Standard Scale</option>
                  <option value="cgpa_10">10.0 CGPA Scale</option>
                  <option value="percentage">Percentage (%) Scale</option>
                  <option value="custom">Custom Score Scale</option>
                </select>
              </div>

              {/* Dynamic Target Score Input */}
              <Input
                label={
                  gradingSystem === 'percentage'
                    ? 'Target Percentage Goal (% Max 100) *'
                    : gradingSystem === 'cgpa_10'
                    ? 'Target CGPA Goal (10.0 Scale) *'
                    : gradingSystem === 'custom'
                    ? 'Target Academic Score Goal *'
                    : 'Target GPA Goal (4.0 Scale) *'
                }
                type="number"
                step={gradingSystem === 'percentage' ? '0.5' : '0.01'}
                min={gradingSystem === 'percentage' ? '35' : '0.0'}
                max={gradingSystem === 'percentage' ? '100' : gradingSystem === 'cgpa_10' ? '10.0' : '4.0'}
                value={targetScore}
                onChange={(e) => setTargetScore(e.target.value)}
              />
            </div>
          </div>
        )}

        {/* STEP 2: Enrolled Subjects & Examination Dates */}
        {currentStep === 2 && (
          <div className="space-y-4 animate-in fade-in">
            <div className="flex items-center justify-between pb-2 border-b border-slate-100 dark:border-slate-800">
              <div>
                <CardTitle className="text-lg flex items-center gap-2">
                  <BookOpen className="h-5 w-5 text-indigo-500" />
                  Step 2: Enrolled Subjects & Upcoming Exams
                </CardTitle>
                <CardDescription>
                  Our Workload Balancer agent calculates countdowns and allocates study weight according to exam dates.
                </CardDescription>
              </div>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={handleAddSubject}
                className="text-xs font-semibold"
              >
                <Plus className="h-3.5 w-3.5 mr-1 text-indigo-500" />
                Add Subject
              </Button>
            </div>

            <div className="space-y-3 pt-2 max-h-96 overflow-y-auto pr-1">
              {subjects.map((subj, index) => (
                <div
                  key={index}
                  className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/60 space-y-3 relative group"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-xs text-indigo-600 dark:text-indigo-400">
                      Subject #{index + 1}
                    </span>
                    <button
                      type="button"
                      onClick={() => handleRemoveSubject(index)}
                      className="text-slate-400 hover:text-rose-500 p-1 rounded-lg transition-colors"
                      title="Remove Subject"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
                    <Input
                      label="Subject Code"
                      value={subj.code}
                      onChange={(e) => handleSubjectChange(index, 'code', e.target.value)}
                      placeholder="e.g. CS-301"
                    />
                    <div className="sm:col-span-2">
                      <Input
                        label="Subject Name"
                        value={subj.name}
                        onChange={(e) => handleSubjectChange(index, 'name', e.target.value)}
                        placeholder="e.g. Algorithms"
                      />
                    </div>
                    <Input
                      label="Exam Date"
                      type="date"
                      value={subj.exam_date || ''}
                      onChange={(e) => handleSubjectChange(index, 'exam_date', e.target.value)}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* STEP 3: Study Availability & Rhythm */}
        {currentStep === 3 && (
          <div className="space-y-5 animate-in fade-in">
            <CardHeader className="p-0 pb-3">
              <CardTitle className="text-lg flex items-center gap-2">
                <Clock className="h-5 w-5 text-indigo-500" />
                Step 3: Daily Available Study Hours & Times
              </CardTitle>
              <CardDescription>
                Schedule Optimizer allocates deep work blocks within your real daily availability boundaries.
              </CardDescription>
            </CardHeader>

            {/* Slider */}
            <div className="space-y-2 p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/50">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                  Target Daily Study Capacity
                </span>
                <span className="font-bold text-lg text-indigo-600 dark:text-indigo-400 font-mono">
                  {dailyHours} hours / day
                </span>
              </div>
              <input
                type="range"
                min="1"
                max="12"
                step="1"
                value={dailyHours}
                onChange={(e) => setDailyHours(parseInt(e.target.value) || 4)}
                className="w-full accent-indigo-600 h-2 bg-slate-200 dark:bg-slate-700 rounded-lg cursor-pointer"
              />
              <div className="flex justify-between text-[10px] text-slate-400">
                <span>1 hr</span>
                <span>4 hrs (Recommended)</span>
                <span>8 hrs</span>
                <span>12 hrs</span>
              </div>
            </div>

            {/* Preferred Study Windows */}
            <div className="space-y-2">
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                Preferred Study Windows (Select all that apply)
              </label>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {[
                  { id: 'early_morning', label: '🌅 Early Morning', desc: '6:00 AM – 9:00 AM (Peak Focus)' },
                  { id: 'afternoon', label: '☀️ Afternoon', desc: '12:00 PM – 3:00 PM (Revision Blocks)' },
                  { id: 'evening', label: '🌆 Evening', desc: '5:00 PM – 8:00 PM (Practice & Quizzes)' },
                  { id: 'late_evening', label: '🌙 Late Night', desc: '9:00 PM – 12:00 AM (Focused Study)' },
                ].map((time) => {
                  const isSelected = preferredTimes.includes(time.id);
                  return (
                    <button
                      key={time.id}
                      type="button"
                      onClick={() => toggleStudyTime(time.id)}
                      className={`p-3 rounded-xl border text-left transition-all ${
                        isSelected
                          ? 'border-indigo-600 bg-indigo-50/60 dark:bg-indigo-950/40 ring-1 ring-indigo-500'
                          : 'border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/60 hover:border-slate-300'
                      }`}
                    >
                      <div className="font-bold text-xs text-slate-900 dark:text-white flex items-center justify-between">
                        <span>{time.label}</span>
                        {isSelected && <CheckCircle2 className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />}
                      </div>
                      <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">{time.desc}</p>
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        )}

        {/* STEP 4: AI Pacing & Multilingual Language (English, Hindi, Nepali) */}
        {currentStep === 4 && (
          <div className="space-y-5 animate-in fade-in">
            <CardHeader className="p-0 pb-3">
              <CardTitle className="text-lg flex items-center gap-2">
                <Globe className="h-5 w-5 text-indigo-500" />
                Step 4: AI Language, Difficulty & Learning Goals
              </CardTitle>
              <CardDescription>
                Personalize the language and cognitive difficulty of AI explanations, tutor chat, and quiz feedback.
              </CardDescription>
            </CardHeader>

            {/* Multilingual Selector: English, Hindi, Nepali */}
            <div className="space-y-2">
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                Preferred AI Explanation Language
              </label>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                {[
                  {
                    code: 'en' as const,
                    flag: '🇬🇧',
                    name: 'English',
                    native: 'Standard English',
                    sample: 'Divide & conquer breaks problems down.',
                  },
                  {
                    code: 'hi' as const,
                    flag: '🇮🇳',
                    name: 'Hindi',
                    native: 'हिंदी',
                    sample: 'डिवाइड एंड कॉनकर समस्याओं को विभाजित करता है।',
                  },
                  {
                    code: 'ne' as const,
                    flag: '🇳🇵',
                    name: 'Nepali',
                    native: 'नेपाली',
                    sample: 'डिभाइड एण्ड कन्करले समस्याहरूलाई विभाजन गर्दछ।',
                  },
                ].map((lang) => {
                  const isSelected = preferredLanguage === lang.code;
                  return (
                    <button
                      key={lang.code}
                      type="button"
                      onClick={() => setPreferredLanguage(lang.code)}
                      className={`p-3.5 rounded-xl border text-left transition-all relative ${
                        isSelected
                          ? 'border-indigo-600 bg-indigo-50/70 dark:bg-indigo-950/40 ring-2 ring-indigo-500 shadow-sm'
                          : 'border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/60 hover:border-slate-300'
                      }`}
                    >
                      <div className="flex items-center justify-between mb-1">
                        <span className="text-base">{lang.flag}</span>
                        {isSelected && <Badge variant="default" size="sm">Active</Badge>}
                      </div>
                      <h4 className="font-bold text-xs text-slate-900 dark:text-white">
                        {lang.name} ({lang.native})
                      </h4>
                      <p className="text-[10px] text-slate-500 dark:text-slate-400 italic mt-1.5 line-clamp-2">
                        "{lang.sample}"
                      </p>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Difficulty Preference */}
            <div className="space-y-2 pt-2">
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                Topic Difficulty & Pacing
              </label>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                {[
                  { id: 'foundational' as const, title: 'Foundational', desc: 'Intuitive breakdowns, step-by-step proofs' },
                  { id: 'balanced' as const, title: 'Balanced', desc: 'Standard university rigor & exam problems' },
                  { id: 'rigorous' as const, title: 'Rigorous', desc: 'Challenging edge-cases & deep reasoning' },
                ].map((d) => (
                  <button
                    key={d.id}
                    type="button"
                    onClick={() => setDifficulty(d.id)}
                    className={`p-3 rounded-xl border text-left transition-all ${
                      difficulty === d.id
                        ? 'border-indigo-600 bg-indigo-50/60 dark:bg-indigo-950/40 ring-1 ring-indigo-500'
                        : 'border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/60'
                    }`}
                  >
                    <span className="font-bold text-xs text-slate-900 dark:text-white block capitalize">
                      {d.title}
                    </span>
                    <span className="text-[10px] text-slate-500 dark:text-slate-400 mt-0.5 block">
                      {d.desc}
                    </span>
                  </button>
                ))}
              </div>
            </div>

            {/* Learning Goals */}
            <div className="space-y-2 pt-2">
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                Primary Academic Goals
              </label>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {[
                  'Ace Semester Final Exams',
                  'Master Core Technical Foundations',
                  'Prepare for Placement & Campus Interviews',
                  'Maintain Competitive CGPA for Higher Studies',
                ].map((goal) => {
                  const isChecked = learningGoals.includes(goal);
                  return (
                    <button
                      key={goal}
                      type="button"
                      onClick={() => toggleGoal(goal)}
                      className={`p-2.5 rounded-lg border text-left text-xs transition-all flex items-center justify-between ${
                        isChecked
                          ? 'border-indigo-500 bg-indigo-500/10 text-indigo-600 dark:text-indigo-300 font-semibold'
                          : 'border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-400'
                      }`}
                    >
                      <span>{goal}</span>
                      {isChecked && <CheckCircle2 className="h-3.5 w-3.5 text-indigo-500 shrink-0" />}
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        )}

        {/* STEP 5: Review & Launch */}
        {currentStep === 5 && (
          <div className="space-y-5 animate-in fade-in">
            <CardHeader className="p-0 pb-3">
              <CardTitle className="text-lg flex items-center gap-2">
                <Rocket className="h-5 w-5 text-indigo-500" />
                Step 5: Review & Launch Autonomous Study Plan
              </CardTitle>
              <CardDescription>
                Confirm your parameters below. Our 4 collaborative AI agents will index your syllabus upon launch.
              </CardDescription>
            </CardHeader>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/50 space-y-2">
                <h4 className="font-bold text-xs uppercase tracking-wider text-slate-400">
                  Student Profile
                </h4>
                <p className="text-sm font-bold text-slate-900 dark:text-white">{name}</p>
                <p className="text-xs text-slate-600 dark:text-slate-300">{course}</p>
                <p className="text-xs text-slate-500">
                  {university || 'University not specified'} •{' '}
                  {academicSystem === 'annual'
                    ? academicYear
                    : academicSystem === 'trimester'
                    ? `${academicYear} • ${trimester}`
                    : `${academicYear} • ${semester}`}
                </p>
                <div className="flex items-center gap-2 pt-1 flex-wrap">
                  <Badge variant="outline" size="sm">
                    System: {academicSystem === 'annual' ? 'Annual' : academicSystem === 'trimester' ? 'Trimester' : 'Semester'}
                  </Badge>
                  <Badge variant="outline" size="sm">
                    Target:{' '}
                    {gradingSystem === 'percentage'
                      ? `${targetScore}%`
                      : gradingSystem === 'cgpa_10'
                      ? `${targetScore} CGPA`
                      : `${targetScore} GPA`}
                  </Badge>
                </div>
              </div>

              <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/50 space-y-2">
                <h4 className="font-bold text-xs uppercase tracking-wider text-slate-400">
                  Study Rhythm & Language
                </h4>
                <p className="text-xs text-slate-700 dark:text-slate-300">
                  Daily Workload: <strong>{dailyHours} hours / day</strong>
                </p>
                <p className="text-xs text-slate-700 dark:text-slate-300 capitalize">
                  Cognitive Pacing: <strong>{difficulty}</strong>
                </p>
                <p className="text-xs text-slate-700 dark:text-slate-300">
                  AI Language: <strong className="text-indigo-600 dark:text-indigo-400 uppercase">{preferredLanguage === 'ne' ? 'Nepali (नेपाली)' : preferredLanguage === 'hi' ? 'Hindi (हिंदी)' : 'English'}</strong>
                </p>
                <p className="text-xs text-slate-700 dark:text-slate-300">
                  Enrolled Subjects: <strong>{subjects.length} courses</strong>
                </p>
              </div>
            </div>

            {/* Subject preview */}
            <div className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/50">
              <h5 className="font-bold text-xs text-slate-700 dark:text-slate-300 mb-2">
                Enrolled Examination Roadmap:
              </h5>
              <div className="flex flex-wrap gap-2">
                {subjects.map((s) => (
                  <span
                    key={s.code}
                    className="px-2.5 py-1 rounded-lg bg-indigo-500/10 border border-indigo-500/20 text-indigo-600 dark:text-indigo-400 text-xs font-semibold"
                  >
                    {s.code}: {s.name} ({s.exam_date || 'No Exam Date'})
                  </span>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* Navigation Buttons */}
        <div className="flex items-center justify-between pt-6 mt-6 border-t border-slate-100 dark:border-slate-800">
          {currentStep > 1 ? (
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setCurrentStep((prev) => prev - 1)}
              className="text-xs font-semibold"
            >
              <ChevronLeft className="h-4 w-4 mr-1" />
              Previous
            </Button>
          ) : (
            <div />
          )}

          {currentStep < 5 ? (
            <Button
              type="button"
              variant="primary"
              size="sm"
              onClick={handleNextStep}
              className="text-xs font-bold"
            >
              Next Step
              <ChevronRight className="h-4 w-4 ml-1" />
            </Button>
          ) : (
            <Button
              type="button"
              variant="primary"
              size="sm"
              onClick={handleSubmitOnboarding}
              isLoading={isSubmitting}
              className="font-bold text-xs bg-gradient-to-r from-indigo-600 to-violet-600 hover:from-indigo-500 hover:to-violet-500"
            >
              <Rocket className="h-4 w-4 mr-1.5" />
              Launch Autonomous Study Plan
            </Button>
          )}
        </div>
      </Card>
    </div>
  );
};
