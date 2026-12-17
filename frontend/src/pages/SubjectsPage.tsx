import React, { useState, useEffect } from 'react';
import {
  BookOpen,
  Upload,
  Plus,
  GraduationCap,
  Sparkles,
  Clock,
  Trash2,
  Edit2,
  ChevronDown,
  ChevronUp,
  Layers,
  LayoutGrid,
  List,
  Search,
} from 'lucide-react';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import {
  subjectsApi,
  SubjectData,
} from '../api/subjects';
import { ExtractedSyllabus } from '../api/documents';
import { SyllabusUploadModal } from '../components/syllabus/SyllabusUploadModal';
import { SyllabusReviewModal } from '../components/syllabus/SyllabusReviewModal';
import { SubjectFormModal } from '../components/syllabus/SubjectFormModal';
import { useToast } from '../context/ToastContext';

export const SubjectsPage: React.FC = () => {
  const { showToast } = useToast();

  const [subjects, setSubjects] = useState<SubjectData[]>([]);
  const [selectedSubjectId, setSelectedSubjectId] = useState<number | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [viewMode, setViewMode] = useState<'grid' | 'list'>('grid');
  const [searchFilter, setSearchFilter] = useState('');

  // Expandable unit states
  const [expandedUnits, setExpandedUnits] = useState<Record<number, boolean>>({});

  // Modals
  const [isUploadModalOpen, setIsUploadModalOpen] = useState(false);
  const [isSubjectModalOpen, setIsSubjectModalOpen] = useState(false);
  const [subjectToEdit, setSubjectToEdit] = useState<SubjectData | null>(null);

  // Review Modal after upload
  const [isReviewModalOpen, setIsReviewModalOpen] = useState(false);
  const [reviewDocId, setReviewDocId] = useState<number | null>(null);
  const [reviewExtracted, setReviewExtracted] = useState<ExtractedSyllabus | null>(null);

  const fetchSubjects = async () => {
    setIsLoading(true);
    try {
      const data = await subjectsApi.getSubjects();
      setSubjects(data);
      if (data.length > 0) {
        const target =
          data.find((s) => s.id === selectedSubjectId) || data[0];
        if (!selectedSubjectId || !data.some((s) => s.id === selectedSubjectId)) {
          setSelectedSubjectId(data[0].id);
        }
        if (target && target.units.length > 0) {
          setExpandedUnits((prev) =>
            Object.keys(prev).length > 0 ? prev : { [target.units[0].id]: true }
          );
        }
      } else {
        setSelectedSubjectId(null);
      }
    } catch (err: any) {
      showToast('error', 'Failed to Load Subjects', err.message || 'Database connection error.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchSubjects();
  }, []);

  const selectedSubject = subjects.find((s) => s.id === selectedSubjectId) || subjects[0];

  // Auto-expand first unit of selected subject
  useEffect(() => {
    if (selectedSubject && selectedSubject.units.length > 0) {
      setExpandedUnits({ [selectedSubject.units[0].id]: true });
    }
  }, [selectedSubjectId]);

  const toggleUnitExpand = (unitId: number) => {
    setExpandedUnits((prev) => ({ ...prev, [unitId]: !prev[unitId] }));
  };

  const handleToggleTopic = async (topicId: number) => {
    try {
      const updatedTopic = await subjectsApi.toggleTopicComplete(topicId);
      // Update local state smoothly
      setSubjects((prev) =>
        prev.map((sub) => ({
          ...sub,
          units: sub.units.map((unit) => {
            const hasTopic = unit.topics.some((t) => t.id === topicId);
            if (!hasTopic) return unit;
            const newTopics = unit.topics.map((t) => (t.id === topicId ? updatedTopic : t));
            const completedCount = newTopics.filter((t) => t.is_completed).length;
            return {
              ...unit,
              topics: newTopics,
              completed_topics: completedCount,
              progress_percentage:
                newTopics.length > 0 ? Math.round((completedCount / newTopics.length) * 100) : 0,
            };
          }),
        }))
      );
      showToast(
        'success',
        updatedTopic.is_completed ? 'Topic Completed' : 'Topic Reopened',
        `"${updatedTopic.title}" marked as ${updatedTopic.is_completed ? 'completed' : 'pending'}.`
      );
    } catch (err: any) {
      showToast('error', 'Update Failed', err.message || 'Failed to update topic status.');
    }
  };

  const handleDeleteSubject = async (subject: SubjectData) => {
    if (!window.confirm(`Are you sure you want to delete ${subject.code} - ${subject.name}? All units and topics will be removed.`)) {
      return;
    }
    try {
      await subjectsApi.deleteSubject(subject.id);
      showToast('success', 'Subject Deleted', `${subject.name} removed.`);
      fetchSubjects();
    } catch (err: any) {
      showToast('error', 'Delete Failed', err.message || 'Failed to delete subject.');
    }
  };

  const filteredSubjects = subjects.filter((s) => {
    if (!searchFilter.trim()) return true;
    const q = searchFilter.toLowerCase();
    return s.code.toLowerCase().includes(q) || s.name.toLowerCase().includes(q);
  });

  return (
    <div className="space-y-6 animate-in fade-in duration-300">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="font-heading text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <BookOpen className="h-6 w-6 text-indigo-500" />
              My Subjects & Academic Curriculum
            </h1>
          </div>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
            Enrolled semester subjects with AI-extracted modules, topics, and completion tracking.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              setSubjectToEdit(null);
              setIsSubjectModalOpen(true);
            }}
            className="text-xs font-semibold"
          >
            <Plus className="h-3.5 w-3.5 mr-1" /> Add Subject
          </Button>

          <Button
            variant="primary"
            size="sm"
            onClick={() => setIsUploadModalOpen(true)}
            className="font-bold text-xs"
          >
            <Upload className="h-3.5 w-3.5 mr-1.5" />
            Upload Syllabus
          </Button>
        </div>
      </div>

      {isLoading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <Card key={i} className="p-5 animate-pulse space-y-3">
              <div className="h-4 bg-slate-200 dark:bg-slate-700 rounded w-1/3" />
              <div className="h-5 bg-slate-200 dark:bg-slate-700 rounded w-2/3" />
              <div className="h-2 bg-slate-100 dark:bg-slate-800 rounded w-full" />
            </Card>
          ))}
        </div>
      ) : subjects.length > 0 ? (
        <>
          {/* Search & Subject Tabs Toolbar */}
          <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3">
            <div className="relative flex-1 max-w-sm">
              <Search className="h-3.5 w-3.5 absolute left-3 top-2.5 text-slate-400" />
              <input
                type="text"
                value={searchFilter}
                onChange={(e) => setSearchFilter(e.target.value)}
                placeholder="Filter subjects by code or name..."
                className="w-full pl-8 pr-3 py-1.5 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>

            <div className="flex items-center gap-1.5 self-end">
              <button
                type="button"
                onClick={() => setViewMode('grid')}
                className={`p-1.5 rounded-lg border text-xs ${
                  viewMode === 'grid'
                    ? 'bg-indigo-50 dark:bg-indigo-950/40 border-indigo-300 dark:border-indigo-700 text-indigo-600 dark:text-indigo-400'
                    : 'border-slate-200 dark:border-slate-700 text-slate-400 hover:text-slate-600'
                }`}
                title="Grid View"
              >
                <LayoutGrid className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={() => setViewMode('list')}
                className={`p-1.5 rounded-lg border text-xs ${
                  viewMode === 'list'
                    ? 'bg-indigo-50 dark:bg-indigo-950/40 border-indigo-300 dark:border-indigo-700 text-indigo-600 dark:text-indigo-400'
                    : 'border-slate-200 dark:border-slate-700 text-slate-400 hover:text-slate-600'
                }`}
                title="List View"
              >
                <List className="h-4 w-4" />
              </button>
            </div>
          </div>

          {/* Subject Selection Cards */}
          <div
            className={`grid gap-4 ${
              viewMode === 'grid'
                ? 'grid-cols-1 sm:grid-cols-2 lg:grid-cols-4'
                : 'grid-cols-1 sm:grid-cols-2'
            }`}
          >
            {filteredSubjects.map((sub) => {
              const isSelected = sub.id === selectedSubject?.id;
              return (
                <Card
                  key={sub.id}
                  onClick={() => setSelectedSubjectId(sub.id)}
                  className={`p-4 cursor-pointer transition-all border ${
                    isSelected
                      ? 'border-indigo-500 bg-indigo-50/20 dark:bg-indigo-950/20 ring-1 ring-indigo-500 shadow-md'
                      : 'hover:border-slate-300 dark:hover:border-slate-700'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span
                      className="font-mono text-xs font-bold px-2 py-0.5 rounded"
                      style={{
                        backgroundColor: `${sub.color || '#6366F1'}15`,
                        color: sub.color || '#6366F1',
                      }}
                    >
                      {sub.code}
                    </span>
                    <Badge variant="outline" size="sm">
                      {sub.credits} Credits
                    </Badge>
                  </div>

                  <h3 className="font-heading font-bold text-sm text-slate-900 dark:text-white mt-2 truncate">
                    {sub.name}
                  </h3>

                  {/* Progress Indicator */}
                  <div className="mt-3 space-y-1">
                    <div className="flex items-center justify-between text-[11px] text-slate-500 dark:text-slate-400">
                      <span>
                        {sub.completed_topics}/{sub.total_topics} Topics
                      </span>
                      <span className="font-semibold">{Math.round(sub.progress_percentage)}%</span>
                    </div>
                    <div className="w-full bg-slate-100 dark:bg-slate-800 rounded-full h-1.5 overflow-hidden">
                      <div
                        className="h-full bg-indigo-600 rounded-full transition-all duration-300"
                        style={{ width: `${sub.progress_percentage}%` }}
                      />
                    </div>
                  </div>

                  <div className="flex items-center justify-between text-[11px] text-slate-400 mt-3 pt-2 border-t border-slate-100 dark:border-slate-800/60">
                    <span className="capitalize">{sub.difficulty}</span>
                    {sub.exam_date && <span>Exam: {sub.exam_date}</span>}
                  </div>
                </Card>
              );
            })}
          </div>

          {/* Active Subject Detail & Units Taxonomy */}
          {selectedSubject && (
            <Card className="p-6 space-y-6">
              {/* Active Subject Header */}
              <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-4 border-b border-slate-100 dark:border-slate-800 gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span
                      className="font-mono text-sm font-bold px-2.5 py-1 rounded-md"
                      style={{
                        backgroundColor: `${selectedSubject.color || '#6366F1'}20`,
                        color: selectedSubject.color || '#6366F1',
                      }}
                    >
                      {selectedSubject.code}
                    </span>
                    <h2 className="font-heading text-xl font-bold text-slate-900 dark:text-white">
                      {selectedSubject.name}
                    </h2>
                    <Badge
                      variant={
                        selectedSubject.syllabus_status === 'analyzed'
                          ? 'success'
                          : 'outline'
                      }
                      size="sm"
                    >
                      {selectedSubject.syllabus_status.replace('_', ' ').toUpperCase()}
                    </Badge>
                  </div>

                  <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                    {selectedSubject.credits} Academic Credits • Priority:{' '}
                    <span className="capitalize font-medium">{selectedSubject.priority}</span> • Target Grade:{' '}
                    <span className="font-medium">{selectedSubject.target_grade}</span>
                    {selectedSubject.exam_date ? ` • Scheduled Exam: ${selectedSubject.exam_date}` : ''}
                  </p>
                </div>

                <div className="flex items-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      setSubjectToEdit(selectedSubject);
                      setIsSubjectModalOpen(true);
                    }}
                    className="text-xs"
                    title="Edit Subject"
                  >
                    <Edit2 className="h-3.5 w-3.5 mr-1" /> Edit
                  </Button>

                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => handleDeleteSubject(selectedSubject)}
                    className="text-xs text-rose-600 dark:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-950/20"
                    title="Delete Subject"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>

                  <Button
                    variant="primary"
                    size="sm"
                    onClick={() => setIsUploadModalOpen(true)}
                    className="text-xs font-semibold"
                  >
                    <Upload className="h-3.5 w-3.5 mr-1" /> Upload Syllabus
                  </Button>
                </div>
              </div>

              {/* Units & Topics Hierarchy */}
              {selectedSubject.units.length > 0 ? (
                <div className="space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="font-heading font-bold text-sm text-slate-900 dark:text-white flex items-center gap-2">
                      <Layers className="h-4 w-4 text-indigo-500" />
                      Academic Modules & Lecture Taxonomy ({selectedSubject.units.length} Units,{' '}
                      {selectedSubject.total_topics} Topics)
                    </h3>
                  </div>

                  <div className="space-y-3">
                    {selectedSubject.units.map((unit) => {
                      const isExpanded = !!expandedUnits[unit.id];
                      return (
                        <div
                          key={unit.id}
                          className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden shadow-sm"
                        >
                          {/* Unit Title Header */}
                          <div
                            onClick={() => toggleUnitExpand(unit.id)}
                            className="p-4 bg-slate-50/70 dark:bg-slate-800/40 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between cursor-pointer hover:bg-slate-100/50 dark:hover:bg-slate-800/70 transition-colors"
                          >
                            <div className="flex items-center gap-3">
                              <span className="p-1 px-2 rounded-md bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 font-mono text-xs font-bold">
                                Unit {unit.unit_number}
                              </span>
                              <div>
                                <h4 className="font-heading font-bold text-sm text-slate-900 dark:text-white">
                                  {unit.title}
                                </h4>
                                {unit.description && (
                                  <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5 line-clamp-1">
                                    {unit.description}
                                  </p>
                                )}
                              </div>
                            </div>

                            <div className="flex items-center gap-4 text-xs shrink-0">
                              <div className="hidden sm:flex items-center gap-1.5 text-slate-500">
                                <Clock className="h-3.5 w-3.5" />
                                <span>{unit.estimated_hours} hrs</span>
                              </div>

                              <div className="flex items-center gap-2">
                                <span className="text-[11px] text-slate-500 font-semibold">
                                  {unit.completed_topics}/{unit.total_topics}
                                </span>
                                <div className="w-16 bg-slate-200 dark:bg-slate-700 rounded-full h-1.5 overflow-hidden">
                                  <div
                                    className="h-full bg-emerald-500 rounded-full"
                                    style={{ width: `${unit.progress_percentage}%` }}
                                  />
                                </div>
                              </div>

                              {isExpanded ? (
                                <ChevronUp className="h-4 w-4 text-slate-400" />
                              ) : (
                                <ChevronDown className="h-4 w-4 text-slate-400" />
                              )}
                            </div>
                          </div>

                          {/* Topics List */}
                          {isExpanded && (
                            <div className="p-4 divide-y divide-slate-100 dark:divide-slate-800">
                              {unit.topics.length > 0 ? (
                                unit.topics.map((topic) => (
                                  <div
                                    key={topic.id}
                                    className="py-3 first:pt-0 last:pb-0 flex items-start justify-between gap-3"
                                  >
                                    <div className="flex items-start gap-3 flex-1">
                                      <input
                                        type="checkbox"
                                        checked={topic.is_completed}
                                        onChange={() => handleToggleTopic(topic.id)}
                                        className="mt-0.5 h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500 cursor-pointer"
                                      />
                                      <div className="space-y-0.5">
                                        <p
                                          className={`text-xs font-semibold ${
                                            topic.is_completed
                                              ? 'line-through text-slate-400 dark:text-slate-500'
                                              : 'text-slate-800 dark:text-slate-200'
                                          }`}
                                        >
                                          {topic.title}
                                        </p>
                                        {topic.description && (
                                          <p className="text-[11px] text-slate-500 dark:text-slate-400">
                                            {topic.description}
                                          </p>
                                        )}
                                      </div>
                                    </div>

                                    <div className="flex items-center gap-2 text-xs shrink-0">
                                      <Badge
                                        variant={
                                          topic.difficulty === 'easy'
                                            ? 'success'
                                            : topic.difficulty === 'hard' || topic.difficulty === 'very_hard'
                                            ? 'destructive'
                                            : 'outline'
                                        }
                                        size="sm"
                                      >
                                        {topic.difficulty}
                                      </Badge>
                                      <span className="text-[11px] text-slate-400">
                                        {topic.estimated_minutes} min
                                      </span>
                                    </div>
                                  </div>
                                ))
                              ) : (
                                <p className="text-xs text-slate-400 py-2">
                                  No topics registered under this unit.
                                </p>
                              )}
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                </div>
              ) : (
                <div className="py-10 text-center space-y-3 bg-slate-50/50 dark:bg-slate-900/40 rounded-2xl border border-dashed border-slate-200 dark:border-slate-800">
                  <div className="inline-flex p-3 rounded-2xl bg-indigo-500/10 text-indigo-500">
                    <Sparkles className="h-6 w-6" />
                  </div>
                  <h4 className="font-heading font-bold text-sm text-slate-900 dark:text-white">
                    No Syllabus Taxonomy Extracted Yet
                  </h4>
                  <p className="text-xs text-slate-500 dark:text-slate-400 max-w-md mx-auto leading-relaxed">
                    Upload your official course syllabus document (PDF, DOCX, TXT) to automatically extract chapters, subtopics, and prerequisite dependencies for <strong>{selectedSubject.name}</strong>.
                  </p>
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={() => setIsUploadModalOpen(true)}
                    className="text-xs font-semibold"
                  >
                    <Upload className="h-3.5 w-3.5 mr-1" />
                    Upload Course Syllabus
                  </Button>
                </div>
              )}
            </Card>
          )}
        </>
      ) : (
        <Card className="p-12 text-center space-y-4">
          <GraduationCap className="h-12 w-12 text-slate-300 dark:text-slate-700 mx-auto" />
          <h3 className="font-heading font-bold text-lg text-slate-900 dark:text-white">
            No Enrolled Subjects Registered
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400 max-w-md mx-auto leading-relaxed">
            Your academic curriculum currently has no subjects enrolled. Add a subject manually or upload a syllabus document to let our AI agent automatically create it for you.
          </p>
          <div className="flex items-center justify-center gap-3 pt-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setSubjectToEdit(null);
                setIsSubjectModalOpen(true);
              }}
              className="text-xs font-semibold"
            >
              <Plus className="h-3.5 w-3.5 mr-1" /> Create Subject Manually
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={() => setIsUploadModalOpen(true)}
              className="font-bold text-xs"
            >
              <Upload className="h-3.5 w-3.5 mr-1.5" />
              Upload Course Syllabus
            </Button>
          </div>
        </Card>
      )}

      {/* Upload Modal */}
      <SyllabusUploadModal
        isOpen={isUploadModalOpen}
        onClose={() => setIsUploadModalOpen(false)}
        subjects={subjects}
        defaultSubjectId={selectedSubject?.id}
        onAnalysisComplete={(docId, extracted) => {
          setReviewDocId(docId);
          setReviewExtracted(extracted);
          setIsReviewModalOpen(true);
        }}
      />

      {/* Interactive Review Modal */}
      {isReviewModalOpen && reviewDocId && reviewExtracted && (
        <SyllabusReviewModal
          isOpen={isReviewModalOpen}
          onClose={() => setIsReviewModalOpen(false)}
          documentId={reviewDocId}
          extractedSyllabus={reviewExtracted}
          targetSubjectId={selectedSubject?.id}
          onConfirmed={(confirmedSubject) => {
            fetchSubjects();
            setSelectedSubjectId(confirmedSubject.id);
            showToast('success', 'Curriculum Committed', `${confirmedSubject.name} is now ready!`);
          }}
        />
      )}

      {/* Subject Create / Edit Modal */}
      <SubjectFormModal
        isOpen={isSubjectModalOpen}
        onClose={() => setIsSubjectModalOpen(false)}
        subjectToEdit={subjectToEdit}
        onSaved={(savedSubject) => {
          fetchSubjects();
          setSelectedSubjectId(savedSubject.id);
        }}
      />
    </div>
  );
};
