import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  Calendar,
  CheckCircle2,
  Clock,
  Plus,
  RefreshCw,
  Trash2,
} from 'lucide-react';
import { Card, CardDescription, CardHeader, CardTitle } from '../ui/Card';
import { Button } from '../ui/Button';
import { Input } from '../ui/Input';
import { Badge } from '../ui/Badge';
import { useToast } from '../../context/ToastContext';
import {
  AcademicWindowType,
  AvailabilityException,
  AvailabilitySetting,
  AvailabilityWindow,
  plannerApi,
} from '../../api/planner';
import { AvailabilitySyncResponse, profileApi } from '../../api/profile';
import type { WeeklyAvailability } from '../../types/user';

const DAYS_LIST = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
const SHORT_DAYS: (keyof WeeklyAvailability)[] = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

const COMMON_TIMEZONES = [
  'Asia/Kolkata',
  'Asia/Kathmandu',
  'UTC',
  'America/New_York',
  'America/Los_Angeles',
  'Europe/London',
  'Europe/Berlin',
  'Asia/Singapore',
  'Australia/Sydney',
];

function parseMinutes(hhmm: string): number {
  const [h, m] = hhmm.split(':').map((x) => parseInt(x, 10) || 0);
  return h * 60 + m;
}

interface AvailabilitySettingsPanelProps {
  dailyAvailabilityHours: number;
  setDailyAvailabilityHours: (v: number) => void;
  weeklyAvailability: WeeklyAvailability;
  setWeeklyAvailability: (v: WeeklyAvailability) => void;
  onNavigate?: (page: string) => void;
}

export const AvailabilitySettingsPanel: React.FC<AvailabilitySettingsPanelProps> = ({
  dailyAvailabilityHours,
  setDailyAvailabilityHours,
  weeklyAvailability,
  setWeeklyAvailability,
  onNavigate,
}) => {
  const { showToast } = useToast();

  const [isLoading, setIsLoading] = useState(true);
  const [settingsData, setSettingsData] = useState<AvailabilitySetting | null>(null);
  const [windows, setWindows] = useState<AvailabilityWindow[]>([]);
  const [exceptions, setExceptions] = useState<AvailabilityException[]>([]);

  // Local editable fields backed by Phase 6 AvailabilityService
  const [timezone, setTimezone] = useState('Asia/Kolkata');
  const [preferredSessionMins, setPreferredSessionMins] = useState(50);
  const [shortBreakMins, setShortBreakMins] = useState(10);
  const [longBreakMins, setLongBreakMins] = useState(20);
  const [restDays, setRestDays] = useState<string[]>([]);
  const [autoApplyLowImpact, setAutoApplyLowImpact] = useState(false);

  // Add window state
  const [newDayIdx, setNewDayIdx] = useState(0);
  const [newStart, setNewStart] = useState('18:00');
  const [newEnd, setNewEnd] = useState('21:00');
  const [newWinType, setNewWinType] = useState<AcademicWindowType>('available');
  const [newWinLabel, setNewWinLabel] = useState('Evening Deep Work');
  const [isAddingWindow, setIsAddingWindow] = useState(false);

  // Add exception state
  const [excDate, setExcDate] = useState('');
  const [excType, setExcType] = useState<'holiday' | 'unavailable' | 'custom_hours'>('holiday');
  const [excFullDay, setExcFullDay] = useState(true);
  const [excStart, setExcStart] = useState('14:00');
  const [excEnd, setExcEnd] = useState('18:00');
  const [excReason, setExcReason] = useState('');
  const [isAddingExc, setIsAddingExc] = useState(false);

  // Sync & self-healing state
  const [isSyncing, setIsSyncing] = useState(false);
  const [syncResult, setSyncResult] = useState<AvailabilitySyncResponse | null>(null);

  const loadAvailability = useCallback(async () => {
    setIsLoading(true);
    try {
      const data = await plannerApi.getAvailability();
      setSettingsData(data.settings);
      setWindows(data.windows || []);
      setExceptions(data.exceptions || []);
      setTimezone(data.settings.timezone || 'Asia/Kolkata');
      setPreferredSessionMins(data.settings.preferred_session_minutes || 50);
      setShortBreakMins(data.settings.short_break_minutes || 10);
      setLongBreakMins(data.settings.long_break_minutes || 20);
      setRestDays(data.settings.rest_days || []);
      setAutoApplyLowImpact(Boolean(data.settings.auto_apply_low_impact_reschedules));
    } catch {
      // Fallback gracefully when planner API not mocked in isolated unit tests
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAvailability();
  }, [loadAvailability]);

  const weeklyMatrixTotalHours = useMemo(() => {
    return SHORT_DAYS.reduce((acc, day, idx) => {
      const fullName = DAYS_LIST[idx];
      if (restDays.includes(fullName)) return acc;
      return acc + (weeklyAvailability[day] || 0);
    }, 0);
  }, [weeklyAvailability, restDays]);

  const activeDaysCount = Math.max(1, 7 - restDays.length);
  const targetWeeklyHours = Number((dailyAvailabilityHours * activeDaysCount).toFixed(1));

  const maxWeeklyWindowHours = useMemo(() => {
    if (!windows.length) return null;
    let availMins = 0;
    let blockedMins = 0;
    for (const w of windows) {
      if (!w.is_active) continue;
      const dayName = DAYS_LIST[w.day_of_week];
      if (restDays.includes(dayName)) continue;
      const dur = Math.max(0, parseMinutes(w.end_time) - parseMinutes(w.start_time));
      if (w.window_type === 'available' || w.window_type === 'preferred_study') {
        availMins += dur;
      } else {
        blockedMins += dur;
      }
    }
    return Number((Math.max(0, availMins - blockedMins) / 60).toFixed(1));
  }, [windows, restDays]);

  const hasCapacityWarning =
    maxWeeklyWindowHours !== null &&
    (targetWeeklyHours > maxWeeklyWindowHours || weeklyMatrixTotalHours > maxWeeklyWindowHours);

  const toggleRestDay = (dayName: string) => {
    setRestDays((prev) =>
      prev.includes(dayName) ? prev.filter((d) => d !== dayName) : [...prev, dayName]
    );
  };

  const handleAddWindow = async () => {
    setIsAddingWindow(true);
    try {
      const created = await plannerApi.createAvailabilityWindow({
        day_of_week: newDayIdx,
        start_time: newStart,
        end_time: newEnd,
        window_type: newWinType,
        label: newWinLabel.trim() || undefined,
      });
      setWindows((prev) => [...prev, created]);
      showToast('success', 'Time Window Added', `${DAYS_LIST[newDayIdx]} ${newStart}-${newEnd} saved.`);
    } catch (err: any) {
      showToast('error', 'Window Error', err?.message || 'Could not add time window.');
    } finally {
      setIsAddingWindow(false);
    }
  };

  const handleDeleteWindow = async (id: number) => {
    try {
      await plannerApi.deleteAvailabilityWindow(id);
      setWindows((prev) => prev.filter((w) => w.id !== id));
      showToast('info', 'Window Removed', 'Weekly time slot deleted.');
    } catch (err: any) {
      showToast('error', 'Remove Failed', err?.message || 'Could not remove window.');
    }
  };

  const handleAddException = async () => {
    if (!excDate) {
      showToast('error', 'Date Required', 'Select an exception date first.');
      return;
    }
    setIsAddingExc(true);
    try {
      const created = await plannerApi.createAvailabilityException({
        exception_date: excDate,
        is_full_day_unavailable: excFullDay,
        start_time: excFullDay ? undefined : excStart,
        end_time: excFullDay ? undefined : excEnd,
        exception_type: excType,
        reason: excReason.trim() || undefined,
      });
      setExceptions((prev) => [...prev, created]);
      setExcReason('');
      showToast('success', 'Exception Added', `Schedule exception saved for ${excDate}.`);
    } catch (err: any) {
      showToast('error', 'Exception Error', err?.message || 'Could not add date exception.');
    } finally {
      setIsAddingExc(false);
    }
  };

  const handleDeleteException = async (id: number) => {
    try {
      await plannerApi.deleteAvailabilityException(id);
      setExceptions((prev) => prev.filter((x) => x.id !== id));
    } catch (err: any) {
      showToast('error', 'Delete Failed', err?.message || 'Could not remove exception.');
    }
  };

  const handleSyncSchedule = async () => {
    setIsSyncing(true);
    try {
      const res = await profileApi.syncAvailability({
        daily_hours_limit: dailyAvailabilityHours,
        preferred_session_minutes: preferredSessionMins,
        short_break_minutes: shortBreakMins,
        long_break_minutes: longBreakMins,
        timezone,
        rest_days: restDays,
        weekly_availability: weeklyAvailability as unknown as Record<string, number>,
        auto_apply_low_impact_reschedules: autoApplyLowImpact,
        generate_proposal_if_conflicts: true,
      });
      setSyncResult(res);
      if (res.conflicting_sessions_count > 0) {
        showToast(
          'warning',
          'Schedule Conflicts Detected',
          `${res.conflicting_sessions_count} future session(s) conflict with your updated availability.`
        );
      } else {
        showToast(
          'success',
          'Availability Synchronized',
          'Your study planner settings and availability windows are in sync.'
        );
      }
    } catch (err: any) {
      showToast('error', 'Sync Failed', err?.message || 'Could not synchronize availability.');
    } finally {
      setIsSyncing(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Summary & Workload Metrics */}
      <Card className="p-4 sm:p-6 space-y-4">
        <CardHeader className="p-0 pb-3 border-b border-slate-100 dark:border-slate-800">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <div>
              <CardTitle className="text-base flex items-center gap-2">
                <Clock className="h-4 w-4 text-indigo-500" />
                Study Rhythm, Session Sizing & Weekly Targets
              </CardTitle>
              <CardDescription>
                Directly synchronized with the Smart Study Planner & Self-Healing Schedule.
              </CardDescription>
            </div>
            {settingsData && <Badge variant="success">Planner Connected</Badge>}
          </div>
        </CardHeader>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 pt-1">
          <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
            <span className="text-[11px] font-semibold text-slate-500 uppercase">Target Weekly Load</span>
            <p className="text-lg font-bold text-indigo-600 dark:text-indigo-400 font-mono mt-0.5">
              {targetWeeklyHours} hrs / week
            </p>
            <span className="text-[11px] text-slate-400">
              {dailyAvailabilityHours}h/day × {activeDaysCount} active days
            </span>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
            <span className="text-[11px] font-semibold text-slate-500 uppercase">Daily Matrix Total</span>
            <p className="text-lg font-bold text-slate-900 dark:text-white font-mono mt-0.5">
              {weeklyMatrixTotalHours} hrs / week
            </p>
            <span className="text-[11px] text-slate-400">Sum of active Mon–Sun hours</span>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
            <span className="text-[11px] font-semibold text-slate-500 uppercase">Configured Free Slots</span>
            <p className="text-lg font-bold text-emerald-600 dark:text-emerald-400 font-mono mt-0.5">
              {maxWeeklyWindowHours !== null ? `${maxWeeklyWindowHours} hrs / week` : 'No fixed slots yet'}
            </p>
            <span className="text-[11px] text-slate-400">Free windows minus commitments</span>
          </div>
        </div>

        {(hasCapacityWarning || syncResult?.capacity_warning) && (
          <div className="p-3 rounded-xl border border-amber-500/30 bg-amber-500/10 flex items-start gap-2.5 text-xs text-amber-800 dark:text-amber-300">
            <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">Study Goal Exceeds Configured Slot Capacity</p>
              <p className="opacity-90 mt-0.5">
                {syncResult?.capacity_warning ||
                  `Your weekly target (${Math.max(targetWeeklyHours, weeklyMatrixTotalHours)} hrs) is higher than your configured open time slots (${maxWeeklyWindowHours} hrs). Add extra study windows below or reduce your daily hours.`}
              </p>
            </div>
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 pt-2">
          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              Timezone
            </label>
            <select
              value={timezone}
              onChange={(e) => setTimezone(e.target.value)}
              className="w-full h-10 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 text-xs text-slate-800 dark:text-slate-200"
            >
              {COMMON_TIMEZONES.map((tz) => (
                <option key={tz} value={tz}>
                  {tz}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              Target Daily Hours ({dailyAvailabilityHours}h)
            </label>
            <input
              type="range"
              min="1"
              max="14"
              step="1"
              value={dailyAvailabilityHours}
              onChange={(e) => setDailyAvailabilityHours(parseInt(e.target.value, 10) || 4)}
              className="w-full accent-indigo-600 mt-2"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              Session Length (mins)
            </label>
            <Input
              type="number"
              min={15}
              max={180}
              value={preferredSessionMins}
              onChange={(e) => setPreferredSessionMins(Math.max(15, Math.min(180, Number(e.target.value) || 50)))}
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              Short / Long Break (mins)
            </label>
            <div className="flex gap-2">
              <Input
                type="number"
                min={5}
                max={45}
                value={shortBreakMins}
                onChange={(e) => setShortBreakMins(Math.max(5, Math.min(45, Number(e.target.value) || 10)))}
                aria-label="Short break minutes"
              />
              <Input
                type="number"
                min={10}
                max={90}
                value={longBreakMins}
                onChange={(e) => setLongBreakMins(Math.max(10, Math.min(90, Number(e.target.value) || 20)))}
                aria-label="Long break minutes"
              />
            </div>
          </div>
        </div>

        {/* Rest Days */}
        <div className="space-y-1.5 pt-2">
          <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
            Rest / No-Study Days
          </label>
          <div className="flex flex-wrap gap-2">
            {DAYS_LIST.map((dayName) => {
              const isRest = restDays.includes(dayName);
              return (
                <button
                  key={dayName}
                  type="button"
                  onClick={() => toggleRestDay(dayName)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors ${
                    isRest
                      ? 'bg-rose-500/15 border-rose-500/40 text-rose-600 dark:text-rose-300'
                      : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:border-indigo-400'
                  }`}
                >
                  {dayName.slice(0, 3)} {isRest ? '(Rest)' : ''}
                </button>
              );
            })}
          </div>
        </div>

        {/* Weekly Matrix */}
        <div className="space-y-2 pt-2">
          <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
            Weekly Study Availability (Hours / Day)
          </label>
          <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-7 gap-2.5">
            {SHORT_DAYS.map((day, idx) => {
              const isRest = restDays.includes(DAYS_LIST[idx]);
              return (
                <div
                  key={day}
                  className={`p-3 rounded-xl border text-center space-y-1.5 ${
                    isRest
                      ? 'border-rose-200 dark:border-rose-900/40 bg-rose-50/40 dark:bg-rose-950/10 opacity-70'
                      : 'border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/50'
                  }`}
                >
                  <span className="font-bold text-xs text-slate-800 dark:text-slate-200 block">{day}</span>
                  <input
                    type="number"
                    min="0"
                    max="14"
                    disabled={isRest}
                    value={isRest ? 0 : weeklyAvailability[day]}
                    onChange={(e) =>
                      setWeeklyAvailability({
                        ...weeklyAvailability,
                        [day]: Math.max(0, Math.min(14, parseInt(e.target.value, 10) || 0)),
                      })
                    }
                    className="w-full text-center text-sm font-bold font-mono py-1 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-indigo-500"
                    aria-label={`${day} study hours`}
                  />
                  <span className="text-[10px] text-slate-400 block">{isRest ? 'Rest day' : 'hrs target'}</span>
                </div>
              );
            })}
          </div>
        </div>

        <label className="flex items-center gap-2.5 text-xs text-slate-700 dark:text-slate-300 pt-2 cursor-pointer">
          <input
            type="checkbox"
            checked={autoApplyLowImpact}
            onChange={(e) => setAutoApplyLowImpact(e.target.checked)}
            className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
          />
          <span>
            Allow low-impact self-healing reschedules cleanly (locked & completed sessions are always preserved)
          </span>
        </label>

        <div className="pt-2 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 dark:border-slate-800">
          <div className="text-xs text-slate-500 dark:text-slate-400">
            Syncing checks future unlocked sessions against your new rest days and time windows.
          </div>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={handleSyncSchedule}
            isLoading={isSyncing}
          >
            <RefreshCw className="h-3.5 w-3.5 mr-1.5" />
            Sync Availability & Detect Conflicts
          </Button>
        </div>

        {syncResult && (
          <div
            className={`p-3 rounded-xl border text-xs flex items-center justify-between flex-wrap gap-2 ${
              syncResult.conflicting_sessions_count > 0
                ? 'border-amber-500/40 bg-amber-500/10 text-amber-800 dark:text-amber-300'
                : 'border-emerald-500/30 bg-emerald-500/10 text-emerald-800 dark:text-emerald-300'
            }`}
          >
            <div className="flex items-center gap-2">
              {syncResult.conflicting_sessions_count > 0 ? (
                <AlertTriangle className="h-4 w-4 shrink-0" />
              ) : (
                <CheckCircle2 className="h-4 w-4 shrink-0" />
              )}
              <span>
                {syncResult.conflicting_sessions_count > 0
                  ? `${syncResult.conflicting_sessions_count} future session(s) conflict with your updated schedule.${
                      syncResult.proposal
                        ? ` Review proposal #${syncResult.proposal.id} ready in Study Planner.`
                        : ''
                    }`
                  : 'Zero timetable conflicts detected. Your active schedule remains intact.'}
              </span>
            </div>
            {syncResult.conflicting_sessions_count > 0 && onNavigate && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => onNavigate('planner')}
              >
                Review in Study Planner
              </Button>
            )}
          </div>
        )}
      </Card>

      {/* Recurring Time Windows */}
      <Card className="p-4 sm:p-6 space-y-4">
        <CardHeader className="p-0 pb-2">
          <CardTitle className="text-base flex items-center gap-2">
            <Calendar className="h-4 w-4 text-indigo-500" />
            Recurring Weekly Time Slots & Commitment Blocks
          </CardTitle>
          <CardDescription>
            Define multiple study availability intervals and college/work commitment blocks per weekday.
          </CardDescription>
        </CardHeader>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-2.5 items-end">
          <div>
            <label className="block text-[11px] font-semibold text-slate-600 dark:text-slate-400 mb-1">Day</label>
            <select
              value={newDayIdx}
              onChange={(e) => setNewDayIdx(Number(e.target.value))}
              className="w-full h-9 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 text-xs"
            >
              {DAYS_LIST.map((d, i) => (
                <option key={d} value={i}>
                  {d}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-600 dark:text-slate-400 mb-1">Start</label>
            <Input type="time" value={newStart} onChange={(e) => setNewStart(e.target.value)} className="h-9 text-xs" />
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-600 dark:text-slate-400 mb-1">End</label>
            <Input type="time" value={newEnd} onChange={(e) => setNewEnd(e.target.value)} className="h-9 text-xs" />
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-600 dark:text-slate-400 mb-1">Type</label>
            <select
              value={newWinType}
              onChange={(e) => setNewWinType(e.target.value as AcademicWindowType)}
              className="w-full h-9 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-2 text-xs"
            >
              <option value="available">Available Study</option>
              <option value="preferred_study">Preferred Focus Study</option>
              <option value="college">College / Class Block</option>
              <option value="work">Work / Internship</option>
              <option value="personal_commitment">Personal Commitment</option>
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-600 dark:text-slate-400 mb-1">Label</label>
            <Input
              value={newWinLabel}
              onChange={(e) => setNewWinLabel(e.target.value)}
              placeholder="e.g. Morning Slot"
              className="h-9 text-xs"
            />
          </div>
          <Button type="button" size="sm" onClick={handleAddWindow} isLoading={isAddingWindow} className="h-9 text-xs">
            <Plus className="h-3.5 w-3.5 mr-1" /> Add Slot
          </Button>
        </div>

        {isLoading ? (
          <p className="text-xs text-slate-400">Loading planner windows...</p>
        ) : windows.length === 0 ? (
          <p className="text-xs text-slate-500 dark:text-slate-400">
            No custom weekday time slots added yet. Add open study windows or class blocks above.
          </p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
            {windows.map((w) => (
              <div
                key={w.id}
                className="flex items-center justify-between px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-900/40 text-xs"
              >
                <div>
                  <span className="font-semibold text-slate-800 dark:text-slate-200">
                    {DAYS_LIST[w.day_of_week]} {w.start_time}–{w.end_time}
                  </span>
                  <span className="ml-2 text-[11px] px-2 py-0.5 rounded-full bg-indigo-500/10 text-indigo-600 dark:text-indigo-300">
                    {w.window_type.replace('_', ' ')}
                  </span>
                  {w.label && <span className="block text-[11px] text-slate-400">{w.label}</span>}
                </div>
                <button
                  type="button"
                  onClick={() => void handleDeleteWindow(w.id)}
                  className="p-1.5 text-slate-400 hover:text-rose-500 rounded-lg"
                  title="Delete slot"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Date Exceptions */}
      <Card className="p-4 sm:p-6 space-y-4">
        <CardHeader className="p-0 pb-2">
          <CardTitle className="text-base">Specific Date Exceptions & Holidays</CardTitle>
          <CardDescription>
            Mark exam leave, travel, or blocked hours on specific dates without changing your weekly template.
          </CardDescription>
        </CardHeader>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5 items-end">
          <div>
            <label className="block text-[11px] font-semibold text-slate-600 dark:text-slate-400 mb-1">Date</label>
            <Input type="date" value={excDate} onChange={(e) => setExcDate(e.target.value)} className="h-9 text-xs" />
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-600 dark:text-slate-400 mb-1">Type</label>
            <select
              value={excType}
              onChange={(e) => setExcType(e.target.value as any)}
              className="w-full h-9 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 text-xs"
            >
              <option value="holiday">Holiday</option>
              <option value="unavailable">Unavailable</option>
              <option value="custom_hours">Custom Hours</option>
            </select>
          </div>
          <label className="flex items-center gap-2 text-xs text-slate-700 dark:text-slate-300 h-9">
            <input
              type="checkbox"
              checked={excFullDay}
              onChange={(e) => setExcFullDay(e.target.checked)}
              className="rounded border-slate-300 text-indigo-600"
            />
            Full day blocked
          </label>
          <div>
            <label className="block text-[11px] font-semibold text-slate-600 dark:text-slate-400 mb-1">Reason</label>
            <Input
              value={excReason}
              onChange={(e) => setExcReason(e.target.value)}
              placeholder="Optional note"
              className="h-9 text-xs"
            />
          </div>
          <Button type="button" size="sm" onClick={handleAddException} isLoading={isAddingExc} className="h-9 text-xs">
            <Plus className="h-3.5 w-3.5 mr-1" /> Add Exception
          </Button>
        </div>

        {!excFullDay && (
          <div className="flex gap-3 max-w-xs">
            <Input type="time" value={excStart} onChange={(e) => setExcStart(e.target.value)} className="h-8 text-xs" />
            <Input type="time" value={excEnd} onChange={(e) => setExcEnd(e.target.value)} className="h-8 text-xs" />
          </div>
        )}

        {exceptions.length > 0 && (
          <div className="flex flex-wrap gap-2">
            {exceptions.map((ex) => (
              <div
                key={ex.id}
                className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/50 text-xs"
              >
                <span className="font-mono font-semibold">{ex.exception_date}</span>
                <span className="text-slate-500">({ex.exception_type}{ex.reason ? `: ${ex.reason}` : ''})</span>
                <button
                  type="button"
                  onClick={() => void handleDeleteException(ex.id)}
                  className="text-slate-400 hover:text-rose-500"
                >
                  <Trash2 className="h-3 w-3" />
                </button>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
};
