import React, { useRef, useState } from 'react';
import FullCalendar, {
  CalendarRef,
  EventClickInfo,
  DateClickInfo,
  EventDropInfo,
} from '@fullcalendar/react';
import dayGridPlugin from '@fullcalendar/react/daygrid';
import timeGridPlugin from '@fullcalendar/react/timegrid';
import listPlugin from '@fullcalendar/react/list';
import interactionPlugin from '@fullcalendar/react/interaction';
import classicThemePlugin from '@fullcalendar/react/themes/classic';
import '@fullcalendar/react/skeleton.css';
import '@fullcalendar/react/themes/classic/theme.css';
import '@fullcalendar/react/themes/classic/palette.css';
import {
  Calendar as CalendarIcon,
  RefreshCw,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';
import { Button } from '../ui/Button';
import { StudySessionItem, ExaminationItem, AvailabilityWindow } from '../../api/planner';

interface StudyCalendarViewProps {
  sessions: StudySessionItem[];
  exams: ExaminationItem[];
  windows: AvailabilityWindow[];
  subjects: Array<{ id?: number; code: string; name: string }>;
  onSelectSession: (session: StudySessionItem) => void;
  onQuickCreateSlot: (dateStr: string, startTime: string, endTime: string) => void;
  onMoveSession: (sessionId: number, newDate: string, newStart: string, newEnd: string) => Promise<boolean>;
  onRefresh: () => void;
}

const STATUS_COLORS: Record<string, string> = {
  scheduled: '#6366F1',
  in_progress: '#8B5CF6',
  completed: '#10B981',
  partially_completed: '#0EA5E9',
  missed: '#EF4444',
  rescheduled: '#64748B',
  skipped: '#F59E0B',
  cancelled: '#475569',
};

export const StudyCalendarView: React.FC<StudyCalendarViewProps> = ({
  sessions,
  exams,
  windows,
  subjects,
  onSelectSession,
  onQuickCreateSlot,
  onMoveSession,
  onRefresh,
}) => {
  const calendarRef = useRef<CalendarRef | null>(null);
  const [viewMode, setViewMode] = useState<'timeGridWeek' | 'timeGridDay' | 'dayGridMonth' | 'listWeek'>('timeGridWeek');
  const [subjectFilter, setSubjectFilter] = useState<string>('ALL');
  const [statusFilter, setStatusFilter] = useState<string>('ALL');

  const changeView = (newView: typeof viewMode) => {
    setViewMode(newView);
    const api = calendarRef.current?.getApi();
    if (api) api.changeView(newView);
  };

  const handleNav = (action: 'prev' | 'next' | 'today') => {
    const api = calendarRef.current?.getApi();
    if (!api) return;
    if (action === 'prev') api.prev();
    else if (action === 'next') api.next();
    else api.today();
  };

  const filteredSessions = sessions.filter((s) => {
    if (s.status === 'cancelled' || s.status === 'rescheduled') {
      if (statusFilter === 'ALL') return false;
    }
    if (subjectFilter !== 'ALL' && String(s.subject_id) !== subjectFilter) return false;
    if (statusFilter !== 'ALL' && s.status !== statusFilter) return false;
    return true;
  });

  // Map study sessions, exams, and personal commitments into FullCalendar events
  const calendarEvents: any[] = [
    ...filteredSessions.map((s) => {
      const color = s.status === 'completed' || s.status === 'missed'
        ? STATUS_COLORS[s.status]
        : (s.subject_color || STATUS_COLORS[s.status] || '#6366F1');
      return {
        id: `session_${s.id}`,
        title: `${s.is_locked ? '🔒 ' : ''}${s.subject_code ? `[${s.subject_code}] ` : ''}${s.title}`,
        start: `${s.scheduled_date}T${s.start_time}:00`,
        end: `${s.scheduled_date}T${s.end_time}:00`,
        backgroundColor: color,
        borderColor: color,
        textColor: '#FFFFFF',
        editable: !s.is_locked && s.status !== 'completed',
        extendedProps: { kind: 'session', session: s },
      };
    }),
    ...exams
      .filter((ex) => ex.exam_date && (subjectFilter === 'ALL' || String(ex.subject_id) === subjectFilter))
      .map((ex) => ({
        id: `exam_${ex.id}`,
        title: `🎓 EXAM: ${ex.subject_code ? `[${ex.subject_code}] ` : ''}${ex.title}`,
        start: ex.exam_time ? `${ex.exam_date}T${ex.exam_time}:00` : ex.exam_date,
        allDay: !ex.exam_time,
        backgroundColor: '#F59E0B',
        borderColor: '#D97706',
        textColor: '#0F172A',
        editable: false,
        extendedProps: { kind: 'exam', exam: ex },
      })),
    ...windows
      .filter((w) => w.is_active && ['college', 'work', 'personal_commitment'].includes(w.window_type))
      .map((w) => ({
        id: `comm_${w.id}`,
        title: `${w.window_type.replace('_', ' ').toUpperCase()}${w.label ? `: ${w.label}` : ''}`,
        daysOfWeek: [(w.day_of_week + 1) % 7], // FullCalendar uses 0=Sun..6=Sat; backend uses 0=Mon..6=Sun
        startTime: `${w.start_time}:00`,
        endTime: `${w.end_time}:00`,
        display: 'background',
        backgroundColor: '#64748B',
        editable: false,
        extendedProps: { kind: 'commitment' },
      })),
  ];

  const handleEventClick = (arg: EventClickInfo) => {
    const props = arg.event.extendedProps;
    if (props?.kind === 'session' && props.session) {
      onSelectSession(props.session as StudySessionItem);
    }
  };

  const handleDateClick = (arg: DateClickInfo) => {
    const dt = arg.date;
    const dateStr = arg.dateStr.slice(0, 10);
    const startH = arg.allDay ? 18 : dt.getHours();
    const startM = arg.allDay ? 0 : dt.getMinutes();
    const endTotal = Math.min(23 * 60 + 45, startH * 60 + startM + 60);
    const pad = (n: number) => String(n).padStart(2, '0');
    onQuickCreateSlot(
      dateStr,
      `${pad(startH)}:${pad(startM)}`,
      `${pad(Math.floor(endTotal / 60))}:${pad(endTotal % 60)}`
    );
  };

  const handleEventDrop = async (info: EventDropInfo) => {
    const props = info.event.extendedProps;
    if (props?.kind !== 'session' || !info.event.start || !info.event.end) {
      info.revert();
      return;
    }
    const sess = props.session as StudySessionItem;
    const pad = (n: number) => String(n).padStart(2, '0');
    const st = info.event.start;
    const en = info.event.end;
    const newDate = `${st.getFullYear()}-${pad(st.getMonth() + 1)}-${pad(st.getDate())}`;
    const newStart = `${pad(st.getHours())}:${pad(st.getMinutes())}`;
    const newEnd = `${pad(en.getHours())}:${pad(en.getMinutes())}`;

    const ok = await onMoveSession(sess.id, newDate, newStart, newEnd);
    if (!ok) {
      info.revert();
    }
  };

  return (
    <div className="space-y-3">
      {/* Calendar Toolbar */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 pb-2 border-b border-slate-200 dark:border-slate-800">
        <div className="flex items-center gap-1.5 flex-wrap">
          <Button type="button" variant="outline" size="sm" onClick={() => handleNav('prev')} aria-label="Previous dates">
            <ChevronLeft className="h-4 w-4" />
          </Button>
          <Button type="button" variant="outline" size="sm" onClick={() => handleNav('today')} className="text-xs font-semibold">
            Today
          </Button>
          <Button type="button" variant="outline" size="sm" onClick={() => handleNav('next')} aria-label="Next dates">
            <ChevronRight className="h-4 w-4" />
          </Button>

          <div className="inline-flex rounded-xl p-0.5 bg-slate-100 dark:bg-slate-800 ml-2">
            {(
              [
                { id: 'timeGridDay', label: 'Daily' },
                { id: 'timeGridWeek', label: 'Weekly' },
                { id: 'dayGridMonth', label: 'Monthly' },
                { id: 'listWeek', label: 'Agenda' },
              ] as const
            ).map((v) => (
              <button
                key={v.id}
                type="button"
                onClick={() => changeView(v.id)}
                className={`px-2.5 py-1 rounded-lg text-xs font-semibold transition-all ${
                  viewMode === v.id
                    ? 'bg-indigo-600 text-white shadow-sm'
                    : 'text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white'
                }`}
              >
                {v.label}
              </button>
            ))}
          </div>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <select
            aria-label="Filter by subject"
            value={subjectFilter}
            onChange={(e) => setSubjectFilter(e.target.value)}
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-1.5 text-xs"
          >
            <option value="ALL">All Subjects</option>
            {subjects.filter((s) => s.id).map((s) => (
              <option key={s.id} value={String(s.id)}>{s.code}: {s.name}</option>
            ))}
          </select>

          <select
            aria-label="Filter by status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-1.5 text-xs"
          >
            <option value="ALL">Active & Scheduled</option>
            <option value="scheduled">Scheduled</option>
            <option value="in_progress">In Progress</option>
            <option value="completed">Completed</option>
            <option value="missed">Missed</option>
            <option value="partially_completed">Partial</option>
            <option value="skipped">Skipped</option>
          </select>

          <Button type="button" variant="outline" size="sm" onClick={onRefresh} aria-label="Refresh calendar">
            <RefreshCw className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>

      {/* FullCalendar Surface */}
      <div className="studyorbit-calendar rounded-xl overflow-hidden border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-2 text-xs">
        <FullCalendar
          ref={calendarRef}
          plugins={[classicThemePlugin, dayGridPlugin, timeGridPlugin, listPlugin, interactionPlugin]}
          initialView={viewMode}
          headerToolbar={false}
          height="auto"
          slotMinTime="05:00:00"
          slotMaxTime="23:59:00"
          allDaySlot={true}
          nowIndicator={true}
          editable={true}
          selectable={true}
          events={calendarEvents}
          eventClick={handleEventClick}
          dateClick={handleDateClick}
          eventDrop={handleEventDrop}
        />
      </div>

      <div className="flex items-center gap-3 flex-wrap text-[11px] text-slate-500">
        <span className="flex items-center gap-1"><CalendarIcon className="h-3 w-3" /> Click any slot to add a session</span>
        <span>• Drag unlocked future sessions to reschedule (backend conflict-checked)</span>
        <span>• Click a session to start, complete, log notes, or open Focus Timer</span>
      </div>
    </div>
  );
};
