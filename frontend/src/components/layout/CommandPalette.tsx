import React, { useState, useEffect } from 'react';
import {
  Search,
  LayoutDashboard,
  Calendar,
  BookOpen,
  MessageSquare,
  Timer,
  Award,
  BarChart3,
  Bot,
  Settings,
  ShieldCheck,
  X,
  ArrowRight,
  HelpCircle,
  Info,
  Sparkles,
  Network,
  Flame,
  Bell,
  Megaphone,
  Activity,
  FileText,
} from 'lucide-react';
import type { NavPageId } from './CollapsibleSidebar';
import { useAuth } from '../../context/AuthContext';

interface CommandPaletteProps {
  isOpen: boolean;
  onClose: () => void;
  onNavigate: (page: NavPageId) => void;
}

export const CommandPalette: React.FC<CommandPaletteProps> = ({
  isOpen,
  onClose,
  onNavigate,
}) => {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';
  const [query, setQuery] = useState('');

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault();
        if (isOpen) onClose();
        else setQuery('');
      }
      if (e.key === 'Escape' && isOpen) {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const studentItems = [
    { id: 'dashboard' as NavPageId, label: 'Dashboard', category: 'Learn & Organize', icon: LayoutDashboard },
    { id: 'planner' as NavPageId, label: 'Smart Study Planner & Calendar', category: 'Learn & Organize', icon: Calendar },
    { id: 'subjects' as NavPageId, label: 'My Subjects & Curriculum', category: 'Learn & Organize', icon: BookOpen },
    { id: 'documents' as NavPageId, label: 'Document Library', category: 'Learn & Organize', icon: BookOpen },
    { id: 'tutor' as NavPageId, label: 'AI Tutor Studio', category: 'AI Learning Studio', icon: MessageSquare },
    { id: 'learning-studio' as NavPageId, label: 'Learning Studio & Notes', category: 'AI Learning Studio', icon: BookOpen },
    { id: 'quiz' as NavPageId, label: 'Quiz and Mock Exams', category: 'AI Learning Studio', icon: Award },
    { id: 'viva' as NavPageId, label: 'AI Viva Simulator', category: 'AI Learning Studio', icon: Sparkles },
    { id: 'analytics' as NavPageId, label: 'Learning Analytics', category: 'Progress & Productivity', icon: BarChart3 },
    { id: 'twin' as NavPageId, label: 'Digital Learning Twin', category: 'Progress & Productivity', icon: Sparkles },
    { id: 'graph' as NavPageId, label: 'Academic Knowledge Graph & Learning Path', category: 'Progress & Productivity', icon: Network },
    { id: 'survival' as NavPageId, label: 'Exam Survival Mode & Past Papers', category: 'Progress & Productivity', icon: Flame },
    { id: 'timer' as NavPageId, label: 'Focus Timer & Workspace', category: 'Progress & Productivity', icon: Timer },
    { id: 'notifications' as NavPageId, label: 'Notifications Center', category: 'Account', icon: Bell },
    { id: 'settings' as NavPageId, label: 'Profile & Settings', category: 'Account', icon: Settings },
    { id: 'help' as NavPageId, label: 'Help and Support', category: 'Account', icon: HelpCircle },
    { id: 'about' as NavPageId, label: 'About StudyOrbit AI', category: 'Account', icon: Info },
    { id: 'landing' as NavPageId, label: 'Public Home Page', category: 'Navigation', icon: ArrowRight },
  ];

  const adminItems = [
    { id: 'admin' as NavPageId, label: 'Admin Overview', category: 'Institutional Control', icon: ShieldCheck },
    { id: 'admin-analytics' as NavPageId, label: 'Application Analytics', category: 'Governance & Audits', icon: BarChart3 },
    { id: 'admin-usage' as NavPageId, label: 'AI Usage & Tokens', category: 'AI System Monitoring', icon: Activity },
    { id: 'admin-agents' as NavPageId, label: 'AI Agent Command Center', category: 'AI System Monitoring', icon: Bot },
    { id: 'admin-health' as NavPageId, label: 'System Health & DB', category: 'AI System Monitoring', icon: BarChart3 },
    { id: 'admin-users' as NavPageId, label: 'Student Management', category: 'Institutional Control', icon: ShieldCheck },
    { id: 'admin-announcements' as NavPageId, label: 'Announcements', category: 'Governance & Audits', icon: Megaphone },
    { id: 'admin-logs' as NavPageId, label: 'Audit Logs', category: 'Governance & Audits', icon: FileText },
    { id: 'admin-settings' as NavPageId, label: 'Administrator Settings & Governance', category: 'Governance', icon: Settings },
    { id: 'landing' as NavPageId, label: 'Public Home Page', category: 'Navigation', icon: ArrowRight },
  ];

  const searchItems = isAdmin ? adminItems : studentItems;

  const filtered = searchItems.filter(
    (item) =>
      item.label.toLowerCase().includes(query.toLowerCase()) ||
      item.category.toLowerCase().includes(query.toLowerCase())
  );

  const handleSelect = (id: NavPageId) => {
    onNavigate(id);
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-20 px-4 sm:px-6">
      <div className="fixed inset-0 bg-slate-950/70 backdrop-blur-sm" onClick={onClose} />

      <div className="relative w-full max-w-lg rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-2xl overflow-hidden z-10 animate-in fade-in-50 zoom-in-95">
        {/* Search Input Bar */}
        <div className="flex items-center px-4 border-b border-slate-100 dark:border-slate-800">
          <Search className="h-5 w-5 text-slate-400 shrink-0 mr-3" />
          <input
            autoFocus
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Type a page, tool, subject, or AI action..."
            className="w-full py-4 text-sm bg-transparent text-slate-900 dark:text-slate-100 placeholder:text-slate-400 focus:outline-none"
          />
          <button
            onClick={onClose}
            className="p-1 rounded-md text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Results List */}
        <div className="p-2 max-h-80 overflow-y-auto divide-y divide-slate-100 dark:divide-slate-800/60">
          {filtered.length > 0 ? (
            filtered.map((item) => {
              const Icon = item.icon;
              return (
                <button
                  key={item.id}
                  onClick={() => handleSelect(item.id)}
                  className="w-full flex items-center justify-between p-3 rounded-xl hover:bg-slate-100 dark:hover:bg-slate-800/70 transition-colors text-left group"
                >
                  <div className="flex items-center gap-3">
                    <div className="p-2 rounded-lg bg-indigo-500/10 text-indigo-500 dark:text-indigo-400 group-hover:bg-indigo-600 group-hover:text-white transition-colors">
                      <Icon className="h-4 w-4" />
                    </div>
                    <div>
                      <p className="text-xs font-semibold text-slate-800 dark:text-slate-200">
                        {item.label}
                      </p>
                      <p className="text-[10px] text-slate-400">{item.category}</p>
                    </div>
                  </div>
                  <kbd className="text-[10px] text-slate-400 group-hover:text-indigo-400 transition-colors">
                    ↵ Jump
                  </kbd>
                </button>
              );
            })
          ) : (
            <div className="p-8 text-center text-xs text-slate-400">
              No results found for &ldquo;{query}&rdquo;.
            </div>
          )}
        </div>

        {/* Footer shortcuts helper */}
        <div className="px-4 py-2 bg-slate-50 dark:bg-slate-950/60 border-t border-slate-100 dark:border-slate-800 flex items-center justify-between text-[11px] text-slate-400">
          <span>Search StudyOrbit Knowledge</span>
          <span>ESC to close</span>
        </div>
      </div>
    </div>
  );
};
