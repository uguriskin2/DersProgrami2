from flask import Flask, render_template, redirect, url_for, flash, request
from flask_login import LoginManager, current_user, login_user, logout_user, login_required
from werkzeug.security import generate_password_hash
from functools import wraps 
import os
import random

# --- A. Uygulama ve DB Başlatma ---

app = Flask(__name__)
app.config['SECRET_KEY'] = 'sizin_cok_gizli_anahtarınız' 
basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'timetable.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

from models import db, User 
db.init_app(app) 

login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = "Bu sayfaya erişmek için giriş yapmalısınız."

# GÜNCELLENDİ: TimeSlot ve TimeSlotForm eklendi
from models import (Branch, Teacher, Class, Course, Schedule, 
                    Curriculum, TeacherBlockedSlot, TimeSlot)
from forms import (LoginForm, RegistrationForm, BranchForm, TeacherForm, 
                   ClassForm, CourseForm, CurriculumForm, CopyCurriculumForm, 
                   TimeSlotForm)


# --- B. Yardımcı Fonksiyonlar ---

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash('Bu işlemi yapmak için yönetici yetkisine sahip olmanız gerekmektedir.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

# Formlar için dinamik seçenek listeleri
def get_branch_choices():
    choices = [(0, '--- Branş Seçiniz ---')]
    choices.extend([(b.id, b.name) for b in Branch.query.order_by('name').all()])
    return choices

def get_class_choices(exclude_default=False):
    choices = []
    if not exclude_default:
        choices.append((0, '--- Sınıf Seçiniz ---'))
    choices.extend([(c.id, c.name) for c in Class.query.order_by('name').all()])
    return choices

def get_course_choices():
    choices = [(0, '--- Ders Seçiniz ---')]
    courses = db.session.query(Course, Branch).join(Branch).order_by(Branch.name, Course.name).all()
    choices.extend([(c.id, f"{b.name} - {c.name}") for c, b in courses])
    return choices

# --- C. Rotalar (Kullanıcı Yönetimi) ---
@app.route('/')
def index():
    if current_user.is_authenticated:
        if current_user.is_admin:
            return redirect(url_for('admin_panel'))
        else:
             return redirect(url_for('report_selection')) 
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user and user.check_password(form.password.data):
            if user.is_approved:
                login_user(user)
                flash('Başarıyla giriş yapıldı.', 'success')
                next_page = request.args.get('next')
                return redirect(next_page) if next_page else redirect(url_for('index'))
            else:
                flash('Girişiniz admin onayı bekliyor.', 'warning')
        else:
            flash('Giriş başarısız. Lütfen kullanıcı adı ve parolanızı kontrol edin.', 'danger')
    return render_template('login.html', form=form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Başarıyla çıkış yaptınız.', 'success')
    return redirect(url_for('index'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    form = RegistrationForm()
    if form.validate_on_submit():
        if User.query.filter_by(username=form.username.data).first():
            flash('Bu kullanıcı adı zaten alınmış. Lütfen başka bir tane seçin.', 'danger')
            return render_template('register.html', form=form)

        user = User(username=form.username.data, is_approved=False)
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash('Kayıt işleminiz başarılı. Yönetici onayı beklemektedir.', 'warning')
        return redirect(url_for('login'))
        
    return render_template('register.html', form=form)

# --- D. Rotalar (Admin ve Onay İşlemleri) ---
@app.route('/admin_panel')
@login_required
@admin_required
def admin_panel():
    unapproved_users = User.query.filter_by(is_approved=False, is_admin=False).all()
    all_users = User.query.order_by(User.is_approved.asc(), User.is_admin.desc()).all()
    return render_template('admin_panel.html', 
                           unapproved_users=unapproved_users, 
                           all_users=all_users)

@app.route('/approve_user/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def approve_user(user_id):
    user = db.session.get(User, user_id)
    if not user: return redirect(url_for('admin_panel'))
    if not user.is_approved:
        user.is_approved = True
        db.session.commit()
        flash(f'Kullanıcı **{user.username}** başarıyla onaylandı.', 'success')
    return redirect(url_for('admin_panel'))

@app.route('/delete_user/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def delete_user(user_id):
    user = db.session.get(User, user_id)
    if not user: return redirect(url_for('admin_panel'))
    if user.is_admin and user.id == current_user.id:
        flash('Kendi yönetici hesabınızı silemezsiniz.', 'danger')
        return redirect(url_for('admin_panel'))
    db.session.delete(user)
    db.session.commit()
    flash(f'Kullanıcı **{user.username}** sistemden başarıyla silindi.', 'warning')
    return redirect(url_for('admin_panel'))

# --- E. Rotalar (Branş CRUD) ---
@app.route('/branches')
@login_required
@admin_required
def branch_list():
    branches = Branch.query.order_by(Branch.name).all()
    return render_template('branch_list.html', branches=branches)

@app.route('/add_branch', methods=['GET', 'POST'])
@login_required
@admin_required
def add_branch():
    form = BranchForm()
    if form.validate_on_submit():
        try:
            new_branch = Branch(name=form.name.data)
            db.session.add(new_branch)
            db.session.commit()
            flash(f'"{new_branch.name}" branşı başarıyla eklendi.', 'success')
            return redirect(url_for('branch_list'))
        except Exception:
            db.session.rollback()
            flash('Bu branş adı zaten mevcut.', 'danger')
    return render_template('add_edit_branch.html', form=form, title='Yeni Branş Ekle')

@app.route('/edit_branch/<int:branch_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_branch(branch_id):
    branch = db.session.get(Branch, branch_id)
    if not branch: return redirect(url_for('branch_list'))
    form = BranchForm(obj=branch)
    if form.validate_on_submit():
        try:
            branch.name = form.name.data
            db.session.commit()
            flash(f'"{branch.name}" branşı başarıyla güncellendi.', 'success')
            return redirect(url_for('branch_list'))
        except Exception:
            db.session.rollback()
            flash('Bu branş adı zaten mevcut.', 'danger')
    return render_template('add_edit_branch.html', form=form, title='Branş Düzenle')

@app.route('/delete_branch/<int:branch_id>', methods=['POST'])
@login_required
@admin_required
def delete_branch(branch_id):
    branch = db.session.get(Branch, branch_id)
    if not branch: return redirect(url_for('branch_list'))
    if branch.teachers or branch.courses:
        flash(f'"{branch.name}" branşı silinemez! Bu branşa kayıtlı öğretmenler veya dersler var.', 'danger')
        return redirect(url_for('branch_list'))
    try:
        db.session.delete(branch)
        db.session.commit()
        flash(f'"{branch.name}" branşı başarıyla silindi.', 'info')
    except Exception as e:
        db.session.rollback()
        flash(f'Silme işlemi başarısız: {e}', 'danger')
    return redirect(url_for('branch_list'))

# --- F. Rotalar (Öğretmen CRUD) ---
@app.route('/teacher_list')
@login_required
def teacher_list():
    teachers = Teacher.query.join(Branch).order_by(Teacher.name).all()
    return render_template('teacher_list.html', teachers=teachers)

@app.route('/add_teacher', methods=['GET', 'POST'])
@login_required
def add_teacher():
    form = TeacherForm()
    form.branch_id.choices = get_branch_choices()
    form.allowed_classes.choices = get_class_choices(exclude_default=True)
    
    if form.validate_on_submit():
        if form.branch_id.data == 0: 
            flash('Lütfen geçerli bir branş seçin.', 'danger')
            return render_template('add_edit_teacher.html', form=form, title='Öğretmen Ekle')
        
        new_teacher = Teacher(
            name=form.name.data,
            max_weekly_hours=form.max_weekly_hours.data,
            branch_id=form.branch_id.data
        )
        
        selected_classes = Class.query.filter(Class.id.in_(form.allowed_classes.data)).all()
        new_teacher.allowed_classes = selected_classes
        
        db.session.add(new_teacher)
        db.session.commit()
        flash(f'{new_teacher.name} eklendi.', 'success')
        return redirect(url_for('teacher_list'))
    return render_template('add_edit_teacher.html', form=form, title='Öğretmen Ekle')

@app.route('/edit_teacher/<int:teacher_id>', methods=['GET', 'POST'])
@login_required
def edit_teacher(teacher_id):
    teacher = db.session.get(Teacher, teacher_id)
    if not teacher: return redirect(url_for('teacher_list'))
    form = TeacherForm(obj=teacher)
    form.branch_id.choices = get_branch_choices()
    form.allowed_classes.choices = get_class_choices(exclude_default=True)
    
    if form.validate_on_submit():
        if form.branch_id.data == 0:
            flash('Lütfen geçerli bir branş seçin.', 'danger')
            return render_template('add_edit_teacher.html', form=form, title='Öğretmen Düzenle')
        
        teacher.name = form.name.data
        teacher.max_weekly_hours = form.max_weekly_hours.data
        teacher.branch_id = form.branch_id.data
        
        selected_classes = Class.query.filter(Class.id.in_(form.allowed_classes.data)).all()
        teacher.allowed_classes = selected_classes
        
        db.session.commit()
        flash(f'{teacher.name} güncellendi.', 'success')
        return redirect(url_for('teacher_list'))
    
    if request.method == 'GET':
        form.branch_id.data = teacher.branch_id
        form.allowed_classes.data = [c.id for c in teacher.allowed_classes]
        
    return render_template('add_edit_teacher.html', form=form, title='Öğretmen Düzenle')

@app.route('/delete_teacher/<int:teacher_id>', methods=['POST'])
@login_required
@admin_required
def delete_teacher(teacher_id):
    teacher = db.session.get(Teacher, teacher_id)
    if not teacher: return redirect(url_for('teacher_list'))
    
    schedules_count = Schedule.query.filter(
        (Schedule.teacher_id == teacher_id) | (Schedule.teacher2_id == teacher_id)
    ).count()
    if schedules_count > 0:
        flash(f'"{teacher.name}" silinemez! Bu öğretmene ait atanmış ders programı var.', 'danger')
        return redirect(url_for('teacher_list'))
    try:
        db.session.delete(teacher)
        db.session.commit()
        flash(f'{teacher.name} başarıyla silindi.', 'info')
    except Exception as e:
        db.session.rollback()
        flash(f'Silme işlemi başarısız: {e}', 'danger')
    return redirect(url_for('teacher_list'))

# GÜNCELLENDİ: Öğretmen Müsaitlik (Yasaklı Saat) Ayarlama Rotası
@app.route('/teacher_availability/<int:teacher_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_teacher_availability(teacher_id):
    teacher = db.session.get(Teacher, teacher_id)
    if not teacher: return redirect(url_for('teacher_list'))

    sorted_days = ['Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma']
    # Artık saatleri (1-8) değil, TimeSlot nesnelerini veritabanından çekiyoruz
    timeslots = TimeSlot.query.order_by(TimeSlot.order).all()

    if request.method == 'POST':
        TeacherBlockedSlot.query.filter_by(teacher_id=teacher_id).delete()
        blocked_slots_data = request.form.getlist('blocked_slots') # 'day-timeslot_id' formatında
        
        for slot in blocked_slots_data:
            try:
                day, timeslot_id_str = slot.split('-')
                timeslot_id = int(timeslot_id_str)
                if db.session.get(TimeSlot, timeslot_id): # TimeSlot ID'si geçerli mi?
                    new_blocked = TeacherBlockedSlot(
                        teacher_id=teacher_id, day=day, timeslot_id=timeslot_id
                    )
                    db.session.add(new_blocked)
            except ValueError:
                pass # Hatalı formatı yoksay
        
        db.session.commit()
        flash(f'"{teacher.name}" için yasaklı saatler güncellendi.', 'success')
        return redirect(url_for('teacher_list'))

    blocked_slots = TeacherBlockedSlot.query.filter_by(teacher_id=teacher_id).all()
    # Şablonun hızlıca kontrol edebilmesi için 'day-timeslot_id' formatında set oluştur
    blocked_set = {f"{slot.day}-{slot.timeslot_id}" for slot in blocked_slots}
    
    return render_template('edit_teacher_availability.html', 
                           teacher=teacher, 
                           blocked_set=blocked_set,
                           days=sorted_days, 
                           timeslots=timeslots) # 'hours' yerine 'timeslots' gönder

# --- G. Rotalar (Sınıf CRUD) ---
@app.route('/class_list')
@login_required
def class_list():
    classes = Class.query.order_by(Class.name).all()
    return render_template('class_list.html', classes=classes)

@app.route('/add_class', methods=['GET', 'POST'])
@login_required
def add_class():
    form = ClassForm()
    if form.validate_on_submit():
        try:
            new_class = Class(name=form.name.data, total_hours_per_week=form.total_hours_per_week.data)
            db.session.add(new_class)
            db.session.commit()
            flash(f'"{new_class.name}" adlı sınıf başarıyla eklendi.', 'success')
            return redirect(url_for('class_list'))
        except Exception:
            db.session.rollback()
            flash('Bu sınıf adı zaten mevcut.', 'danger')
    return render_template('add_edit_class.html', form=form, title='Sınıf Ekle')

@app.route('/edit_class/<int:class_id>', methods=['GET', 'POST'])
@login_required
def edit_class(class_id):
    class_to_edit = db.session.get(Class, class_id)
    if not class_to_edit: return redirect(url_for('class_list'))
    form = ClassForm(obj=class_to_edit) 
    if form.validate_on_submit():
        try:
            class_to_edit.name = form.name.data
            class_to_edit.total_hours_per_week = form.total_hours_per_week.data
            db.session.commit()
            flash(f'"{class_to_edit.name}" sınıfı başarıyla güncellendi.', 'success')
            return redirect(url_for('class_list'))
        except Exception:
            db.session.rollback()
            flash('Bu sınıf adı zaten mevcut.', 'danger')
    return render_template('add_edit_class.html', form=form, title='Sınıf Düzenle')

@app.route('/delete_class/<int:class_id>', methods=['POST'])
@login_required
@admin_required
def delete_class(class_id):
    class_to_delete = db.session.get(Class, class_id)
    if not class_to_delete: return redirect(url_for('class_list'))
    if class_to_delete.schedules or class_to_delete.curriculum_entries:
        flash(f'"{class_to_delete.name}" silinemez! Bu sınıfa ait atanmış ders programı veya müfredat var.', 'danger')
        return redirect(url_for('class_list'))
    try:
        db.session.delete(class_to_delete)
        db.session.commit()
        flash(f'"{class_to_delete.name}" sınıfı başarıyla silindi.', 'info')
    except Exception as e:
        db.session.rollback()
        flash(f'Silme işlemi başarısız: {e}', 'danger')
    return redirect(url_for('class_list'))

# --- H. Rotalar (Ders CRUD) ---
@app.route('/course_list')
@login_required
def course_list():
    courses = Course.query.join(Branch).order_by(Course.name).all()
    return render_template('course_list.html', courses=courses)

@app.route('/add_course', methods=['GET', 'POST'])
@login_required
def add_course():
    form = CourseForm()
    form.branch_id.choices = get_branch_choices()
    
    if form.validate_on_submit():
        if form.branch_id.data == 0:
            flash('Lütfen geçerli bir branş seçin.', 'danger')
            return render_template('add_edit_course.html', form=form, title='Ders Ekle')
            
        new_course = Course(
            name=form.name.data, 
            branch_id=form.branch_id.data
        )
        db.session.add(new_course)
        db.session.commit()
        flash(f'"{new_course.name}" dersi başarıyla eklendi.', 'success')
        return redirect(url_for('course_list'))
    return render_template('add_edit_course.html', form=form, title='Ders Ekle')

@app.route('/edit_course/<int:course_id>', methods=['GET', 'POST'])
@login_required
def edit_course(course_id):
    course = db.session.get(Course, course_id)
    if not course: return redirect(url_for('course_list'))
    form = CourseForm(obj=course)
    form.branch_id.choices = get_branch_choices()
    
    if form.validate_on_submit():
        if form.branch_id.data == 0:
            flash('Lütfen geçerli bir branş seçin.', 'danger')
            return render_template('add_edit_course.html', form=form, title='Ders Düzenle')
            
        course.name = form.name.data
        course.branch_id = form.branch_id.data
        db.session.commit()
        flash(f'"{course.name}" dersi başarıyla güncellendi.', 'success')
        return redirect(url_for('course_list'))
        
    if request.method == 'GET':
        form.branch_id.data = course.branch_id
        
    return render_template('add_edit_course.html', form=form, title='Ders Düzenle')

@app.route('/delete_course/<int:course_id>', methods=['POST'])
@login_required
@admin_required
def delete_course(course_id):
    course = db.session.get(Course, course_id)
    if not course: return redirect(url_for('course_list'))
    if course.schedules or course.curriculum_entries:
        flash(f'"{course.name}" silinemez! Bu derse ait atanmış ders programı veya müfredat var.', 'danger')
        return redirect(url_for('course_list'))
    try:
        db.session.delete(course)
        db.session.commit()
        flash(f'"{course.name}" dersi başarıyla silindi.', 'info')
    except Exception as e:
        db.session.rollback()
        flash(f'Silme işlemi başarısız: {e}', 'danger')
    return redirect(url_for('course_list'))

# --- I. Rotalar (Müfredat CRUD) ---
@app.route('/curriculum')
@login_required
@admin_required
def curriculum_list():
    entries = Curriculum.query.join(Class).join(Course).join(Branch).order_by(Class.name, Course.name).all()
    return render_template('curriculum_list.html', entries=entries)

@app.route('/add_curriculum', methods=['GET', 'POST'])
@login_required
@admin_required
def add_curriculum():
    form = CurriculumForm()
    form.class_id.choices = get_class_choices()
    form.course_id.choices = get_course_choices()
    
    if form.validate_on_submit():
        if form.class_id.data == 0 or form.course_id.data == 0:
            flash('Lütfen geçerli bir Sınıf ve Ders seçin.', 'danger')
            return render_template('add_edit_curriculum.html', form=form, title='Müfredata Ekle')
        
        try:
            entry = Curriculum(
                class_id=form.class_id.data,
                course_id=form.course_id.data,
                hours_per_week=form.hours_per_week.data,
                requires_two_teachers=form.requires_two_teachers.data 
            )
            db.session.add(entry)
            db.session.commit()
            flash(f'Müfredat kaydı eklendi.', 'success')
            return redirect(url_for('curriculum_list'))
        except Exception:
            db.session.rollback()
            flash('Bu ders bu sınıf için zaten tanımlanmış.', 'danger')
            
    return render_template('add_edit_curriculum.html', form=form, title='Müfredata Ekle')

@app.route('/edit_curriculum/<int:entry_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_curriculum(entry_id):
    entry = db.session.get(Curriculum, entry_id)
    if not entry: return redirect(url_for('curriculum_list'))
    form = CurriculumForm(obj=entry)
    form.class_id.choices = get_class_choices()
    form.course_id.choices = get_course_choices()
    
    if form.validate_on_submit():
        if form.class_id.data == 0 or form.course_id.data == 0:
            flash('Lütfen geçerli bir Sınıf ve Ders seçin.', 'danger')
            return render_template('add_edit_curriculum.html', form=form, title='Müfredatı Düzenle')
        
        try:
            entry.class_id = form.class_id.data
            entry.course_id = form.course_id.data
            entry.hours_per_week = form.hours_per_week.data
            entry.requires_two_teachers = form.requires_two_teachers.data 
            db.session.commit()
            flash(f'Müfredat kaydı güncellendi.', 'success')
            return redirect(url_for('curriculum_list'))
        except Exception:
            db.session.rollback()
            flash('Bu ders bu sınıf için zaten tanımlanmış.', 'danger')
    
    if request.method == 'GET':
        form.class_id.data = entry.class_id
        form.course_id.data = entry.course_id
        
    return render_template('add_edit_curriculum.html', form=form, title='Müfredatı Düzenle')

@app.route('/delete_curriculum/<int:entry_id>', methods=['POST'])
@login_required
@admin_required
def delete_curriculum(entry_id):
    entry = db.session.get(Curriculum, entry_id)
    if not entry: return redirect(url_for('curriculum_list'))
    try:
        db.session.delete(entry)
        db.session.commit()
        flash('Müfredat kaydı silindi.', 'info')
    except Exception as e:
        db.session.rollback()
        flash(f'Silme işlemi başarısız: {e}', 'danger')
    return redirect(url_for('curriculum_list'))

@app.route('/curriculum/copy', methods=['GET', 'POST'])
@login_required
@admin_required
def copy_curriculum():
    form = CopyCurriculumForm()
    form.source_class_id.choices = get_class_choices() 
    form.target_class_ids.choices = get_class_choices(exclude_default=True) 

    if form.validate_on_submit():
        source_id = form.source_class_id.data
        target_ids = form.target_class_ids.data

        if source_id == 0:
            flash('Lütfen geçerli bir Kaynak Sınıf seçin.', 'danger')
            return render_template('copy_curriculum.html', form=form, title='Müfredat Kopyala')

        source_entries = Curriculum.query.filter_by(class_id=source_id).all()
        
        if not source_entries:
            flash(f'Kaynak sınıfın (ID: {source_id}) kopyalanacak müfredat verisi bulunamadı.', 'warning')
            return redirect(url_for('copy_curriculum'))

        copied_count = 0
        target_class_names = []
        
        for target_id in target_ids:
            if target_id == source_id:
                continue
                
            target_class = db.session.get(Class, target_id)
            if not target_class:
                continue
            
            target_class_names.append(f"<b>{target_class.name}</b>")

            Curriculum.query.filter_by(class_id=target_id).delete()
            
            for entry in source_entries:
                new_entry = Curriculum(
                    class_id=target_id,
                    course_id=entry.course_id,
                    hours_per_week=entry.hours_per_week,
                    requires_two_teachers=entry.requires_two_teachers
                )
                db.session.add(new_entry)
                copied_count += 1
        
        try:
            db.session.commit()
            flash(f'Müfredat, {", ".join(target_class_names)} sınıflarına başarıyla kopyalandı (Toplam {copied_count} kayıt).', 'success')
            return redirect(url_for('curriculum_list'))
        except Exception as e:
            db.session.rollback()
            flash(f'Kopyalama sırasında bir hata oluştu: {e}', 'danger')

    return render_template('copy_curriculum.html', form=form, title='Müfredat Kopyala')

# --- J. YENİ ROTALAR (Ders Saati CRUD) ---

@app.route('/timeslots')
@login_required
@admin_required
def timeslot_list():
    timeslots = TimeSlot.query.order_by(TimeSlot.order).all()
    return render_template('timeslot_list.html', timeslots=timeslots)

@app.route('/add_timeslot', methods=['GET', 'POST'])
@login_required
@admin_required
def add_timeslot():
    form = TimeSlotForm()
    if form.validate_on_submit():
        try:
            new_slot = TimeSlot(
                order=form.order.data,
                name=form.name.data,
                start_time=form.start_time.data,
                end_time=form.end_time.data,
                is_lesson_slot=form.is_lesson_slot.data
            )
            db.session.add(new_slot)
            db.session.commit()
            flash(f'"{new_slot.name}" başarıyla eklendi.', 'success')
            return redirect(url_for('timeslot_list'))
        except Exception as e:
            db.session.rollback()
            flash(f'Bu Sıra No ({form.order.data}) zaten kullanılıyor. Hata: {e}', 'danger')
    return render_template('add_edit_timeslot.html', form=form, title='Yeni Ders Saati Ekle')

@app.route('/edit_timeslot/<int:timeslot_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_timeslot(timeslot_id):
    slot = db.session.get(TimeSlot, timeslot_id)
    if not slot: return redirect(url_for('timeslot_list'))
    form = TimeSlotForm(obj=slot)
    
    if form.validate_on_submit():
        try:
            slot.order = form.order.data
            slot.name = form.name.data
            slot.start_time = form.start_time.data
            slot.end_time = form.end_time.data
            slot.is_lesson_slot = form.is_lesson_slot.data
            db.session.commit()
            flash(f'"{slot.name}" başarıyla güncellendi.', 'success')
            return redirect(url_for('timeslot_list'))
        except Exception as e:
            db.session.rollback()
            flash(f'Bu Sıra No ({form.order.data}) zaten kullanılıyor. Hata: {e}', 'danger')
            
    return render_template('add_edit_timeslot.html', form=form, title='Ders Saatini Düzenle')

@app.route('/delete_timeslot/<int:timeslot_id>', methods=['POST'])
@login_required
@admin_required
def delete_timeslot(timeslot_id):
    slot = db.session.get(TimeSlot, timeslot_id)
    if not slot: return redirect(url_for('timeslot_list'))
    
    if slot.schedules or slot.blocked_slots:
        flash(f'"{slot.name}" silinemez! Bu ders saatine ait atanmış ders programı veya öğretmen yasağı var.', 'danger')
        return redirect(url_for('timeslot_list'))
        
    try:
        db.session.delete(slot)
        db.session.commit()
        flash(f'"{slot.name}" başarıyla silindi.', 'info')
    except Exception as e:
        db.session.rollback()
        flash(f'Silme işlemi başarısız: {e}', 'danger')
    return redirect(url_for('timeslot_list'))


# --- K. Algoritma ve Raporlama (Dinamik Saatlere Göre) ---

DAYS = ['Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma']

@app.route('/reset_schedule', methods=['POST'])
@login_required
@admin_required
def reset_schedule():
    try:
        Schedule.query.delete()
        db.session.commit()
        flash("Tüm ders programı kayıtları başarıyla sıfırlandı.", 'success')
    except Exception as e:
        db.session.rollback()
        flash(f"Program sıfırlanırken hata oluştu: {e}", 'danger')
    return redirect(url_for('admin_panel'))

# GÜNCELLENMİŞ ALGORİTMA: Dinamik Saatler (TimeSlots)
@app.route('/run_distribution')
@login_required
@admin_required 
def run_distribution():
    
    # --- 1. ÖN TEMİZLİK ---
    try:
        Schedule.query.delete()
        db.session.commit()
        flash('Mevcut program temizlendi. Yeni dağıtım başlıyor.', 'info')
    except Exception as e:
        flash(f'Program temizlenirken hata oluştu: {e}', 'danger')
        return redirect(url_for('admin_panel'))

    # --- 2. VERİLERİ HAZIRLAMA ---
    all_classes = {c.id: c for c in Class.query.all()}
    all_teachers = Teacher.query.all()
    all_lesson_slots = TimeSlot.query.filter_by(is_lesson_slot=True).order_by(TimeSlot.order).all()
    
    if not all_lesson_slots:
        flash("<b>HATA:</b> Hiç 'Ders Atanabilir Saat' (is_lesson_slot=True) tanımlanmamış. Lütfen Yönetim -> Ders Saatleri bölümünden saatleri ekleyin.", 'danger')
        return redirect(url_for('admin_panel'))
        
    ordered_slot_ids = [slot.id for slot in all_lesson_slots]
    
    next_slot_id_map = {ordered_slot_ids[i]: ordered_slot_ids[i+1] for i in range(len(ordered_slot_ids) - 1)}
    next_slot_id_map[ordered_slot_ids[-1]] = None 
    
    lessons_to_assign = []
    for entry in Curriculum.query.all():
        course = db.session.get(Course, entry.course_id)
        if not course or entry.class_id not in all_classes:
            flash(f"<b>Hata:</b> Müfredat ID {entry.id} geçersiz. Lütfen müfredatı kontrol edin.", 'danger')
            continue
            
        lessons_to_assign.append({
            'curriculum_id': entry.id,
            'class_id': entry.class_id,
            'class_name': all_classes[entry.class_id].name,
            'course_id': entry.course_id,
            'course_name': course.name,
            'branch_id': course.branch_id,
            'hours_left': entry.hours_per_week,
            'requires_two_teachers': entry.requires_two_teachers
        })

    teacher_hours_map = {teacher.id: 0 for teacher in all_teachers}
    teachers_by_branch = {}
    teacher_allowed_classes_map = {} 
    for teacher in all_teachers:
        if teacher.branch_id not in teachers_by_branch:
            teachers_by_branch[teacher.branch_id] = []
        teachers_by_branch[teacher.branch_id].append(teacher)
        teacher_allowed_classes_map[teacher.id] = {c.id for c in teacher.allowed_classes}

    timetable = {day: {slot.id: {'class': {}, 'teacher': {}} for slot in all_lesson_slots} for day in DAYS}
    
    all_course_ids = {c.id for c in Course.query.all()}
    class_daily_course_count = {cls_id: {day: {crs_id: 0 for crs_id in all_course_ids} for day in DAYS} for cls_id in all_classes.keys()}
    class_total_hours_map = {cls_id: 0 for cls_id in all_classes.keys()}
    
    all_blocked_slots = TeacherBlockedSlot.query.all()
    for slot in all_blocked_slots:
        if slot.day in timetable and slot.timeslot_id in timetable[slot.day]:
            timetable[slot.day][slot.timeslot_id]['teacher'][slot.teacher_id] = True
            
    messages = []
    # DERSLERİ KARIŞTIR (Daha dengeli bir dağılım için)
    random.shuffle(lessons_to_assign) 

    # --- 3. İKİLİ DERS DAĞITIMI (ÖNCELİK) ---
    # Algoritma değişikliği: Önce boş slotu bul, sonra o slota uygun dersi ara
    
    shuffled_days = random.sample(DAYS, len(DAYS))
    for day in shuffled_days:
        # Düzeltme: Saatleri (1-8) yerine TimeSlot nesneleri (sıralı) üzerinden dön
        for current_slot in all_lesson_slots: 
            
            next_slot_id = next_slot_id_map.get(current_slot.id)
            if not next_slot_id:
                continue # Son saat veya arada boşluk var
                
            next_slot = db.session.get(TimeSlot, next_slot_id)
            if not next_slot.is_lesson_slot:
                continue # Sonraki slot ders saati değil (Örn: Öğle Arası)

            # Bu blok (current_slot ve next_slot) için atanabilecek dersleri ara
            random.shuffle(lessons_to_assign) # Her slot için ders sırasını tekrar karıştır
            for lesson in lessons_to_assign:
                if lesson['hours_left'] < 2:
                    continue # Bu ders ikili dağıtıma uygun değil (veya bitti)

                # KURAL KONTROLLERİ
                # 1. Sınıfın max saati doldu mu?
                if class_total_hours_map.get(lesson['class_id'], 0) + 2 > all_classes[lesson['class_id']].total_hours_per_week:
                    continue 
                # 2. Günde max 2 saat kuralı (zaten atanmışsa blok atama)
                if class_daily_course_count[lesson['class_id']][day][lesson['course_id']] > 0:
                    continue 
                # 3. Sınıf Çakışması (2 saat için)
                is_slot1_ok = not timetable[day][current_slot.id]['class'].get(lesson['class_id'])
                is_slot2_ok = not timetable[day][next_slot.id]['class'].get(lesson['class_id'])
                if not (is_slot1_ok and is_slot2_ok):
                    continue # Sınıf bu blokta meşgul

                # 4. Öğretmenleri Bul
                available_teachers_all = teachers_by_branch.get(lesson['branch_id'], [])
                available_teachers = [
                    t for t in available_teachers_all 
                    if lesson['class_id'] in teacher_allowed_classes_map.get(t.id, set())
                ]
                
                needed_teacher_count = 2 if lesson['requires_two_teachers'] else 1
                if len(available_teachers) < needed_teacher_count:
                    continue # Bu ders için yeterli öğretmen yok

                teacher1, teacher2 = None, None
                
                # 5. Uygun Öğretmenleri Seç
                if lesson['requires_two_teachers']:
                    found_teachers = []
                    for t in available_teachers:
                        if (teacher_hours_map.get(t.id, 0) + 2 <= t.max_weekly_hours and
                            not timetable[day][current_slot.id]['teacher'].get(t.id) and
                            not timetable[day][next_slot.id]['teacher'].get(t.id)):
                            found_teachers.append(t)
                        if len(found_teachers) == 2:
                            teacher1, teacher2 = found_teachers[0], found_teachers[1]
                            break
                    if not (teacher1 and teacher2):
                        continue # Bu slot için 2 uygun öğretmen bulunamadı
                else:
                    for t in available_teachers:
                        if (teacher_hours_map.get(t.id, 0) + 2 <= t.max_weekly_hours and
                            not timetable[day][current_slot.id]['teacher'].get(t.id) and
                            not timetable[day][next_slot.id]['teacher'].get(t.id)):
                            teacher1 = t
                            break
                    if not teacher1:
                        continue # Bu slot için 1 uygun öğretmen bulunamadı
                
                # --- ATAMA BAŞARILI (İKİLİ) ---
                schedule1 = Schedule(class_id=lesson['class_id'], teacher_id=teacher1.id, teacher2_id=teacher2.id if teacher2 else None, course_id=lesson['course_id'], day=day, timeslot_id=current_slot.id, is_double_hour=True)
                db.session.add(schedule1)
                timetable[day][current_slot.id]['class'][lesson['class_id']] = True
                timetable[day][current_slot.id]['teacher'][teacher1.id] = True
                if teacher2: timetable[day][current_slot.id]['teacher'][teacher2.id] = True
                
                schedule2 = Schedule(class_id=lesson['class_id'], teacher_id=teacher1.id, teacher2_id=teacher2.id if teacher2 else None, course_id=lesson['course_id'], day=day, timeslot_id=next_slot.id, is_double_hour=True)
                db.session.add(schedule2)
                timetable[day][next_slot.id]['class'][lesson['class_id']] = True
                timetable[day][next_slot.id]['teacher'][teacher1.id] = True
                if teacher2: timetable[day][next_slot.id]['teacher'][teacher2.id] = True

                # Haritaları güncelle
                lesson['hours_left'] -= 2
                teacher_hours_map[teacher1.id] += 2
                if teacher2: teacher_hours_map[teacher2.id] += 2
                class_daily_course_count[lesson['class_id']][day][lesson['course_id']] += 2
                class_total_hours_map[lesson['class_id']] += 2
                
                t2_name = f" & {teacher2.name}" if teacher2 else ""
                messages.append(f"İkili Atama: {lesson['class_name']} / {lesson['course_name']} -> {teacher1.name}{t2_name} ({day} {current_slot.name}-{next_slot.name})")
                
                break # Bu slot doldu, sonraki slota geç

    # --- 4. TEKLİ DERS DAĞITIMI (KALANLAR) ---
    
    shuffled_days = random.sample(DAYS, len(DAYS))
    for day in shuffled_days:
        shuffled_slots = random.sample(all_lesson_slots, len(all_lesson_slots))
        for slot in shuffled_slots:
            
            # Bu slot (gün/saat) için atanabilecek dersleri ara
            random.shuffle(lessons_to_assign)
            for lesson in lessons_to_assign:
                if lesson['hours_left'] == 0:
                    continue

                # KURAL KONTROLLERİ
                # 1. Sınıfın max saati doldu mu?
                if class_total_hours_map.get(lesson['class_id'], 0) + 1 > all_classes[lesson['class_id']].total_hours_per_week:
                    continue 
                # 2. Günde max 2 saat kuralı
                if class_daily_course_count[lesson['class_id']][day][lesson['course_id']] >= 2:
                    continue 
                # 3. Sınıf Çakışması
                if timetable[day][slot.id]['class'].get(lesson['class_id']):
                    continue # Sınıf bu slotta meşgul

                # 4. Öğretmenleri Bul
                available_teachers_all = teachers_by_branch.get(lesson['branch_id'], [])
                available_teachers = [
                    t for t in available_teachers_all 
                    if lesson['class_id'] in teacher_allowed_classes_map.get(t.id, set())
                ]
                
                needed_teacher_count = 2 if lesson['requires_two_teachers'] else 1
                if len(available_teachers) < needed_teacher_count:
                    continue 

                teacher1, teacher2 = None, None
                
                # 5. Uygun Öğretmenleri Seç
                if lesson['requires_two_teachers']:
                    found_teachers = []
                    for t in available_teachers:
                        if (teacher_hours_map.get(t.id, 0) + 1 <= t.max_weekly_hours and
                            not timetable[day][slot.id]['teacher'].get(t.id)):
                            found_teachers.append(t)
                        if len(found_teachers) == 2:
                            teacher1, teacher2 = found_teachers[0], found_teachers[1]
                            break
                    if not (teacher1 and teacher2):
                        continue # Bu slot için 2 uygun öğretmen bulunamadı
                else:
                    for t in available_teachers:
                        if (teacher_hours_map.get(t.id, 0) + 1 <= t.max_weekly_hours and
                            not timetable[day][slot.id]['teacher'].get(t.id)):
                            teacher1 = t
                            break
                    if not teacher1:
                        continue # Bu slot için 1 uygun öğretmen bulunamadı
                
                # --- ATAMA BAŞARILI (TEKLİ) ---
                schedule = Schedule(class_id=lesson['class_id'], teacher_id=teacher1.id, teacher2_id=teacher2.id if teacher2 else None, course_id=lesson['course_id'], day=day, timeslot_id=slot.id, is_double_hour=False)
                db.session.add(schedule)
                timetable[day][slot.id]['class'][lesson['class_id']] = True
                timetable[day][slot.id]['teacher'][teacher1.id] = True
                if teacher2: timetable[day][slot.id]['teacher'][teacher2.id] = True

                lesson['hours_left'] -= 1
                teacher_hours_map[teacher1.id] += 1
                if teacher2: teacher_hours_map[teacher2.id] += 1
                class_daily_course_count[lesson['class_id']][day][lesson['course_id']] += 1
                class_total_hours_map[lesson['class_id']] += 1
                
                t2_name = f" & {teacher2.name}" if teacher2 else ""
                messages.append(f"Tekli Atama: {lesson['class_name']} / {lesson['course_name']} -> {teacher1.name}{t2_name} ({day} {slot.name})")
                
                break # Bu slot doldu, sonraki slota geç

    # --- 5. SONUÇ VE RAPORLAMA ---
    try:
        db.session.commit()
        unassigned_lessons = [l for l in lessons_to_assign if l['hours_left'] > 0]
        if not unassigned_lessons:
            flash("🎉 <b>Dağıtım Başarılı!</b> Tüm dersler programa başarıyla yerleştirildi.", 'success')
        else:
            flash(f"⚠️ <b>Dağıtım Tamamlandı (Kısmi Başarı):</b> {len(unassigned_lessons)} ders atanamadı veya eksik kaldı.", 'warning')
            for l in unassigned_lessons:
                # DÜZELTME: Atanamayan dersler için daha net mesaj
                messages.append(f"<b>ATANAMADI:</b> {l['class_name']} / {l['course_name']} (Kalan {l['hours_left']} saat). Kısıtlamalar (Öğretmen saati, Sınıf saati, Yasaklı saatler) kontrol edilmeli.")
        
        for msg in messages:
            level = 'info'
            if "HATA" in msg or "UYARI" in msg:
                level = 'danger'
            elif "İkili" in msg or "Tekli" in msg:
                level = 'success'
            flash(msg, level)
            
    except Exception as e:
        db.session.rollback()
        flash(f'Veritabanına kaydederken hata oluştu: {e}', 'danger')
        
    return redirect(url_for('report_selection')) 

# --- K. Raporlama Rotaları (Dinamik Saatlere Göre) ---

@app.route('/report/selection')
@login_required
def report_selection():
    classes = Class.query.order_by(Class.name).all()
    teachers = Teacher.query.join(Branch).order_by(Teacher.name).all()
    return render_template('report_selection.html', classes=classes, teachers=teachers)

def get_schedule_table_data(schedules):
    """
    Program kayıtlarını (schedules) alır ve şablonun kullanabileceği bir 
    [Gün][TimeSlotID] = Schedule nesnesi yapısına dönüştürür.
    """
    sorted_days = ['Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma']
    # Sadece ders atanabilir saatleri rapora dahil et
    timeslots = TimeSlot.query.filter_by(is_lesson_slot=True).order_by(TimeSlot.order).all()
    
    schedule_table = {day: {slot.id: None for slot in timeslots} for day in sorted_days}
    
    for s in schedules: 
        # Programda olmayan bir gün veya saat varsa (örn: eski veri), atla
        if s.day in schedule_table and s.timeslot_id in schedule_table[s.day]:
            # İlişkili verileri önceden yükle (Lazy loading'i tetikle)
            _ = s.teacher_rel.name
            _ = s.course_rel.name
            _ = s.class_rel.name
            if s.teacher2_id:
                # İkinci öğretmen null değilse, onu da yükle
                if s.teacher2_rel:
                    _ = s.teacher2_rel.name
            schedule_table[s.day][s.timeslot_id] = s
            
    return schedule_table, sorted_days, timeslots

@app.route('/report/class/<int:class_id>')
@login_required
def report_class(class_id):
    class_obj = db.session.get(Class, class_id)
    if not class_obj: return redirect(url_for('report_selection'))
    schedules = Schedule.query.filter_by(class_id=class_id).all()
    schedule_table, sorted_days, timeslots = get_schedule_table_data(schedules)
            
    return render_template('timetable_report.html', 
                           title=f"{class_obj.name} Sınıfı Programı", 
                           schedule_table=schedule_table, 
                           days=sorted_days,
                           timeslots=timeslots, 
                           report_type='class')

@app.route('/report/teacher/<int:teacher_id>')
@login_required
def report_teacher(teacher_id):
    teacher_obj = db.session.get(Teacher, teacher_id)
    if not teacher_obj: return redirect(url_for('report_selection'))
    schedules = Schedule.query.filter(
        (Schedule.teacher_id == teacher_id) | (Schedule.teacher2_id == teacher_id)
    ).all()
    schedule_table, sorted_days, timeslots = get_schedule_table_data(schedules)
            
    return render_template('timetable_report.html', 
                           title=f"{teacher_obj.name} Öğretmen Programı", 
                           schedule_table=schedule_table, 
                           days=sorted_days,
                           timeslots=timeslots, 
                           report_type='teacher',
                           current_teacher_id=teacher_id) 

@app.route('/report/full_school')
@login_required
def report_full_school():
    sorted_days = ['Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma']
    timeslots = TimeSlot.query.filter_by(is_lesson_slot=True).order_by(TimeSlot.order).all()
    all_schedules = Schedule.query.all()
    
    all_classes = Class.query.order_by(Class.name).all()
    class_timetables = {}
    for cls in all_classes:
        class_timetables[cls.id] = {'class_obj': cls, 'table': {day: {slot.id: None for slot in timeslots} for day in sorted_days}}
        
    all_teachers = Teacher.query.join(Branch).order_by(Teacher.name).all()
    teacher_timetables = {}
    for teacher in all_teachers:
        teacher_timetables[teacher.id] = {'teacher_obj': teacher, 'table': {day: {slot.id: None for slot in timeslots} for day in sorted_days}}

    for s in all_schedules:
        # İlişkili verileri önceden yükle
        _ = s.teacher_rel.name
        _ = s.course_rel.name
        _ = s.class_rel.name
        if s.teacher2_id:
            if s.teacher2_rel:
                _ = s.teacher2_rel.name
            
        # Sınıf tablosunu doldur
        if s.class_id in class_timetables and s.day in sorted_days and s.timeslot_id in class_timetables[s.class_id]['table'][s.day]: 
            class_timetables[s.class_id]['table'][s.day][s.timeslot_id] = s
        
        # 1. Öğretmen tablosunu doldur
        if s.teacher_id in teacher_timetables and s.day in sorted_days and s.timeslot_id in teacher_timetables[s.teacher_id]['table'][s.day]: 
            teacher_timetables[s.teacher_id]['table'][s.day][s.timeslot_id] = s
            
        # 2. Öğretmen (eğer varsa) tablosunu doldur
        if s.teacher2_id and s.teacher2_id in teacher_timetables and s.day in sorted_days and s.timeslot_id in teacher_timetables[s.teacher2_id]['table'][s.day]:
            teacher_timetables[s.teacher2_id]['table'][s.day][s.timeslot_id] = s
            
    return render_template('full_school_report.html', 
                           title="Tüm Okul Ders Programı",
                           class_timetables=class_timetables.values(), 
                           teacher_timetables=teacher_timetables.values(),
                           days=sorted_days, 
                           timeslots=timeslots)

# --- L. İlk Çalıştırma ve Main ---

def add_default_data():
    """Varsayılan Admin, Branşlar ve Ders Saatlerini ekler."""
    try:
        if User.query.filter_by(username='admin').first() is None:
            admin = User(username='admin', is_admin=True, is_approved=True)
            admin.set_password('adminparola') 
            db.session.add(admin)
            print("Admin kullanıcısı oluşturuldu: admin/adminparola")

        if Branch.query.count() == 0:
            default_branches = ['Matematik', 'Fizik', 'Kimya', 'Biyoloji', 'Edebiyat', 'Tarih', 'Coğrafya', 'Yabancı Dil', 'Beden Eğitimi', 'Müzik', 'Resim', 'Bilişim', 'Din']
            for b in default_branches:
                db.session.add(Branch(name=b))
            print(f"{len(default_branches)} adet varsayılan branş eklendi.")

        if TimeSlot.query.count() == 0:
            default_slots = [
                (1, "1. Ders", "09:00", "09:40", True),
                (2, "2. Ders", "09:50", "10:30", True),
                (3, "3. Ders", "10:40", "11:20", True),
                (4, "4. Ders", "11:30", "12:10", True),
                (5, "Öğle Arası", "12:10", "13:00", False), # Ders Atanamaz
                (6, "5. Ders", "13:00", "13:40", True),
                (7, "6. Ders", "13:50", "14:30", True),
                (8, "7. Ders", "14:40", "15:20", True),
                (9, "8. Ders", "15:30", "16:10", True),
            ]
            for s in default_slots:
                db.session.add(TimeSlot(order=s[0], name=s[1], start_time=s[2], end_time=s[3], is_lesson_slot=s[4]))
            print(f"{len(default_slots)} adet varsayılan ders saati (ve ara) eklendi.")
        
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        print(f"Varsayılan veri eklenirken hata oluştu: {e}")


with app.app_context():
    db.create_all() 
    add_default_data() 

if __name__ == '__main__':
    app.run(debug=True)