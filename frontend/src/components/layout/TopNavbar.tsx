import React, { useState } from 'react';
import {
  Menu,
  Search,
  Bell,
  Sun,
  Moon,
  ChevronRight,
  Shield,
  GraduationCap,
  CheckCheck,
  Settings,
  HelpCircle,
  Info,
  LogOut,
  ChevronDown,
} from 'lucide-react';
import { useTheme } from '../../context/ThemeContext';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { notificationsApi } from '../../api/notifications';
import { Badge } from '../ui/Badge';
import { UserAvatar } from '../ui/UserAvatar';
import type { NavPageId } from './CollapsibleSidebar';

interface TopNavbarProps {
  currentPage: NavPageId;
  onNavigate: (page: NavPageId) => void;
  onOpenMobileSidebar: () => void;
  onOpenSearch: () => void;
}

export const TopNavbar: React.FC<TopNavbarProps> = ({
  currentPage,
  onNavigate,
  onOpenMobileSidebar,
  onOpenSearch,
}) => {
  const { theme, toggleTheme } = useTheme();
  const { user, logout } = useAuth();
  const { showToast } = useToast();
  const [showNotifications, setShowNotifications] = useState(false);
  const [showAccountMenu, setShowAccountMenu] = useState(false);

  const userNotifications = React.useMemo(() => {
    if (!user) return [];
    const list = [];
    if (user.role === 'admin') {
      list.push({
        id: 'notif_admin_1',
        title: 'Institutional Control Center Active',
        message: 'PostgreSQL telemetry, role governance, and student directory are operational.',
        time: 'Live',
        unread: false,
        type: 'system',
      });
    } else {
      list.push({
        id: 'notif_stud_1',
        title: 'Welcome to StudyOrbit AI',
        message: user.name
          ? `Hello ${user.name}! Your personalized learning workspace is ready.`
          : 'Your personalized learning workspace is ready.',
        time: 'Synced',
        unread: false,
        type: 'system',
      });
      if (!user.university || !user.major) {
        list.push({
          id: 'notif_stud_2',
          title: 'Complete Onboarding Setup',
          message: 'Set up your degree program, enrolled subjects, and exam dates to unlock tailored scheduling.',
          time: 'Action Required',
          unread: true,
          type: 'reminder',
        });
      }
    }
    return list;
  }, [user]);

  const [notifications, setNotifications] = useState(userNotifications);

  React.useEffect(() => {
    setNotifications(userNotifications);
  }, [userNotifications]);

  // Close dropdown menus cleanly on Escape key
  React.useEffect(() => {
    if (!showNotifications && !showAccountMenu) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setShowNotifications(false);
        setShowAccountMenu(false);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [showNotifications, showAccountMenu]);

  // Load real categorized notifications for authenticated students & stay synced on notification actions
  React.useEffect(() => {
    let mounted = true;
    if (!user || user.role !== 'student') return;

    const refreshNotifications = () => {
      notificationsApi
        .list({ sync: false, limit: 25 })
        .then((res) => {
          if (!mounted) return;
          const mapped = res.notifications.map((n) => ({
            id: `notif_${n.id}`,
            dbId: n.id,
            title: n.title,
            message: n.message,
            time: new Date(n.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
            unread: !n.is_read,
            type: n.notification_type,
          }));
          setNotifications(mapped);
        })
        .catch(() => {
          // Fallback quietly to baseline session notifications
        });
    };

    if (currentPage !== 'notifications') {
      refreshNotifications();
    }

    const onSyncEvent = () => refreshNotifications();
    window.addEventListener('studyorbit:notifications-updated', onSyncEvent);
    return () => {
      mounted = false;
      window.removeEventListener('studyorbit:notifications-updated', onSyncEvent);
    };
  }, [user, currentPage]);

  const unreadCount = notifications.filter((n) => n.unread).length;

  const markSingleRead = async (notifId: string, dbId?: number) => {
    setNotifications((prev) =>
      prev.map((n) => (n.id === notifId ? { ...n, unread: false } : n))
    );
    if (user?.role === 'student' && dbId) {
      try {
        await notificationsApi.markRead(dbId);
      } catch {
        // Quiet
      }
    }
  };

  const markAllRead = async () => {
    setNotifications((prev) => prev.map((n) => ({ ...n, unread: false })));
    if (user?.role === 'student') {
      try {
        await notificationsApi.markAllRead();
      } catch {
        // Quiet
      }
    }
    showToast('info', 'Notifications cleared', 'All unread notifications marked as read.');
  };

  const pageNames: Record<NavPageId, string> = {
    landing: 'Home & Features',
    login: 'Sign In / Register',
    onboarding: 'Get Started Setup',
    dashboard: 'Dashboard',
    planner: 'Smart Study Planner',
    subjects: 'My Subjects',
    documents: 'Document Library',
    tutor: 'AI Tutor Studio',
    'learning-studio': 'Learning Studio',
    quiz: 'Quiz and Mock Exams',
    viva: 'AI Viva Simulator',
    twin: 'Digital Learning Twin',
    graph: 'Knowledge Graph',
    survival: 'Exam Survival Mode',
    analytics: 'Learning Analytics',
    agents: 'AI Agent Center',
    timer: 'Focus Timer',
    notifications: 'Notifications Center',
    settings: 'Settings',
    help: 'Help and Support',
    about: 'About StudyOrbit AI',
    'admin-settings': 'Administrator Settings & Platform Governance',
    admin: 'Institutional Director Overview',
    'admin-users': 'Student & User Accounts Management',
    'admin-health': 'System Health & Diagnostics',
    'admin-agents': 'AI Agent Command Center',
    'admin-usage': 'AI Usage & Quotas',
    'admin-analytics': 'Application Analytics',
    'admin-announcements': 'Institutional Announcements',
    'admin-feedback': 'Feedback Management',
    'admin-logs': 'Audit Logs',
  };

  const isAdmin = user?.role === 'admin';

  return (
    <header
      data-testid="app-header"
      className="relative z-40 shrink-0 w-full h-16 border-b border-slate-200 dark:border-slate-800 bg-white/95 dark:bg-[#0F172A]/95 backdrop-blur-md px-3 sm:px-6 flex items-center justify-between gap-2"
    >
      {/* Left: Mobile hamburger & Breadcrumbs */}
      <div className="flex items-center gap-2 sm:gap-3 min-w-0">
        <button
          onClick={onOpenMobileSidebar}
          className="lg:hidden p-2 rounded-lg text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
          aria-label="Open sidebar navigation"
        >
          <Menu className="h-5 w-5" />
        </button>

        {/* Breadcrumb Navigation */}
        <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 text-xs">
          <span
            onClick={() => onNavigate(isAdmin ? 'admin' : 'dashboard')}
            className="text-slate-400 hover:text-indigo-500 cursor-pointer font-medium transition-colors hidden sm:inline"
          >
            StudyOrbit
          </span>
          <ChevronRight className="h-3.5 w-3.5 text-slate-400 hidden sm:inline" />
          <span className="font-heading font-bold text-slate-800 dark:text-slate-100">
            {pageNames[currentPage] || 'Dashboard'}
          </span>
        </nav>
      </div>

      {/* Center/Right: Global Search, Role Badge, Theme, Notifications, Avatar */}
      <div className="flex items-center gap-2 sm:gap-3">
        {/* Global Search Button (Cmd+K) */}
        <button
          onClick={onOpenSearch}
          className="flex items-center gap-2 px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/60 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 hover:border-slate-300 dark:hover:border-slate-600 text-xs transition-all w-28 sm:w-52 justify-between group"
          title="Search actions, subjects, study tools (Ctrl+K)"
        >
          <span className="flex items-center gap-2 truncate">
            <Search className="h-3.5 w-3.5 group-hover:text-indigo-500 transition-colors" />
            <span className="hidden sm:inline">Search anything...</span>
            <span className="sm:hidden">Search...</span>
          </span>
          <kbd className="hidden sm:inline-block px-1.5 py-0.5 text-[10px] font-mono rounded bg-slate-200 dark:bg-slate-700 text-slate-500 dark:text-slate-300 border border-slate-300 dark:border-slate-600">
            ⌘K
          </kbd>
        </button>

        {/* Real Authenticated Role Badge (Server-verified, read-only) */}
        {user && (
          <div className="hidden md:flex items-center gap-1.5 text-xs font-semibold">
            {isAdmin ? (
              <span className="flex items-center gap-1.5 text-violet-600 dark:text-violet-300 bg-violet-50 dark:bg-violet-950/40 border border-violet-500/20 px-2 py-0.5 rounded-md">
                <Shield className="h-3.5 w-3.5 text-violet-500" />
                Institutional Admin
              </span>
            ) : (
              <span className="flex items-center gap-1.5 text-indigo-600 dark:text-indigo-300 bg-indigo-50 dark:bg-indigo-950/40 border border-indigo-500/20 px-2 py-0.5 rounded-md">
                <GraduationCap className="h-3.5 w-3.5 text-indigo-500" />
                Student
              </span>
            )}
          </div>
        )}

        {/* Theme Toggle (Light / Dark) */}
        <button
          onClick={toggleTheme}
          className="p-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/60 text-slate-600 dark:text-slate-300 hover:text-indigo-500 transition-colors"
          title={`Switch to ${theme === 'dark' ? 'Light' : 'Dark'} mode`}
          aria-label="Toggle visual theme"
        >
          {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
        </button>

        {/* Notification Bell with Badge & Dropdown */}
        <div className="relative">
          <button
            onClick={() => setShowNotifications(!showNotifications)}
            className="p-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/60 text-slate-600 dark:text-slate-300 hover:text-indigo-500 relative transition-colors"
            title="Notifications"
            aria-label="Notifications"
          >
            <Bell className="h-4 w-4" />
            {unreadCount > 0 && (
              <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-rose-500 text-white text-[10px] font-bold flex items-center justify-center ring-2 ring-white dark:ring-[#0F172A]">
                {unreadCount > 99 ? '99+' : unreadCount}
              </span>
            )}
          </button>

          {/* Notifications Dropdown Drawer */}
          {showNotifications && (
            <>
              <div
                className="fixed inset-0 z-40"
                onClick={() => setShowNotifications(false)}
              />
              <div className="absolute right-0 mt-2 w-80 sm:w-96 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-2xl p-4 z-50 text-slate-900 dark:text-slate-100 animate-in fade-in-50 zoom-in-95">
                <div className="flex items-center justify-between pb-3 border-b border-slate-100 dark:border-slate-800">
                  <div className="flex items-center gap-2">
                    <h4 className="font-heading font-bold text-sm">Notifications</h4>
                    {unreadCount > 0 && (
                      <Badge variant="destructive" size="sm">
                        {unreadCount} new
                      </Badge>
                    )}
                  </div>
                  {unreadCount > 0 && (
                    <button
                      onClick={markAllRead}
                      className="text-[11px] text-indigo-500 hover:underline flex items-center gap-1 font-medium"
                    >
                      <CheckCheck className="h-3 w-3" />
                      Mark all read
                    </button>
                  )}
                </div>

                <div className="py-2 divide-y divide-slate-100 dark:divide-slate-800/80 max-h-80 overflow-y-auto">
                  {notifications.length > 0 ? (
                    notifications.slice(0, 8).map((notif: any) => (
                      <button
                        type="button"
                        key={notif.id}
                        onClick={() => markSingleRead(notif.id, notif.dbId)}
                        className={`w-full text-left py-2.5 px-2 flex flex-col gap-1 transition-colors hover:bg-slate-50 dark:hover:bg-slate-800/60 rounded-lg ${
                          notif.unread ? 'bg-indigo-50/50 dark:bg-indigo-950/20' : ''
                        }`}
                      >
                        <div className="flex items-center justify-between w-full">
                          <span className="font-semibold text-xs text-slate-800 dark:text-slate-200">
                            {notif.title}
                          </span>
                          <span className="text-[10px] text-slate-400">{notif.time}</span>
                        </div>
                        <p className="text-[11px] text-slate-500 dark:text-slate-400 leading-snug">
                          {notif.message}
                        </p>
                      </button>
                    ))
                  ) : (
                    <div className="py-8 text-center text-xs text-slate-400">
                      No notifications available
                    </div>
                  )}
                </div>

                <div className="pt-2 border-t border-slate-100 dark:border-slate-800 text-center">
                  <button
                    onClick={() => {
                      setShowNotifications(false);
                      onNavigate(isAdmin ? 'admin-agents' : 'notifications');
                    }}
                    className="text-xs text-indigo-500 dark:text-indigo-400 font-semibold hover:underline"
                  >
                    {isAdmin ? 'Open AI Agent Command Center' : 'View All Notifications'} &rarr;
                  </button>
                </div>
              </div>
            </>
          )}
        </div>

        {/* Working Account Menu */}
        {user && (
          <div className="relative">
            <button
              type="button"
              onClick={() => setShowAccountMenu((v) => !v)}
              aria-expanded={showAccountMenu}
              aria-haspopup="menu"
              aria-label="Open account menu"
              className="flex items-center gap-2 pl-1 pr-2 py-1 rounded-xl hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors group"
              title={`Account menu (${user.name})`}
            >
              <UserAvatar
                name={user.name}
                avatarUrl={user.avatarUrl}
                size="sm"
                showBorder={true}
              />
              <span className="hidden xl:inline text-xs font-semibold text-slate-700 dark:text-slate-200 max-w-[120px] truncate">
                {user.name}
              </span>
              <ChevronDown className="h-3.5 w-3.5 text-slate-400 hidden sm:inline" />
            </button>

            {showAccountMenu && (
              <>
                <div className="fixed inset-0 z-40" onClick={() => setShowAccountMenu(false)} />
                <div
                  role="menu"
                  className="absolute right-0 mt-2 w-56 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-2xl p-2 z-50 text-xs"
                >
                  <div className="px-3 py-2 border-b border-slate-100 dark:border-slate-800 mb-1">
                    <p className="font-bold text-slate-900 dark:text-white truncate">{user.name}</p>
                    <p className="text-[11px] text-slate-400 truncate">{user.email}</p>
                  </div>
                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => {
                      setShowAccountMenu(false);
                      onNavigate(isAdmin ? 'admin-settings' : 'settings');
                    }}
                    className="w-full flex items-center gap-2 px-3 py-2 rounded-xl text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 text-left"
                  >
                    <Settings className="h-3.5 w-3.5 text-slate-400" />
                    Settings
                  </button>
                  {!isAdmin && (
                    <>
                      <button
                        type="button"
                        role="menuitem"
                        onClick={() => {
                          setShowAccountMenu(false);
                          onNavigate('help');
                        }}
                        className="w-full flex items-center gap-2 px-3 py-2 rounded-xl text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 text-left"
                      >
                        <HelpCircle className="h-3.5 w-3.5 text-slate-400" />
                        Help and Support
                      </button>
                      <button
                        type="button"
                        role="menuitem"
                        onClick={() => {
                          setShowAccountMenu(false);
                          onNavigate('about');
                        }}
                        className="w-full flex items-center gap-2 px-3 py-2 rounded-xl text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 text-left"
                      >
                        <Info className="h-3.5 w-3.5 text-slate-400" />
                        About StudyOrbit AI
                      </button>
                    </>
                  )}
                  <div className="border-t border-slate-100 dark:border-slate-800 mt-1 pt-1">
                    <button
                      type="button"
                      role="menuitem"
                      onClick={async () => {
                        setShowAccountMenu(false);
                        await logout();
                        onNavigate('login');
                      }}
                      className="w-full flex items-center gap-2 px-3 py-2 rounded-xl text-rose-600 dark:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-950/40 text-left font-semibold"
                    >
                      <LogOut className="h-3.5 w-3.5" />
                      Sign Out
                    </button>
                  </div>
                </div>
              </>
            )}
          </div>
        )}
      </div>
    </header>
  );
};
