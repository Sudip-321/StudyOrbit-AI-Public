"""
Multi-Agent Orchestration module for StudyOrbit AI (Phase 5).
Exports all 10 specialized agents and LLM factory.
"""

from app.agents.llm_factory import get_chat_llm
from app.agents.supervisor_agent import supervisor_agent, SupervisorAgent
from app.agents.syllabus_agent import syllabus_agent, SyllabusAgent
from app.agents.planner_agent import study_planner_agent, StudyPlannerAgent
from app.agents.plan_validator_agent import plan_validator_agent, PlanValidatorAgent
from app.agents.tutor_agent import tutor_agent, TutorAgent
from app.agents.quiz_agent import quiz_agent, QuizAgent
from app.agents.progress_agent import progress_agent, ProgressAgent
from app.agents.revision_agent import revision_agent, RevisionAgent
from app.agents.resource_agent import resource_agent, ResourceAgent
from app.agents.exam_strategy_agent import exam_strategy_agent, ExamStrategyAgent
from app.agents.syllabus_analyzer import syllabus_analyzer, SyllabusAnalyzerAgent
from app.agents.question_validator import question_validator, QuestionValidator
from app.agents.answer_evaluator import answer_evaluator, AnswerEvaluator

__all__ = [
    "get_chat_llm",
    "supervisor_agent",
    "SupervisorAgent",
    "syllabus_agent",
    "SyllabusAgent",
    "study_planner_agent",
    "StudyPlannerAgent",
    "plan_validator_agent",
    "PlanValidatorAgent",
    "tutor_agent",
    "TutorAgent",
    "quiz_agent",
    "QuizAgent",
    "progress_agent",
    "ProgressAgent",
    "revision_agent",
    "RevisionAgent",
    "resource_agent",
    "ResourceAgent",
    "exam_strategy_agent",
    "ExamStrategyAgent",
    "syllabus_analyzer",
    "SyllabusAnalyzerAgent",
    "question_validator",
    "QuestionValidator",
    "answer_evaluator",
    "AnswerEvaluator",
]
