import React, { useState, useRef } from 'react';
import {
  Upload,
  FileText,
  AlertTriangle,
  Sparkles,
  Loader2,
  X,
} from 'lucide-react';
import { Modal } from '../ui/Modal';
import { Button } from '../ui/Button';
import {
  documentsApi,
  DocumentData,
  ExtractedSyllabus,
} from '../../api/documents';
import { SubjectData } from '../../api/subjects';
import { useToast } from '../../context/ToastContext';

interface SyllabusUploadModalProps {
  isOpen: boolean;
  onClose: () => void;
  subjects: SubjectData[];
  defaultSubjectId?: number;
  onAnalysisComplete: (documentId: number, extracted: ExtractedSyllabus, subjectId?: number) => void;
}

const MAX_FILE_SIZE = 20 * 1024 * 1024; // 20 MB

export const SyllabusUploadModal: React.FC<SyllabusUploadModalProps> = ({
  isOpen,
  onClose,
  subjects,
  defaultSubjectId,
  onAnalysisComplete,
}) => {
  const { showToast } = useToast();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [selectedSubjectId, setSelectedSubjectId] = useState<number | undefined>(defaultSubjectId);
  const [isDragging, setIsDragging] = useState(false);

  // Upload & processing state
  const [stage, setStage] = useState<'idle' | 'uploading' | 'analyzing' | 'done'>('idle');
  const [statusMessage, setStatusMessage] = useState('');
  const [scannedWarning, setScannedWarning] = useState(false);

  const handleFileSelect = (file: File) => {
    if (file.size > MAX_FILE_SIZE) {
      showToast('error', 'File Too Large', 'Maximum allowed file size is 20 MB.');
      return;
    }

    const ext = file.name.split('.').pop()?.toLowerCase();
    if (!['pdf', 'docx', 'txt'].includes(ext || '')) {
      showToast(
        'error',
        'Unsupported Format',
        'Please upload a PDF (.pdf), Microsoft Word (.docx), or Text (.txt) file.'
      );
      return;
    }

    setSelectedFile(file);
    setScannedWarning(false);
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileSelect(e.dataTransfer.files[0]);
    }
  };

  const handleProcess = async () => {
    if (!selectedFile) {
      showToast('error', 'No File Selected', 'Please select a syllabus document first.');
      return;
    }

    try {
      // 1. Upload & Text Ingestion
      setStage('uploading');
      setStatusMessage('Validating magic bytes and extracting document text...');

      const uploadedDoc: DocumentData = await documentsApi.uploadDocument(
        selectedFile,
        selectedSubjectId
      );

      if (uploadedDoc.is_scanned) {
        setScannedWarning(true);
      }

      // 2. AI Syllabus Analysis
      setStage('analyzing');
      setStatusMessage('AI Syllabus Analyzer Agent is structuring units and topics...');

      const extracted: ExtractedSyllabus = await documentsApi.analyzeSyllabus(uploadedDoc.id);

      setStage('done');
      setStatusMessage('Analysis complete! Opening review...');

      setTimeout(() => {
        onAnalysisComplete(uploadedDoc.id, extracted, selectedSubjectId);
        handleReset();
        onClose();
      }, 600);
    } catch (err: any) {
      setStage('idle');
      showToast('error', 'Processing Failed', err.message || 'Failed to process syllabus document.');
    }
  };

  const handleReset = () => {
    setSelectedFile(null);
    setStage('idle');
    setStatusMessage('');
    setScannedWarning(false);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={() => {
        if (stage === 'idle') {
          handleReset();
          onClose();
        }
      }}
      title="Upload Course Syllabus"
      description="Upload your PDF, Word, or Text syllabus for intelligent AI taxonomy extraction and curriculum mapping."
    >
      <div className="space-y-4 pt-2">
        {/* Subject association */}
        <div className="space-y-1">
          <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">
            Target Subject (Optional)
          </label>
          <select
            value={selectedSubjectId ?? ''}
            onChange={(e) =>
              setSelectedSubjectId(e.target.value ? Number(e.target.value) : undefined)
            }
            disabled={stage !== 'idle'}
            className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            <option value="">Auto-Detect Subject from Syllabus</option>
            {subjects.map((sub) => (
              <option key={sub.id} value={sub.id}>
                {sub.code} - {sub.name}
              </option>
            ))}
          </select>
        </div>

        {/* Drag & Drop Zone */}
        {!selectedFile ? (
          <div
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
            onClick={() => fileInputRef.current?.click()}
            className={`border-2 border-dashed rounded-2xl p-8 text-center cursor-pointer transition-all ${
              isDragging
                ? 'border-indigo-500 bg-indigo-50/40 dark:bg-indigo-950/30'
                : 'border-slate-200 dark:border-slate-700 hover:border-indigo-400 bg-slate-50/50 dark:bg-slate-800/20'
            }`}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.docx,.txt"
              onChange={(e) => {
                if (e.target.files && e.target.files[0]) {
                  handleFileSelect(e.target.files[0]);
                }
              }}
              className="hidden"
            />
            <div className="p-3 rounded-full bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 inline-flex mb-3">
              <Upload className="h-6 w-6" />
            </div>
            <p className="text-xs font-bold text-slate-800 dark:text-slate-200">
              Drag & drop syllabus here, or click to browse
            </p>
            <p className="text-[11px] text-slate-400 mt-1">
              Supports PDF (.pdf), Microsoft Word (.docx), Text (.txt) up to 20 MB
            </p>
          </div>
        ) : (
          <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50/50 dark:bg-slate-800/30 flex items-center justify-between">
            <div className="flex items-center gap-3 truncate">
              <div className="p-2 rounded-lg bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 shrink-0">
                <FileText className="h-5 w-5" />
              </div>
              <div className="truncate">
                <p className="text-xs font-bold text-slate-900 dark:text-white truncate">
                  {selectedFile.name}
                </p>
                <p className="text-[11px] text-slate-400">
                  {(selectedFile.size / (1024 * 1024)).toFixed(2)} MB • {selectedFile.type || 'Document'}
                </p>
              </div>
            </div>

            {stage === 'idle' && (
              <button
                type="button"
                onClick={handleReset}
                className="p-1.5 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
              >
                <X className="h-4 w-4" />
              </button>
            )}
          </div>
        )}

        {/* Scanned Warning Notification */}
        {scannedWarning && (
          <div className="p-3 rounded-xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 flex items-start gap-2.5 text-xs text-amber-800 dark:text-amber-300">
            <AlertTriangle className="h-4 w-4 shrink-0 text-amber-500 mt-0.5" />
            <p>
              This document appears to contain scanned images with limited digital text. Optical Character Recognition (OCR) is advised for maximum extraction accuracy.
            </p>
          </div>
        )}

        {/* Processing Indicator */}
        {stage !== 'idle' && (
          <div className="p-4 rounded-xl bg-indigo-50/60 dark:bg-indigo-950/20 border border-indigo-200 dark:border-indigo-800/40 space-y-2">
            <div className="flex items-center justify-between text-xs font-semibold text-indigo-700 dark:text-indigo-300">
              <span className="flex items-center gap-2">
                <Loader2 className="h-4 w-4 animate-spin" />
                {statusMessage}
              </span>
              <span>{stage === 'uploading' ? '30%' : stage === 'analyzing' ? '75%' : '100%'}</span>
            </div>
            <div className="w-full bg-indigo-100 dark:bg-indigo-900/40 rounded-full h-1.5 overflow-hidden">
              <div
                className={`h-full bg-indigo-600 transition-all duration-500 ${
                  stage === 'uploading'
                    ? 'w-1/3'
                    : stage === 'analyzing'
                    ? 'w-3/4'
                    : 'w-full'
                }`}
              />
            </div>
          </div>
        )}

        {/* Modal Buttons */}
        <div className="flex justify-end gap-2 pt-2 border-t border-slate-100 dark:border-slate-800">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => {
              handleReset();
              onClose();
            }}
            disabled={stage !== 'idle'}
          >
            Cancel
          </Button>

          <Button
            type="button"
            variant="primary"
            size="sm"
            onClick={handleProcess}
            disabled={!selectedFile || stage !== 'idle'}
            isLoading={stage !== 'idle'}
            className="font-bold text-xs"
          >
            <Sparkles className="h-3.5 w-3.5 mr-1.5" />
            Parse with AI Agent
          </Button>
        </div>
      </div>
    </Modal>
  );
};
