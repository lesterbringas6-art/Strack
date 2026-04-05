from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
import mysql.connector
import os
import string
import random
from functools import wraps
from io import BytesIO
import json

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-this-in-production'

# Admin Secret Code Configuration
ADMIN_SECRET_CODE = 'admin123'  # Change this to a strong secret code in production

# Configuration
UPLOAD_FOLDER = 'static/uploads'
ALLOWED_EXTENSIONS = {'txt', 'pdf', 'png', 'jpg', 'jpeg', 'gif', 'doc', 'docx', 'mp4', 'avi', 'mov', 'html'}
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100 MB

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_FILE_SIZE

# Database Configuration
db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': '',
    'database': 'st',
    'auth_plugin': 'mysql_native_password'
}

def get_db_connection():
    return mysql.connector.connect(**db_config)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in first.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                flash('Please log in first.', 'warning')
                return redirect(url_for('login'))
            
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute('SELECT role FROM users WHERE user_id = %s', (session['user_id'],))
            user = cursor.fetchone()
            cursor.close()
            conn.close()
            
            if user and user['role'] in roles:
                return f(*args, **kwargs)
            else:
                flash('You do not have permission to access this page.', 'danger')
                return redirect(url_for('dashboard'))
        return decorated_function
    return decorator

@app.before_request
def before_request():
    if 'user_id' in session:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT user_id, username, role, first_name, last_name FROM users WHERE user_id = %s', (session['user_id'],))
        user = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if user:
            session['user'] = user

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        first_name = request.form.get('first_name')
        last_name = request.form.get('last_name')
        role = request.form.get('role', 'student')
        admin_secret_code = request.form.get('admin_secret_code', '')
        
        if password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return redirect(url_for('register'))
        
        # Validate admin secret code if registering as admin
        if role == 'admin':
            if not admin_secret_code:
                flash('Admin secret code is required.', 'danger')
                return redirect(url_for('register'))
            
            if admin_secret_code != ADMIN_SECRET_CODE:
                flash('Invalid admin secret code.', 'danger')
                return redirect(url_for('register'))
        
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            
            hashed_password = generate_password_hash(password)
            cursor.execute(
                'INSERT INTO users (username, email, password, role, first_name, last_name) VALUES (%s, %s, %s, %s, %s, %s)',
                (username, email, hashed_password, role, first_name, last_name)
            )
            conn.commit()
            cursor.close()
            conn.close()
            
            flash('Registration successful! Please log in.', 'success')
            return redirect(url_for('login'))
        except mysql.connector.Error as err:
            if err.errno == 1062:
                flash('Username or email already exists.', 'danger')
            else:
                flash('An error occurred during registration.', 'danger')
            return redirect(url_for('register'))
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute('SELECT user_id, username, password, role FROM users WHERE username = %s', (username,))
            user = cursor.fetchone()
            cursor.close()
            conn.close()
            
            if user and check_password_hash(user['password'], password):
                session['user_id'] = user['user_id']
                session['username'] = user['username']
                session['role'] = user['role']
                flash(f'Welcome, {username}!', 'success')
                return redirect(url_for('dashboard'))
            else:
                flash('Invalid username or password.', 'danger')
        except Exception as e:
            flash('An error occurred during login.', 'danger')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'success')
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    role = session.get('role')
    
    if role == 'admin':
        return redirect(url_for('admin_dashboard'))
    elif role == 'teacher':
        return redirect(url_for('teacher_dashboard'))
    elif role == 'student':
        return redirect(url_for('student_dashboard'))
    
    return redirect(url_for('login'))

# ========== ADMIN ROUTES ==========
@app.route('/admin/dashboard')
@role_required('admin')
def admin_dashboard():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Get statistics
        cursor.execute('SELECT COUNT(*) as total FROM users')
        total_users = cursor.fetchone()['total']
        
        cursor.execute('SELECT COUNT(*) as total FROM users WHERE role = "teacher"')
        total_teachers = cursor.fetchone()['total']
        
        cursor.execute('SELECT COUNT(*) as total FROM users WHERE role = "student"')
        total_students = cursor.fetchone()['total']
        
        cursor.execute('SELECT COUNT(*) as total FROM classes')
        total_classes = cursor.fetchone()['total']
        
        cursor.execute('SELECT COUNT(*) as total FROM activities')
        total_activities = cursor.fetchone()['total']
        
        cursor.execute('SELECT COUNT(*) as total FROM submissions')
        total_submissions = cursor.fetchone()['total']
        
        cursor.close()
        conn.close()
        
        stats = {
            'total_users': total_users,
            'total_teachers': total_teachers,
            'total_students': total_students,
            'total_classes': total_classes,
            'total_activities': total_activities,
            'total_submissions': total_submissions
        }
        
        return render_template('dashboard/admin/admin_dashboard.html', stats=stats)
    except Exception as e:
        flash('Error loading admin dashboard.', 'danger')
        return redirect(url_for('login'))

@app.route('/admin/activities')
@role_required('admin')
def admin_activities_overview():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Get filter parameters
        search = request.args.get('search', '')
        teacher_filter = request.args.get('teacher', '')
        class_filter = request.args.get('class', '')
        
        # Build query
        query = '''
            SELECT a.activity_id, a.activity_name, a.description, a.due_date, a.status,
                   u.username as teacher_name, c.class_name,
                   COUNT(s.submission_id) as submission_count
            FROM activities a
            JOIN users u ON a.teacher_id = u.user_id
            JOIN classes c ON a.class_id = c.class_id
            LEFT JOIN submissions s ON a.activity_id = s.activity_id
            WHERE 1=1
        '''
        params = []
        
        if search:
            query += ' AND a.activity_name LIKE %s'
            params.append(f'%{search}%')
        
        if teacher_filter:
            query += ' AND a.teacher_id = %s'
            params.append(teacher_filter)
        
        if class_filter:
            query += ' AND a.class_id = %s'
            params.append(class_filter)
        
        query += ' GROUP BY a.activity_id ORDER BY a.due_date DESC'
        
        cursor.execute(query, params)
        activities = cursor.fetchall()
        
        # Get filter options
        cursor.execute('SELECT DISTINCT user_id, username FROM users WHERE role = "teacher"')
        teachers = cursor.fetchall()
        
        cursor.execute('SELECT class_id, class_name FROM classes')
        classes = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        return render_template('dashboard/admin/activities_overview.html', 
                             activities=activities, teachers=teachers, classes=classes,
                             search=search, teacher_filter=teacher_filter, class_filter=class_filter)
    except Exception as e:
        flash('Error loading activities overview.', 'danger')
        return redirect(url_for('admin_dashboard'))

@app.route('/admin/submissions')
@role_required('admin')
def admin_submissions_overview():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        search = request.args.get('search', '')
        activity_filter = request.args.get('activity', '')
        class_filter = request.args.get('class', '')
        
        query = '''
            SELECT s.submission_id, s.submitted_at, s.grade, s.feedback,
                   u.username as student_name, u.first_name, u.last_name,
                   a.activity_name, c.class_name, t.username as teacher_name,
                   s.text_submission, s.file_submission, s.file_type
            FROM submissions s
            JOIN users u ON s.student_id = u.user_id
            JOIN activities a ON s.activity_id = a.activity_id
            JOIN classes c ON a.class_id = c.class_id
            JOIN users t ON a.teacher_id = t.user_id
            WHERE 1=1
        '''
        params = []
        
        if search:
            query += ' AND u.username LIKE %s'
            params.append(f'%{search}%')
        
        if activity_filter:
            query += ' AND s.activity_id = %s'
            params.append(activity_filter)
        
        if class_filter:
            query += ' AND c.class_id = %s'
            params.append(class_filter)
        
        query += ' ORDER BY s.submitted_at DESC'
        
        cursor.execute(query, params)
        submissions = cursor.fetchall()
        
        # Get filter options
        cursor.execute('SELECT activity_id, activity_name FROM activities')
        activities = cursor.fetchall()
        
        cursor.execute('SELECT class_id, class_name FROM classes')
        classes = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        return render_template('dashboard/admin/submissions_overview.html',
                             submissions=submissions, activities=activities, classes=classes,
                             search=search, activity_filter=activity_filter, class_filter=class_filter)
    except Exception as e:
        flash('Error loading submissions overview.', 'danger')
        return redirect(url_for('admin_dashboard'))

@app.route('/admin/classes')
@role_required('admin')
def admin_classes_overview():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        search = request.args.get('search', '')
        teacher_filter = request.args.get('teacher', '')
        
        query = '''
            SELECT c.class_id, c.class_name, c.class_code, c.description,
                   u.username as teacher_name, u.first_name, u.last_name,
                   COUNT(DISTINCT ce.student_id) as student_count,
                   COUNT(DISTINCT a.activity_id) as activity_count
            FROM classes c
            JOIN users u ON c.teacher_id = u.user_id
            LEFT JOIN class_enrollments ce ON c.class_id = ce.class_id
            LEFT JOIN activities a ON c.class_id = a.class_id
            WHERE 1=1
        '''
        params = []
        
        if search:
            query += ' AND c.class_name LIKE %s'
            params.append(f'%{search}%')
        
        if teacher_filter:
            query += ' AND c.teacher_id = %s'
            params.append(teacher_filter)
        
        query += ' GROUP BY c.class_id ORDER BY c.created_at DESC'
        
        cursor.execute(query, params)
        classes = cursor.fetchall()
        
        # Get filter options
        cursor.execute('SELECT DISTINCT user_id, username FROM users WHERE role = "teacher"')
        teachers = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        return render_template('dashboard/admin/classes_overview.html',
                             classes=classes, teachers=teachers,
                             search=search, teacher_filter=teacher_filter)
    except Exception as e:
        flash('Error loading classes overview.', 'danger')
        return redirect(url_for('admin_dashboard'))

@app.route('/admin/class/<int:class_id>/students')
@role_required('admin')
def admin_class_students(class_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute('''
            SELECT u.user_id, u.username, u.first_name, u.last_name, ce.enrolled_at
            FROM class_enrollments ce
            JOIN users u ON ce.student_id = u.user_id
            WHERE ce.class_id = %s
            ORDER BY u.first_name
        ''', (class_id,))
        students = cursor.fetchall()
        
        cursor.execute('SELECT class_name FROM classes WHERE class_id = %s', (class_id,))
        class_info = cursor.fetchone()
        
        cursor.close()
        conn.close()
        
        return render_template('dashboard/admin/class_students.html',
                             class_info=class_info, students=students, class_id=class_id)
    except Exception as e:
        flash('Error loading class students.', 'danger')
        return redirect(url_for('admin_classes_overview'))

@app.route('/admin/reports')
@role_required('admin')
def admin_reports():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Activity completion rate
        cursor.execute('''
            SELECT COUNT(DISTINCT s.submission_id) as submitted,
                   COUNT(DISTINCT a.activity_id * ce.student_id) as total_expected
            FROM activities a
            LEFT JOIN class_enrollments ce ON a.class_id = ce.class_id
            LEFT JOIN submissions s ON a.activity_id = s.activity_id AND ce.student_id = s.student_id
        ''')
        completion_data = cursor.fetchone()
        
        # Average grades per class
        cursor.execute('''
            SELECT c.class_name, AVG(s.grade) as avg_grade
            FROM submissions s
            JOIN activities a ON s.activity_id = a.activity_id
            JOIN classes c ON a.class_id = c.class_id
            WHERE s.grade IS NOT NULL
            GROUP BY c.class_id
        ''')
        grade_data = cursor.fetchall()
        
        # Late submissions
        cursor.execute('''
            SELECT COUNT(*) as late_count
            FROM submissions s
            JOIN activities a ON s.activity_id = a.activity_id
            WHERE s.submitted_at > a.due_date
        ''')
        late_data = cursor.fetchone()
        
        cursor.close()
        conn.close()
        
        return render_template('dashboard/admin/reports.html',
                             completion_data=completion_data,
                             grade_data=grade_data,
                             late_data=late_data)
    except Exception as e:
        flash('Error loading reports.', 'danger')
        return redirect(url_for('admin_dashboard'))

# ========== TEACHER ROUTES ==========
@app.route('/teacher/dashboard')
@role_required('teacher')
def teacher_dashboard():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        teacher_id = session['user_id']
        
        cursor.execute('SELECT COUNT(*) as total FROM classes WHERE teacher_id = %s', (teacher_id,))
        total_classes = cursor.fetchone()['total']
        
        cursor.execute('SELECT COUNT(*) as total FROM activities WHERE teacher_id = %s', (teacher_id,))
        total_activities = cursor.fetchone()['total']
        
        cursor.execute('''
            SELECT COUNT(DISTINCT ce.student_id) as total
            FROM classes c
            JOIN class_enrollments ce ON c.class_id = ce.class_id
            WHERE c.teacher_id = %s
        ''', (teacher_id,))
        total_students = cursor.fetchone()['total']
        
        cursor.execute('''
            SELECT COUNT(*) as total
            FROM submissions s
            JOIN activities a ON s.activity_id = a.activity_id
            WHERE a.teacher_id = %s AND s.grade IS NULL
        ''', (teacher_id,))
        pending_submissions = cursor.fetchone()['total']
        
        cursor.close()
        conn.close()
        
        stats = {
            'total_classes': total_classes,
            'total_activities': total_activities,
            'total_students': total_students,
            'pending_submissions': pending_submissions
        }
        
        return render_template('dashboard/teacher/teacher_dashboard.html', stats=stats)
    except Exception as e:
        flash('Error loading teacher dashboard.', 'danger')
        return redirect(url_for('login'))

@app.route('/teacher/create-class', methods=['GET', 'POST'])
@role_required('teacher')
def teacher_create_class():
    if request.method == 'POST':
        class_name = request.form.get('class_name')
        description = request.form.get('description')
        
        # Generate unique class code
        class_code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                'INSERT INTO classes (class_name, class_code, description, teacher_id) VALUES (%s, %s, %s, %s)',
                (class_name, class_code, description, session['user_id'])
            )
            conn.commit()
            cursor.close()
            conn.close()
            
            flash(f'Class created successfully! Class Code: {class_code}', 'success')
            return redirect(url_for('teacher_my_classes'))
        except Exception as e:
            flash('Error creating class.', 'danger')
    
    return render_template('dashboard/teacher/create_class.html')

@app.route('/teacher/classes')
@role_required('teacher')
def teacher_my_classes():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute('''
            SELECT c.class_id, c.class_name, c.class_code, c.description,
                   COUNT(DISTINCT ce.student_id) as student_count,
                   COUNT(DISTINCT a.activity_id) as activity_count
            FROM classes c
            LEFT JOIN class_enrollments ce ON c.class_id = ce.class_id
            LEFT JOIN activities a ON c.class_id = a.class_id
            WHERE c.teacher_id = %s
            GROUP BY c.class_id
            ORDER BY c.created_at DESC
        ''', (session['user_id'],))
        classes = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        return render_template('dashboard/teacher/my_classes.html', classes=classes)
    except Exception as e:
        flash('Error loading classes.', 'danger')
        return redirect(url_for('teacher_dashboard'))

@app.route('/teacher/class/<int:class_id>/edit', methods=['GET', 'POST'])
@role_required('teacher')
def teacher_edit_class(class_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Check ownership
        cursor.execute('SELECT * FROM classes WHERE class_id = %s AND teacher_id = %s', (class_id, session['user_id']))
        class_info = cursor.fetchone()
        
        if not class_info:
            flash('Class not found or you do not have permission to edit it.', 'danger')
            return redirect(url_for('teacher_my_classes'))
        
        if request.method == 'POST':
            class_name = request.form.get('class_name')
            description = request.form.get('description')
            
            cursor.execute(
                'UPDATE classes SET class_name = %s, description = %s WHERE class_id = %s',
                (class_name, description, class_id)
            )
            conn.commit()
            
            flash('Class updated successfully.', 'success')
            return redirect(url_for('teacher_my_classes'))
        
        cursor.close()
        conn.close()
        
        return render_template('dashboard/teacher/edit_class.html', class_info=class_info)
    except Exception as e:
        flash('Error loading class.', 'danger')
        return redirect(url_for('teacher_my_classes'))

@app.route('/teacher/class/<int:class_id>/students')
@role_required('teacher')
def teacher_class_students(class_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Check ownership
        cursor.execute('SELECT class_name FROM classes WHERE class_id = %s AND teacher_id = %s', (class_id, session['user_id']))
        class_info = cursor.fetchone()
        
        if not class_info:
            flash('Class not found or you do not have permission.', 'danger')
            return redirect(url_for('teacher_my_classes'))
        
        cursor.execute('''
            SELECT u.user_id, u.username, u.first_name, u.last_name, ce.enrolled_at
            FROM class_enrollments ce
            JOIN users u ON ce.student_id = u.user_id
            WHERE ce.class_id = %s
            ORDER BY u.first_name
        ''', (class_id,))
        students = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        return render_template('dashboard/teacher/class_students.html',
                             class_info=class_info, students=students, class_id=class_id)
    except Exception as e:
        flash('Error loading class students.', 'danger')
        return redirect(url_for('teacher_my_classes'))

@app.route('/teacher/create-activity', methods=['GET', 'POST'])
@role_required('teacher')
def teacher_create_activity():
    try:
        if request.method == 'POST':
            activity_name = request.form.get('activity_name', '').strip()
            description = request.form.get('description', '').strip()
            # New field: Get activity_type from the form
            activity_type = request.form.get('activity_type', '').strip()
            due_date = request.form.get('due_date', '').strip()
            submission_type = request.form.get('submission_type', 'both').strip()
            class_id = request.form.get('class_id', '').strip()
            
            # Validation
            if not activity_name:
                flash('Activity name is required.', 'danger')
                return redirect(url_for('teacher_create_activity'))
            
            # New Validation: Check if activity_type is selected and valid
            valid_types = ['assignment', 'quiz', 'project', 'exam', 'other']
            if not activity_type or activity_type not in valid_types:
                flash('Please select a valid activity type.', 'danger')
                return redirect(url_for('teacher_create_activity'))
            
            if not due_date:
                flash('Due date is required.', 'danger')
                return redirect(url_for('teacher_create_activity'))
            
            if not class_id:
                flash('Please select a class.', 'danger')
                return redirect(url_for('teacher_create_activity'))
            
            if submission_type not in ['text', 'file', 'both']:
                flash('Invalid submission type.', 'danger')
                return redirect(url_for('teacher_create_activity'))
            
            try:
                class_id = int(class_id)
            except (ValueError, TypeError):
                flash('Invalid class selected.', 'danger')
                return redirect(url_for('teacher_create_activity'))
            
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            
            # Verify teacher owns this class
            cursor.execute('SELECT class_id FROM classes WHERE class_id = %s AND teacher_id = %s', 
                          (class_id, session['user_id']))
            if not cursor.fetchone():
                cursor.close()
                conn.close()
                flash('You do not have permission to add activities to this class.', 'danger')
                return redirect(url_for('teacher_my_activities'))
            
            # Updated Insert activity to include activity_type
            cursor.execute(
                '''INSERT INTO activities (activity_name, description, activity_type, due_date, submission_type, teacher_id, class_id, status)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s)''',
                (activity_name, description, activity_type, due_date, submission_type, session['user_id'], class_id, 'open')
            )
            conn.commit()
            cursor.close()
            conn.close()
            
            flash('Activity created successfully.', 'success')
            return redirect(url_for('teacher_my_activities'))
        
        # GET request logic remains the same
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT class_id, class_name FROM classes WHERE teacher_id = %s ORDER BY class_name', (session['user_id'],))
        classes = cursor.fetchall()
        cursor.close()
        conn.close()
        
        return render_template('dashboard/teacher/create_activity.html', classes=classes)
    except Exception as e:
        print(f"[v0] Error in create_activity: {str(e)}")
        flash(f'Error creating activity: {str(e)}', 'danger')
        return redirect(url_for('teacher_dashboard'))

@app.route('/teacher/activities')
@role_required('teacher')
def teacher_my_activities():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Get all classes for the teacher
        cursor.execute('SELECT class_id, class_name FROM classes WHERE teacher_id = %s ORDER BY class_name', 
                      (session['user_id'],))
        classes = cursor.fetchall()
        
        # Organize activities by class
        activities_by_class = {}
        for class_item in classes:
            class_id = class_item['class_id']
            class_name = class_item['class_name']
            
            # Updated SELECT to include a.activity_type
            cursor.execute('''
                SELECT a.activity_id, a.activity_name, a.description, a.activity_type, 
                       a.due_date, a.status, c.class_id, c.class_name, 
                       COUNT(s.submission_id) as submission_count,
                       COUNT(CASE WHEN s.grade IS NULL AND s.submission_id IS NOT NULL THEN 1 END) as pending_count
                FROM activities a
                JOIN classes c ON a.class_id = c.class_id
                LEFT JOIN submissions s ON a.activity_id = s.activity_id
                WHERE a.teacher_id = %s AND a.class_id = %s
                GROUP BY a.activity_id
                ORDER BY a.due_date DESC
            ''', (session['user_id'], class_id))
            activities = cursor.fetchall()
            
            if activities:
                activities_by_class[class_name] = activities
        
        cursor.close()
        conn.close()
        
        return render_template('dashboard/teacher/my_activities.html', activities_by_class=activities_by_class)
    except Exception as e:
        print(f"[v0] Error in teacher_my_activities: {str(e)}")
        flash('Error loading activities.', 'danger')
        return redirect(url_for('teacher_dashboard'))
@app.route('/teacher/activity/<int:activity_id>/submissions')
@role_required('teacher')
def teacher_activity_submissions(activity_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Check ownership
        cursor.execute('SELECT activity_name FROM activities WHERE activity_id = %s AND teacher_id = %s', (activity_id, session['user_id']))
        activity = cursor.fetchone()
        
        if not activity:
            flash('Activity not found or you do not have permission.', 'danger')
            return redirect(url_for('teacher_my_activities'))
        
        cursor.execute('''
            SELECT s.submission_id, s.submitted_at, s.grade, s.text_submission, s.file_submission,
                   u.user_id, u.username, u.first_name, u.last_name
            FROM submissions s
            JOIN users u ON s.student_id = u.user_id
            WHERE s.activity_id = %s
            ORDER BY s.submitted_at DESC
        ''', (activity_id,))
        submissions = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        return render_template('dashboard/teacher/activity_submissions.html',
                             activity=activity, submissions=submissions, activity_id=activity_id)
    except Exception as e:
        print(f"[v0] Error in teacher_activity_submissions: {str(e)}")
        flash(f'Error loading submissions: {str(e)}', 'danger')
        return redirect(url_for('teacher_my_activities'))

@app.route('/teacher/grade-submissions', methods=['GET', 'POST'])
@role_required('teacher')
def teacher_grade_submissions():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        if request.method == 'POST':
            submission_id = request.form.get('submission_id')
            grade = request.form.get('grade')
            feedback = request.form.get('feedback')
            
            cursor.execute(
                '''UPDATE submissions SET grade = %s, feedback = %s, graded_at = NOW(), graded_by = %s
                   WHERE submission_id = %s''',
                (grade, feedback, session['user_id'], submission_id)
            )
            conn.commit()
            
            flash('Grade submitted successfully.', 'success')
        
        # Get all ungraded submissions for this teacher
        cursor.execute('''
            SELECT s.submission_id, s.submitted_at, s.text_submission, s.file_submission,
                   u.username, u.first_name, u.last_name,
                   a.activity_name, c.class_name
            FROM submissions s
            JOIN users u ON s.student_id = u.user_id
            JOIN activities a ON s.activity_id = a.activity_id
            JOIN classes c ON a.class_id = c.class_id
            WHERE a.teacher_id = %s AND s.grade IS NULL
            ORDER BY s.submitted_at ASC
        ''', (session['user_id'],))
        submissions = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        return render_template('dashboard/teacher/grade_submissions.html', submissions=submissions)
    except Exception as e:
        flash('Error processing grade.', 'danger')
        return redirect(url_for('teacher_dashboard'))

@app.route('/teacher/reports')
@role_required('teacher')
def teacher_generate_report():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        teacher_id = session['user_id']
        
        # 1. Get teacher's classes for filtering
        cursor.execute('SELECT class_id, class_name FROM classes WHERE teacher_id = %s ORDER BY class_name', (teacher_id,))
        classes = cursor.fetchall()
        
        # 2. Get class performance data (FIXED QUERY)
        cursor.execute('''
            SELECT 
                c.class_id, 
                c.class_name, 
                COUNT(DISTINCT ce.student_id) as total_students,
                COUNT(DISTINCT s.submission_id) as total_submissions,
                # Fix: Count only unique submission IDs where the grade is not null
                COUNT(DISTINCT CASE WHEN s.grade IS NOT NULL THEN s.submission_id END) as graded_submissions,
                ROUND(AVG(s.grade), 2) as avg_grade,
                MAX(s.grade) as highest_grade,
                MIN(s.grade) as lowest_grade
            FROM classes c
            LEFT JOIN class_enrollments ce ON c.class_id = ce.class_id
            LEFT JOIN activities a ON c.class_id = a.class_id
            LEFT JOIN submissions s ON a.activity_id = s.activity_id
            WHERE c.teacher_id = %s
            GROUP BY c.class_id, c.class_name
            ORDER BY c.class_name
        ''', (teacher_id,))
        class_performance = cursor.fetchall()
        
        # 3. Get recent activities (Updated pending_grading logic)
        cursor.execute('''
            SELECT 
                a.activity_id, 
                a.activity_name, 
                c.class_name, 
                COUNT(s.submission_id) as submission_count,
                # Fix: Standard count where grade is null
                COUNT(CASE WHEN s.grade IS NULL AND s.submission_id IS NOT NULL THEN 1 END) as pending_grading
            FROM activities a
            JOIN classes c ON a.class_id = c.class_id
            LEFT JOIN submissions s ON a.activity_id = s.activity_id
            WHERE c.teacher_id = %s
            GROUP BY a.activity_id, a.activity_name, c.class_name
            ORDER BY a.created_at DESC
            LIMIT 10
        ''', (teacher_id,))
        recent_activities = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        return render_template('dashboard/teacher/generate_report.html',
                               classes=classes, 
                               class_performance=class_performance,
                               recent_activities=recent_activities)
    except Exception as e:
        print(f"Error in generate_report: {str(e)}")
        flash('Error loading reports.', 'danger')
        return redirect(url_for('teacher_dashboard'))

# ========== STUDENT ROUTES ==========
@app.route('/student/dashboard')
@role_required('student')
def student_dashboard():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        student_id = session['user_id']
        
        cursor.execute('SELECT COUNT(*) as total FROM class_enrollments WHERE student_id = %s', (student_id,))
        total_classes = cursor.fetchone()['total']
        
        cursor.execute('''
            SELECT COUNT(DISTINCT a.activity_id) as total
            FROM activities a
            JOIN class_enrollments ce ON a.class_id = ce.class_id
            WHERE ce.student_id = %s
        ''', (student_id,))
        total_activities = cursor.fetchone()['total']
        
        cursor.execute('SELECT COUNT(*) as total FROM submissions WHERE student_id = %s', (student_id,))
        submitted_activities = cursor.fetchone()['total']
        
        cursor.execute('SELECT COUNT(*) as total FROM submissions WHERE student_id = %s AND grade IS NOT NULL', (student_id,))
        graded_activities = cursor.fetchone()['total']
        
        cursor.execute('SELECT AVG(grade) as avg_grade FROM submissions WHERE student_id = %s', (student_id,))
        avg_grade_data = cursor.fetchone()
        avg_grade = round(avg_grade_data['avg_grade'], 2) if avg_grade_data['avg_grade'] else 0
        
        cursor.close()
        conn.close()
        
        stats = {
            'total_classes': total_classes,
            'total_activities': total_activities,
            'submitted_activities': submitted_activities,
            'graded_activities': graded_activities,
            'avg_grade': avg_grade
        }
        
        return render_template('dashboard/student/student_dashboard.html', stats=stats)
    except Exception as e:
        flash('Error loading student dashboard.', 'danger')
        return redirect(url_for('login'))

@app.route('/student/enroll-class', methods=['GET', 'POST'])
@role_required('student')
def student_enroll_class():
    if request.method == 'POST':
        class_code = request.form.get('class_code')
        
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            
            cursor.execute('SELECT class_id FROM classes WHERE class_code = %s', (class_code,))
            class_info = cursor.fetchone()
            
            if not class_info:
                flash('Invalid class code.', 'danger')
                return redirect(url_for('student_enroll_class'))
            
            class_id = class_info['class_id']
            student_id = session['user_id']
            
            # Check if already enrolled
            cursor.execute('SELECT * FROM class_enrollments WHERE class_id = %s AND student_id = %s', (class_id, student_id))
            if cursor.fetchone():
                flash('You are already enrolled in this class.', 'info')
                return redirect(url_for('student_my_classes'))
            
            cursor.execute(
                'INSERT INTO class_enrollments (class_id, student_id) VALUES (%s, %s)',
                (class_id, student_id)
            )
            conn.commit()
            cursor.close()
            conn.close()
            
            flash('Successfully enrolled in class!', 'success')
            return redirect(url_for('student_my_classes'))
        except Exception as e:
            flash('Error enrolling in class.', 'danger')
    
    return render_template('dashboard/student/enroll_class.html')

@app.route('/student/classes')
@role_required('student')
def student_my_classes():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute('''
            SELECT c.class_id, c.class_name, c.description,
                   u.username as teacher_name, u.first_name, u.last_name,
                   COUNT(DISTINCT a.activity_id) as activity_count
            FROM class_enrollments ce
            JOIN classes c ON ce.class_id = c.class_id
            JOIN users u ON c.teacher_id = u.user_id
            LEFT JOIN activities a ON c.class_id = a.class_id
            WHERE ce.student_id = %s
            GROUP BY c.class_id
            ORDER BY ce.enrolled_at DESC
        ''', (session['user_id'],))
        classes = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        return render_template('dashboard/student/my_classes.html', classes=classes)
    except Exception as e:
        flash('Error loading classes.', 'danger')
        return redirect(url_for('student_dashboard'))

@app.route('/student/activities')
@role_required('student')
def student_my_activities():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Get all enrolled classes for the student
        cursor.execute('''
            SELECT DISTINCT c.class_id, c.class_name 
            FROM classes c
            JOIN class_enrollments ce ON c.class_id = ce.class_id
            WHERE ce.student_id = %s
            ORDER BY c.class_name
        ''', (session['user_id'],))
        classes = cursor.fetchall()
        
        # Organize activities by class
        activities_by_class = {}
        for class_item in classes:
            class_id = class_item['class_id']
            class_name = class_item['class_name']
            
            cursor.execute('''
                SELECT a.activity_id, a.activity_name, a.description, a.due_date, a.submission_type,
                       c.class_id, c.class_name, u.username as teacher_name,
                       s.submission_id, s.grade, s.text_submission, s.file_submission,
                       CASE 
                           WHEN s.submission_id IS NULL THEN 'pending'
                           WHEN s.grade IS NULL THEN 'submitted'
                           ELSE 'graded'
                       END as status
                FROM activities a
                JOIN classes c ON a.class_id = c.class_id
                JOIN users u ON a.teacher_id = u.user_id
                JOIN class_enrollments ce ON a.class_id = ce.class_id
                LEFT JOIN submissions s ON a.activity_id = s.activity_id AND ce.student_id = s.student_id
                WHERE ce.student_id = %s AND a.class_id = %s
                ORDER BY a.due_date DESC
            ''', (session['user_id'], class_id))
            activities = cursor.fetchall()
            
            if activities:
                activities_by_class[class_name] = activities
        
        cursor.close()
        conn.close()
        
        return render_template('dashboard/student/my_activities.html', activities_by_class=activities_by_class)
    except Exception as e:
        print(f"[v0] Error in student_my_activities: {str(e)}")
        flash('Error loading activities.', 'danger')
        return redirect(url_for('student_dashboard'))

@app.route('/student/class/<int:class_id>/activities')
@role_required('student')
def student_class_activities(class_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Verify student is enrolled in this class
        cursor.execute('SELECT ce.class_id FROM class_enrollments ce WHERE ce.class_id = %s AND ce.student_id = %s',
                      (class_id, session['user_id']))
        if not cursor.fetchone():
            flash('You do not have access to this class.', 'danger')
            return redirect(url_for('student_my_classes'))
        
        # Get class info
        cursor.execute('SELECT class_id, class_name FROM classes WHERE class_id = %s', (class_id,))
        class_info = cursor.fetchone()
        
        # Get activities for this class only
        cursor.execute('''
            SELECT a.activity_id, a.activity_name, a.description, a.due_date, a.submission_type,
                   c.class_id, c.class_name, u.username as teacher_name,
                   s.submission_id, s.grade, s.text_submission, s.file_submission,
                   CASE 
                       WHEN s.submission_id IS NULL THEN 'pending'
                       WHEN s.grade IS NULL THEN 'submitted'
                       ELSE 'graded'
                   END as status
            FROM activities a
            JOIN classes c ON a.class_id = c.class_id
            JOIN users u ON a.teacher_id = u.user_id
            JOIN class_enrollments ce ON a.class_id = ce.class_id
            LEFT JOIN submissions s ON a.activity_id = s.activity_id AND ce.student_id = s.student_id
            WHERE ce.student_id = %s AND a.class_id = %s
            ORDER BY a.due_date DESC
        ''', (session['user_id'], class_id))
        activities = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        return render_template('dashboard/student/class_activities.html', 
                             class_info=class_info, activities=activities)
    except Exception as e:
        print(f"[v0] Error in student_class_activities: {str(e)}")
        flash('Error loading activities.', 'danger')
        return redirect(url_for('student_my_classes'))

@app.route('/student/activity/<int:activity_id>/submit', methods=['GET', 'POST'])
@role_required('student')
def student_submit_activity(activity_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute('''
            SELECT a.activity_id, a.activity_name, a.description, a.due_date, a.submission_type
            FROM activities a
            JOIN class_enrollments ce ON a.class_id = ce.class_id
            WHERE a.activity_id = %s AND ce.student_id = %s
        ''', (activity_id, session['user_id']))
        activity = cursor.fetchone()
        
        if not activity:
            flash('Activity not found or you do not have access.', 'danger')
            return redirect(url_for('student_my_activities'))
        
        if request.method == 'POST':
            text_submission = request.form.get('text_submission')
            file_submission = None
            file_type = None
            
            # Handle file upload
            if 'file_submission' in request.files and request.files['file_submission'].filename:
                file = request.files['file_submission']
                if file and allowed_file(file.filename):
                    filename = secure_filename(f"{session['user_id']}_{activity_id}_{file.filename}")
                    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                    file.save(filepath)
                    file_submission = filename
                    file_type = file.filename.rsplit('.', 1)[1].lower()
                else:
                    flash('Invalid file format.', 'danger')
                    return redirect(url_for('student_submit_activity', activity_id=activity_id))
            
            # Check if already submitted
            cursor.execute('SELECT submission_id FROM submissions WHERE activity_id = %s AND student_id = %s', 
                          (activity_id, session['user_id']))
            existing = cursor.fetchone()
            
            if existing:
                # Update submission
                cursor.execute('''
                    UPDATE submissions 
                    SET text_submission = %s, file_submission = %s, file_type = %s, submitted_at = NOW()
                    WHERE activity_id = %s AND student_id = %s
                ''', (text_submission, file_submission, file_type, activity_id, session['user_id']))
            else:
                # Create new submission
                cursor.execute('''
                    INSERT INTO submissions (activity_id, student_id, text_submission, file_submission, file_type)
                    VALUES (%s, %s, %s, %s, %s)
                ''', (activity_id, session['user_id'], text_submission, file_submission, file_type))
            
            conn.commit()
            cursor.close()
            conn.close()
            
            flash('Submission successful!', 'success')
            return redirect(url_for('student_my_activities'))
        
        # Check if already submitted
        cursor.execute('''
            SELECT submission_id, text_submission, file_submission
            FROM submissions
            WHERE activity_id = %s AND student_id = %s
        ''', (activity_id, session['user_id']))
        submission = cursor.fetchone()
        
        cursor.close()
        conn.close()
        
        return render_template('dashboard/student/submit_activity.html',
                             activity=activity, submission=submission)
    except Exception as e:
        flash('Error loading activity submission.', 'danger')
        return redirect(url_for('student_my_activities'))

@app.route('/student/grades')
@role_required('student')
def student_my_grades():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute('''
            SELECT s.submission_id, s.grade, s.feedback, s.graded_at,
                   a.activity_name, c.class_name, u.username as teacher_name
            FROM submissions s
            JOIN activities a ON s.activity_id = a.activity_id
            JOIN classes c ON a.class_id = c.class_id
            JOIN users u ON a.teacher_id = u.user_id
            WHERE s.student_id = %s AND s.grade IS NOT NULL
            ORDER BY s.graded_at DESC
        ''', (session['user_id'],))
        grades = cursor.fetchall()
        
        cursor.execute('''
            SELECT AVG(grade) as avg_grade, COUNT(*) as total_graded
            FROM submissions
            WHERE student_id = %s AND grade IS NOT NULL
        ''', (session['user_id'],))
        stats = cursor.fetchone()
        
        cursor.close()
        conn.close()
        
        return render_template('dashboard/student/my_grades.html', grades=grades, stats=stats)
    except Exception as e:
        print(f"[v0] Error in student_my_grades: {str(e)}")
        flash(f'Error loading grades: {str(e)}', 'danger')
        return redirect(url_for('student_dashboard'))

@app.route('/student/profile', methods=['GET', 'POST'])
@role_required('student')
def student_profile():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        if request.method == 'POST':
            first_name = request.form.get('first_name')
            last_name = request.form.get('last_name')
            password = request.form.get('password')
            
            update_query = 'UPDATE users SET first_name = %s, last_name = %s'
            params = [first_name, last_name]
            
            if password:
                hashed_password = generate_password_hash(password)
                update_query += ', password = %s'
                params.append(hashed_password)
            
            update_query += ' WHERE user_id = %s'
            params.append(session['user_id'])
            
            cursor.execute(update_query, params)
            conn.commit()
            
            flash('Profile updated successfully.', 'success')
        
        cursor.execute('SELECT * FROM users WHERE user_id = %s', (session['user_id'],))
        user = cursor.fetchone()
        
        cursor.close()
        conn.close()
        
        return render_template('dashboard/student/profile.html', user=user)
    except Exception as e:
        flash('Error updating profile.', 'danger')
        return redirect(url_for('student_dashboard'))

@app.route('/download/<path:filename>')
@login_required
def download_file(filename):
    try:
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        if os.path.exists(file_path):
            return redirect(f'/static/uploads/{filename}')
        else:
            flash('File not found.', 'danger')
            return redirect(request.referrer)
    except Exception as e:
        flash('Error downloading file.', 'danger')
        return redirect(request.referrer)


# new
@app.route('/teacher/class/<int:class_id>/add_student', methods=['POST'])
@role_required('teacher')
def teacher_add_student(class_id):
    student_id = request.form.get('student_id')
    
    if not student_id:
        flash('Please provide a Student ID.', 'warning')
        return redirect(url_for('teacher_class_students', class_id=class_id))

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        # 1. Verify class ownership (security check)
        cursor.execute('SELECT class_id FROM classes WHERE class_id = %s AND teacher_id = %s', 
                       (class_id, session['user_id']))
        if not cursor.fetchone():
            flash('Unauthorized action.', 'danger')
            return redirect(url_for('teacher_my_classes'))

        # 2. Verify the target user exists and is a student
        cursor.execute('SELECT user_id FROM users WHERE user_id = %s AND role = "student"', (student_id,))
        student = cursor.fetchone()
        
        if not student:
            flash('No student found with that ID.', 'danger')
        else:
            # 3. Attempt enrollment (Unique constraint in DB will handle duplicates)
            try:
                cursor.execute(
                    'INSERT INTO class_enrollments (class_id, student_id) VALUES (%s, %s)',
                    (class_id, student_id)
                )
                conn.commit()
                flash('Student added successfully!', 'success')
            except mysql.connector.Error as err:
                if err.errno == 1062: # Duplicate entry error
                    flash('This student is already enrolled in this class.', 'info')
                else:
                    flash(f'Database error: {err}', 'danger')

        cursor.close()
        conn.close()
    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
        
    return redirect(url_for('teacher_class_students', class_id=class_id))

@app.route('/teacher/class/<int:class_id>/remove_student/<int:student_id>', methods=['POST'])
@role_required('teacher')
def teacher_remove_student(class_id, student_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Security check: Ensure the teacher owns this class
        cursor.execute('SELECT class_id FROM classes WHERE class_id = %s AND teacher_id = %s', 
                       (class_id, session['user_id']))
        if not cursor.fetchone():
            flash('Unauthorized action.', 'danger')
            return redirect(url_for('teacher_my_classes'))

        # Remove the enrollment record
        cursor.execute(
            'DELETE FROM class_enrollments WHERE class_id = %s AND student_id = %s',
            (class_id, student_id)
        )
        conn.commit()

        if cursor.rowcount > 0:
            flash('Student removed from class.', 'success')
        else:
            flash('Student not found in this class.', 'warning')

        cursor.close()
        conn.close()
    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
        
    return redirect(url_for('teacher_class_students', class_id=class_id))



@app.errorhandler(404)
def not_found(e):
    return render_template('404.html'), 404

if __name__ == '__main__':
    app.run(debug=True, port=5000)
