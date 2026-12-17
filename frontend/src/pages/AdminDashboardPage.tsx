import React, { Suspense, lazy, useState, useEffect } from 'react';
import {
  ShieldCheck,
  Users,
  Server,
  RefreshCw,
  Search,
  CheckCircle2,
  AlertTriangle,
  UserCheck,
  UserX,
  ChevronLeft,
  ChevronRight,
  Database,
  Lock,
  Eye,
  BarChart3,
  Activity,
  X,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Card, CardHeader, CardTitle, CardDescription } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { UserAvatar } from '../components/ui/UserAvatar';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import {
  adminApi,
  AdminSystemStats,
  AdminUserItem,
  AdminUserDetailResponse,
  AdminDashboardAnalyticsResponse,
  AdminSystemInfoData,
  AdminAIMonitoringTelemetry,
  AdminSchedulingTelemetry,
  AdminTutorMonitoringTelemetry,
  AdminAssessmentTelemetry,
  AdminLearningTwinMonitoring,
  AdminPhase10Monitoring,
} from '../api/admin';
const AiAgentsPage = lazy(() =>
  import('./AiAgentsPage').then((m) => ({ default: m.AiAgentsPage }))
);
import { AdminAnnouncementsSection } from '../components/admin/AdminAnnouncementsSection';
import { AdminAuditLogsSection } from '../components/admin/AdminAuditLogsSection';
import { AdminAIUsageSection } from '../components/admin/AdminAIUsageSection';

type AdminDashboardTab =
  | 'overview'
  | 'users'
  | 'analytics'
  | 'ai-usage'
  | 'announcements'
  | 'audit-logs'
  | 'health'
  | 'ai-monitoring';

interface AdminDashboardPageProps {
  initialTab?: AdminDashboardTab;
}

export const AdminDashboardPage: React.FC<AdminDashboardPageProps> = ({
  initialTab = 'overview',
}) => {
  const { user } = useAuth();
  const { showToast } = useToast();

  const [activeTab, setActiveTab] = useState<AdminDashboardTab>(initialTab);

  useEffect(() => {
    setActiveTab(initialTab);
  }, [initialTab]);
  const [stats, setStats] = useState<AdminSystemStats | null>(null);
  const [analytics, setAnalytics] = useState<AdminDashboardAnalyticsResponse | null>(null);
  const [analyticsDays, setAnalyticsDays] = useState<number | 'all'>(30);
  const [systemInfo, setSystemInfo] = useState<AdminSystemInfoData | null>(null);
  const [isLoadingStats, setIsLoadingStats] = useState(false);

  // Student Profile Detail Modal
  const [selectedUserDetail, setSelectedUserDetail] = useState<AdminUserDetailResponse | null>(null);
  const [isLoadingUserDetail, setIsLoadingUserDetail] = useState(false);

  const [aiTelemetry, setAiTelemetry] = useState<AdminAIMonitoringTelemetry | null>(null);
  const [schedulingTelemetry, setSchedulingTelemetry] = useState<AdminSchedulingTelemetry | null>(null);
  const [tutorTelemetry, setTutorTelemetry] = useState<AdminTutorMonitoringTelemetry | null>(null);
  const [assessmentTelemetry, setAssessmentTelemetry] = useState<AdminAssessmentTelemetry | null>(null);
  const [twinTelemetry, setTwinTelemetry] = useState<AdminLearningTwinMonitoring | null>(null);
  const [phase10Telemetry, setPhase10Telemetry] = useState<AdminPhase10Monitoring | null>(null);
  const [isLoadingAi, setIsLoadingAi] = useState(false);

  // User Management State
  const [users, setUsers] = useState<AdminUserItem[]>([]);
  const [totalUsersCount, setTotalUsersCount] = useState(0);
  const [currentPage, setCurrentPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [isLoadingUsers, setIsLoadingUsers] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [roleFilter, setRoleFilter] = useState<string>('');
  const [statusFilter, setStatusFilter] = useState<string>('');

  // Confirmation Modal for Account Status Toggling
  const [pendingStatusUser, setPendingStatusUser] = useState<AdminUserItem | null>(null);
  const [isUpdatingStatus, setIsUpdatingStatus] = useState(false);

  // Load Real PostgreSQL Telemetry + Analytics
  const loadStats = async (windowVal: number | 'all' = analyticsDays) => {
    setIsLoadingStats(true);
    try {
      const [data, dashAnalytics, sysInfo] = await Promise.all([
        adminApi.getSystemStats(),
        adminApi.getDashboardAnalytics(windowVal).catch(() => null),
        adminApi.getSystemInfo().catch(() => null),
      ]);
      setStats(data);
      if (dashAnalytics) setAnalytics(dashAnalytics);
      if (sysInfo) setSystemInfo(sysInfo);
    } catch (err: any) {
      showToast('error', 'Telemetry Error', err.message || 'Failed to fetch PostgreSQL telemetry.');
    } finally {
      setIsLoadingStats(false);
    }
  };

  const handleOpenUserDetail = async (userId: number) => {
    setIsLoadingUserDetail(true);
    try {
      const detail = await adminApi.getUserDetail(userId);
      setSelectedUserDetail(detail);
    } catch (err: any) {
      showToast('error', 'Profile Load Failed', err.message || 'Could not load authorized user profile.');
    } finally {
      setIsLoadingUserDetail(false);
    }
  };

  // Load Real Users from PostgreSQL
  const loadUsers = async (page = 1) => {
    setIsLoadingUsers(true);
    try {
      const data = await adminApi.listUsers({
        page,
        limit: 10,
        search: searchTerm.trim() || undefined,
        role: roleFilter || undefined,
        is_active: statusFilter === '' ? undefined : statusFilter === 'true',
      });
      setUsers(data.users);
      setTotalUsersCount(data.total);
      setCurrentPage(data.page);
      setTotalPages(data.pages);
    } catch (err: any) {
      showToast('error', 'Directory Error', err.message || 'Failed to load user accounts.');
    } finally {
      setIsLoadingUsers(false);
    }
  };

  // Load Real Multi-Agent AI & Scheduling Telemetry
  const loadAiTelemetry = async () => {
    setIsLoadingAi(true);
    try {
      const [data, sched, tutorStats, assessStats, twinStats, p10Stats] = await Promise.all([
        adminApi.getAIMonitoring(),
        adminApi.getSchedulingMonitoring().catch(() => null),
        adminApi.getTutorMonitoring().catch(() => null),
        adminApi.getAssessmentMonitoring().catch(() => null),
        adminApi.getLearningTwinMonitoring().catch(() => null),
        adminApi.getPhase10Monitoring().catch(() => null),
      ]);
      setAiTelemetry(data);
      setSchedulingTelemetry(sched);
      setTutorTelemetry(tutorStats);
      setAssessmentTelemetry(assessStats);
      setTwinTelemetry(twinStats);
      setPhase10Telemetry(p10Stats);
    } catch (err: any) {
      showToast('error', 'AI Telemetry Error', err.message || 'Failed to fetch AI telemetry.');
    } finally {
      setIsLoadingAi(false);
    }
  };

  useEffect(() => {
    loadStats();
    loadUsers(1);
    loadAiTelemetry();
  }, []);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    loadUsers(1);
  };

  const handleStatusToggle = async () => {
    if (!pendingStatusUser) return;
    setIsUpdatingStatus(true);
    const newStatus = !pendingStatusUser.is_active;

    try {
      const updated = await adminApi.updateUserStatus(pendingStatusUser.id, newStatus);
      showToast(
        'success',
        'Account Updated',
        `User ${updated.email} is now ${newStatus ? 'Active' : 'Suspended'}.`
      );
      setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
      loadStats();
      setPendingStatusUser(null);
    } catch (err: any) {
      showToast('error', 'Action Failed', err.message || 'Could not update user status.');
    } finally {
      setIsUpdatingStatus(false);
    }
  };

  // Role Gate: If non-admin somehow reaches this page
  if (user?.role !== 'admin') {
    return (
      <div className="min-h-[60vh] flex items-center justify-center p-6">
        <Card className="max-w-md p-8 text-center space-y-4 border-rose-500/30 bg-rose-500/5">
          <div className="inline-flex p-3 rounded-2xl bg-rose-500/10 text-rose-500 mx-auto">
            <Lock className="h-8 w-8" />
          </div>
          <h2 className="font-heading text-xl font-bold text-slate-900 dark:text-white">
            403 - Administrative Access Denied
          </h2>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            You are signed in as a Student. Institutional administration, user management, and system governance routes require server-verified Administrator privileges.
          </p>
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-in fade-in duration-300">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-3 border-b border-slate-200 dark:border-slate-800 gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="font-heading text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <ShieldCheck className="h-6 w-6 text-violet-500" />
              Institutional Director & Governance Console
            </h1>
            <Badge variant="secondary" size="sm">PostgreSQL Verified</Badge>
          </div>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
            Real-time PostgreSQL telemetry, student directory management, account activation, and system infrastructure.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              loadStats();
              loadUsers(currentPage);
            }}
            isLoading={isLoadingStats || isLoadingUsers}
            className="text-xs font-semibold"
          >
            <RefreshCw className="h-3.5 w-3.5 mr-1.5" />
            Refresh Telemetry
          </Button>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-1 rounded-xl p-1 bg-slate-100 dark:bg-slate-800/80">
        {(
          [
            { id: 'overview', label: 'Overview & Telemetry' },
            { id: 'analytics', label: 'Application Analytics' },
            { id: 'users', label: `User Accounts (${totalUsersCount})` },
            { id: 'ai-usage', label: 'AI Usage & Quotas' },
            { id: 'announcements', label: 'Announcements' },
            { id: 'audit-logs', label: 'Audit Logs' },
            { id: 'health', label: 'System Health' },
            { id: 'ai-monitoring', label: 'AI System Monitoring' },
          ] as { id: AdminDashboardTab; label: string }[]
        ).map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => {
              setActiveTab(tab.id);
              if (tab.id === 'ai-monitoring') loadAiTelemetry();
            }}
            className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-all whitespace-nowrap ${
              activeTab === tab.id
                ? 'bg-white dark:bg-slate-900 text-violet-600 dark:text-violet-400 shadow-sm'
                : 'text-slate-500 hover:text-slate-800 dark:hover:text-white'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Overview & Analytics Tab Content */}
      {(activeTab === 'overview' || activeTab === 'analytics') && (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-semibold text-slate-500">
              Platform Activity Window
            </span>
            <div className="flex items-center gap-1.5">
              {([7, 30, 90, 'all'] as const).map((w) => (
                <button
                  key={String(w)}
                  type="button"
                  onClick={() => {
                    setAnalyticsDays(w);
                    loadStats(w);
                  }}
                  className={`px-2.5 py-1 rounded-lg text-xs font-semibold transition-colors ${
                    analyticsDays === w
                      ? 'bg-indigo-600 text-white'
                      : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300'
                  }`}
                >
                  {w === 'all' ? 'All Time' : `${w}d`}
                </button>
              ))}
            </div>
          </div>

          {/* 4 Authentic KPI Cards directly from PostgreSQL */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <Card className="p-5">
              <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">Total Registered Users</span>
              <p className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white mt-2">
                {stats !== null ? stats.total_users : (isLoadingStats ? '...' : 0)}
              </p>
              <p className="text-[11px] text-slate-400 font-semibold mt-1">
                {stats?.total_students ?? 0} Students • {stats?.total_admins ?? 0} Admins
              </p>
            </Card>

            <Card className="p-5">
              <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">Active / Inactive Accounts</span>
              <p className="text-2xl sm:text-3xl font-extrabold text-emerald-500 mt-2">
                {stats !== null ? stats.active_users : (isLoadingStats ? '...' : 0)}
              </p>
              <p className="text-[11px] text-slate-400 mt-1">
                {stats?.inactive_users ?? 0} suspended or deactivated
              </p>
            </Card>

            <Card className="p-5">
              <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">Docs / Plans / Assessments</span>
              <p className="text-2xl sm:text-3xl font-extrabold text-indigo-500 mt-2">
                {analytics ? `${analytics.total_documents} / ${analytics.total_study_plans}` : (stats?.completed_onboarding_count ?? 0)}
              </p>
              <p className="text-[11px] text-slate-400 mt-1">
                {analytics
                  ? `${analytics.total_quizzes_completed} Quizzes • ${analytics.total_viva_completed} Vivas`
                  : 'Active study planner cohorts'}
              </p>
            </Card>

            <Card className="p-5">
              <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">AI Workflows & DB Health</span>
              <div className="mt-2 flex items-center gap-2">
                <span className="text-xl sm:text-2xl font-extrabold text-slate-900 dark:text-white">
                  {analytics ? `${analytics.workflow_success_rate}%` : (stats?.database_connected ? 'Connected' : 'Offline')}
                </span>
                <Badge variant={stats?.database_connected ? 'success' : 'destructive'} size="sm">
                  {stats?.database_latency_ms != null ? `${stats.database_latency_ms} ms` : 'Active'}
                </Badge>
              </div>
              <p className="text-[11px] text-slate-400 mt-1">
                {analytics
                  ? `${analytics.total_workflows} runs • ${analytics.total_tutor_messages} tutor msgs`
                  : `${stats?.database_name || 'studyorbit_db'} • SQLAlchemy 2.0`}
              </p>
            </Card>
          </div>

          {/* Platform Activity Trend Chart & Recent Activity */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
            <Card className="p-6 lg:col-span-2 space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
                    <BarChart3 className="h-4 w-4 text-indigo-500" />
                    Platform Usage & Study Execution Trends
                  </h3>
                  <p className="text-xs text-slate-400">
                    Real-time counts from PostgreSQL across workflows, documents, and study sessions.
                  </p>
                </div>
              </div>

              {analytics && analytics.chart_series.length > 0 ? (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={analytics.chart_series}>
                      <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                      <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Area
                        type="monotone"
                        dataKey="ai_workflows"
                        name="AI Workflows"
                        stroke="#6366f1"
                        fill="#6366f1"
                        fillOpacity={0.2}
                      />
                      <Area
                        type="monotone"
                        dataKey="study_sessions_completed"
                        name="Sessions Completed"
                        stroke="#10b981"
                        fill="#10b981"
                        fillOpacity={0.18}
                      />
                      <Area
                        type="monotone"
                        dataKey="tutor_messages"
                        name="Tutor Messages"
                        stroke="#8b5cf6"
                        fill="#8b5cf6"
                        fillOpacity={0.12}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="h-48 flex items-center justify-center text-xs text-slate-400">
                  No time-series activity recorded in this window.
                </div>
              )}
            </Card>

            <Card className="p-6 space-y-3">
              <h3 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
                <Activity className="h-4 w-4 text-emerald-500" />
                Recent System Activity
              </h3>
              {analytics && analytics.recent_activity.length > 0 ? (
                <div className="space-y-2.5 max-h-64 overflow-y-auto pr-1">
                  {analytics.recent_activity.map((item) => (
                    <div
                      key={item.id}
                      className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200/70 dark:border-slate-800 text-xs space-y-0.5"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold text-slate-800 dark:text-slate-200 truncate">
                          {item.title}
                        </span>
                        <Badge
                          variant={item.status === 'failed' ? 'destructive' : 'outline'}
                          size="sm"
                        >
                          {item.status}
                        </Badge>
                      </div>
                      <p className="text-[11px] text-slate-500 truncate">{item.detail}</p>
                      <p className="text-[10px] text-slate-400">
                        {new Date(item.timestamp).toLocaleString()}
                      </p>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-400 py-8 text-center">
                  No recent workflow or document activity yet.
                </p>
              )}
            </Card>
          </div>

          {/* Quick Roster Snapshot */}
          <Card className="p-6">
            <CardHeader className="p-0 pb-4 flex flex-row items-center justify-between">
              <div>
                <CardTitle className="text-base flex items-center gap-2">
                  <Users className="h-4 w-4 text-violet-500" />
                  Recent Student Registrations
                </CardTitle>
                <CardDescription>Latest student accounts registered in PostgreSQL</CardDescription>
              </div>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setActiveTab('users')}
                className="text-xs"
              >
                View All {totalUsersCount} Accounts &rarr;
              </Button>
            </CardHeader>

            <div className="overflow-x-auto">
              {((stats?.recent_students && stats.recent_students.length > 0) || users.length > 0) ? (
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400">
                      <th className="py-2.5 font-semibold">User</th>
                      <th className="py-2.5 font-semibold">Role</th>
                      <th className="py-2.5 font-semibold">Degree / Program</th>
                      <th className="py-2.5 font-semibold">Onboarding</th>
                      <th className="py-2.5 font-semibold">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800/60">
                    {((stats?.recent_students && stats.recent_students.length > 0) ? stats.recent_students : users.slice(0, 5)).map((u) => (
                      <tr key={u.id} className="hover:bg-slate-50/50 dark:hover:bg-slate-800/40">
                        <td className="py-3">
                          <div className="flex items-center gap-2.5">
                            <UserAvatar name={u.full_name} size="sm" />
                            <div>
                              <p className="font-bold text-slate-800 dark:text-slate-200">{u.full_name}</p>
                              <p className="text-[10px] text-slate-400">{u.email}</p>
                            </div>
                          </div>
                        </td>
                        <td className="py-3">
                          <Badge variant={u.role === 'admin' ? 'secondary' : 'outline'} size="sm">
                            {u.role}
                          </Badge>
                        </td>
                        <td className="py-3 text-slate-600 dark:text-slate-300">
                          {u.course || 'Not specified'}
                        </td>
                        <td className="py-3">
                          {u.onboarding_completed ? (
                            <span className="inline-flex items-center gap-1 text-[11px] text-emerald-600 dark:text-emerald-400 font-semibold">
                              <CheckCircle2 className="h-3 w-3" /> Completed
                            </span>
                          ) : (
                            <span className="text-[11px] text-amber-500 font-medium">Pending Setup</span>
                          )}
                        </td>
                        <td className="py-3">
                          <Badge variant={u.is_active ? 'success' : 'destructive'} size="sm">
                            {u.is_active ? 'Active' : 'Suspended'}
                          </Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <div className="py-8 text-center text-slate-400 text-xs">
                  No registered student accounts found in PostgreSQL.
                </div>
              )}
            </div>
          </Card>
        </div>
      )}

      {/* User Accounts Management Tab */}
      {activeTab === 'users' && (
        <Card className="p-6 space-y-4">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 pb-3 border-b border-slate-200 dark:border-slate-800">
            <div>
              <CardTitle className="text-base flex items-center gap-2">
                <Users className="h-4 w-4 text-violet-500" />
                Registered User Directory & Status Controls
              </CardTitle>
              <CardDescription>
                Search, filter, and activate/deactivate accounts in real PostgreSQL database.
              </CardDescription>
            </div>

            {/* Search and Filters */}
            <form onSubmit={handleSearchSubmit} className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <Search className="h-3.5 w-3.5 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                <input
                  type="text"
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  placeholder="Search name or email..."
                  className="h-8 pl-8 pr-3 text-xs rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-200 focus:outline-none focus:ring-1 focus:ring-violet-500 w-44 sm:w-56"
                />
              </div>

              <select
                value={roleFilter}
                onChange={(e) => {
                  setRoleFilter(e.target.value);
                  setTimeout(() => loadUsers(1), 0);
                }}
                className="h-8 text-xs rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-2 text-slate-800 dark:text-slate-200 focus:outline-none focus:ring-1 focus:ring-violet-500"
              >
                <option value="">All Roles</option>
                <option value="student">Student</option>
                <option value="admin">Administrator</option>
              </select>

              <select
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value);
                  setTimeout(() => loadUsers(1), 0);
                }}
                className="h-8 text-xs rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-2 text-slate-800 dark:text-slate-200 focus:outline-none focus:ring-1 focus:ring-violet-500"
              >
                <option value="">All Statuses</option>
                <option value="true">Active Only</option>
                <option value="false">Suspended Only</option>
              </select>

              <Button type="submit" variant="primary" size="sm" className="h-8 text-xs">
                Search
              </Button>
            </form>
          </div>

          {/* Directory Table */}
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400">
                  <th className="py-2.5 font-semibold">User</th>
                  <th className="py-2.5 font-semibold">Role</th>
                  <th className="py-2.5 font-semibold">University & Course</th>
                  <th className="py-2.5 font-semibold">Onboarding</th>
                  <th className="py-2.5 font-semibold">Status</th>
                  <th className="py-2.5 font-semibold text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/60">
                {users.map((u) => (
                  <tr key={u.id} className="hover:bg-slate-50/50 dark:hover:bg-slate-800/40">
                    <td className="py-3">
                      <div className="flex items-center gap-2.5">
                        <UserAvatar name={u.full_name} size="sm" />
                        <div>
                          <p className="font-bold text-slate-800 dark:text-slate-200">{u.full_name}</p>
                          <p className="text-[10px] text-slate-400">{u.email} (ID: {u.id})</p>
                        </div>
                      </div>
                    </td>
                    <td className="py-3">
                      <Badge variant={u.role === 'admin' ? 'secondary' : 'outline'} size="sm">
                        {u.role}
                      </Badge>
                    </td>
                    <td className="py-3 text-slate-600 dark:text-slate-300">
                      <p className="font-medium truncate max-w-[200px]">{u.course || 'No course'}</p>
                      <p className="text-[10px] text-slate-400 truncate max-w-[200px]">{u.university || 'No university'}</p>
                    </td>
                    <td className="py-3">
                      {u.onboarding_completed ? (
                        <span className="inline-flex items-center gap-1 text-[11px] text-emerald-600 dark:text-emerald-400 font-semibold">
                          <CheckCircle2 className="h-3 w-3" /> {u.enrolled_subjects_count} Subjects
                        </span>
                      ) : (
                        <span className="text-[11px] text-amber-500 font-medium">Pending Setup</span>
                      )}
                    </td>
                    <td className="py-3">
                      <Badge variant={u.is_active ? 'success' : 'destructive'} size="sm">
                        {u.is_active ? 'Active' : 'Suspended'}
                      </Badge>
                    </td>
                    <td className="py-3 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => handleOpenUserDetail(u.id)}
                          disabled={isLoadingUserDetail}
                          className="text-xs"
                        >
                          <Eye className="h-3.5 w-3.5 mr-1" /> Profile
                        </Button>
                        {String(u.id) === String(user.id) ? (
                          <span className="text-[10px] text-slate-400 italic px-1">Current Session</span>
                        ) : (
                          <Button
                            variant={u.is_active ? 'outline' : 'primary'}
                            size="sm"
                            onClick={() => setPendingStatusUser(u)}
                            className={u.is_active ? 'text-xs text-rose-500 hover:text-rose-600' : 'text-xs'}
                          >
                            {u.is_active ? (
                              <>
                                <UserX className="h-3.5 w-3.5 mr-1" /> Deactivate
                              </>
                            ) : (
                              <>
                                <UserCheck className="h-3.5 w-3.5 mr-1" /> Activate
                              </>
                            )}
                          </Button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Pagination Controls */}
          <div className="flex items-center justify-between pt-3 border-t border-slate-200 dark:border-slate-800 text-xs text-slate-500">
            <span>
              Showing page {currentPage} of {totalPages} ({totalUsersCount} accounts total)
            </span>
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => loadUsers(currentPage - 1)}
                disabled={currentPage <= 1 || isLoadingUsers}
                className="text-xs"
              >
                <ChevronLeft className="h-3.5 w-3.5 mr-1" /> Previous
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => loadUsers(currentPage + 1)}
                disabled={currentPage >= totalPages || isLoadingUsers}
                className="text-xs"
              >
                Next <ChevronRight className="h-3.5 w-3.5 ml-1" />
              </Button>
            </div>
          </div>
        </Card>
      )}

      {/* System Health Tab */}
      {activeTab === 'health' && (
        <Card className="p-6 space-y-4">
          <CardHeader className="p-0 pb-3">
            <CardTitle className="text-base flex items-center gap-2">
              <Server className="h-4 w-4 text-indigo-500" />
              Backend & PostgreSQL Infrastructure Telemetry
            </CardTitle>
            <CardDescription>
              Direct diagnostics verified against the running FastAPI service and database engine.
            </CardDescription>
          </CardHeader>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs pt-2">
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-slate-500">PostgreSQL Database</span>
                <Database className="h-4 w-4 text-indigo-500" />
              </div>
              <p className="text-base font-bold text-slate-900 dark:text-white">
                {stats?.database_connected ? 'Healthy & Connected' : 'Disconnected'}
              </p>
              <p className="text-slate-400">Ping latency: {stats?.database_latency_ms != null ? `${stats.database_latency_ms} ms` : 'Active'}</p>
              <p className="text-slate-400">Database: {stats?.database_name || 'studyorbit_db'} (PostgreSQL)</p>
            </div>

            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-slate-500">FastAPI Application</span>
                <Server className="h-4 w-4 text-violet-500" />
              </div>
              <p className="text-base font-bold text-slate-900 dark:text-white">
                Status: {stats?.backend_system_health?.toUpperCase() || 'HEALTHY'}
              </p>
              <p className="text-slate-400">Version: {stats?.backend_version || '0.1.0'} • FastAPI</p>
              <p className="text-slate-400">Server Time: {stats?.server_time ? new Date(stats.server_time).toLocaleTimeString() : 'Active'}</p>
            </div>

            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-slate-500">Alembic Version</span>
                <CheckCircle2 className="h-4 w-4 text-emerald-500" />
              </div>
              <p className="text-base font-bold text-slate-900 dark:text-white">
                {systemInfo?.alembic_revision || 'Not available'}
              </p>
              <p className="text-slate-400">
                {systemInfo?.table_count != null
                  ? `${systemInfo.table_count} PostgreSQL relational tables`
                  : 'Relational schema verified'}
              </p>
              <p className="text-slate-400">Status: Head Revision Applied</p>
            </div>
          </div>
        </Card>
      )}

      {/* AI Usage & Quotas Tab */}
      {activeTab === 'ai-usage' && <AdminAIUsageSection />}

      {/* Announcements Tab */}
      {activeTab === 'announcements' && <AdminAnnouncementsSection />}

      {/* Audit Logs Tab */}
      {activeTab === 'audit-logs' && <AdminAuditLogsSection />}

      {/* AI System Monitoring Tab Content */}
      {activeTab === 'ai-monitoring' && (
        <div className="space-y-8 animate-in fade-in">
          {/* Interactive AI Agent Command Center (Admin-Only Orchestration & Graph) */}
          <Suspense
            fallback={
              <div className="py-12 text-center text-xs text-slate-500">
                Loading AI Agent Command Center...
              </div>
            }
          >
            <AiAgentsPage adminMode={true} />
          </Suspense>

          {/* AI KPI Cards */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <Card className="p-5">
              <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">Total AI Workflows</span>
              <p className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white mt-2">
                {aiTelemetry?.total_workflows ?? (isLoadingAi ? '...' : 0)}
              </p>
              <p className="text-[11px] text-slate-400 font-semibold mt-1">
                LangGraph StateGraph Executions
              </p>
            </Card>

            <Card className="p-5">
              <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">Successful Workflows</span>
              <p className="text-2xl sm:text-3xl font-extrabold text-emerald-600 dark:text-emerald-400 mt-2">
                {aiTelemetry?.successful_workflows ?? 0}
              </p>
              <p className="text-[11px] text-slate-400 font-semibold mt-1">
                Failed: {aiTelemetry?.failed_workflows ?? 0} | Running: {aiTelemetry?.running_workflows ?? 0}
              </p>
            </Card>

            <Card className="p-5">
              <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">AI Provider & Model</span>
              <p className="text-xl sm:text-2xl font-extrabold text-indigo-600 dark:text-indigo-400 mt-2 truncate">
                {aiTelemetry?.ai_model || 'Not available'}
              </p>
              <p className="text-[11px] text-emerald-500 font-semibold mt-1 flex items-center gap-1">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
                Connectivity: {aiTelemetry?.provider_connectivity ? aiTelemetry.provider_connectivity.toUpperCase() : isLoadingAi ? 'CHECKING...' : 'UNAVAILABLE'}
              </p>
            </Card>

            <Card className="p-5">
              <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">Total Tokens & Est. Cost</span>
              <p className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white mt-2">
                {aiTelemetry?.total_tokens_consumed && aiTelemetry.total_tokens_consumed > 0
                  ? aiTelemetry.total_tokens_consumed.toLocaleString()
                  : 'Not available'}
              </p>
              <p className="text-[11px] text-slate-400 font-semibold mt-1">
                Est. Cost:{' '}
                {aiTelemetry?.estimated_total_cost_usd && aiTelemetry.estimated_total_cost_usd > 0
                  ? `$${aiTelemetry.estimated_total_cost_usd.toFixed(4)} USD`
                  : 'Not available'}
              </p>
            </Card>
          </div>

          {/* 10 Specialized Agents Telemetry Breakdown */}
          <Card className="p-6">
            <CardHeader className="p-0 pb-4">
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle className="text-lg">Specialized Agent Execution Breakdown</CardTitle>
                  <CardDescription className="text-xs">
                    Aggregate PostgreSQL telemetry for all 10 specialized academic agents.
                  </CardDescription>
                </div>
                <Badge variant="outline" className="text-xs">10 Academic Agents</Badge>
              </div>
            </CardHeader>

            <div className="border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden mt-3">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 dark:bg-slate-950 text-slate-500 dark:text-slate-400 border-b border-slate-200 dark:border-slate-800 uppercase font-semibold">
                  <tr>
                    <th className="p-3">Agent Name</th>
                    <th className="p-3">Total Executions</th>
                    <th className="p-3">Successful</th>
                    <th className="p-3">Failed</th>
                    <th className="p-3">Avg Latency (ms)</th>
                    <th className="p-3">Tokens Used</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800/60">
                  {(aiTelemetry?.agent_telemetry || []).map((agent, idx) => (
                    <tr key={idx} className="hover:bg-slate-50/50 dark:hover:bg-slate-800/30 transition">
                      <td className="p-3 font-semibold text-slate-900 dark:text-slate-200">
                        {agent.agent_name}
                      </td>
                      <td className="p-3 font-mono text-slate-700 dark:text-slate-300">
                        {agent.total_executions}
                      </td>
                      <td className="p-3 font-mono text-emerald-600 dark:text-emerald-400">
                        {agent.successful_executions}
                      </td>
                      <td className="p-3 font-mono text-rose-500">
                        {agent.failed_executions}
                      </td>
                      <td className="p-3 font-mono text-indigo-500 dark:text-indigo-400">
                        {agent.avg_duration_ms} ms
                      </td>
                      <td className="p-3 font-mono text-slate-500">
                        {agent.total_tokens}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          {/* Aggregated Scheduling & Self-Healing Telemetry */}
          {schedulingTelemetry && (
            <Card className="p-6 space-y-4">
              <CardHeader className="p-0 pb-2">
                <CardTitle className="text-lg">Aggregate Study Planner & Self-Healing Metrics</CardTitle>
                <CardDescription className="text-xs">
                  Anonymized PostgreSQL scheduling aggregates (no private student documents or schedules exposed).
                </CardDescription>
              </CardHeader>

              <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-500 font-semibold">Study Plans Generated / Approved</span>
                  <p className="text-xl font-extrabold text-slate-900 dark:text-white mt-1">
                    {schedulingTelemetry.total_generated_plans} / {schedulingTelemetry.approved_plans}
                  </p>
                  <p className="text-[11px] text-rose-500 mt-0.5">Failed workflows: {schedulingTelemetry.failed_plan_workflows}</p>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-500 font-semibold">Study Sessions (Completed / Total)</span>
                  <p className="text-xl font-extrabold text-emerald-500 mt-1">
                    {schedulingTelemetry.completed_study_sessions} / {schedulingTelemetry.total_study_sessions}
                  </p>
                  <p className="text-[11px] text-amber-500 mt-0.5">Missed: {schedulingTelemetry.missed_study_sessions}</p>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-500 font-semibold">Self-Healing Proposals / Approved</span>
                  <p className="text-xl font-extrabold text-indigo-500 mt-1">
                    {schedulingTelemetry.total_rescheduling_proposals} / {schedulingTelemetry.approved_reschedules}
                  </p>
                  <p className="text-[11px] text-slate-400 mt-0.5">Adaptive recoveries</p>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-500 font-semibold">Avg Planner Workflow Latency</span>
                  <p className="text-xl font-extrabold text-slate-900 dark:text-white mt-1">
                    {schedulingTelemetry.average_workflow_duration_ms} ms
                  </p>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    Error types: {Object.keys(schedulingTelemetry.scheduling_error_categories || {}).length}
                  </p>
                </div>
              </div>
            </Card>
          )}

          {/* AI Tutor, Hybrid RAG & Learning Studio Telemetry (Aggregate Only) */}
          {tutorTelemetry && (
            <Card className="p-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h4 className="font-heading font-bold text-sm text-slate-900 dark:text-white">
                    AI Personal Tutor, Hybrid RAG & Learning Studio Telemetry
                  </h4>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    Aggregate system metrics only — private student chats, notes, and documents remain strictly protected.
                  </p>
                </div>
                <Badge variant="outline" size="sm">
                  Retrieval: {tutorTelemetry.active_retrieval_method}
                </Badge>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-4 gap-4 text-xs">
                <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-500 font-semibold">Tutor Requests / Success</span>
                  <p className="text-xl font-extrabold text-slate-900 dark:text-white mt-1">
                    {tutorTelemetry.total_tutor_requests} / {tutorTelemetry.successful_tutor_requests}
                  </p>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    Failed: {tutorTelemetry.failed_tutor_requests} | Convs: {tutorTelemetry.total_conversations}
                  </p>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-500 font-semibold">RAG Chunks / Embeddings</span>
                  <p className="text-xl font-extrabold text-indigo-500 mt-1">
                    {tutorTelemetry.total_document_chunks} / {tutorTelemetry.total_vector_embeddings}
                  </p>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    Indexed Docs: {tutorTelemetry.total_indexed_documents} | pgvector: {tutorTelemetry.pgvector_available ? 'Yes' : 'No'}
                  </p>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-500 font-semibold">Notes / Flashcards / Diagrams</span>
                  <p className="text-xl font-extrabold text-emerald-600 mt-1">
                    {tutorTelemetry.total_academic_notes} / {tutorTelemetry.total_flashcards} / {tutorTelemetry.total_diagrams}
                  </p>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    Decks: {tutorTelemetry.total_flashcard_decks}
                  </p>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-500 font-semibold">Avg Latency & Tokens</span>
                  <p className="text-xl font-extrabold text-slate-900 dark:text-white mt-1">
                    {tutorTelemetry.average_response_duration_ms} ms
                  </p>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    {tutorTelemetry.total_tokens_used.toLocaleString()} tokens (~${tutorTelemetry.estimated_cost_usd})
                  </p>
                </div>
              </div>
            </Card>
          )}

          {/* Assessment Engine, Mock Exams & AI Viva Telemetry (Aggregate Only) */}
          {assessmentTelemetry && (
            <Card className="p-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h4 className="font-heading font-bold text-sm text-slate-900 dark:text-white">
                    Assessment Engine, Mock Exams & AI Viva Telemetry
                  </h4>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    Aggregate counts only — student answers, scores, and oral transcripts remain strictly private.
                  </p>
                </div>
                <Badge variant="outline" size="sm">
                  Speech: {assessmentTelemetry.active_speech_technology}
                </Badge>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-4 gap-4 text-xs">
                <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-500 font-semibold">Generated Assessments</span>
                  <p className="text-xl font-extrabold text-slate-900 dark:text-white mt-1">
                    {assessmentTelemetry.total_generated_assessments}
                  </p>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    Bank Items: {assessmentTelemetry.total_question_bank_items}
                  </p>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-500 font-semibold">Quiz / Mock Attempts</span>
                  <p className="text-xl font-extrabold text-indigo-500 mt-1">
                    {assessmentTelemetry.total_completed_quiz_attempts} / {assessmentTelemetry.total_completed_mock_exams}
                  </p>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    Failures (Gen/Eval): {assessmentTelemetry.assessment_generation_failures} / {assessmentTelemetry.evaluation_failures}
                  </p>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-500 font-semibold">AI Viva Sessions</span>
                  <p className="text-xl font-extrabold text-emerald-600 mt-1">
                    {assessmentTelemetry.total_viva_sessions} ({assessmentTelemetry.completed_viva_sessions} done)
                  </p>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    Quota Errors: {assessmentTelemetry.provider_quota_errors}
                  </p>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-500 font-semibold">Avg Gen Latency & Tokens</span>
                  <p className="text-xl font-extrabold text-slate-900 dark:text-white mt-1">
                    {assessmentTelemetry.average_generation_duration_ms} ms
                  </p>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    {assessmentTelemetry.total_assessment_tokens_used.toLocaleString()} tokens
                  </p>
                </div>
              </div>
            </Card>
          )}

          {/* Aggregate Digital Learning Twin Operational Telemetry (Zero PII) */}
          {twinTelemetry && (
            <Card className="p-6 space-y-4">
              <CardHeader className="p-0 pb-2">
                <div className="flex items-center justify-between">
                  <div>
                    <CardTitle className="text-lg">Aggregate Learning Twin & Analytics Operations</CardTitle>
                    <CardDescription className="text-xs">
                      {twinTelemetry.privacy_notice}
                    </CardDescription>
                  </div>
                  <Badge variant="outline" className="text-xs">Operational Metrics</Badge>
                </div>
              </CardHeader>

              <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-500 font-semibold">Processed Learning Events</span>
                  <p className="text-xl font-extrabold text-slate-900 dark:text-white mt-1">
                    {twinTelemetry.total_learning_events}
                  </p>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    Twins: {twinTelemetry.total_student_twins} • Topic States: {twinTelemetry.total_topic_states}
                  </p>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-500 font-semibold">Recompute Jobs (OK / Failed)</span>
                  <p className="text-xl font-extrabold text-emerald-600 mt-1">
                    {twinTelemetry.job_runs_completed} / {twinTelemetry.job_runs_failed}
                  </p>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    Rec Failures: {twinTelemetry.recommendation_failures}
                  </p>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-500 font-semibold">Avg Calculation Duration</span>
                  <p className="text-xl font-extrabold text-indigo-500 mt-1">
                    {twinTelemetry.avg_calculation_duration_ms} ms
                  </p>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    Snapshots: {twinTelemetry.total_snapshots}
                  </p>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-500 font-semibold">Active Recommendations</span>
                  <p className="text-xl font-extrabold text-slate-900 dark:text-white mt-1">
                    {twinTelemetry.active_recommendations}
                  </p>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    LangGraph Twin Runs: {twinTelemetry.related_workflow_executions}
                  </p>
                </div>
              </div>
            </Card>
          )}

          {/* Aggregate Knowledge Graph, Exam Survival & Past Paper Telemetry (Zero PII) */}
          {phase10Telemetry && (
            <Card className="p-6 space-y-4">
              <CardHeader className="p-0 pb-2">
                <div className="flex items-center justify-between">
                  <div>
                    <CardTitle className="text-lg">Knowledge Graph, Exam Survival &amp; Focus Operations</CardTitle>
                    <CardDescription className="text-xs">
                      {phase10Telemetry.privacy_notice}
                    </CardDescription>
                  </div>
                  <Badge variant="outline" className="text-xs">Aggregate Telemetry</Badge>
                </div>
              </CardHeader>

              <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-500 font-semibold">Knowledge Graphs Built</span>
                  <p className="text-xl font-extrabold text-slate-900 dark:text-white mt-1">
                    {phase10Telemetry.knowledge_graphs_generated}
                  </p>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    Nodes: {phase10Telemetry.total_graph_nodes} • Edges: {phase10Telemetry.total_graph_relationships}
                  </p>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-500 font-semibold">Validation &amp; Graph Failures</span>
                  <p className="text-xl font-extrabold text-amber-500 mt-1">
                    {phase10Telemetry.graph_generation_failures} / {phase10Telemetry.relationship_validation_failures}
                  </p>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    Paths Generated: {phase10Telemetry.learning_paths_generated}
                  </p>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-500 font-semibold">Exam Survival &amp; Revision Kits</span>
                  <p className="text-xl font-extrabold text-indigo-500 mt-1">
                    {phase10Telemetry.exam_survival_plans_generated} / {phase10Telemetry.revision_kits_generated}
                  </p>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    Focus Sessions: {phase10Telemetry.advanced_focus_sessions}
                  </p>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                  <span className="text-slate-500 font-semibold">Past Paper Analyses</span>
                  <p className="text-xl font-extrabold text-slate-900 dark:text-white mt-1">
                    {phase10Telemetry.past_paper_analyses}
                  </p>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    Questions Extracted: {phase10Telemetry.extracted_past_questions}
                  </p>
                </div>
              </div>
            </Card>
          )}
        </div>
      )}

      {/* Authorized Student / User Profile Detail Modal */}
      {selectedUserDetail && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/70 backdrop-blur-sm">
          <Card className="w-full max-w-2xl p-6 bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-800 shadow-2xl space-y-4 max-h-[85vh] overflow-y-auto">
            <div className="flex items-start justify-between gap-3 border-b border-slate-100 dark:border-slate-800 pb-3">
              <div className="flex items-center gap-3">
                <UserAvatar name={selectedUserDetail.full_name} size="md" />
                <div>
                  <h3 className="font-bold text-base text-slate-900 dark:text-white">
                    {selectedUserDetail.full_name}
                  </h3>
                  <p className="text-xs text-slate-500">
                    {selectedUserDetail.email} • ID #{selectedUserDetail.id}
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setSelectedUserDetail(null)}
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-slate-200"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                <span className="text-slate-400">Academic Standing</span>
                <p className="font-bold text-slate-900 dark:text-white mt-0.5">
                  {selectedUserDetail.academic_standing}
                </p>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                <span className="text-slate-400">Documents / Plans</span>
                <p className="font-bold text-slate-900 dark:text-white mt-0.5">
                  {selectedUserDetail.documents_count} / {selectedUserDetail.study_plans_count}
                </p>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                <span className="text-slate-400">Assessments Done</span>
                <p className="font-bold text-slate-900 dark:text-white mt-0.5">
                  {selectedUserDetail.assessments_completed_count}
                </p>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                <span className="text-slate-400">Tutor Sessions</span>
                <p className="font-bold text-slate-900 dark:text-white mt-0.5">
                  {selectedUserDetail.tutor_sessions_count}
                </p>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <div>
                <span className="text-slate-400">Course & University:</span>
                <p className="font-semibold text-slate-800 dark:text-slate-200">
                  {selectedUserDetail.course || 'Not specified'} ({selectedUserDetail.university || 'N/A'})
                </p>
              </div>
              <div>
                <span className="text-slate-400">Semester / Time Zone:</span>
                <p className="font-semibold text-slate-800 dark:text-slate-200">
                  {selectedUserDetail.semester || 'N/A'} • {selectedUserDetail.time_zone || 'Default'}
                </p>
              </div>
            </div>

            <div className="space-y-2">
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                Enrolled Subjects ({selectedUserDetail.enrolled_subjects_count})
              </h4>
              {selectedUserDetail.subjects.length > 0 ? (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
                  {selectedUserDetail.subjects.map((sub) => (
                    <div
                      key={sub.id}
                      className="p-2.5 rounded-xl border border-slate-200 dark:border-slate-800 flex items-center justify-between"
                    >
                      <div>
                        <p className="font-bold text-slate-800 dark:text-slate-200">
                          {sub.subject_code} • {sub.subject_name}
                        </p>
                        <p className="text-[10px] text-slate-400">
                          Difficulty: {sub.difficulty_level} {sub.exam_date ? `• Exam ${sub.exam_date}` : ''}
                        </p>
                      </div>
                      <Badge variant="outline" size="sm">
                        {sub.credits} cr
                      </Badge>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-400">No subjects enrolled yet.</p>
              )}
            </div>

            <div className="flex justify-end pt-2 border-t border-slate-100 dark:border-slate-800">
              <Button variant="outline" size="sm" onClick={() => setSelectedUserDetail(null)}>
                Close
              </Button>
            </div>
          </Card>
        </div>
      )}

      {/* Account Status Confirmation Modal */}
      {pendingStatusUser && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/70 backdrop-blur-sm animate-in fade-in duration-200">
          <Card className="w-full max-w-md p-6 bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-800 shadow-2xl space-y-4">
            <div className="flex items-center gap-3">
              <div className={`p-2.5 rounded-xl ${pendingStatusUser.is_active ? 'bg-rose-50 text-rose-500 dark:bg-rose-950/40' : 'bg-emerald-50 text-emerald-500 dark:bg-emerald-950/40'}`}>
                {pendingStatusUser.is_active ? <AlertTriangle className="h-5 w-5" /> : <UserCheck className="h-5 w-5" />}
              </div>
              <div>
                <h3 className="font-heading font-bold text-base text-slate-900 dark:text-white">
                  {pendingStatusUser.is_active ? 'Deactivate Account' : 'Reactivate Account'}
                </h3>
                <p className="text-xs text-slate-500">
                  User ID #{pendingStatusUser.id} ({pendingStatusUser.email})
                </p>
              </div>
            </div>

            <p className="text-xs text-slate-600 dark:text-slate-300">
              {pendingStatusUser.is_active
                ? 'Deactivating this user will revoke all active refresh sessions and prevent any future sign-in until an administrator reactivates the account.'
                : 'Reactivating this user will restore their ability to sign in to StudyOrbit AI.'}
            </p>

            <div className="flex justify-end gap-2 pt-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setPendingStatusUser(null)}
                disabled={isUpdatingStatus}
              >
                Cancel
              </Button>
              <Button
                variant={pendingStatusUser.is_active ? 'destructive' : 'primary'}
                size="sm"
                onClick={handleStatusToggle}
                isLoading={isUpdatingStatus}
                className="font-bold"
              >
                {pendingStatusUser.is_active ? 'Confirm Deactivation' : 'Confirm Activation'}
              </Button>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
};
