"""
StudyPlan Pydantic Schemas for StudyOrbit AI.
"""

from datetime import date, datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, ConfigDict, Field


class StudyPlanBase(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    description: Optional[str] = None
    target_exam_date: Optional[date] = None
    status: str = Field(default="draft", max_length=50)


class StudyPlanCreate(StudyPlanBase):
    user_id: int


class StudyPlanUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=2, max_length=255)
    description: Optional[str] = None
    target_exam_date: Optional[date] = None
    status: Optional[str] = None
    agent_state_metadata: Optional[Dict[str, Any]] = None


class StudyPlanRead(StudyPlanBase):
    id: int
    user_id: int
    agent_state_metadata: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
