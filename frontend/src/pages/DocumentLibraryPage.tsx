import React, { useState, useEffect } from 'react';
import {
  FileText,
  Upload,
  Search,
  Download,
  Trash2,
  Sparkles,
  Filter,
  RefreshCw,
} from 'lucide-react';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import {
  documentsApi,
  DocumentData,
  DocumentChunkData,
  ExtractedSyllabus,
} from '../api/documents';
import { subjectsApi, SubjectData } from '../api/subjects';
import { SyllabusUploadModal } from '../components/syllabus/SyllabusUploadModal';
import { SyllabusReviewModal } from '../components/syllabus/SyllabusReviewModal';
import { useToast } from '../context/ToastContext';

export const DocumentLibraryPage: React.FC = () => {
  const { showToast } = useToast();

  const [documents, setDocuments] = useState<DocumentData[]>([]);
  const [subjects, setSubjects] = useState<SubjectData[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  // Filters
  const [searchQuery, setSearchQuery] = useState('');
  const [fileTypeFilter, setFileTypeFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');

  // FTS Search Results
  const [searchResults, setSearchResults] = useState<DocumentChunkData[]>([]);
  const [isSearchingFts, setIsSearchingFts] = useState(false);

  // Modals
  const [isUploadModalOpen, setIsUploadModalOpen] = useState(false);
  const [isReviewModalOpen, setIsReviewModalOpen] = useState(false);
  const [activeReviewDocId, setActiveReviewDocId] = useState<number | null>(null);
  const [activeExtractedSyllabus, setActiveExtractedSyllabus] = useState<ExtractedSyllabus | null>(null);

  const fetchData = async () => {
    setIsLoading(true);
    try {
      const [docsData, subjsData] = await Promise.all([
        documentsApi.getDocuments(),
        subjectsApi.getSubjects(),
      ]);
      setDocuments(docsData);
      setSubjects(subjsData);
    } catch (err: any) {
      showToast('error', 'Fetch Failed', err.message || 'Failed to load documents.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  // Handle Full-Text Search when query is 2+ chars
  useEffect(() => {
    if (searchQuery.trim().length >= 2) {
      setIsSearchingFts(true);
      const timer = setTimeout(async () => {
        try {
          const results = await documentsApi.searchDocuments(searchQuery.trim());
          setSearchResults(results);
        } catch {
          setSearchResults([]);
        } finally {
          setIsSearchingFts(false);
        }
      }, 300);
      return () => clearTimeout(timer);
    } else {
      setSearchResults([]);
      setIsSearchingFts(false);
    }
  }, [searchQuery]);

  const handleDelete = async (doc: DocumentData) => {
    if (!window.confirm(`Are you sure you want to delete "${doc.filename}"?`)) {
      return;
    }

    try {
      await documentsApi.deleteDocument(doc.id);
      showToast('success', 'Document Deleted', `${doc.filename} removed.`);
      setDocuments((prev) => prev.filter((d) => d.id !== doc.id));
    } catch (err: any) {
      showToast('error', 'Delete Failed', err.message || 'Failed to delete document.');
    }
  };

  const handleOpenReview = async (docId: number) => {
    try {
      const extracted = await documentsApi.getSyllabusReview(docId);
      setActiveReviewDocId(docId);
      setActiveExtractedSyllabus(extracted);
      setIsReviewModalOpen(true);
    } catch {
      // If review isn't ready, trigger analysis
      try {
        showToast('info', 'Analyzing Syllabus', 'Running AI analysis on document...');
        const extracted = await documentsApi.analyzeSyllabus(docId);
        setActiveReviewDocId(docId);
        setActiveExtractedSyllabus(extracted);
        setIsReviewModalOpen(true);
      } catch (err: any) {
        showToast('error', 'Analysis Failed', err.message || 'Could not analyze document.');
      }
    }
  };

  const filteredDocs = documents.filter((doc) => {
    if (fileTypeFilter !== 'all' && doc.file_type !== fileTypeFilter) return false;
    if (statusFilter !== 'all' && doc.status !== statusFilter) return false;
    if (searchQuery.trim() && !searchResults.length) {
      return doc.filename.toLowerCase().includes(searchQuery.toLowerCase());
    }
    return true;
  });

  const getSubjectName = (subjectId?: number) => {
    if (!subjectId) return null;
    const sub = subjects.find((s) => s.id === subjectId);
    return sub ? `${sub.code} - ${sub.name}` : null;
  };

  return (
    <div className="space-y-6 animate-in fade-in duration-300">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="font-heading text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <FileText className="h-6 w-6 text-indigo-500" />
              Academic Document Library
            </h1>
          </div>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
            Store, search, and parse course syllabi, lecture notes, and curriculum guides up to 20 MB.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={fetchData}
            className="text-xs"
            title="Refresh documents"
          >
            <RefreshCw className="h-3.5 w-3.5" />
          </Button>

          <Button
            variant="primary"
            size="sm"
            onClick={() => setIsUploadModalOpen(true)}
            className="font-bold text-xs"
          >
            <Upload className="h-3.5 w-3.5 mr-1.5" />
            Upload Document
          </Button>
        </div>
      </div>

      {/* Filters & Full-Text Search Toolbar */}
      <Card className="p-4">
        <div className="flex flex-col md:flex-row items-stretch md:items-center justify-between gap-3">
          <div className="relative flex-1">
            <Search className="h-4 w-4 absolute left-3 top-2.5 text-slate-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search documents by keyword or full-text phrase (FTS)..."
              className="w-full pl-9 pr-3 py-2 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div className="flex items-center gap-2 overflow-x-auto pb-1 md:pb-0">
            <div className="flex items-center gap-1.5 text-xs text-slate-500">
              <Filter className="h-3.5 w-3.5" />
              <span>Type:</span>
            </div>
            <select
              value={fileTypeFilter}
              onChange={(e) => setFileTypeFilter(e.target.value)}
              className="px-2.5 py-1.5 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              <option value="all">All Formats</option>
              <option value="pdf">PDF (.pdf)</option>
              <option value="docx">Word (.docx)</option>
              <option value="txt">Text (.txt)</option>
            </select>

            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="px-2.5 py-1.5 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              <option value="all">All Statuses</option>
              <option value="uploaded">Uploaded</option>
              <option value="text_extracted">Text Extracted</option>
              <option value="analyzing_syllabus">Analyzing Syllabus</option>
              <option value="awaiting_review">Awaiting Review</option>
              <option value="syllabus_saved">Syllabus Saved</option>
              <option value="failed">Failed</option>
            </select>
          </div>
        </div>
      </Card>

      {/* Semantic FTS Search Results Preview if active */}
      {searchQuery.trim().length >= 2 && (
        <Card className="p-4 space-y-3 bg-indigo-50/20 dark:bg-indigo-950/10 border-indigo-200 dark:border-indigo-800/40">
          <div className="flex items-center justify-between">
            <h4 className="font-heading font-bold text-xs uppercase tracking-wider text-indigo-700 dark:text-indigo-300 flex items-center gap-1.5">
              <Sparkles className="h-3.5 w-3.5" /> PostgreSQL Full-Text Search Matches ({searchResults.length})
            </h4>
            {isSearchingFts && <span className="text-[11px] text-slate-400">Searching chunks...</span>}
          </div>

          {searchResults.length > 0 ? (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {searchResults.map((res) => (
                <div
                  key={res.id}
                  className="p-3 rounded-lg bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 space-y-1.5 shadow-sm text-xs"
                >
                  <div className="flex items-center justify-between text-slate-500 dark:text-slate-400 text-[11px]">
                    <span className="font-semibold text-indigo-600 dark:text-indigo-400 truncate max-w-[200px]">
                      {res.document_name}
                    </span>
                    {res.page_number && <span>Page {res.page_number}</span>}
                  </div>
                  <p className="text-slate-700 dark:text-slate-300 line-clamp-3 leading-relaxed">
                    {res.content}
                  </p>
                </div>
              ))}
            </div>
          ) : !isSearchingFts ? (
            <p className="text-xs text-slate-400">
              No matching document chunks found for "{searchQuery}".
            </p>
          ) : null}
        </Card>
      )}

      {/* Document Cards Grid */}
      {isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {[1, 2, 3].map((i) => (
            <Card key={i} className="p-5 animate-pulse space-y-3">
              <div className="h-5 bg-slate-200 dark:bg-slate-700 rounded w-2/3" />
              <div className="h-4 bg-slate-100 dark:bg-slate-800 rounded w-1/2" />
              <div className="h-8 bg-slate-100 dark:bg-slate-800 rounded" />
            </Card>
          ))}
        </div>
      ) : filteredDocs.length > 0 ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {filteredDocs.map((doc) => {
            const linkedSubject = getSubjectName(doc.subject_id);
            return (
              <Card
                key={doc.id}
                className="p-5 flex flex-col justify-between hover:border-slate-300 dark:hover:border-slate-700 transition-all shadow-sm"
              >
                <div className="space-y-3">
                  <div className="flex items-start justify-between gap-2">
                    <div className="p-2.5 rounded-xl bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 shrink-0">
                      <FileText className="h-5 w-5" />
                    </div>
                    {doc.status === 'completed' ? (
                      <Badge variant="success" size="sm">COMPLETED</Badge>
                    ) : doc.status === 'syllabus_saved' ? (
                      <Badge variant="success" size="sm">SYLLABUS SAVED</Badge>
                    ) : doc.status === 'awaiting_review' || doc.status === 'review_required' ? (
                      <Badge variant="warning" size="sm">AWAITING REVIEW</Badge>
                    ) : doc.status === 'analyzing_syllabus' ? (
                      <Badge variant="default" size="sm" className="animate-pulse">ANALYZING SYLLABUS</Badge>
                    ) : doc.status === 'text_extracted' || doc.status === 'analyzed' ? (
                      <Badge variant="secondary" size="sm">TEXT EXTRACTED</Badge>
                    ) : doc.status === 'failed' ? (
                      <Badge variant="destructive" size="sm">FAILED</Badge>
                    ) : (
                      <Badge variant="outline" size="sm">UPLOADED</Badge>
                    )}
                  </div>

                  <div>
                    <h3 className="font-heading font-bold text-sm text-slate-900 dark:text-white truncate" title={doc.filename}>
                      {doc.filename}
                    </h3>
                    <p className="text-[11px] text-slate-400 mt-0.5">
                      {(doc.file_size_bytes / (1024 * 1024)).toFixed(2)} MB • {doc.file_type.toUpperCase()} • {doc.page_count} pages • {doc.extracted_char_count.toLocaleString()} chars
                    </p>
                  </div>

                  {linkedSubject && (
                    <div className="p-2 rounded-lg bg-slate-50 dark:bg-slate-800/40 border border-slate-100 dark:border-slate-800 text-[11px] text-slate-600 dark:text-slate-300 flex items-center gap-1.5 truncate">
                      <span className="font-semibold text-indigo-500">Subject:</span>
                      <span className="truncate">{linkedSubject}</span>
                    </div>
                  )}

                  {doc.is_scanned && (
                    <div className="text-[11px] text-amber-600 dark:text-amber-400 bg-amber-50/50 dark:bg-amber-950/20 px-2.5 py-1 rounded border border-amber-200 dark:border-amber-800/50">
                      Scanned / Image Document (OCR Advised)
                    </div>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] px-2.5 py-1.5 rounded-lg bg-slate-50 dark:bg-slate-800/50 border border-slate-200/70 dark:border-slate-700/60">
                    <span className="font-semibold text-slate-600 dark:text-slate-300">
                      AI Learning: {doc.indexing_status === 'completed' ? 'Ready' : (doc.indexing_status || 'Pending')} ({doc.indexed_chunks_count || 0} sections)
                    </span>
                  </div>
                </div>

                <div className="flex items-center justify-between pt-4 mt-4 border-t border-slate-100 dark:border-slate-800 gap-2">
                  <div className="flex items-center gap-1">
                    <a
                      href={documentsApi.getDownloadUrl(doc.id)}
                      download
                      className="p-1.5 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 transition-colors rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800"
                      title="Download Original"
                    >
                      <Download className="h-4 w-4" />
                    </a>
                    <button
                      type="button"
                      onClick={() => {
                        void documentsApi
                          .indexDocument(doc.id)
                          .then((res) => {
                            showToast(
                              'success',
                              'Document Prepared for AI Learning',
                              `${doc.filename}: ${res.total_chunks} study sections prepared.`
                            );
                            void fetchData();
                          })
                          .catch((err) => {
                            showToast('error', 'Preparation Failed', err?.message || 'Unable to prepare document for AI learning.');
                          });
                      }}
                      className="p-1.5 text-slate-400 hover:text-indigo-500 transition-colors rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800"
                      title="Prepare Document for AI Learning"
                    >
                      <RefreshCw className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDelete(doc)}
                      className="p-1.5 text-slate-400 hover:text-rose-500 transition-colors rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800"
                      title="Delete Document"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>

                  <Button
                    variant={doc.status === 'completed' || doc.status === 'syllabus_saved' ? 'outline' : 'primary'}
                    size="sm"
                    onClick={() => handleOpenReview(doc.id)}
                    className="text-xs font-semibold"
                  >
                    <Sparkles className="h-3 w-3 mr-1" />
                    {doc.status === 'completed' || doc.status === 'syllabus_saved'
                      ? 'View Syllabus'
                      : doc.status === 'awaiting_review' || doc.status === 'review_required'
                      ? 'Review & Save'
                      : 'Analyze Syllabus'}
                  </Button>
                </div>
              </Card>
            );
          })}
        </div>
      ) : (
        <Card className="p-12 text-center space-y-4">
          <FileText className="h-12 w-12 text-slate-300 dark:text-slate-700 mx-auto" />
          <h3 className="font-heading font-bold text-lg text-slate-900 dark:text-white">
            No Documents Ingested
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400 max-w-md mx-auto leading-relaxed">
            Upload your course syllabus documents (PDF, Word, or Text up to 20 MB). Our AI agent will extract chapters, topics, prerequisites, and study hours automatically.
          </p>
          <Button
            variant="primary"
            size="sm"
            onClick={() => setIsUploadModalOpen(true)}
            className="font-bold text-xs"
          >
            <Upload className="h-3.5 w-3.5 mr-1.5" />
            Upload First Syllabus
          </Button>
        </Card>
      )}

      {/* Upload Modal */}
      <SyllabusUploadModal
        isOpen={isUploadModalOpen}
        onClose={() => setIsUploadModalOpen(false)}
        subjects={subjects}
        onAnalysisComplete={(docId, extracted) => {
          setActiveReviewDocId(docId);
          setActiveExtractedSyllabus(extracted);
          setIsReviewModalOpen(true);
          fetchData();
        }}
      />

      {/* Interactive Review Modal */}
      {isReviewModalOpen && activeReviewDocId && activeExtractedSyllabus && (
        <SyllabusReviewModal
          isOpen={isReviewModalOpen}
          onClose={() => setIsReviewModalOpen(false)}
          documentId={activeReviewDocId}
          extractedSyllabus={activeExtractedSyllabus}
          onConfirmed={(confirmedSubject) => {
            fetchData();
            showToast('success', 'Curriculum Synchronized', `${confirmedSubject.name} is now updated.`);
          }}
        />
      )}
    </div>
  );
};
