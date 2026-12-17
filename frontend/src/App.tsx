import React, { Suspense, lazy, useState, useEffect } from 'react';
import { Orbit } from 'lucide-react';
import { ThemeProvider, useTheme } from './context/ThemeContext';
import { ToastProvider } from './context/ToastContext';
import { AuthProvider, useAuth } from './context/AuthContext';
import { CollapsibleSidebar, NavPageId } from './components/layout/CollapsibleSidebar';
import { TopNavbar } from './components/layout/TopNavbar';
import { CommandPalette } from './components/layout/CommandPalette';
import { OnboardingWizard } from './components/onboarding/OnboardingWizard';
import { UpcomingFeaturePlaceholder } from './components/ui/UpcomingFeaturePlaceholder';

// Eager Core Views for Instant First Paint
import { LandingPage } from './pages/LandingPage';
import { AuthPage } from './pages/AuthPage';
import { DashboardPage } from './pages/DashboardPage';
import { HelpSupportPage } from './pages/HelpSupportPage';
import { AboutPage } from './pages/AboutPage';

// Lazy-Loaded Heavy Workspace, Diagram, Chart, Calendar & Admin Modules (Code-Split Chunks)
const SubjectsPage = lazy(() =>
  import('./pages/SubjectsPage').then((m) => ({ default: m.SubjectsPage }))
);
const DocumentLibraryPage = lazy(() =>
  import('./pages/DocumentLibraryPage').then((m) => ({ default: m.DocumentLibraryPage }))
);
const AiTutorPage = lazy(() =>
  import('./pages/AiTutorPage').then((m) => ({ default: m.AiTutorPage }))
);
const AnalyticsPage = lazy(() =>
  import('./pages/AnalyticsPage').then((m) => ({ default: m.AnalyticsPage }))
);
const FocusTimerPage = lazy(() =>
  import('./pages/FocusTimerPage').then((m) => ({ default: m.FocusTimerPage }))
);
const SettingsPage = lazy(() =>
  import('./pages/SettingsPage').then((m) => ({ default: m.SettingsPage }))
);
const StudyPlannerPage = lazy(() =>
  import('./pages/StudyPlannerPage').then((m) => ({ default: m.StudyPlannerPage }))
);
const LearningStudioPage = lazy(() =>
  import('./components/learning/LearningStudioPage').then((m) => ({ default: m.LearningStudioPage }))
);
const QuizExamPage = lazy(() =>
  import('./pages/QuizExamPage').then((m) => ({ default: m.QuizExamPage }))
);
const AiVivaPage = lazy(() =>
  import('./pages/AiVivaPage').then((m) => ({ default: m.AiVivaPage }))
);
const DigitalLearningTwinPage = lazy(() =>
  import('./pages/DigitalLearningTwinPage').then((m) => ({ default: m.DigitalLearningTwinPage }))
);
const KnowledgeGraphPage = lazy(() =>
  import('./pages/KnowledgeGraphPage').then((m) => ({ default: m.KnowledgeGraphPage }))
);
const ExamSurvivalPage = lazy(() =>
  import('./pages/ExamSurvivalPage').then((m) => ({ default: m.ExamSurvivalPage }))
);
const AdminDashboardPage = lazy(() =>
  import('./pages/AdminDashboardPage').then((m) => ({ default: m.AdminDashboardPage }))
);
const AdminSettingsPage = lazy(() =>
  import('./pages/AdminSettingsPage').then((m) => ({ default: m.AdminSettingsPage }))
);
const NotificationsPage = lazy(() =>
  import('./pages/NotificationsPage').then((m) => ({ default: m.NotificationsPage }))
);

const VALID_PAGES: NavPageId[] = [
  'landing',
  'login',
  'onboarding',
  'dashboard',
  'planner',
  'subjects',
  'documents',
  'tutor',
  'learning-studio',
  'quiz',
  'viva',
  'twin',
  'graph',
  'survival',
  'analytics',
  'agents',
  'timer',
  'notifications',
  'settings',
  'help',
  'about',
  'admin',
  'admin-users',
  'admin-health',
  'admin-agents',
  'admin-usage',
  'admin-analytics',
  'admin-announcements',
  'admin-feedback',
  'admin-logs',
  'admin-settings',
];

const PageLoadingFallback: React.FC = () => (
  <div className="min-h-[45vh] flex flex-col items-center justify-center gap-3 text-slate-500">
    <div className="h-8 w-8 animate-spin rounded-full border-2 border-indigo-600 border-t-transparent" />
    <p className="text-xs font-medium">Loading workspace module...</p>
  </div>
);

const AppContent: React.FC = () => {
  const { user, isAuthenticated, isOnboardingCompleted, isLoadingSession } = useAuth();
  const { setThemePreference } = useTheme();
  const [hasUnsavedSettings, setHasUnsavedSettings] = useState(false);

  // Sync saved backend theme preference when user profile loads
  useEffect(() => {
    if (
      user?.themePreference === 'light' ||
      user?.themePreference === 'dark' ||
      user?.themePreference === 'system'
    ) {
      setThemePreference(user.themePreference);
    }
  }, [user?.themePreference]);

  // Sync page state with window.location.hash
  const [currentPage, setCurrentPage] = useState<NavPageId>(() => {
    const rawHash = window.location.hash.replace('#/', '').replace('#', '').split('?')[0];
    if (rawHash === 'register') {
      try {
        sessionStorage.setItem('studyorbit_auth_initial_mode', 'signup');
      } catch {
        // ignore storage access issues
      }
      return 'login';
    }
    if (rawHash === 'verify-email' || rawHash === 'check-inbox') {
      return 'login';
    }
    return VALID_PAGES.includes(rawHash as NavPageId) ? (rawHash as NavPageId) : 'dashboard';
  });

  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);
  const [isSearchOpen, setIsSearchOpen] = useState(false);

  // Update hash when page changes (guarding unsaved settings changes cleanly)
  const handleNavigate = (page: NavPageId) => {
    if (currentPage === 'settings' && page !== 'settings' && hasUnsavedSettings) {
      const leave = window.confirm('You have unsaved changes in Settings. Leave without saving?');
      if (!leave) return;
      setHasUnsavedSettings(false);
    }
    setCurrentPage(page);
    window.location.hash = `#/${page}`;
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  // Listen to browser hash change (back/forward)
  useEffect(() => {
    const handleHashChange = () => {
      const raw = window.location.hash.replace('#/', '').replace('#', '').split('?')[0];
      if (raw === 'register') {
        try {
          sessionStorage.setItem('studyorbit_auth_initial_mode', 'signup');
        } catch {
          // ignore
        }
        setCurrentPage('login');
        return;
      }
      const targetPage =
        raw === 'verify-email' || raw === 'check-inbox' ? 'login' : (raw as NavPageId);
      if (targetPage && targetPage !== currentPage && VALID_PAGES.includes(targetPage)) {
        setCurrentPage(targetPage);
      }
    };
    window.addEventListener('hashchange', handleHashChange);
    return () => window.removeEventListener('hashchange', handleHashChange);
  }, [currentPage]);

  // Route Protection & Role Authorization Guards
  useEffect(() => {
    if (isLoadingSession) return;

    // 1. Unauthenticated users cannot access protected pages
    if (!isAuthenticated && currentPage !== 'landing' && currentPage !== 'login') {
      handleNavigate('login');
      return;
    }

    // 2. Students cannot access administrative pages or internal Agent Command Center
    if (user?.role === 'student' && (currentPage.startsWith('admin') || currentPage === 'agents')) {
      handleNavigate('dashboard');
      return;
    }

    // 3. Admin user redirected to admin overview by default on login, admin-agents for agents, or admin-settings from settings
    if (user?.role === 'admin' && (currentPage === 'dashboard' || currentPage === 'planner')) {
      handleNavigate('admin');
      return;
    }

    if (user?.role === 'admin' && currentPage === 'agents') {
      handleNavigate('admin-agents');
      return;
    }

    if (user?.role === 'admin' && currentPage === 'settings') {
      handleNavigate('admin-settings');
      return;
    }
  }, [currentPage, isAuthenticated, user?.role, isLoadingSession]);

  // Branded Loading Screen while verifying active session
  if (isLoadingSession) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#F8FAFC] dark:bg-[#0F172A]">
        <div className="flex flex-col items-center gap-3 text-slate-600 dark:text-slate-300">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-tr from-indigo-600 to-violet-500 text-white shadow-lg">
            <Orbit className="h-5 w-5 animate-pulse" />
          </div>
          <span className="font-heading font-bold text-sm text-slate-900 dark:text-white">
            StudyOrbit AI
          </span>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Loading your workspace...
          </p>
        </div>
      </div>
    );
  }

  // If on Landing Page, render full width
  if (currentPage === 'landing') {
    return <LandingPage onNavigate={handleNavigate} />;
  }

  // If on Login / Register Page, render full width auth view
  if (currentPage === 'login') {
    return <AuthPage onNavigate={handleNavigate} />;
  }

  // Render Page Component with Onboarding Guard
  const renderActivePage = () => {
    if (
      currentPage === 'onboarding' ||
      (!isOnboardingCompleted && currentPage === 'dashboard' && user?.role === 'student')
    ) {
      return <OnboardingWizard onComplete={() => handleNavigate('dashboard')} />;
    }

    switch (currentPage) {
      case 'dashboard':
        return <DashboardPage onNavigate={handleNavigate} />;
      case 'planner':
        return <StudyPlannerPage onNavigate={handleNavigate} />;
      case 'subjects':
        return <SubjectsPage />;
      case 'documents':
        return <DocumentLibraryPage />;
      case 'tutor':
        return <AiTutorPage onNavigate={(p) => handleNavigate(p as NavPageId)} />;
      case 'learning-studio':
        return <LearningStudioPage />;
      case 'quiz':
        return <QuizExamPage onNavigate={(p) => handleNavigate(p as NavPageId)} />;
      case 'viva':
        return <AiVivaPage onNavigate={(p) => handleNavigate(p as NavPageId)} />;
      case 'analytics':
        return <AnalyticsPage onNavigate={handleNavigate} />;
      case 'agents':
        return user?.role === 'admin' ? (
          <AdminDashboardPage initialTab="ai-monitoring" />
        ) : (
          <DashboardPage onNavigate={handleNavigate} />
        );
      case 'timer':
        return <FocusTimerPage onNavigate={handleNavigate} />;
      case 'notifications':
        return <NotificationsPage onNavigate={handleNavigate} />;
      case 'help':
        return <HelpSupportPage onNavigate={handleNavigate} />;
      case 'about':
        return <AboutPage onNavigate={handleNavigate} />;
      case 'settings':
        return user?.role === 'admin' ? (
          <AdminSettingsPage />
        ) : (
          <SettingsPage
            onNavigate={(page) => handleNavigate(page as NavPageId)}
            onDirtyChange={setHasUnsavedSettings}
          />
        );
      case 'admin-settings':
        return user?.role === 'admin' ? (
          <AdminSettingsPage />
        ) : (
          <DashboardPage onNavigate={handleNavigate} />
        );

      case 'twin':
        return <DigitalLearningTwinPage onNavigate={handleNavigate} />;
      case 'graph':
        return <KnowledgeGraphPage onNavigate={handleNavigate} />;
      case 'survival':
        return <ExamSurvivalPage onNavigate={handleNavigate} />;

      // Administrator Pages
      case 'admin':
        return user?.role === 'admin' ? (
          <AdminDashboardPage initialTab="overview" />
        ) : (
          <DashboardPage onNavigate={handleNavigate} />
        );
      case 'admin-users':
        return user?.role === 'admin' ? (
          <AdminDashboardPage initialTab="users" />
        ) : (
          <DashboardPage onNavigate={handleNavigate} />
        );
      case 'admin-health':
        return user?.role === 'admin' ? (
          <AdminDashboardPage initialTab="health" />
        ) : (
          <DashboardPage onNavigate={handleNavigate} />
        );
      case 'admin-agents':
        return user?.role === 'admin' ? (
          <AdminDashboardPage initialTab="ai-monitoring" />
        ) : (
          <DashboardPage onNavigate={handleNavigate} />
        );
      case 'admin-usage':
        return user?.role === 'admin' ? (
          <AdminDashboardPage initialTab="ai-usage" />
        ) : (
          <DashboardPage onNavigate={handleNavigate} />
        );
      case 'admin-analytics':
        return user?.role === 'admin' ? (
          <AdminDashboardPage initialTab="analytics" />
        ) : (
          <DashboardPage onNavigate={handleNavigate} />
        );
      case 'admin-announcements':
        return user?.role === 'admin' ? (
          <AdminDashboardPage initialTab="announcements" />
        ) : (
          <DashboardPage onNavigate={handleNavigate} />
        );
      case 'admin-feedback':
        return (
          <UpcomingFeaturePlaceholder
            title="Student Feedback Management"
            benefit="Centralizes student issue reports and quality review notes."
            description="Review workflow for student quality reports, syllabus parser corrections, and feature requests."
            onBack={() => handleNavigate('admin')}
          />
        );
      case 'admin-logs':
        return user?.role === 'admin' ? (
          <AdminDashboardPage initialTab="audit-logs" />
        ) : (
          <DashboardPage onNavigate={handleNavigate} />
        );

      default:
        return <DashboardPage onNavigate={handleNavigate} />;
    }
  };

  return (
    <div
      data-testid="app-shell"
      className="h-[100dvh] w-full flex overflow-hidden bg-[#F8FAFC] dark:bg-[#0F172A] text-slate-900 dark:text-slate-100 transition-colors"
    >
      <CollapsibleSidebar
        currentPage={currentPage}
        onNavigate={handleNavigate}
        isCollapsed={isSidebarCollapsed}
        onToggleCollapse={() => setIsSidebarCollapsed(!isSidebarCollapsed)}
        isOpenMobile={isMobileSidebarOpen}
        onCloseMobile={() => setIsMobileSidebarOpen(false)}
      />

      <div className="flex-1 flex flex-col min-w-0 min-h-0 h-full">
        <TopNavbar
          currentPage={currentPage}
          onNavigate={handleNavigate}
          onOpenMobileSidebar={() => setIsMobileSidebarOpen(true)}
          onOpenSearch={() => setIsSearchOpen(true)}
        />

        <main
          data-testid="app-main-scroll"
          className={`flex-1 min-h-0 w-full min-w-0 ${
            currentPage === 'tutor'
              ? 'flex flex-col overflow-hidden p-2 sm:p-3 lg:p-4'
              : currentPage === 'notifications'
              ? 'overflow-y-auto overflow-x-hidden md:overflow-hidden'
              : 'overflow-y-auto overflow-x-hidden'
          }`}
        >
          {currentPage === 'tutor' ? (
            <Suspense fallback={<PageLoadingFallback />}>{renderActivePage()}</Suspense>
          ) : (
            <div
              className={`w-full mx-auto ${
                currentPage === 'notifications'
                  ? 'max-w-5xl p-4 sm:p-6 lg:p-8 md:h-full md:min-h-0 md:flex md:flex-col'
                  : 'max-w-7xl p-4 sm:p-6 lg:p-8'
              }`}
            >
              <Suspense fallback={<PageLoadingFallback />}>{renderActivePage()}</Suspense>
            </div>
          )}
        </main>
      </div>

      <CommandPalette
        isOpen={isSearchOpen}
        onClose={() => setIsSearchOpen(false)}
        onNavigate={handleNavigate}
      />
    </div>
  );
};

export const App: React.FC = () => {
  return (
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <AppContent />
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  );
};
