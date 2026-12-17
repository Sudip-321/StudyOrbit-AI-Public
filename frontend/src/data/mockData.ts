export interface Subject {
  id: string;
  code: string;
  name: string;
  instructor: string;
  credits: number;
  progress: number;
  color: string;
  accentBg: string;
  examDate: string;
  modulesCount: number;
  completedModules: number;
  syllabus: {
    id: string;
    title: string;
    duration: string;
    completed: boolean;
    topics: string[];
  }[];
}

export interface Task {
  id: string;
  title: string;
  subjectCode: string;
  subjectName: string;
  durationMinutes: number;
  dueDate: string;
  priority: 'high' | 'medium' | 'low';
  completed: boolean;
  type: 'review' | 'practice' | 'reading' | 'assignment';
}

export interface Exam {
  id: string;
  subjectCode: string;
  subjectName: string;
  date: string;
  time: string;
  daysRemaining: number;
  urgency: 'critical' | 'upcoming' | 'normal';
  targetScore: string;
  predictedScore: string;
}

export interface StudySession {
  id: string;
  title: string;
  subject: string;
  day: string;
  startTime: string;
  endTime: string;
  type: 'deep-work' | 'revision' | 'practice' | 'lecture';
  agentGenerated: boolean;
}

export interface AgentActivity {
  id: string;
  agentName: 'Syllabus Parser' | 'Schedule Optimizer' | 'Workload Balancer' | 'Exam Predictor';
  action: string;
  status: 'completed' | 'running' | 'idle' | 'warning';
  timestamp: string;
  details: string;
  confidence: number;
}

export interface QuizQuestion {
  id: number;
  subject: string;
  topic: string;
  question: string;
  options: string[];
  correctAnswer: number;
  explanation: string;
  difficulty: 'Easy' | 'Medium' | 'Hard';
}

export const MOCK_SUBJECTS: Subject[] = [
  {
    id: 'sub_1',
    code: 'CS-301',
    name: 'Data Structures & Algorithms',
    instructor: 'Dr. Emily Chen',
    credits: 4,
    progress: 74,
    color: '#6366F1',
    accentBg: 'rgba(99, 102, 241, 0.12)',
    examDate: '2026-12-08',
    modulesCount: 6,
    completedModules: 4,
    syllabus: [
      {
        id: 'm1',
        title: 'Module 1: Advanced Graph Algorithms',
        duration: '2.5 hrs',
        completed: true,
        topics: ['Dijkstra & A* Pathfinding', 'Bellman-Ford & Negative Cycles', 'Minimum Spanning Trees (Kruskal/Prim)'],
      },
      {
        id: 'm2',
        title: 'Module 2: Dynamic Programming & Memoization',
        duration: '3.0 hrs',
        completed: true,
        topics: ['Knapsack Problems (0/1 & Fractional)', 'Longest Common Subsequence', 'Matrix Chain Multiplication'],
      },
      {
        id: 'm3',
        title: 'Module 3: Balanced Search Trees',
        duration: '2.0 hrs',
        completed: true,
        topics: ['Red-Black Trees Properties', 'AVL Rotations & Height Balancing', 'B-Trees & 2-3 Trees in Storage'],
      },
      {
        id: 'm4',
        title: 'Module 4: Amortized Complexity Analysis',
        duration: '1.5 hrs',
        completed: true,
        topics: ['Aggregate Analysis', 'The Accounting Method', 'The Potential Method'],
      },
      {
        id: 'm5',
        title: 'Module 5: NP-Completeness & Approximation',
        duration: '3.5 hrs',
        completed: false,
        topics: ['Polynomial Reductions', 'Cook-Levin Theorem', 'Vertex Cover & TSP Approximation'],
      },
      {
        id: 'm6',
        title: 'Module 6: Randomized Algorithms',
        duration: '2.0 hrs',
        completed: false,
        topics: ['Monte Carlo vs Las Vegas', 'Randomized Quicksort & Skip Lists', 'Hashing with High Probability'],
      },
    ],
  },
  {
    id: 'sub_2',
    code: 'CS-304',
    name: 'Operating Systems & Concurrency',
    instructor: 'Prof. Jonathan Reed',
    credits: 4,
    progress: 60,
    color: '#8B5CF6',
    accentBg: 'rgba(139, 92, 246, 0.12)',
    examDate: '2026-12-14',
    modulesCount: 5,
    completedModules: 3,
    syllabus: [
      {
        id: 'os1',
        title: 'Module 1: Threads, Mutexes & Semaphores',
        duration: '2.5 hrs',
        completed: true,
        topics: ['POSIX Thread APIs', 'Race Conditions & Critical Sections', 'Deadlock Detection & Banker Algorithm'],
      },
      {
        id: 'os2',
        title: 'Module 2: Virtual Memory & Paging',
        duration: '3.0 hrs',
        completed: true,
        topics: ['Page Tables & Multi-level Paging', 'TLB Architecture & Miss Handlers', 'Page Replacement Policies (LRU/Clock)'],
      },
      {
        id: 'os3',
        title: 'Module 3: CPU Scheduling Algorithms',
        duration: '2.0 hrs',
        completed: true,
        topics: ['Multi-Level Feedback Queues (MLFQ)', 'Completely Fair Scheduler (CFS)', 'Real-time Scheduling (EDF)'],
      },
      {
        id: 'os4',
        title: 'Module 4: File Systems & Journaling',
        duration: '3.0 hrs',
        completed: false,
        topics: ['Inodes & Directory Tree Traversals', 'Ext4 & Crash Consistency', 'Log-Structured File Systems'],
      },
      {
        id: 'os5',
        title: 'Module 5: Distributed Systems & IPC',
        duration: '2.5 hrs',
        completed: false,
        topics: ['RPC & Socket Programming', 'Consensus Basics (Raft/Paxos)', 'Container Isolation (Namespaces & Cgroups)'],
      },
    ],
  },
  {
    id: 'sub_3',
    code: 'AI-401',
    name: 'Machine Learning Foundations',
    instructor: 'Dr. Sarah Lin',
    credits: 3,
    progress: 82,
    color: '#10B981',
    accentBg: 'rgba(16, 185, 129, 0.12)',
    examDate: '2026-12-18',
    modulesCount: 5,
    completedModules: 4,
    syllabus: [
      {
        id: 'ml1',
        title: 'Module 1: Linear Models & Convex Optimization',
        duration: '2.0 hrs',
        completed: true,
        topics: ['Gradient Descent & Adam Optimizer', 'Ridge vs Lasso Regularization', 'Support Vector Machines'],
      },
      {
        id: 'ml2',
        title: 'Module 2: Neural Networks & Backpropagation',
        duration: '3.5 hrs',
        completed: true,
        topics: ['Computational Graphs & Autograd', 'Vanishing/Exploding Gradients', 'Batch Normalization & Dropout'],
      },
      {
        id: 'ml3',
        title: 'Module 3: Transformer Architectures',
        duration: '4.0 hrs',
        completed: true,
        topics: ['Multi-Head Self-Attention', 'Positional Encodings', 'Encoder-Decoder vs Decoder-Only Models'],
      },
      {
        id: 'ml4',
        title: 'Module 4: Unsupervised & Representation Learning',
        duration: '2.5 hrs',
        completed: true,
        topics: ['PCA & Manifold Learning', 'Autoencoders & Latent Spaces', 'Self-Supervised Pretraining'],
      },
      {
        id: 'ml5',
        title: 'Module 5: Evaluation & AI Alignment',
        duration: '2.0 hrs',
        completed: false,
        topics: ['Bias-Variance Tradeoff & ROC/AUC', 'RLHF & Constitutional AI', 'Model Hallucination & Factuality Metrics'],
      },
    ],
  },
  {
    id: 'sub_4',
    code: 'CS-310',
    name: 'Distributed Database Systems',
    instructor: 'Prof. David Thorne',
    credits: 3,
    progress: 45,
    color: '#0EA5E9',
    accentBg: 'rgba(14, 165, 233, 0.12)',
    examDate: '2026-12-22',
    modulesCount: 4,
    completedModules: 2,
    syllabus: [
      {
        id: 'db1',
        title: 'Module 1: Query Execution & Storage Engines',
        duration: '2.5 hrs',
        completed: true,
        topics: ['LSM Trees vs B+ Trees', 'Volcano Iterator Execution Model', 'Cost-Based Query Optimization'],
      },
      {
        id: 'db2',
        title: 'Module 2: Transaction Isolation & ACID',
        duration: '3.0 hrs',
        completed: true,
        topics: ['Two-Phase Locking (2PL)', 'Multi-Version Concurrency Control (MVCC)', 'Snapshot Isolation Anomalies'],
      },
      {
        id: 'db3',
        title: 'Module 3: Distributed Transactions & 2PC',
        duration: '3.0 hrs',
        completed: false,
        topics: ['Two-Phase Commit Protocol (2PC)', 'CAP Theorem & PACELC Tradeoffs', 'Vector Clocks & Causality'],
      },
      {
        id: 'db4',
        title: 'Module 4: Sharding & Distributed Consensus',
        duration: '3.5 hrs',
        completed: false,
        topics: ['Consistent Hashing Algorithms', 'Raft Consensus Implementation', 'Distributed SQL (Cockroach/Spanner)'],
      },
    ],
  },
];

export const MOCK_TASKS: Task[] = [
  {
    id: 'tsk_1',
    title: 'Review A* Pathfinding & Heuristic Admissibility',
    subjectCode: 'CS-301',
    subjectName: 'Data Structures & Algorithms',
    durationMinutes: 45,
    dueDate: 'Today, 6:00 PM',
    priority: 'high',
    completed: false,
    type: 'review',
  },
  {
    id: 'tsk_2',
    title: 'Implement Multi-Level Page Table Simulation',
    subjectCode: 'CS-304',
    subjectName: 'Operating Systems',
    durationMinutes: 60,
    dueDate: 'Today, 9:00 PM',
    priority: 'high',
    completed: false,
    type: 'assignment',
  },
  {
    id: 'tsk_3',
    title: 'Solve 5 DP Knapsack Variation Problems',
    subjectCode: 'CS-301',
    subjectName: 'Data Structures & Algorithms',
    durationMinutes: 50,
    dueDate: 'Tomorrow, 11:00 AM',
    priority: 'medium',
    completed: true,
    type: 'practice',
  },
  {
    id: 'tsk_4',
    title: 'Read Transformer Attention Mechanism Paper',
    subjectCode: 'AI-401',
    subjectName: 'Machine Learning',
    durationMinutes: 40,
    dueDate: 'Tomorrow, 4:00 PM',
    priority: 'medium',
    completed: false,
    type: 'reading',
  },
  {
    id: 'tsk_5',
    title: 'Practice MVCC & Read Anomaly Verification',
    subjectCode: 'CS-310',
    subjectName: 'Database Systems',
    durationMinutes: 30,
    dueDate: 'Nov 27, 2:00 PM',
    priority: 'low',
    completed: false,
    type: 'practice',
  },
];

export const MOCK_EXAMS: Exam[] = [
  {
    id: 'ex_1',
    subjectCode: 'CS-301',
    subjectName: 'Data Structures & Algorithms',
    date: 'Dec 08, 2026',
    time: '09:00 AM',
    daysRemaining: 14,
    urgency: 'critical',
    targetScore: '92%',
    predictedScore: '89%',
  },
  {
    id: 'ex_2',
    subjectCode: 'CS-304',
    subjectName: 'Operating Systems & Concurrency',
    date: 'Dec 14, 2026',
    time: '02:00 PM',
    daysRemaining: 20,
    urgency: 'upcoming',
    targetScore: '88%',
    predictedScore: '84%',
  },
  {
    id: 'ex_3',
    subjectCode: 'AI-401',
    subjectName: 'Machine Learning Foundations',
    date: 'Dec 18, 2026',
    time: '10:00 AM',
    daysRemaining: 24,
    urgency: 'normal',
    targetScore: '95%',
    predictedScore: '93%',
  },
  {
    id: 'ex_4',
    subjectCode: 'CS-310',
    subjectName: 'Distributed Database Systems',
    date: 'Dec 22, 2026',
    time: '01:30 PM',
    daysRemaining: 28,
    urgency: 'normal',
    targetScore: '85%',
    predictedScore: '81%',
  },
];

export const MOCK_WEEKLY_ACTIVITY = [
  { day: 'Mon', targetHours: 3.5, completedHours: 4.0, efficiency: 94 },
  { day: 'Tue', targetHours: 4.0, completedHours: 3.8, efficiency: 89 },
  { day: 'Wed', targetHours: 3.0, completedHours: 3.5, efficiency: 95 },
  { day: 'Thu', targetHours: 4.5, completedHours: 4.2, efficiency: 91 },
  { day: 'Fri', targetHours: 3.5, completedHours: 2.5, efficiency: 82 },
  { day: 'Sat', targetHours: 5.0, completedHours: 5.8, efficiency: 96 },
  { day: 'Sun', targetHours: 4.0, completedHours: 4.4, efficiency: 92 },
];

export const MOCK_SUBJECT_DISTRIBUTION = [
  { name: 'Algorithms (CS-301)', hours: 10.5, color: '#6366F1' },
  { name: 'Operating Systems (CS-304)', hours: 8.0, color: '#8B5CF6' },
  { name: 'Machine Learning (AI-401)', hours: 6.5, color: '#10B981' },
  { name: 'Databases (CS-310)', hours: 3.2, color: '#0EA5E9' },
];

export const MOCK_RETENTION_TREND = [
  { week: 'Wk 1', retention: 68, benchmark: 60 },
  { week: 'Wk 2', retention: 73, benchmark: 65 },
  { week: 'Wk 3', retention: 79, benchmark: 70 },
  { week: 'Wk 4', retention: 84, benchmark: 72 },
  { week: 'Wk 5', retention: 89, benchmark: 75 },
  { week: 'Wk 6', retention: 92, benchmark: 78 },
];

export const MOCK_SCHEDULE_SESSIONS: StudySession[] = [
  { id: 's1', title: 'A* Pathfinding & Heuristic Search', subject: 'CS-301', day: 'Monday', startTime: '09:00 AM', endTime: '10:30 AM', type: 'deep-work', agentGenerated: true },
  { id: 's2', title: 'Paging & TLB Hit Rate Proofs', subject: 'CS-304', day: 'Monday', startTime: '02:00 PM', endTime: '03:30 PM', type: 'revision', agentGenerated: true },
  { id: 's3', title: 'Attention Mechanism Matrix Math', subject: 'AI-401', day: 'Tuesday', startTime: '10:00 AM', endTime: '11:45 AM', type: 'deep-work', agentGenerated: false },
  { id: 's4', title: 'Two-Phase Locking & Serializable Proofs', subject: 'CS-310', day: 'Tuesday', startTime: '03:00 PM', endTime: '04:15 PM', type: 'practice', agentGenerated: true },
  { id: 's5', title: 'Dynamic Programming Practice Sprint', subject: 'CS-301', day: 'Wednesday', startTime: '09:30 AM', endTime: '11:00 AM', type: 'practice', agentGenerated: true },
  { id: 's6', title: 'Deadlock Detection Banker Algorithm Lab', subject: 'CS-304', day: 'Thursday', startTime: '01:00 PM', endTime: '02:30 PM', type: 'deep-work', agentGenerated: true },
  { id: 's7', title: 'Backpropagation Gradient Derivation', subject: 'AI-401', day: 'Friday', startTime: '11:00 AM', endTime: '12:30 PM', type: 'revision', agentGenerated: false },
  { id: 's8', title: 'Weekly Multi-Agent Mock Quiz Assessment', subject: 'All Courses', day: 'Saturday', startTime: '10:00 AM', endTime: '11:30 AM', type: 'practice', agentGenerated: true },
];

export const MOCK_AGENT_ACTIVITIES: AgentActivity[] = [
  {
    id: 'act_1',
    agentName: 'Schedule Optimizer',
    action: 'Dynamic Schedule Rebalance Triggered',
    status: 'completed',
    timestamp: '12 mins ago',
    details: 'Shifted CS-301 revision slot ahead by 2 days based on upcoming exam proximity.',
    confidence: 96,
  },
  {
    id: 'act_2',
    agentName: 'Syllabus Parser',
    action: 'Ingested "CS-301_Spring_Syllabus.pdf"',
    status: 'completed',
    timestamp: '45 mins ago',
    details: 'Extracted 6 modules, 22 learning outcomes, and mapped prerequisites to knowledge graph.',
    confidence: 99,
  },
  {
    id: 'act_3',
    agentName: 'Workload Balancer',
    action: 'Cognitive Burnout Prevention Warning',
    status: 'idle',
    timestamp: '2 hours ago',
    details: 'Detected 5.5 consecutive study hours on Thursday; inserted 20-min active recovery interval.',
    confidence: 92,
  },
  {
    id: 'act_4',
    agentName: 'Exam Predictor',
    action: 'Monte Carlo Mastery Projection Updated',
    status: 'completed',
    timestamp: '4 hours ago',
    details: 'Projected CS-301 final exam score at 89.4% (up +3.1% after Graph Algorithms practice).',
    confidence: 88,
  },
];

export const MOCK_QUIZ_QUESTIONS: QuizQuestion[] = [
  {
    id: 1,
    subject: 'Data Structures & Algorithms',
    topic: 'Graph Algorithms',
    question: 'Under what specific condition is the A* pathfinding algorithm guaranteed to find the optimal shortest path?',
    options: [
      'The heuristic function h(n) must be monotonic (consistent) and admissible (never overestimates).',
      'The graph must be a Directed Acyclic Graph (DAG) with non-negative edge weights.',
      'The branching factor must be strictly bounded by O(log V).',
      'The search space must be explored using Depth-First Search with iterative deepening.',
    ],
    correctAnswer: 0,
    explanation: 'A* is guaranteed to be admissible and return the shortest path when the heuristic h(n) is admissible (never overestimates the true cost to reach the goal) and consistent/monotonic.',
    difficulty: 'Medium',
  },
  {
    id: 2,
    subject: 'Operating Systems',
    topic: 'Virtual Memory',
    question: 'What is the primary architectural cause of "Thrashing" in a virtual memory operating system?',
    options: [
      'A hardware fault in the Translation Lookaside Buffer (TLB).',
      'The sum of the working sets of all active processes exceeds available physical RAM frames.',
      'An unhandled page fault occurring in kernel supervisor mode.',
      'A deadlock condition between two processes acquiring shared semaphores.',
    ],
    correctAnswer: 1,
    explanation: 'Thrashing occurs when the total working sets of active processes exceed physical memory capacity. The OS spends the vast majority of CPU cycles swapping pages in and out of disk rather than executing application instructions.',
    difficulty: 'Hard',
  },
  {
    id: 3,
    subject: 'Machine Learning',
    topic: 'Transformers',
    question: 'Why do Transformer attention blocks divide the Query-Key dot product by the square root of the key dimension (sqrt(d_k))?',
    options: [
      'To prevent the softmax function from entering regions with vanishingly small gradients as dimensions grow.',
      'To enforce orthogonality between Query and Value projection matrices.',
      'To reduce the computational time complexity from O(N^2) to O(N log N).',
      'To normalize the output vector so its L2 norm is equal to 1.0.',
    ],
    correctAnswer: 0,
    explanation: 'For large values of d_k, the dot products grow large in magnitude, pushing the softmax function into regions where gradients are extremely tiny (gradient vanishing). Scaling by 1/sqrt(d_k) counteracts this growth.',
    difficulty: 'Hard',
  },
  {
    id: 4,
    subject: 'Distributed Databases',
    topic: 'Concurrency Control',
    question: 'Which concurrency anomaly is prevented by Serializable isolation but permitted under Snapshot Isolation (SI)?',
    options: [
      'Dirty Reads (G1)',
      'Write Skew (G-skew)',
      'Non-Repeatable Reads (Fuzzy Read)',
      'Phantom Reads on simple range predicates',
    ],
    correctAnswer: 1,
    explanation: 'Snapshot Isolation guarantees that each transaction reads a consistent snapshot. However, two concurrent transactions can update overlapping datasets based on mutual invariants (such as on-call doctor shifts), resulting in Write Skew, which only true Serializability prevents.',
    difficulty: 'Hard',
  },
];

export const MOCK_NOTIFICATIONS = [
  {
    id: 'notif_1',
    title: 'Study Session Starts in 15 Minutes',
    message: 'A* Pathfinding & Heuristics revision slot begins at 09:00 AM.',
    time: '5 mins ago',
    unread: true,
    type: 'reminder',
  },
  {
    id: 'notif_2',
    title: 'AI Agent Optimized Your Schedule',
    message: 'Schedule Optimizer adjusted 2 slots to balance your Thursday cognitive load.',
    time: '25 mins ago',
    unread: true,
    type: 'agent',
  },
  {
    id: 'notif_3',
    title: 'New Mock Quiz Available',
    message: 'Algorithms & Complexity 10-Question Diagnostic is ready for practice.',
    time: '2 hours ago',
    unread: false,
    type: 'quiz',
  },
  {
    id: 'notif_4',
    title: 'Upcoming Exam Milestone',
    message: 'CS-301 Midterm is in 14 days. 4 review topics remain.',
    time: '1 day ago',
    unread: false,
    type: 'exam',
  },
];
