import React, { useState, useEffect } from 'react';
import { Clock, Plus, Trash2, CalendarOff, ShieldAlert, Check } from 'lucide-react';
import { Modal } from '../ui/Modal';
import { Button } from '../ui/Button';
import { Input } from '../ui/Input';
import { Badge } from '../ui/Badge';
import { useToast } from '../../context/ToastContext';
import {
  plannerApi,
  AvailabilityOverview,
  AcademicWindowType,
} from '../../api/planner';

interface AvailabilityModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSaved: () => void;
}

const WEEKDAYS = [
  'Monday',
  'Tuesday',
  'Wednesday',
  'Thursday',
  'Friday',
  'Saturday',
  'Sunday',
];

const PERIOD_OPTIONS = [
  { id: 'morning', label: 'Morning (06:00–12:00)' },
  { id: 'afternoon', label: 'Afternoon (12:00–17:00)' },
  { id: 'evening', label: 'Evening (17:00–21:00)' },
  { id: 'night', label: 'Night (21:00–23:45)' },
];

const WINDOW_TYPES: { id: AcademicWindowType; label: string }[] = [
  { id: 'available', label: 'Available Study Slot' },
  { id: 'preferred_study', label: 'Preferred Study Period' },
  { id: 'college', label: 'College / University Hours' },
  { id: 'work', label: 'Work Commitment' },
  { id: 'personal_commitment', label: 'Personal Commitment' },
];

export const AvailabilityModal: React.FC<AvailabilityModalProps> = ({
  isOpen,
  onClose,
  onSaved,
}) => {
  const { showToast } = useToast();
  const [data, setData] = useState<AvailabilityOverview | null>(null);
  const [loading, setLoading] = useState(false);
  const [savingSettings, setSavingSettings] = useState(false);

  // Settings form state
  const [timezone, setTimezone] = useState('Asia/Kolkata');
  const [dailyLimit, setDailyLimit] = useState(4);
  const [sessionMins, setSessionMins] = useState(60);
  const [shortBreak, setShortBreak] = useState(10);
  const [longBreak, setLongBreak] = useState(25);
  const [maxContinuous, setMaxContinuous] = useState(120);
  const [restDays, setRestDays] = useState<string[]>([]);
  const [preferredPeriods, setPreferredPeriods] = useState<string[]>(['morning', 'evening']);
  const [autoApplyLowImpact, setAutoApplyLowImpact] = useState(false);

  // New Window form state
  const [winDay, setWinDay] = useState(0);
  const [winStart, setWinStart] = useState('18:00');
  const [winEnd, setWinEnd] = useState('21:00');
  const [winType, setWinType] = useState<AcademicWindowType>('available');
  const [winLabel, setWinLabel] = useState('');

  // New Exception form state
  const [excDate, setExcDate] = useState('');
  const [excType, setExcType] = useState<'holiday' | 'unavailable' | 'custom_hours'>('holiday');
  const [excFullDay, setExcFullDay] = useState(true);
  const [excStart, setExcStart] = useState('09:00');
  const [excEnd, setExcEnd] = useState('12:00');
  const [excReason, setExcReason] = useState('');

  const loadAvailability = async () => {
    setLoading(true);
    try {
      const res = await plannerApi.getAvailability();
      setData(res);
      setTimezone(res.settings.timezone);
      setDailyLimit(res.settings.daily_hours_limit);
      setSessionMins(res.settings.preferred_session_minutes);
      setShortBreak(res.settings.short_break_minutes);
      setLongBreak(res.settings.long_break_minutes);
      setMaxContinuous(res.settings.max_continuous_study_minutes);
      setRestDays(res.settings.rest_days || []);
      setPreferredPeriods(res.settings.preferred_periods || []);
      setAutoApplyLowImpact(res.settings.auto_apply_low_impact_reschedules);
    } catch (err: any) {
      showToast('error', 'Failed to load availability', err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      loadAvailability();
    }
  }, [isOpen]);

  const toggleRestDay = (day: string) => {
    setRestDays((prev) =>
      prev.includes(day) ? prev.filter((d) => d !== day) : [...prev, day]
    );
  };

  const togglePeriod = (period: string) => {
    setPreferredPeriods((prev) =>
      prev.includes(period) ? prev.filter((p) => p !== period) : [...prev, period]
    );
  };

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingSettings(true);
    try {
      await plannerApi.updateAvailabilitySettings({
        timezone,
        daily_hours_limit: Number(dailyLimit),
        preferred_session_minutes: Number(sessionMins),
        short_break_minutes: Number(shortBreak),
        long_break_minutes: Number(longBreak),
        max_continuous_study_minutes: Number(maxContinuous),
        rest_days: restDays,
        preferred_periods: preferredPeriods,
        auto_apply_low_impact_reschedules: autoApplyLowImpact,
      });
      showToast('success', 'Availability Settings Saved', 'Synchronized with your study profile.');
      await loadAvailability();
      onSaved();
    } catch (err: any) {
      showToast('error', 'Update Failed', err.message || 'Could not update availability settings.');
    } finally {
      setSavingSettings(false);
    }
  };

  const handleAddWindow = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await plannerApi.createAvailabilityWindow({
        day_of_week: winDay,
        start_time: winStart,
        end_time: winEnd,
        window_type: winType,
        label: winLabel,
      });
      setWinLabel('');
      showToast('success', 'Time Window Added', `${WEEKDAYS[winDay]} ${winStart}–${winEnd}`);
      await loadAvailability();
      onSaved();
    } catch (err: any) {
      showToast('error', 'Window Conflict', err.message || 'Could not add window.');
    }
  };

  const handleDeleteWindow = async (id: number) => {
    try {
      await plannerApi.deleteAvailabilityWindow(id);
      await loadAvailability();
      onSaved();
    } catch (err: any) {
      showToast('error', 'Delete Failed', err.message);
    }
  };

  const handleAddException = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!excDate) return;
    try {
      await plannerApi.createAvailabilityException({
        exception_date: excDate,
        is_full_day_unavailable: excFullDay,
        start_time: excFullDay ? undefined : excStart,
        end_time: excFullDay ? undefined : excEnd,
        exception_type: excType,
        reason: excReason,
      });
      setExcDate('');
      setExcReason('');
      showToast('success', 'Date Exception Added', 'Timetable solver will respect this exception.');
      await loadAvailability();
      onSaved();
    } catch (err: any) {
      showToast('error', 'Failed to add exception', err.message);
    }
  };

  const handleDeleteException = async (id: number) => {
    try {
      await plannerApi.deleteAvailabilityException(id);
      await loadAvailability();
      onSaved();
    } catch (err: any) {
      showToast('error', 'Delete Failed', err.message);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Study Availability & Scheduling Preferences"
      description="Configure daily capacity, recurring weekly windows, college/work commitments, holidays, and break intervals."
      maxWidth="2xl"
    >
      {loading && !data ? (
        <div className="py-10 text-center text-xs text-slate-400">Loading availability profile...</div>
      ) : (
        <div className="space-y-6 max-h-[75vh] overflow-y-auto pr-1">
          {/* Section 1: Global Settings */}
          <form onSubmit={handleSaveSettings} className="space-y-4 p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-900/40">
            <h4 className="text-xs font-bold uppercase tracking-wider text-indigo-500 flex items-center gap-1.5">
              <Clock className="h-3.5 w-3.5" />
              Core Capacity, Timezone & Pacing
            </h4>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label className="text-[11px] font-semibold text-slate-600 dark:text-slate-300">Timezone</label>
                <select
                  value={timezone}
                  onChange={(e) => setTimezone(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-1.5 text-xs"
                >
                  <option value="Asia/Kolkata">Asia/Kolkata (IST)</option>
                  <option value="Asia/Kathmandu">Asia/Kathmandu (NPT)</option>
                  <option value="UTC">UTC</option>
                  <option value="America/New_York">America/New_York (EST)</option>
                  <option value="Europe/London">Europe/London (GMT/BST)</option>
                </select>
              </div>
              <Input
                label="Daily Study Cap (hrs)"
                type="number"
                min={0.5}
                max={16}
                step={0.5}
                value={dailyLimit}
                onChange={(e) => setDailyLimit(Number(e.target.value))}
              />
              <Input
                label="Preferred Session (mins)"
                type="number"
                min={15}
                max={180}
                step={5}
                value={sessionMins}
                onChange={(e) => setSessionMins(Number(e.target.value))}
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <Input
                label="Short Break (mins)"
                type="number"
                min={5}
                max={45}
                value={shortBreak}
                onChange={(e) => setShortBreak(Number(e.target.value))}
              />
              <Input
                label="Long Break (mins)"
                type="number"
                min={10}
                max={90}
                value={longBreak}
                onChange={(e) => setLongBreak(Number(e.target.value))}
              />
              <Input
                label="Max Continuous Study (mins)"
                type="number"
                min={30}
                max={240}
                step={15}
                value={maxContinuous}
                onChange={(e) => setMaxContinuous(Number(e.target.value))}
              />
            </div>

            <div className="space-y-1.5">
              <label className="text-[11px] font-semibold text-slate-600 dark:text-slate-300">
                Preferred Study Periods
              </label>
              <div className="flex flex-wrap gap-2">
                {PERIOD_OPTIONS.map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => togglePeriod(p.id)}
                    className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold border transition-colors ${
                      preferredPeriods.includes(p.id)
                        ? 'bg-indigo-600 text-white border-indigo-600'
                        : 'bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-400 border-slate-300 dark:border-slate-700'
                    }`}
                  >
                    {p.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-1.5">
              <label className="text-[11px] font-semibold text-slate-600 dark:text-slate-300">
                Weekly Rest Days (No study sessions scheduled)
              </label>
              <div className="flex flex-wrap gap-1.5">
                {WEEKDAYS.map((d) => (
                  <button
                    key={d}
                    type="button"
                    onClick={() => toggleRestDay(d)}
                    className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold border transition-colors ${
                      restDays.includes(d)
                        ? 'bg-amber-500 text-white border-amber-500'
                        : 'bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-400 border-slate-300 dark:border-slate-700'
                    }`}
                  >
                    {d.slice(0, 3)}
                  </button>
                ))}
              </div>
            </div>

            <label className="flex items-center gap-2 text-xs text-slate-700 dark:text-slate-300 cursor-pointer pt-1">
              <input
                type="checkbox"
                checked={autoApplyLowImpact}
                onChange={(e) => setAutoApplyLowImpact(e.target.checked)}
                className="rounded border-slate-300 text-indigo-600"
              />
              <span>Auto-apply low-impact self-healing reschedules (high/medium changes still require explicit approval)</span>
            </label>

            <div className="flex justify-end">
              <Button type="submit" variant="primary" size="sm" isLoading={savingSettings}>
                <Check className="h-3.5 w-3.5 mr-1" /> Save Settings
              </Button>
            </div>
          </form>

          {/* Section 2: Recurring Weekly Windows & Commitments */}
          <div className="space-y-3 p-4 rounded-xl border border-slate-200 dark:border-slate-800">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-200">
              Weekly Study Windows & Commitments
            </h4>

            <form onSubmit={handleAddWindow} className="grid grid-cols-2 sm:grid-cols-6 gap-2 items-end">
              <div>
                <label className="text-[10px] font-semibold text-slate-500">Weekday</label>
                <select
                  value={winDay}
                  onChange={(e) => setWinDay(Number(e.target.value))}
                  className="mt-0.5 w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-2 py-1.5 text-xs"
                >
                  {WEEKDAYS.map((d, idx) => (
                    <option key={d} value={idx}>{d}</option>
                  ))}
                </select>
              </div>
              <Input label="Start" type="time" value={winStart} onChange={(e) => setWinStart(e.target.value)} required />
              <Input label="End" type="time" value={winEnd} onChange={(e) => setWinEnd(e.target.value)} required />
              <div className="sm:col-span-2">
                <label className="text-[10px] font-semibold text-slate-500">Type</label>
                <select
                  value={winType}
                  onChange={(e) => setWinType(e.target.value as AcademicWindowType)}
                  className="mt-0.5 w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-2 py-1.5 text-xs"
                >
                  {WINDOW_TYPES.map((t) => (
                    <option key={t.id} value={t.id}>{t.label}</option>
                  ))}
                </select>
              </div>
              <Button type="submit" variant="outline" size="sm" className="h-8 text-xs">
                <Plus className="h-3.5 w-3.5 mr-1" /> Add
              </Button>
            </form>

            <div className="space-y-1.5 max-h-40 overflow-y-auto">
              {data?.windows.length ? (
                data.windows.map((w) => (
                  <div
                    key={w.id}
                    className="flex items-center justify-between px-3 py-1.5 rounded-lg bg-slate-50 dark:bg-slate-800/50 text-xs"
                  >
                    <div className="flex items-center gap-2">
                      <Badge
                        variant={w.window_type === 'available' || w.window_type === 'preferred_study' ? 'success' : 'secondary'}
                        size="sm"
                      >
                        {w.window_type.replace('_', ' ')}
                      </Badge>
                      <span className="font-semibold text-slate-800 dark:text-slate-200">
                        {WEEKDAYS[w.day_of_week]}
                      </span>
                      <span className="font-mono text-slate-500">{w.start_time} – {w.end_time}</span>
                      {w.label && <span className="text-slate-400">({w.label})</span>}
                    </div>
                    <button
                      type="button"
                      onClick={() => handleDeleteWindow(w.id)}
                      className="text-rose-500 hover:text-rose-600 p-1"
                      aria-label="Delete window"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))
              ) : (
                <p className="text-[11px] text-slate-400 italic">
                  No explicit weekday windows added yet. Solver uses your preferred study periods and daily hours cap.
                </p>
              )}
            </div>
          </div>

          {/* Section 3: Holidays & Date Exceptions */}
          <div className="space-y-3 p-4 rounded-xl border border-slate-200 dark:border-slate-800">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-200 flex items-center gap-1.5">
              <CalendarOff className="h-3.5 w-3.5 text-amber-500" />
              Holidays & Unavailable Dates
            </h4>

            <form onSubmit={handleAddException} className="grid grid-cols-1 sm:grid-cols-5 gap-2 items-end">
              <Input label="Date" type="date" value={excDate} onChange={(e) => setExcDate(e.target.value)} required />
              <div>
                <label className="text-[10px] font-semibold text-slate-500">Type</label>
                <select
                  value={excType}
                  onChange={(e) => setExcType(e.target.value as any)}
                  className="mt-0.5 w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-2 py-1.5 text-xs"
                >
                  <option value="holiday">Holiday</option>
                  <option value="unavailable">Unavailable</option>
                  <option value="custom_hours">Custom Hours</option>
                </select>
              </div>
              <div className="sm:col-span-2">
                <Input label="Reason" placeholder="e.g. Festival / Family event" value={excReason} onChange={(e) => setExcReason(e.target.value)} />
              </div>
              <Button type="submit" variant="outline" size="sm" className="h-8 text-xs">
                <Plus className="h-3.5 w-3.5 mr-1" /> Add
              </Button>
            </form>

            {excType === 'custom_hours' && (
              <div className="grid grid-cols-2 gap-2">
                <label className="col-span-2 flex items-center gap-2 text-xs">
                  <input type="checkbox" checked={!excFullDay} onChange={(e) => setExcFullDay(!e.target.checked)} />
                  <span>Specify custom study window for this date</span>
                </label>
                {!excFullDay && (
                  <>
                    <Input label="Custom Start" type="time" value={excStart} onChange={(e) => setExcStart(e.target.value)} />
                    <Input label="Custom End" type="time" value={excEnd} onChange={(e) => setExcEnd(e.target.value)} />
                  </>
                )}
              </div>
            )}

            <div className="space-y-1.5 max-h-32 overflow-y-auto">
              {data?.exceptions.map((exc) => (
                <div key={exc.id} className="flex items-center justify-between px-3 py-1.5 rounded-lg bg-slate-50 dark:bg-slate-800/50 text-xs">
                  <div className="flex items-center gap-2">
                    <ShieldAlert className="h-3.5 w-3.5 text-amber-500" />
                    <span className="font-mono font-semibold">{exc.exception_date}</span>
                    <Badge variant="outline" size="sm">{exc.exception_type}</Badge>
                    <span className="text-slate-500">{exc.reason || 'Unavailable'}</span>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleDeleteException(exc.id)}
                    className="text-rose-500 hover:text-rose-600 p-1"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </Modal>
  );
};
