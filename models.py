from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

# 1. Kullanıcı Modeli
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(128))
    is_admin = db.Column(db.Boolean, default=False)
    is_approved = db.Column(db.Boolean, default=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

# 2. Branş Modeli
class Branch(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False, unique=True)
    teachers = db.relationship('Teacher', backref='branch_rel', lazy=True)
    courses = db.relationship('Course', backref='branch_rel', lazy=True)

# 3. Öğretmen-Sınıf İlişki Tablosu
teacher_class_association = db.Table('teacher_class_association',
    db.Column('teacher_id', db.Integer, db.ForeignKey('teacher.id'), primary_key=True),
    db.Column('class_id', db.Integer, db.ForeignKey('class.id'), primary_key=True)
)

# 4. Öğretmen Modeli
class Teacher(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    max_weekly_hours = db.Column(db.Integer, default=30)
    branch_id = db.Column(db.Integer, db.ForeignKey('branch.id'), nullable=False)
    schedules_as_primary = db.relationship('Schedule', backref='teacher_rel', lazy=True, foreign_keys='Schedule.teacher_id')
    schedules_as_secondary = db.relationship('Schedule', backref='teacher2_rel', lazy=True, foreign_keys='Schedule.teacher2_id')
    blocked_slots = db.relationship('TeacherBlockedSlot', backref='teacher', lazy=True, cascade="all, delete-orphan")
    allowed_classes = db.relationship('Class', secondary=teacher_class_association,
                                        backref=db.backref('allowed_teachers', lazy='dynamic'),
                                        lazy='dynamic')

# 5. Sınıf Modeli
class Class(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False, unique=True)
    total_hours_per_week = db.Column(db.Integer, default=40, nullable=False)
    schedules = db.relationship('Schedule', backref='class_rel', lazy=True)
    curriculum_entries = db.relationship('Curriculum', backref='class_rel', lazy=True, cascade="all, delete-orphan")

# 6. Ders Modeli
class Course(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    branch_id = db.Column(db.Integer, db.ForeignKey('branch.id'), nullable=False)
    schedules = db.relationship('Schedule', backref='course_rel', lazy=True)
    curriculum_entries = db.relationship('Curriculum', backref='course_rel', lazy=True, cascade="all, delete-orphan")

# 7. Müfredat Modeli
class Curriculum(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    class_id = db.Column(db.Integer, db.ForeignKey('class.id'), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey('course.id'), nullable=False)
    hours_per_week = db.Column(db.Integer, nullable=False) 
    requires_two_teachers = db.Column(db.Boolean, default=False, nullable=False)
    __table_args__ = (db.UniqueConstraint('class_id', 'course_id', name='_class_course_uc'),)

# 8. YENİ MODEL: Ders Saatleri (Time Slots)
class TimeSlot(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order = db.Column(db.Integer, nullable=False, unique=True) # Sıralama için (1, 2, 3...)
    name = db.Column(db.String(50), nullable=False) # Örn: "1. Saat" veya "Öğle Arası"
    start_time = db.Column(db.String(5), nullable=False) # Örn: "09:00"
    end_time = db.Column(db.String(5), nullable=False) # Örn: "09:40"
    is_lesson_slot = db.Column(db.Boolean, default=True, nullable=False) # Bu saate ders atanabilir mi?
    
    schedules = db.relationship('Schedule', backref='timeslot_rel', lazy=True, foreign_keys='Schedule.timeslot_id')
    blocked_slots = db.relationship('TeacherBlockedSlot', backref='timeslot_rel', lazy=True, foreign_keys='TeacherBlockedSlot.timeslot_id')

# 9. Ders Dağıtım Modeli (Program)
class Schedule(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    class_id = db.Column(db.Integer, db.ForeignKey('class.id'), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey('course.id'), nullable=False)
    day = db.Column(db.String(10), nullable=False) 
    # GÜNCELLENDİ: 'hour' (saat) artık 'timeslot_id' (ders saati ID'si) oldu
    timeslot_id = db.Column(db.Integer, db.ForeignKey('time_slot.id'), nullable=False)
    
    is_double_hour = db.Column(db.Boolean, default=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey('teacher.id'), nullable=False)
    teacher2_id = db.Column(db.Integer, db.ForeignKey('teacher.id'), nullable=True) 

# 10. Öğretmen Yasaklı Saatleri Modeli
class TeacherBlockedSlot(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey('teacher.id'), nullable=False)
    day = db.Column(db.String(20), nullable=False)
    # GÜNCELLENDİ: 'hour' (saat) artık 'timeslot_id' (ders saati ID'si) oldu
    timeslot_id = db.Column(db.Integer, db.ForeignKey('time_slot.id'), nullable=False)