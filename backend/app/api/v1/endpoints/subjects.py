"""
Subject, Unit, and Topic Management Endpoints for StudyOrbit AI Phase 4.
Provides full CRUD, hierarchy navigation, progress tracking, and topic completion toggling.
All operations are strictly isolated to the authenticated student.
"""

from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func, delete
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.academic import SubjectTopic, SubjectUnit, TopicPrerequisite
from app.models.student_profile import StudentProfile, StudentSubject
from app.models.user import User
from app.schemas.syllabus import (
    SubjectCreate,
    SubjectRead,
    SubjectUpdate,
    TopicCreate,
    TopicRead,
    TopicUpdate,
    UnitCreate,
    UnitRead,
    UnitUpdate,
)

router = APIRouter(prefix="/subjects", tags=["Subject Management"])


def _build_subject_read(subject: StudentSubject) -> SubjectRead:
    """Helper to assemble a SubjectRead schema with nested units, topics, and progress stats."""
    total_topics = 0
    completed_topics = 0
    unit_reads: List[UnitRead] = []

    for unit in subject.units:
        unit_total = len(unit.topics)
        unit_completed = sum(1 for t in unit.topics if t.is_completed)
        total_topics += unit_total
        completed_topics += unit_completed

        topic_reads = [
            TopicRead(
                id=t.id,
                unit_id=t.unit_id,
                subject_id=t.subject_id,
                user_id=t.user_id,
                title=t.title,
                description=t.description,
                is_completed=t.is_completed,
                completed_at=t.completed_at,
                estimated_minutes=t.estimated_minutes,
                difficulty=t.difficulty,
                order_index=t.order_index,
                learning_objectives=t.learning_objectives or [],
                marks_weightage=t.marks_weightage,
                source_page_ref=t.source_page_ref,
                created_at=t.created_at,
                updated_at=t.updated_at,
            )
            for t in unit.topics
        ]

        unit_progress = round((unit_completed / unit_total * 100), 1) if unit_total > 0 else 0.0

        unit_reads.append(
            UnitRead(
                id=unit.id,
                subject_id=unit.subject_id,
                user_id=unit.user_id,
                unit_number=unit.unit_number,
                title=unit.title,
                description=unit.description,
                estimated_hours=unit.estimated_hours,
                order_index=unit.order_index,
                topics=topic_reads,
                total_topics=unit_total,
                completed_topics=unit_completed,
                progress_percentage=unit_progress,
                created_at=unit.created_at,
                updated_at=unit.updated_at,
            )
        )

    overall_progress = round((completed_topics / total_topics * 100), 1) if total_topics > 0 else 0.0

    return SubjectRead(
        id=subject.id,
        user_id=subject.user_id,
        profile_id=subject.profile_id,
        code=subject.code,
        name=subject.name,
        credits=subject.credits,
        exam_date=subject.exam_date,
        target_grade=subject.target_grade,
        priority=subject.priority,
        difficulty=subject.difficulty,
        color=subject.color or "#6366F1",
        description=subject.description,
        syllabus_status=subject.syllabus_status,
        units=unit_reads,
        total_units=len(subject.units),
        total_topics=total_topics,
        completed_topics=completed_topics,
        progress_percentage=overall_progress,
        created_at=subject.created_at,
        updated_at=subject.updated_at,
    )


@router.get("", response_model=List[SubjectRead], summary="List all subjects for authenticated student")
def get_student_subjects(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[SubjectRead]:
    subjects = (
        db.execute(
            select(StudentSubject)
            .where(StudentSubject.user_id == current_user.id)
            .options(
                selectinload(StudentSubject.units).selectinload(SubjectUnit.topics)
            )
            .order_by(StudentSubject.code)
        )
        .scalars()
        .all()
    )

    return [_build_subject_read(s) for s in subjects]


@router.post("", response_model=SubjectRead, status_code=status.HTTP_201_CREATED, summary="Create a new subject manually")
def create_subject(
    payload: SubjectCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SubjectRead:
    # Check duplicate code for this student
    existing = db.execute(
        select(StudentSubject).where(
            StudentSubject.user_id == current_user.id,
            func.upper(StudentSubject.code) == payload.code.strip().upper(),
        )
    ).scalar_one_or_none()

    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"A subject with code '{payload.code.strip().upper()}' already exists.",
        )

    # Find student profile if exists
    profile = db.execute(
        select(StudentProfile).where(StudentProfile.user_id == current_user.id)
    ).scalar_one_or_none()

    subject = StudentSubject(
        user_id=current_user.id,
        profile_id=profile.id if profile else None,
        code=payload.code.strip().upper(),
        name=payload.name.strip(),
        credits=payload.credits,
        exam_date=payload.exam_date,
        target_grade=payload.target_grade,
        priority=payload.priority,
        difficulty=payload.difficulty,
        color=payload.color or "#6366F1",
        description=payload.description,
        syllabus_status="pending_syllabus",
    )
    db.add(subject)
    db.commit()
    db.refresh(subject)

    # Reload with relationships
    subject = db.execute(
        select(StudentSubject)
        .where(StudentSubject.id == subject.id)
        .options(selectinload(StudentSubject.units).selectinload(SubjectUnit.topics))
    ).scalar_one()

    return _build_subject_read(subject)


@router.get("/{subject_id}", response_model=SubjectRead, summary="Get subject details by ID")
def get_subject_detail(
    subject_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SubjectRead:
    subject = db.execute(
        select(StudentSubject)
        .where(StudentSubject.id == subject_id, StudentSubject.user_id == current_user.id)
        .options(selectinload(StudentSubject.units).selectinload(SubjectUnit.topics))
    ).scalar_one_or_none()

    if not subject:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found.")

    return _build_subject_read(subject)


@router.put("/{subject_id}", response_model=SubjectRead, summary="Update subject details")
def update_subject(
    subject_id: int,
    payload: SubjectUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SubjectRead:
    subject = db.execute(
        select(StudentSubject).where(
            StudentSubject.id == subject_id, StudentSubject.user_id == current_user.id
        )
    ).scalar_one_or_none()

    if not subject:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found.")

    updates = payload.model_dump(exclude_unset=True)
    if "code" in updates and updates["code"]:
        updates["code"] = updates["code"].strip().upper()

    for k, v in updates.items():
        if hasattr(subject, k):
            setattr(subject, k, v)

    db.commit()
    db.refresh(subject)

    subject = db.execute(
        select(StudentSubject)
        .where(StudentSubject.id == subject.id)
        .options(selectinload(StudentSubject.units).selectinload(SubjectUnit.topics))
    ).scalar_one()

    return _build_subject_read(subject)


@router.delete("/{subject_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete subject")
def delete_subject(
    subject_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    subject = db.execute(
        select(StudentSubject).where(
            StudentSubject.id == subject_id, StudentSubject.user_id == current_user.id
        )
    ).scalar_one_or_none()

    if not subject:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found.")

    db.delete(subject)
    db.commit()


# =====================================================================
# Unit Management Sub-routes
# =====================================================================

@router.post("/{subject_id}/units", response_model=UnitRead, status_code=status.HTTP_201_CREATED, summary="Add unit to subject")
def add_unit(
    subject_id: int,
    payload: UnitCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UnitRead:
    subject = db.execute(
        select(StudentSubject).where(
            StudentSubject.id == subject_id, StudentSubject.user_id == current_user.id
        )
    ).scalar_one_or_none()

    if not subject:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found.")

    unit = SubjectUnit(
        subject_id=subject.id,
        user_id=current_user.id,
        unit_number=payload.unit_number,
        title=payload.title.strip(),
        description=payload.description or "",
        estimated_hours=payload.estimated_hours,
        order_index=payload.order_index,
    )
    db.add(unit)
    db.commit()
    db.refresh(unit)

    return UnitRead(
        id=unit.id,
        subject_id=unit.subject_id,
        user_id=unit.user_id,
        unit_number=unit.unit_number,
        title=unit.title,
        description=unit.description,
        estimated_hours=unit.estimated_hours,
        order_index=unit.order_index,
        topics=[],
        total_topics=0,
        completed_topics=0,
        progress_percentage=0.0,
        created_at=unit.created_at,
        updated_at=unit.updated_at,
    )


@router.put("/units/{unit_id}", response_model=UnitRead, summary="Update a unit")
def update_unit(
    unit_id: int,
    payload: UnitUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UnitRead:
    unit = db.execute(
        select(SubjectUnit)
        .where(SubjectUnit.id == unit_id, SubjectUnit.user_id == current_user.id)
        .options(selectinload(SubjectUnit.topics))
    ).scalar_one_or_none()

    if not unit:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unit not found.")

    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        if hasattr(unit, k):
            setattr(unit, k, v)

    db.commit()
    db.refresh(unit)

    unit_total = len(unit.topics)
    unit_completed = sum(1 for t in unit.topics if t.is_completed)
    unit_progress = round((unit_completed / unit_total * 100), 1) if unit_total > 0 else 0.0

    return UnitRead(
        id=unit.id,
        subject_id=unit.subject_id,
        user_id=unit.user_id,
        unit_number=unit.unit_number,
        title=unit.title,
        description=unit.description,
        estimated_hours=unit.estimated_hours,
        order_index=unit.order_index,
        topics=[TopicRead.model_validate(t) for t in unit.topics],
        total_topics=unit_total,
        completed_topics=unit_completed,
        progress_percentage=unit_progress,
        created_at=unit.created_at,
        updated_at=unit.updated_at,
    )


@router.delete("/units/{unit_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a unit")
def delete_unit(
    unit_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    unit = db.execute(
        select(SubjectUnit).where(
            SubjectUnit.id == unit_id, SubjectUnit.user_id == current_user.id
        )
    ).scalar_one_or_none()

    if not unit:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unit not found.")

    db.delete(unit)
    db.commit()


# =====================================================================
# Topic Management Sub-routes
# =====================================================================

@router.post("/units/{unit_id}/topics", response_model=TopicRead, status_code=status.HTTP_201_CREATED, summary="Add topic to unit")
def add_topic(
    unit_id: int,
    payload: TopicCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TopicRead:
    unit = db.execute(
        select(SubjectUnit).where(
            SubjectUnit.id == unit_id, SubjectUnit.user_id == current_user.id
        )
    ).scalar_one_or_none()

    if not unit:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unit not found.")

    topic = SubjectTopic(
        unit_id=unit.id,
        subject_id=unit.subject_id,
        user_id=current_user.id,
        title=payload.title.strip(),
        description=payload.description or "",
        is_completed=False,
        estimated_minutes=payload.estimated_minutes,
        difficulty=payload.difficulty,
        order_index=payload.order_index,
        learning_objectives=payload.learning_objectives or [],
        marks_weightage=payload.marks_weightage,
        source_page_ref=payload.source_page_ref or "",
    )
    db.add(topic)
    db.commit()
    db.refresh(topic)

    return TopicRead.model_validate(topic)


@router.put("/topics/{topic_id}", response_model=TopicRead, summary="Update topic details")
def update_topic(
    topic_id: int,
    payload: TopicUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TopicRead:
    topic = db.execute(
        select(SubjectTopic).where(
            SubjectTopic.id == topic_id, SubjectTopic.user_id == current_user.id
        )
    ).scalar_one_or_none()

    if not topic:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found.")

    updates = payload.model_dump(exclude_unset=True)
    if "is_completed" in updates and updates["is_completed"] != topic.is_completed:
        topic.completed_at = datetime.now(timezone.utc) if updates["is_completed"] else None

    for k, v in updates.items():
        if hasattr(topic, k):
            setattr(topic, k, v)

    db.commit()
    db.refresh(topic)

    if topic.is_completed:
        from app.services.learning_evidence_service import learning_evidence_service
        learning_evidence_service.safe_emit(
            db,
            user_id=current_user.id,
            event_type="topic_completed",
            source_table="subject_topics",
            source_record_id=topic.id,
            subject_id=topic.subject_id,
            unit_id=topic.unit_id,
            topic_id=topic.id,
            dedup_suffix=str(int(topic.completed_at.timestamp())) if topic.completed_at else "",
            metadata={"difficulty": topic.difficulty, "marks_weightage": topic.marks_weightage},
        )

    return TopicRead.model_validate(topic)


@router.patch("/topics/{topic_id}/complete", response_model=TopicRead, summary="Toggle topic completion status")
def toggle_topic_completion(
    topic_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TopicRead:
    topic = db.execute(
        select(SubjectTopic).where(
            SubjectTopic.id == topic_id, SubjectTopic.user_id == current_user.id
        )
    ).scalar_one_or_none()

    if not topic:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found.")

    topic.is_completed = not topic.is_completed
    topic.completed_at = datetime.now(timezone.utc) if topic.is_completed else None

    db.commit()
    db.refresh(topic)

    if topic.is_completed:
        from app.services.learning_evidence_service import learning_evidence_service
        learning_evidence_service.safe_emit(
            db,
            user_id=current_user.id,
            event_type="topic_completed",
            source_table="subject_topics",
            source_record_id=topic.id,
            subject_id=topic.subject_id,
            unit_id=topic.unit_id,
            topic_id=topic.id,
            dedup_suffix=str(int(topic.completed_at.timestamp())) if topic.completed_at else "",
            metadata={"difficulty": topic.difficulty, "marks_weightage": topic.marks_weightage},
        )

    return TopicRead.model_validate(topic)


@router.delete("/topics/{topic_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete topic")
def delete_topic(
    topic_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    topic = db.execute(
        select(SubjectTopic).where(
            SubjectTopic.id == topic_id, SubjectTopic.user_id == current_user.id
        )
    ).scalar_one_or_none()

    if not topic:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found.")

    db.delete(topic)
    db.commit()
