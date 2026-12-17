"""
Database Base Module.
Defines SQLAlchemy 2.0 DeclarativeBase.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """
    Base class for all SQLAlchemy declarative models.
    """
    pass
