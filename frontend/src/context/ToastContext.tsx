import React, { createContext, useContext, useState, useCallback, useRef, useEffect } from 'react';
import { CheckCircle2, AlertCircle, Info, AlertTriangle, X } from 'lucide-react';

export type ToastType = 'success' | 'error' | 'info' | 'warning';

export interface ToastItem {
  id: string;
  type: ToastType;
  title: string;
  message?: string;
}

interface ToastContextType {
  toasts: ToastItem[];
  showToast: (type: ToastType, title: string, message?: string) => void;
  dismissToast: (id: string) => void;
}

const ToastContext = createContext<ToastContextType | undefined>(undefined);

export const ToastProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const toastsRef = useRef<ToastItem[]>([]);
  const timersRef = useRef<Record<string, ReturnType<typeof setTimeout>>>({});

  const dismissToast = useCallback((id: string) => {
    if (timersRef.current[id]) {
      clearTimeout(timersRef.current[id]);
      delete timersRef.current[id];
    }
    const next = toastsRef.current.filter((t) => t.id !== id);
    toastsRef.current = next;
    setToasts(next);
  }, []);

  const showToast = useCallback((type: ToastType, title: string, message?: string) => {
    const normalizedMessage = message || '';
    if (
      toastsRef.current.some(
        (t) =>
          t.type === type &&
          t.title === title &&
          (t.message || '') === normalizedMessage
      )
    ) {
      return;
    }

    const id = `${Date.now()}-${Math.random().toString(36).substring(2, 9)}`;
    const newToast: ToastItem = { id, type, title, message };
    const next = [...toastsRef.current, newToast];
    toastsRef.current = next;
    setToasts(next);

    // Auto dismiss after 4 seconds
    timersRef.current[id] = setTimeout(() => {
      dismissToast(id);
    }, 4000);
  }, [dismissToast]);

  useEffect(() => {
    return () => {
      Object.values(timersRef.current).forEach(clearTimeout);
      timersRef.current = {};
    };
  }, []);

  return (
    <ToastContext.Provider value={{ toasts, showToast, dismissToast }}>
      {children}
      {/* Toast container */}
      <div className="fixed bottom-5 right-5 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none px-4 sm:px-0">
        {toasts.map((toast) => {
          const typeConfig = {
            success: {
              icon: CheckCircle2,
              border: 'border-emerald-500/30 bg-slate-900/95 dark:bg-slate-900/95 text-emerald-400',
              iconClass: 'text-emerald-400',
            },
            error: {
              icon: AlertCircle,
              border: 'border-rose-500/30 bg-slate-900/95 dark:bg-slate-900/95 text-rose-400',
              iconClass: 'text-rose-400',
            },
            warning: {
              icon: AlertTriangle,
              border: 'border-amber-500/30 bg-slate-900/95 dark:bg-slate-900/95 text-amber-400',
              iconClass: 'text-amber-400',
            },
            info: {
              icon: Info,
              border: 'border-indigo-500/30 bg-slate-900/95 dark:bg-slate-900/95 text-indigo-400',
              iconClass: 'text-indigo-400',
            },
          }[toast.type];

          const Icon = typeConfig.icon;

          return (
            <div
              key={toast.id}
              role="alert"
              className={`pointer-events-auto flex items-start gap-3 p-4 rounded-xl border shadow-xl backdrop-blur-md transition-all duration-300 animate-in slide-in-from-bottom-3 ${typeConfig.border}`}
            >
              <Icon className={`h-5 w-5 shrink-0 mt-0.5 ${typeConfig.iconClass}`} />
              <div className="flex-1 text-xs">
                <p className="font-semibold text-slate-100">{toast.title}</p>
                {toast.message && (
                  <p className="text-slate-300 mt-0.5 leading-relaxed">{toast.message}</p>
                )}
              </div>
              <button
                onClick={() => dismissToast(toast.id)}
                className="text-slate-400 hover:text-slate-200 transition-colors p-1"
                aria-label="Dismiss notification"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
};

export const useToast = (): ToastContextType => {
  const context = useContext(ToastContext);
  if (!context) {
    throw new Error('useToast must be used within a ToastProvider');
  }
  return context;
};
