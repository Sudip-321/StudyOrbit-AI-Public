import React, { useEffect, useState } from 'react';
import { ChevronLeft, ChevronRight, FileText, Search } from 'lucide-react';
import { Card } from '../ui/Card';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import { EmptyState } from '../ui/EmptyState';
import { useToast } from '../../context/ToastContext';
import { adminApi, type AdminAuditLogItem } from '../../api/admin';

export const AdminAuditLogsSection: React.FC = () => {
  const { showToast } = useToast();
  const [logs, setLogs] = useState<AdminAuditLogItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(1);
  const [search, setSearch] = useState('');
  const [actionType, setActionType] = useState('');
  const [days, setDays] = useState<number>(30);
  const [isLoading, setIsLoading] = useState(true);

  const loadLogs = async (targetPage = 1) => {
    setIsLoading(true);
    try {
      const res = await adminApi.listAuditLogs({
        page: targetPage,
        limit: 15,
        search: search.trim() || undefined,
        action_type: actionType || undefined,
        days,
      });
      setLogs(res.logs);
      setTotal(res.total);
      setPage(res.page);
      setPages(res.pages);
    } catch (err: any) {
      showToast('error', 'Audit Load Failed', err.message || 'Failed to fetch audit trail.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadLogs(1);
  }, [actionType, days]);

  return (
    <Card className="p-6 space-y-5">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <FileText className="h-4 w-4 text-indigo-500" />
            Administrator Governance & Security Audit Trail
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Immutable chronological log of account status changes, announcements, platform configuration updates, and session revocations.
          </p>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            loadLogs(1);
          }}
          className="flex flex-wrap items-center gap-2"
        >
          <div className="relative">
            <Search className="h-3.5 w-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search admin or summary..."
              className="pl-8 pr-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
            />
          </div>
          <select
            value={actionType}
            onChange={(e) => setActionType(e.target.value)}
            className="py-1.5 px-2.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
          >
            <option value="">All Actions</option>
            <option value="user_activated">User Activated</option>
            <option value="user_deactivated">User Deactivated</option>
            <option value="platform_settings_updated">Platform Settings Updated</option>
            <option value="ai_config_updated">AI Config Updated</option>
            <option value="ANNOUNCEMENT_CREATED">Announcement Drafted</option>
            <option value="ANNOUNCEMENT_PUBLISHED">Announcement Published</option>
            <option value="ANNOUNCEMENT_ARCHIVED">Announcement Archived</option>
            <option value="admin_password_changed">Password Changed</option>
            <option value="admin_sessions_revoked">Sessions Revoked</option>
          </select>
          <select
            value={days}
            onChange={(e) => setDays(Number(e.target.value))}
            className="py-1.5 px-2.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
          >
            <option value={7}>Last 7 Days</option>
            <option value={30}>Last 30 Days</option>
            <option value={90}>Last 90 Days</option>
            <option value={365}>Last 365 Days</option>
          </select>
          <Button type="submit" size="sm" variant="secondary">
            Filter
          </Button>
        </form>
      </div>

      {isLoading ? (
        <div className="py-10 text-center text-xs text-slate-400">Loading audit logs...</div>
      ) : logs.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="No matching audit events"
          description="Administrative actions will automatically appear here as they occur."
        />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400">
                <th className="py-2.5 font-semibold">Timestamp</th>
                <th className="py-2.5 font-semibold">Administrator</th>
                <th className="py-2.5 font-semibold">Action</th>
                <th className="py-2.5 font-semibold">Target</th>
                <th className="py-2.5 font-semibold">Summary</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/60">
              {logs.map((entry) => (
                <tr key={entry.id} className="hover:bg-slate-50/50 dark:hover:bg-slate-800/40">
                  <td className="py-2.5 whitespace-nowrap text-slate-500">
                    {new Date(entry.created_at).toLocaleString()}
                  </td>
                  <td className="py-2.5 font-semibold text-slate-800 dark:text-slate-200">
                    {entry.admin_email}
                  </td>
                  <td className="py-2.5">
                    <Badge variant="outline" size="sm">
                      {entry.action_type}
                    </Badge>
                  </td>
                  <td className="py-2.5 font-mono text-[11px] text-slate-500">
                    {entry.target_type}
                    {entry.target_id ? ` #${entry.target_id}` : ''}
                  </td>
                  <td className="py-2.5 text-slate-600 dark:text-slate-300">{entry.summary}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="flex items-center justify-between pt-3 border-t border-slate-200 dark:border-slate-800 text-xs text-slate-500">
        <span>
          Page {page} of {pages} ({total} audit records)
        </span>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            disabled={page <= 1 || isLoading}
            onClick={() => loadLogs(page - 1)}
          >
            <ChevronLeft className="h-3.5 w-3.5 mr-1" /> Previous
          </Button>
          <Button
            variant="outline"
            size="sm"
            disabled={page >= pages || isLoading}
            onClick={() => loadLogs(page + 1)}
          >
            Next <ChevronRight className="h-3.5 w-3.5 ml-1" />
          </Button>
        </div>
      </div>
    </Card>
  );
};
