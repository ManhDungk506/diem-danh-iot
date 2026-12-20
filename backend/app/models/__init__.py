from app.db.base import Base
from app.models.user import User
from app.models.class_model import ClassModel
from app.models.subject import Subject
from app.models.course_schedule import CourseSchedule
from app.models.student import Student
from app.models.card_issue import CardIssue
from app.models.camera_test import CameraTest, CameraTestPhoto
from app.models.face_profile import FaceProfile
from app.models.enrollment import Enrollment
from app.models.attendance_session import AttendanceSession
from app.models.attendance import AttendanceRecord
from app.models.device import Device
from app.models.verification_log import VerificationLog

__all__ = [
    "Base",
    "User",
    "ClassModel",
    "Subject",
    "CourseSchedule",
    "Student",
    "CardIssue",
    "CameraTest",
    "CameraTestPhoto",
    "FaceProfile",
    "Enrollment",
    "AttendanceSession",
    "AttendanceRecord",
    "Device",
    "VerificationLog"
]
