import React from 'react';
import { ArrowLeft, Sparkles } from 'lucide-react';
import { Card } from './Card';
import { Button } from './Button';
import { Badge } from './Badge';

interface UpcomingFeaturePlaceholderProps {
  title: string;
  benefit?: string;
  description: string;
  icon?: React.ReactNode;
  onBack: () => void;
}

export const UpcomingFeaturePlaceholder: React.FC<UpcomingFeaturePlaceholderProps> = ({
  title,
  benefit,
  description,
  icon,
  onBack,
}) => {
  return (
    <div className="min-h-[55vh] flex items-center justify-center p-4">
      <Card className="max-w-lg w-full p-8 text-center space-y-5 border-indigo-200 dark:border-indigo-900/60 bg-white dark:bg-[#1E293B] shadow-lg">
        <div className="inline-flex p-4 rounded-2xl bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400 mx-auto">
          {icon || <Sparkles className="h-8 w-8" />}
        </div>

        <div className="space-y-2.5">
          <div className="flex flex-wrap items-center justify-center gap-2">
            <Badge variant="outline" size="sm">
              Coming Soon
            </Badge>
          </div>
          <h1 className="font-heading text-xl sm:text-2xl font-bold text-slate-900 dark:text-white">
            {title}
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-300 leading-relaxed max-w-md mx-auto">
            {description}
          </p>
          {benefit && (
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800 text-xs text-slate-600 dark:text-slate-300 text-left">
              <span className="font-semibold text-indigo-600 dark:text-indigo-400">Expected Benefit: </span>
              {benefit}
            </div>
          )}
        </div>

        <div className="pt-2 flex justify-center">
          <Button variant="primary" size="sm" onClick={onBack}>
            <ArrowLeft className="h-3.5 w-3.5 mr-1.5" /> Return to Dashboard
          </Button>
        </div>
      </Card>
    </div>
  );
};
