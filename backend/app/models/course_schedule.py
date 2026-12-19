from sqlalchemy import Column, Date, ForeignKey, Integer, String, Time
from sqlalchemy.orm import relationship

from app.db.base import Base


class CourseSchedule(Base):
    """Một khung giờ lặp hằng tuần của một lớp học phần."""
    __tablename__ = "course_schedules"

    id = Column(Integer, primary_key=True)
    semester = Column(String(10), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=False)
    class_id = Column(Integer, ForeignKey("classes.id"), nullable=False)
    lecturer_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    first_week = Column(Date, nullable=False)
    last_week = Column(Date, nullable=False)
    weekday = Column(Integer, nullable=False)
    start_at = Column(Time, nullable=False)
    end_at = Column(Time, nullable=False)

    subject = relationship("Subject")
    class_obj = relationship("ClassModel")
    lecturer = relationship("User")
