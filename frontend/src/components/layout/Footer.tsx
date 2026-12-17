import React from 'react';

export const Footer: React.FC = () => {
  return (
    <footer className="w-full border-t border-slate-800 bg-slate-950 py-8 text-slate-400">
      <div className="container mx-auto px-4 sm:px-8 max-w-7xl flex flex-col md:flex-row items-center justify-between gap-4 text-xs">
        <div className="flex flex-col sm:flex-row items-center gap-2 sm:gap-4 text-center sm:text-left">
          <span className="font-semibold text-slate-200">StudyOrbit AI</span>
          <span className="hidden sm:inline text-slate-700">|</span>
          <span>Your Intelligent Learning Companion</span>
        </div>
        <div className="flex items-center gap-4 text-slate-400">
          <span>Smart Study Plans</span>
          <span>•</span>
          <span>Personalized AI Tutor</span>
          <span>•</span>
          <span>Quizzes & AI Viva</span>
        </div>
      </div>
    </footer>
  );
};
