from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.db.database import get_db
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.student import Student
from app.models.subject import Subject
from app.models.class_model import ClassModel
from app.models.user import User
from app.schemas.class_schema import CourseCreate, CourseResponse, CourseEnrollRequest
from app.schemas.student import StudentResponse
from app.api.deps import require_admin, require_staff

router = APIRouter(prefix="/courses", tags=["Courses"])


def _serialize_course(c: Course, db: Session) -> dict:
    enrolled_count = db.query(Enrollment).filter(Enrollment.course_id == c.id).count()
    return {
        "id": c.id,
        "course_code": c.course_code,
        "course_name": c.course_name,
        "subject_id": c.subject_id,
        "subject_code": c.subject.subject_code if c.subject else None,
        "subject_name": c.subject.subject_name if c.subject else None,
        "class_id": c.class_id,
        "class_code": c.class_obj.class_code if c.class_obj else None,
        "class_name": c.class_obj.class_name if c.class_obj else None,
        "lecturer_id": c.lecturer_id,
        "lecturer_name": c.lecturer.full_name if c.lecturer else None,
        "semester": c.semester,
        "status": c.status,
        "enrolled_count": enrolled_count,
        "created_at": c.created_at,
    }


@router.get("", response_model=List[CourseResponse])
def get_courses(db: Session = Depends(get_db), current_user: User = Depends(require_staff)):
    """Lấy danh sách các lớp học phần (Course Sections)."""
    query = db.query(Course)
    if current_user.role == "lecturer":
        query = query.filter(Course.lecturer_id == current_user.id)
    courses = query.order_by(Course.id.desc()).all()
    return [_serialize_course(c, db) for c in courses]


@router.post("", response_model=CourseResponse)
def create_course(
    course_in: CourseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Tạo mới lớp học phần."""
    existing = db.query(Course).filter(Course.course_code == course_in.course_code).first()
    if existing:
        raise HTTPException(status_code=400, detail="Mã lớp học phần đã tồn tại.")

    subj = db.query(Subject).filter(Subject.id == course_in.subject_id).first()
    if not subj:
        raise HTTPException(status_code=404, detail="Không tìm thấy môn học.")

    lecturer = db.get(User, course_in.lecturer_id) if course_in.lecturer_id else None
    if not lecturer or lecturer.role != "lecturer" or not lecturer.is_active:
        raise HTTPException(422, detail="Chọn giảng viên đang hoạt động.")
    if course_in.class_id and not db.get(ClassModel, course_in.class_id):
        raise HTTPException(404, detail="Không tìm thấy lớp sinh hoạt.")

    new_course = Course(
        course_code=course_in.course_code.strip(),
        course_name=course_in.course_name.strip(),
        subject_id=course_in.subject_id,
        class_id=course_in.class_id,
        lecturer_id=lecturer.id,
        semester=course_in.semester,
        status=course_in.status,
    )
    db.add(new_course)
    db.commit()
    db.refresh(new_course)
    return _serialize_course(new_course, db)


@router.get("/{course_id}/students", response_model=List[StudentResponse])
def get_course_students(course_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_staff)):
    """Lấy danh sách sinh viên đã đăng ký lớp học phần."""
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course or (current_user.role == "lecturer" and course.lecturer_id != current_user.id):
        raise HTTPException(status_code=404, detail="Không tìm thấy lớp học phần.")

    enrollments = db.query(Enrollment).filter(Enrollment.course_id == course_id).all()
    result = []
    for e in enrollments:
        s = e.student
        if not s:
            continue
        result.append({
            "id": s.id,
            "mssv": s.mssv,
            "full_name": s.full_name,
            "email": s.email,
            "class_id": s.class_id,
            "class_code": s.student_class.class_code if s.student_class else None,
            "class_name": s.student_class.class_name if s.student_class else None,
            "status": s.status,
            "created_at": s.created_at,
            "has_face_registered": s.face_profile is not None and s.face_profile.registration_status == "active",
        })
    return result


@router.post("/{course_id}/enroll")
def enroll_students(
    course_id: int,
    payload: CourseEnrollRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Đăng ký danh sách sinh viên vào lớp học phần."""
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Không tìm thấy lớp học phần.")

    added = 0
    for st_id in dict.fromkeys(payload.student_ids):
        st = db.query(Student).filter(Student.id == st_id).first()
        if not st:
            continue
        existing = (
            db.query(Enrollment)
            .filter(Enrollment.student_id == st.id, Enrollment.course_id == course.id)
            .first()
        )
        if existing:
            continue
        # Kiểm tra xem có bản ghi legacy theo (student_id, class_id, subject_id) chưa
        legacy = (
            db.query(Enrollment)
            .filter(
                Enrollment.student_id == st.id,
                Enrollment.course_id.is_(None),
                Enrollment.class_id == st.class_id,
                Enrollment.subject_id == course.subject_id,
            )
            .first()
        )
        if legacy:
            legacy.course_id = course.id
        else:
            db.add(
                Enrollment(
                    student_id=st.id,
                    course_id=course.id,
                    class_id=st.class_id,
                    subject_id=course.subject_id,
                )
            )
        added += 1

    db.commit()
    return {"message": f"Đã đăng ký {added} sinh viên vào học phần {course.course_code}.", "added": added}


@router.delete("/{course_id}/enroll/{student_id}")
def unenroll_student(
    course_id: int,
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Xóa sinh viên khỏi lớp học phần."""
    enr = (
        db.query(Enrollment)
        .filter(Enrollment.course_id == course_id, Enrollment.student_id == student_id)
        .first()
    )
    if not enr:
        raise HTTPException(status_code=404, detail="Sinh viên chưa đăng ký học phần này.")
    db.delete(enr)
    db.commit()
    return {"message": "Đã xóa sinh viên khỏi lớp học phần."}


@router.put("/{course_id}", response_model=CourseResponse)
def update_course(course_id: int, payload: CourseCreate, db: Session = Depends(get_db),
                  actor: User = Depends(require_admin)):
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(404, detail="Không tìm thấy lớp học phần.")
    lecturer = db.get(User, payload.lecturer_id) if payload.lecturer_id else None
    if not lecturer or lecturer.role != "lecturer" or not lecturer.is_active:
        raise HTTPException(422, detail="Chọn giảng viên đang hoạt động.")
    if not db.get(Subject, payload.subject_id) or (payload.class_id and not db.get(ClassModel, payload.class_id)):
        raise HTTPException(404, detail="Không tìm thấy môn học hoặc lớp sinh hoạt.")
    from app.models.attendance_session import AttendanceSession
    if course.subject_id != payload.subject_id and db.query(AttendanceSession.id).filter_by(course_id=course.id).first():
        raise HTTPException(409, detail="Học phần đã có buổi học. Hãy tạo lớp học phần khác để đổi môn học.")
    for key, value in payload.model_dump().items():
        setattr(course, key, value)
    db.commit()
    return _serialize_course(course, db)
