import React from 'react';
import {
  LayoutDashboard,
  Calendar,
  BookOpen,
  MessageSquare,
  Timer,
  Award,
  BarChart3,
  Settings,
  ShieldCheck,
  ChevronLeft,
  ChevronRight,
  LogOut,
  Orbit,
  Sparkles,
  Users,
  Server,
  Activity,
  Cpu,
  FileText,
  Zap,
  Network,
  Flame,
  HelpCircle,
  Info,
  Bell,
  Megaphone,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { UserAvatar } from '../ui/UserAvatar';
import { cn } from '../../lib/utils';

export type NavPageId =
  | 'landing'
  | 'login'
  | 'onboarding'
  | 'dashboard'
  | 'planner'
  | 'subjects'
  | 'documents'
  | 'tutor'
  | 'learning-studio'
  | 'quiz'
  | 'viva'
  | 'twin'
  | 'graph'
  | 'survival'
  | 'analytics'
  | 'agents'
  | 'timer'
  | 'notifications'
  | 'settings'
  | 'help'
  | 'about'
  | 'admin'
  | 'admin-users'
  | 'admin-health'
  | 'admin-agents'
  | 'admin-usage'
  | 'admin-analytics'
  | 'admin-announcements'
  | 'admin-feedback'
  | 'admin-logs'
  | 'admin-settings';

interface SidebarProps {
  currentPage: NavPageId;
  onNavigate: (page: NavPageId) => void;
  isCollapsed: boolean;
  onToggleCollapse: () => void;
  isOpenMobile: boolean;
  onCloseMobile: () => void;
}

export const CollapsibleSidebar: React.FC<SidebarProps> = ({
  currentPage,
  onNavigate,
  isCollapsed,
  onToggleCollapse,
  isOpenMobile,
  onCloseMobile,
}) => {
  const { user, logout } = useAuth();
  const isAdmin = user?.role === 'admin';

  // Navigation sections customized for Student vs Administrator
  const studentNavSections: Array<{
    title: string;
    items: Array<{ id: NavPageId; label: string; icon: React.FC<{ className?: string }>; badge?: string }>;
  }> = [
    {
      title: 'Learn and Organize',
      items: [
        { id: 'dashboard' as NavPageId, label: 'Dashboard', icon: LayoutDashboard },
        { id: 'subjects' as NavPageId, label: 'My Subjects', icon: BookOpen },
        { id: 'documents' as NavPageId, label: 'Document Library', icon: FileText },
        { id: 'planner' as NavPageId, label: 'Smart Study Planner', icon: Calendar },
      ],
    },
    {
      title: 'AI Learning Studio',
      items: [
        { id: 'tutor' as NavPageId, label: 'AI Tutor Studio', icon: MessageSquare },
        { id: 'learning-studio' as NavPageId, label: 'Learning Studio', icon: BookOpen },
        { id: 'quiz' as NavPageId, label: 'Quiz and Mock Exams', icon: Award },
        { id: 'viva' as NavPageId, label: 'AI Viva Simulator', icon: Sparkles },
      ],
    },
    {
      title: 'Progress and Productivity',
      items: [
        { id: 'analytics' as NavPageId, label: 'Learning Analytics', icon: BarChart3 },
        { id: 'timer' as NavPageId, label: 'Focus Timer', icon: Timer },
        { id: 'twin' as NavPageId, label: 'Digital Learning Twin', icon: Zap },
        { id: 'graph' as NavPageId, label: 'Knowledge Graph', icon: Network },
        { id: 'survival' as NavPageId, label: 'Exam Survival Mode', icon: Flame },
      ],
    },
    {
      title: 'Account',
      items: [
        { id: 'notifications' as NavPageId, label: 'Notifications', icon: Bell },
        { id: 'settings' as NavPageId, label: 'Settings', icon: Settings },
        { id: 'help' as NavPageId, label: 'Help and Support', icon: HelpCircle },
        { id: 'about' as NavPageId, label: 'About StudyOrbit AI', icon: Info },
      ],
    },
  ];

  const adminNavSections: Array<{
    title: string;
    items: Array<{ id: NavPageId; label: string; icon: React.FC<{ className?: string }>; badge?: string }>;
  }> = [
    {
      title: 'Institutional Control',
      items: [
        { id: 'admin' as NavPageId, label: 'Admin Overview', icon: ShieldCheck },
        { id: 'admin-users' as NavPageId, label: 'Student Management', icon: Users },
      ],
    },
    {
      title: 'AI System Monitoring',
      items: [
        { id: 'admin-agents' as NavPageId, label: 'AI Agent Command Center', icon: Cpu },
        { id: 'admin-health' as NavPageId, label: 'System Health & DB', icon: Server },
        { id: 'admin-usage' as NavPageId, label: 'AI Usage Statistics', icon: Activity },
      ],
    },
    {
      title: 'Governance & Audits',
      items: [
        { id: 'admin-analytics' as NavPageId, label: 'Application Analytics', icon: BarChart3 },
        { id: 'admin-announcements' as NavPageId, label: 'Announcements', icon: Megaphone },
        { id: 'admin-logs' as NavPageId, label: 'Audit Logs', icon: FileText },
        { id: 'admin-settings' as NavPageId, label: 'Admin Settings', icon: Settings },
      ],
    },
  ];

  const navSections = isAdmin ? adminNavSections : studentNavSections;

  const handleNavClick = (id: NavPageId) => {
    onNavigate(id);
    onCloseMobile();
  };

  const handleLogout = async () => {
    await logout();
    onNavigate('login');
  };

  return (
    <>
      {/* Mobile Backdrop */}
      {isOpenMobile && (
        <div
          className="fixed inset-0 z-40 bg-slate-900/60 backdrop-blur-sm lg:hidden animate-in fade-in duration-200"
          onClick={onCloseMobile}
        />
      )}

      {/* Sidebar Container */}
      <aside
        data-testid="app-sidebar"
        className={cn(
          'fixed inset-y-0 left-0 z-50 h-[100dvh] lg:h-full shrink-0 overflow-hidden flex flex-col bg-white dark:bg-[#0F172A] border-r border-slate-200 dark:border-slate-800 transition-all duration-300 ease-in-out lg:static shadow-xl lg:shadow-none',
          isCollapsed ? 'w-20' : 'w-64',
          isOpenMobile ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        )}
      >
        {/* Brand & Collapse Header */}
        <div className="flex h-16 shrink-0 items-center justify-between px-4 border-b border-slate-200 dark:border-slate-800">
          <div
            onClick={() => onNavigate(isAdmin ? 'admin' : 'dashboard')}
            className="flex items-center gap-3 cursor-pointer group overflow-hidden"
          >
            <div className={cn(
              "flex h-10 w-10 shrink-0 items-center justify-center rounded-xl text-white shadow-lg transition-transform group-hover:scale-105",
              isAdmin
                ? "bg-gradient-to-tr from-violet-600 via-purple-600 to-indigo-600 shadow-violet-500/25"
                : "bg-gradient-to-tr from-indigo-600 via-indigo-500 to-violet-500 shadow-indigo-500/25"
            )}>
              {isAdmin ? <ShieldCheck className="h-5 w-5" /> : <Orbit className="h-5 w-5" />}
            </div>
            {!isCollapsed && (
              <div className="flex flex-col">
                <span className="font-heading font-extrabold text-base tracking-tight text-slate-900 dark:text-white leading-tight">
                  StudyOrbit <span className={isAdmin ? "text-violet-500" : "text-indigo-500"}>AI</span>
                </span>
                <span className="text-[10px] font-semibold text-slate-400 uppercase tracking-widest">
                  {isAdmin ? 'Institutional Console' : 'Learning Companion'}
                </span>
              </div>
            )}
          </div>

          <button
            onClick={onToggleCollapse}
            className="hidden lg:flex p-1.5 rounded-lg text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
            aria-label={isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {isCollapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        </div>

        {/* Scrollable Navigation Items */}
        <div
          data-testid="sidebar-nav-scroll"
          className="flex-1 min-h-0 overflow-y-auto overflow-x-hidden px-3 py-4 space-y-6"
        >
          {navSections.map((section, idx) => (
            <div key={idx} className="space-y-1">
              {!isCollapsed && (
                <p className="px-3 text-[10px] font-extrabold uppercase tracking-wider text-slate-400 dark:text-slate-400 mb-2">
                  {section.title}
                </p>
              )}
              {section.items.map((item) => {
                const Icon = item.icon;
                const isActive = currentPage === item.id;
                return (
                  <button
                    key={item.id}
                    onClick={() => handleNavClick(item.id)}
                    aria-current={isActive ? 'page' : undefined}
                    className={cn(
                      'w-full flex items-center gap-3 px-3 py-2 rounded-xl text-xs font-semibold transition-all relative group',
                      isActive
                        ? isAdmin
                          ? 'bg-violet-600 text-white shadow-md shadow-violet-500/20 font-bold'
                          : 'bg-indigo-600 text-white shadow-md shadow-indigo-500/20 font-bold'
                        : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800/80 hover:text-slate-900 dark:hover:text-white'
                    )}
                    title={isCollapsed ? item.label : undefined}
                  >
                    <Icon className={cn('h-4 w-4 shrink-0 transition-transform group-hover:scale-110', isActive ? 'text-white' : 'text-slate-400 group-hover:text-slate-600 dark:group-hover:text-slate-200')} />
                    {!isCollapsed && <span className="truncate">{item.label}</span>}
                    {!isCollapsed && item.badge && (
                      <span className={cn(
                        'ml-auto text-[9px] font-bold px-1.5 py-0.5 rounded-full uppercase',
                        isActive
                          ? 'bg-white/20 text-white'
                          : item.badge === 'Soon'
                          ? 'bg-amber-100 text-amber-700 dark:bg-amber-950/50 dark:text-amber-300 border border-amber-300 dark:border-amber-800'
                          : 'bg-indigo-100 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300'
                      )}>
                        {item.badge}
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
          ))}
        </div>

        {/* Footer Profile & Logout */}
        <div className="shrink-0 p-3 border-t border-slate-200 dark:border-slate-800 space-y-2">
          {user && (
            <div
              onClick={() => handleNavClick(isAdmin ? 'admin-settings' : 'settings')}
              className={cn(
                'flex items-center gap-3 p-2 rounded-xl cursor-pointer hover:bg-slate-100 dark:hover:bg-slate-800/80 transition-colors',
                isCollapsed && 'justify-center p-1'
              )}
            >
              <UserAvatar
                name={user.name || (isAdmin ? 'Admin' : 'Student')}
                avatarUrl={user.avatarUrl}
                size={isCollapsed ? 'sm' : 'md'}
                showBorder={true}
              />
              {!isCollapsed && (
                <div className="flex-1 min-w-0">
                  <p className="text-xs font-bold text-slate-800 dark:text-slate-100 truncate">
                    {user.name || (isAdmin ? 'System Administrator' : 'Student')}
                  </p>
                  <p className="text-[11px] text-slate-400 truncate">
                    {isAdmin ? 'Institutional Admin' : user.major || 'B.Tech CSE'}
                  </p>
                </div>
              )}
            </div>
          )}

          <button
            onClick={handleLogout}
            className={cn(
              'w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-semibold text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/40 hover:text-rose-600 transition-colors',
              isCollapsed && 'justify-center px-0'
            )}
            title="Sign Out"
          >
            <LogOut className="h-4 w-4 shrink-0" />
            {!isCollapsed && <span>Logout</span>}
          </button>
        </div>
      </aside>
    </>
  );
};
