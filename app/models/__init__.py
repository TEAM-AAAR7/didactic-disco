from app.models.user import User
from app.models.attendance import AttendanceSession, AttendanceRecord
from app.models.assessment import Assessment, Mark
from app.models.announcement import Announcement, AnnouncementRead, PersonalAnnouncementArchive
from app.models.schedule import ScheduleEvent
from app.models.study import StudyGoal, StudyTask
from app.models.qr import QrWindow, QrToken
from app.models.messaging import MessageGroup, GroupMember, Message, DirectConversationPreference
from app.models.academic import(
    Department, ClassGroup, Subject, Student, TeachingAssignment,
)
from app.models.registration import RegistrationRequest

from app.models.student_assignment import StudentAssignment, AssignmentSubmission
from app.models.preference import UserPreference