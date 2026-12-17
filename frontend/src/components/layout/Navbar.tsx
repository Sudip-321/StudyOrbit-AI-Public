import React from 'react';
import { Badge } from '../ui/Badge';
import { Orbit } from 'lucide-react';
import type { SystemStatusResponse } from '../../types/health';

interface NavbarProps {
  systemStatus: SystemStatusResponse | null;
  isLoading: boolean;
}

export const Navbar: React.FC<NavbarProps> = ({ systemStatus, isLoading }) => {
  const isHealthy = systemStatus?.status === 'healthy';
  const isDegraded = systemStatus?.status === 'degraded';

  return (
    <header className="sticky top-0 z-50 w-full border-b border-slate-800 bg-slate-950/80 backdrop-blur-md">
      <div className="container mx-auto flex h-16 items-center justify-between px-4 sm:px-8 max-w-7xl">
        {/* Brand */}
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-tr from-indigo-600 via-indigo-500 to-violet-500 shadow-lg shadow-indigo-500/25">
            <Orbit className="h-5 w-5 text-white animate-spin-slow" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-lg font-bold tracking-tight text-white">StudyOrbit AI</span>
            </div>
            <p className="text-xs text-slate-400 hidden sm:block">Intelligent Academic Study Planner</p>
          </div>
        </div>

        {/* Live System Indicators */}
        <div className="flex items-center gap-3">

          {isLoading ? (
            <Badge variant="outline" className="animate-pulse">
              <span className="h-2 w-2 rounded-full bg-slate-400 animate-ping mr-1" />
              Probing...
            </Badge>
          ) : isHealthy ? (
            <Badge variant="success" className="cursor-default">
              <span className="h-2 w-2 rounded-full bg-emerald-400 mr-1" />
              API & DB Online
            </Badge>
          ) : isDegraded ? (
            <Badge variant="warning" className="cursor-default">
              <span className="h-2 w-2 rounded-full bg-amber-400 mr-1" />
              Degraded (DB Offline)
            </Badge>
          ) : (
            <Badge variant="destructive" className="cursor-default">
              <span className="h-2 w-2 rounded-full bg-rose-400 mr-1" />
              Backend Offline
            </Badge>
          )}

          <a
            href="http://127.0.0.1:8000/docs"
            target="_blank"
            rel="noreferrer"
            className="text-xs text-indigo-400 hover:text-indigo-300 transition-colors font-medium hover:underline hidden sm:inline"
          >
            Swagger Docs &rarr;
          </a>
        </div>
      </div>
    </header>
  );
};
