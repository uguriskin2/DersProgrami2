from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed, FileRequired
from wtforms import StringField, PasswordField, SubmitField, IntegerField, SelectField, SelectMultipleField, BooleanField
from wtforms.validators import DataRequired, Length, EqualTo, NumberRange, ValidationError, Regexp

# Kullanıcı Formları
class LoginForm(FlaskForm):
    username = StringField('Kullanıcı Adı', validators=[DataRequired()])
    password = PasswordField('Parola', validators=[DataRequired()])
    submit = SubmitField('Giriş Yap')

class RegistrationForm(FlaskForm):
    username = StringField('Kullanıcı Adı', validators=[DataRequired(), Length(min=2, max=20)])
    password = PasswordField('Parola', validators=[DataRequired()])
    confirm_password = PasswordField('Parola Tekrar', validators=[DataRequired(), EqualTo('password', message='Parolalar eşleşmiyor.')])
    submit = SubmitField('Kayıt Ol')

# Yönetim Formları
class BranchForm(FlaskForm):
    name = StringField('Branş Adı', validators=[DataRequired(), Length(max=50)])
    submit = SubmitField('Branşı Kaydet')

class TeacherForm(FlaskForm):
    name = StringField('Öğretmen Adı', validators=[DataRequired()])
    max_weekly_hours = IntegerField('Maksimum Haftalık Saat', validators=[DataRequired(), NumberRange(min=1, max=40)])
    branch_id = SelectField('Branş', coerce=int, validators=[DataRequired(message="Lütfen bir branş seçin.")])
    allowed_classes = SelectMultipleField('İzin Verilen Şubeler (Ctrl ile çoklu seçin)', coerce=int)
    submit = SubmitField('Kaydet')

class ClassForm(FlaskForm):
    name = StringField('Sınıf Adı (Örn: 9A)', validators=[DataRequired(), Length(max=50)])
    total_hours_per_week = IntegerField('Haftalık Toplam Ders Saati', validators=[DataRequired(), NumberRange(min=20, max=50)])
    submit = SubmitField('Sınıfı Kaydet')

class CourseForm(FlaskForm):
    name = StringField('Ders Adı (Örn: Matematik 9)', validators=[DataRequired(), Length(max=100)])
    branch_id = SelectField('Branş', coerce=int, validators=[DataRequired(message="Lütfen bir branş seçin.")])
    submit = SubmitField('Dersi Kaydet')

class CurriculumForm(FlaskForm):
    class_id = SelectField('Sınıf', coerce=int, validators=[DataRequired(message="Lütfen bir sınıf seçin.")])
    course_id = SelectField('Ders', coerce=int, validators=[DataRequired(message="Lütfen bir ders seçin.")])
    hours_per_week = IntegerField('Haftalık Saat', validators=[DataRequired(), NumberRange(min=1, max=10)])
    requires_two_teachers = BooleanField('Çift Öğretmen Gerekli (Örn: Atölye Dersi)', default=False)
    submit = SubmitField('Müfredata Ekle')

class CopyCurriculumForm(FlaskForm):
    source_class_id = SelectField('Kaynak Sınıf', choices=[], coerce=int, validators=[DataRequired(message="Lütfen bir kaynak sınıf seçin.")])
    target_class_ids = SelectMultipleField('Hedef Sınıflar (Ctrl ile çoklu seçin)', choices=[], coerce=int, validators=[DataRequired(message="Lütfen en az bir hedef sınıf seçin.")])
    submit = SubmitField('Müfredatı Kopyala')

# YENİ FORM: Ders Saatleri
class TimeSlotForm(FlaskForm):
    order = IntegerField('Sıra No', validators=[DataRequired(), NumberRange(min=1, max=20)])
    name = StringField('Saat Adı', validators=[DataRequired(), Length(max=50)])
    start_time = StringField('Başlangıç Saati', validators=[DataRequired(), Regexp(r'^\d{2}:\d{2}$', message='Format 09:00 şeklinde olmalı')])
    end_time = StringField('Bitiş Saati', validators=[DataRequired(), Regexp(r'^\d{2}:\d{2}$', message='Format 09:40 şeklinde olmalı')])
    is_lesson_slot = BooleanField('Ders Atanabilir Saat (Ara değilse işaretleyin)', default=True)
    submit = SubmitField('Ders Saatini Kaydet')

class BackupUploadForm(FlaskForm):
    file = FileField('Yedek JSON Dosyası', validators=[
        FileRequired(),
        FileAllowed(['json'], 'Sadece JSON dosyaları yüklenebilir.')
    ])
    submit = SubmitField('Yedeği Yükle')