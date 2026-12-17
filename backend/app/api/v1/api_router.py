"""
API Router for Version 1 of StudyOrbit AI.
Mounts authentication, student profile, onboarding wizard, and diagnostic endpoints.
"""

from fastapi import APIRouter
from app.api.v1.endpoints import (
    admin,
    assessments,
    auth,
    documents,
    exam_survival,
    health,
    knowledge_graph,
    learning,
    learning_twin,
    notifications,
    onboarding,
    planner,
    profile,
    subjects,
    tutor,
    workflows,
)

api_router = APIRouter()

# Authentication & Session Management
api_router.include_router(auth.router)

# Student Profile & Customization
api_router.include_router(profile.router)

# Student Multi-Step Onboarding Wizard
api_router.include_router(onboarding.router)

# Phase 4: Subject, Unit & Topic Management
api_router.include_router(subjects.router)

# Phase 4: Academic Documents & AI Syllabus Extraction
api_router.include_router(documents.router)

# Phase 5: Multi-Agent AI Workflows & Command Center
api_router.include_router(workflows.router)

# Phase 6: Intelligent Study Planner, Self-Healing & Scheduling
api_router.include_router(planner.router)

# Phase 7: AI Personal Tutor, Hybrid RAG, Notes, Diagrams, Flashcards & Exports
api_router.include_router(tutor.router, prefix="/tutor", tags=["Phase 7: AI Personal Tutor & RAG Conversations"])
api_router.include_router(learning.router, prefix="/learning", tags=["Phase 7: Learning Studio (Notes, Diagrams, Flashcards, Exports)"])

# Phase 8: Intelligent AI Assessments, Timed Mock Exams & Interactive AI Viva
api_router.include_router(assessments.router, prefix="/assessments")

# Phase 9: Digital Learning Twin, Advanced Learning Analytics & Personalized Intelligence
api_router.include_router(learning_twin.router)

# Phase 10: Academic Knowledge Graph, Exam Survival Mode, Past Papers & Advanced Focus Mode
api_router.include_router(knowledge_graph.router)
api_router.include_router(exam_survival.router)

# Smart Notifications Center & Preferences
api_router.include_router(notifications.router)

# Institutional Administration & Telemetry
api_router.include_router(admin.router)

# Health & Diagnostics Endpoints
api_router.include_router(health.router)
