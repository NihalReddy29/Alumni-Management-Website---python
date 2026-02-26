from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import sqlite3
import google.generativeai as genai
import os

from dotenv import load_dotenv


load_dotenv()

key = os.getenv("GEMINI_API_KEY")
if not key:
    raise RuntimeError("GEMINI_API_KEY not found")

genai.configure(api_key=key)


model_name = "gemini-pro" 
try:
    print("--- Searching for available models ---")
    available_models = []
    for m in genai.list_models():
        if 'generateContent' in m.supported_generation_methods:
            available_models.append(m.name)
    
    print("Found models:", available_models)
    
   
    priorities = ["models/gemini-1.5-flash", "models/gemini-1.5-pro", "models/gemini-pro"]
    for p in priorities:
        if p in available_models:
            model_name = p
            break
    else:
        if available_models:
            model_name = available_models[0]

    print(f"✅ Selected Model: {model_name}")

except Exception as e:
    print(f"⚠️ Model list failed: {e}. Defaulting to {model_name}")

model = genai.GenerativeModel(model_name)

app = Flask(__name__)
app.secret_key = 'supersecretkey' 




UPLOAD_FOLDER = 'static/profile_pics'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def get_db_connection():
    conn = sqlite3.connect('users.db')
    conn.row_factory = sqlite3.Row
    return conn


def create_table():
    conn = get_db_connection()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            email TEXT,
            password TEXT NOT NULL,
            role TEXT CHECK(role IN ('student','alumni'))
        )
    ''')
    extra_columns = ['bio', 'skills', 'job', 'experience', 'profile_pic', 'linkedin', 'github']
    existing_cols = [col['name'] for col in conn.execute("PRAGMA table_info(users)").fetchall()]
    for col in extra_columns:
        if col not in existing_cols:
            conn.execute(f'ALTER TABLE users ADD COLUMN {col} TEXT;')
    conn.commit()
    conn.close()



def create_mentorship_table():
    conn = get_db_connection()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS mentorship_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER,
            skills TEXT,
            job_interest TEXT,
            goal TEXT,
            FOREIGN KEY (student_id) REFERENCES users (id)
        )
    ''')
    conn.commit()
    conn.close()

create_mentorship_table()


JOB_OPTIONS = [
    'Web Developer',
    'App Developer',
    'ML Engineer',
    'Data Analyst',
    'Security Analyst',
    'Cloud Engineer',
    'Network Engineer'
]


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()
        role = request.form.get('role', '').strip().lower()
        bio = request.form.get('bio', '').strip()
        skills = request.form.get('skills', '').strip()
        job = request.form.get('job', '').strip()
        experience = request.form.get('experience', '').strip()

        if role not in ['student', 'alumni']:
            return render_template('register.html', error="Role must be 'student' or 'alumni'", job_options=JOB_OPTIONS)
        #    if job not in JOB_OPTIONS:
        #    return render_template('register.html', error="Invalid job selection", job_options=JOB_OPTIONS)

        if not username or not password:
            return render_template('register.html', error="Username and password are required", job_options=JOB_OPTIONS)
        if email and '@' not in email:
            return render_template('register.html', error="Invalid email address", job_options=JOB_OPTIONS)

        conn = get_db_connection()
        existing_user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
        if existing_user:
            conn.close()
            return render_template('register.html', error="Username already exists", job_options=JOB_OPTIONS)

        hashed_password = generate_password_hash(password)
        conn.execute('''
            INSERT INTO users (username, email, password, role, bio, skills, job, experience)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (username, email, hashed_password, role, bio, skills, job, experience))
        conn.commit()
        conn.close()
        flash("✅ Registration successful! Please log in.", "success")
        return redirect(url_for('login'))

    return render_template('register.html', job_options=JOB_OPTIONS)


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
        conn.close()
        if not user:
            return render_template('login.html', error="User not found")
        if not check_password_hash(user['password'], password):
            return render_template('login.html', error="Wrong password")
        session['user_id'] = user['id']
        session['username'] = user['username']
        session['role'] = (user['role'] or '').lower()
        return redirect(url_for('dashboard'))
    return render_template('login.html')


@app.route('/', methods=['GET', 'POST'])
def dashboard():
    if 'username' not in session:
        return redirect(url_for('login'))
    conn = get_db_connection()
    search_query = request.form.get('search', '').strip()
    query = "SELECT * FROM users WHERE id != ?"
    params = [session['user_id']]
    if search_query:
        query += " AND (username LIKE ? OR skills LIKE ? OR job LIKE ?)"
        params.extend([f"%{search_query}%", f"%{search_query}%", f"%{search_query}%"])
    users = conn.execute(query, params).fetchall()
    conn.close()
    return render_template('dashboard.html',
                           users=users,
                           current_user=session['username'],
                           search_query=search_query,
                           upload_folder=app.config['UPLOAD_FOLDER'])



@app.route('/networking_hub', methods=['GET', 'POST'])
def networking_hub():
   
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    current_user = conn.execute('SELECT * FROM users WHERE id = ?', (session['user_id'],)).fetchone()

  
    search_query = request.form.get('search', '').strip()

   
    if search_query:
        alumni = conn.execute("""
            SELECT * FROM users
            WHERE role = 'alumni'
            AND (username LIKE ? OR skills LIKE ? OR job LIKE ? OR bio LIKE ?)
        """, (
            f"%{search_query}%",
            f"%{search_query}%",
            f"%{search_query}%",
            f"%{search_query}%"
        )).fetchall()
    else:
        alumni = conn.execute("""
            SELECT * FROM users
            WHERE role = 'alumni'
        """).fetchall()

    conn.close()

   
    return render_template(
        'networking_hub.html',
        current_user=current_user,
        alumni=alumni,
        search_query=search_query,
        upload_folder=app.config['UPLOAD_FOLDER']
    )



@app.route('/profile')
def my_profile():
    if 'username' not in session:
        return redirect(url_for('login'))
    return redirect(url_for('view_profile', username=session['username']))

@app.route('/profile/<username>')
def view_profile(username):
    if 'username' not in session:
        return redirect(url_for('login'))
    conn = get_db_connection()
    user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
    conn.close()
    if not user:
        return "User not found", 404
    return render_template('profile_view.html', user=user, upload_folder=app.config['UPLOAD_FOLDER'])

@app.route('/edit_profile', methods=['GET', 'POST'])
def edit_profile():
    if 'user_id' not in session:
        flash("Please log in first.", "danger")
        return redirect(url_for('login'))

    conn = get_db_connection()
    user = conn.execute('SELECT * FROM users WHERE id = ?', (session['user_id'],)).fetchone()

    if not user:
        conn.close()
        flash("User not found!", "danger")
        return redirect(url_for('login'))

    if request.method == 'POST':
      
        username = request.form.get('username', user['username']).strip()
        email = request.form.get('email', user['email']).strip()
        bio = request.form.get('bio', user['bio'])
        skills = request.form.get('skills', user['skills'])
        linkedin = request.form.get('linkedin', user['linkedin'])
        github = request.form.get('github', user['github'])

       
        job = user['job']
        experience = user['experience']
        if user['role'] == 'alumni':
            job = request.form.get('job', user['job'])
            experience = request.form.get('experience', user['experience'])

            if job and job not in JOB_OPTIONS:
                flash("Invalid job selection!", "danger")
                conn.close()
                return redirect(url_for('edit_profile'))

       
        profile_pic = user['profile_pic']
        if 'profile_pic' in request.files:
            file = request.files['profile_pic']
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                profile_pic = filename

      
        conn.execute('''
            UPDATE users
            SET username=?, email=?, bio=?, skills=?, job=?, experience=?, 
                linkedin=?, github=?, profile_pic=?
            WHERE id=?
        ''', (username, email, bio, skills, job, experience,
              linkedin, github, profile_pic, session['user_id']))
        conn.commit()
        conn.close()

        flash("✅ Profile updated successfully!", "success")
        return redirect(url_for('my_profile'))

 
    profile_pic_url = None
    if user['profile_pic']:
        profile_pic_url = url_for('static', filename='profile_pics/' + user['profile_pic'])

    conn.close()
    return render_template('profile_edit.html', user=user, job_options=JOB_OPTIONS, profile_pic_url=profile_pic_url)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# -- Mentorship --
@app.route("/mentorship", methods=["GET", "POST"])
def mentorship():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    user = conn.execute('SELECT * FROM users WHERE id = ?', (session['user_id'],)).fetchone()
    role = (user['role'] or '').lower()

    JOB_OPTIONS = [
        'Web Developer',
        'App Developer',
        'ML Engineer',
        'Data Analyst',
        'Security Analyst',
        'Cloud Engineer',
        'Network Engineer'
    ]

    # --student view ----------
    if role == 'student':
        alumni_list = []
        selected_job = None

        if request.method == 'POST':
            selected_job = request.form.get('job_interest', '').strip()
            skills = request.form.get('skills', '').strip()
            goal = request.form.get('goal', '').strip()

            if selected_job not in JOB_OPTIONS:
                flash("Invalid job selection!", "danger")
                conn.close()
                return redirect(url_for('mentorship'))

            conn.execute('''
                INSERT INTO mentorship_requests (student_id, skills, job_interest, goal)
                VALUES (?, ?, ?, ?)
            ''', (session['user_id'], skills, selected_job, goal))
            conn.commit()

        
            alumni_list = conn.execute('''
                SELECT * FROM users
                WHERE role = 'alumni' AND LOWER(job) = LOWER(?)
            ''', (selected_job,)).fetchall()

            flash(f"✅ Found {len(alumni_list)} alumni with job '{selected_job}'!", "success")

        conn.close()
        return render_template(
            'mentorship_student.html',
            user=user,
            alumni_list=alumni_list,
            job_options=JOB_OPTIONS,
            selected_job=selected_job,
            upload_folder=app.config['UPLOAD_FOLDER']
        )

    # -- alumni view --
    elif role == 'alumni':
        if request.method == 'POST':
            action = request.form.get('action')
            if action == 'clear':
                conn.execute('DELETE FROM mentorship_requests')
                conn.commit()
                flash("All mentorship requests cleared successfully!", "info")

       
        alumni_skills = (user['skills'] or '').lower()
        alumni_job = (user['job'] or '').lower()

        requests = conn.execute('''
            SELECT mr.*, u.username, u.skills AS user_skills, u.job AS user_job
            FROM mentorship_requests mr
            JOIN users u ON mr.student_id = u.id
            WHERE LOWER(mr.skills) LIKE ? OR LOWER(mr.job_interest) LIKE ?
        ''', (f'%{alumni_skills}%', f'%{alumni_job}%')).fetchall()

        conn.close()

        return render_template(
            'mentorship_mentor.html',
            user=user,
            requests=requests,
            upload_folder=app.config['UPLOAD_FOLDER']
        )

    # --invalid role--
    else:
        conn.close()
        flash("Invalid role detected!", "warning")
        return redirect(url_for('dashboard'))


    # --student view--
    if role == 'student':
        alumni_list = []
        selected_job = None

        if request.method == 'POST':
            selected_job = request.form.get('job_interest', '').strip()
            skills = request.form.get('skills', '').strip()
            goal = request.form.get('goal', '').strip()

            if selected_job not in JOB_OPTIONS:
                flash("Invalid job selection!", "danger")
                conn.close()
                return redirect(url_for('mentorship'))

          
            conn.execute('''
                INSERT INTO mentorship_requests (student_id, skills, job_interest, goal)
                VALUES (?, ?, ?, ?)
            ''', (session['user_id'], skills, selected_job, goal))
            conn.commit()

          
            alumni_list = conn.execute('''
                SELECT * FROM users
                WHERE role = 'alumni' AND LOWER(job) = LOWER(?)
            ''', (selected_job,)).fetchall()

            flash(f"✅ Found {len(alumni_list)} alumni with job '{selected_job}'!", "success")

        conn.close()
        return render_template(
            'mentorship_student.html',
            user=user,
            alumni_list=alumni_list,
            job_options=JOB_OPTIONS,
            selected_job=selected_job,
            upload_folder=app.config['UPLOAD_FOLDER']
        )

    # -- alumni view--
    elif role == 'alumni':
        alumni_skills = (user['skills'] or '').lower()
        alumni_job = (user['job'] or '').lower()
        requests = conn.execute('''
            SELECT mr.*, u.username, u.skills AS user_skills, u.job AS user_job
            FROM mentorship_requests mr
            JOIN users u ON mr.student_id = u.id
            WHERE LOWER(mr.skills) LIKE ? OR LOWER(mr.job_interest) LIKE ?
        ''', (f'%{alumni_skills}%', f'%{alumni_job}%')).fetchall()
        conn.close()
        return render_template(
            'mentorship_mentor.html',
            user=user,
            requests=requests,
            upload_folder=app.config['UPLOAD_FOLDER']
        )

    
    else:
        conn.close()
        flash("Invalid role detected!", "warning")
        return redirect(url_for('dashboard'))

    if role == 'student':
        alumni_list = []
        selected_job = None

      
        JOB_OPTIONS = [
            "Web developer", "Data scientist", "UI/UX designer",
            "Cybersecurity", "AI engineer", "Mobile developer",
            "Cloud engineer", "Product manager"
        ]

        if request.method == 'POST':
            selected_job = request.form.get('job_interest', '').strip()
            skills = request.form.get('skills', '').strip()
            goal = request.form.get('goal', '').strip()

            if selected_job not in JOB_OPTIONS:
                flash("Invalid job selection!", "danger")
                return redirect(url_for('mentorship'))

          
            conn.execute('''
                INSERT INTO mentorship_requests (student_id, skills, job_interest, goal)
                VALUES (?, ?, ?, ?)
            ''', (session['user_id'], skills, selected_job, goal))
            conn.commit()

          
            alumni_list = conn.execute('''
                SELECT * FROM users
                WHERE role = 'alumni' AND LOWER(job) = LOWER(?)
            ''', (selected_job,)).fetchall()

            flash(f"✅ Found {len(alumni_list)} alumni with job '{selected_job}'!", "success")

        conn.close()
        return render_template(
            'mentorship_student.html',
            user=user,
            alumni_list=alumni_list,
            job_options=JOB_OPTIONS,
            selected_job=selected_job,
            upload_folder=app.config['UPLOAD_FOLDER']
        )

   
    elif role == 'alumni':
        alumni_skills = (user['skills'] or '').lower()
        alumni_job = (user['job'] or '').lower()
        requests = conn.execute('''
            SELECT mr.*, u.username, u.skills AS user_skills, u.job AS user_job
            FROM mentorship_requests mr
            JOIN users u ON mr.student_id = u.id
            WHERE LOWER(mr.skills) LIKE ? OR LOWER(mr.job_interest) LIKE ?
        ''', (f'%{alumni_skills}%', f'%{alumni_job}%')).fetchall()
        conn.close()
        return render_template('mentorship_mentor.html', user=user, requests=requests, upload_folder=app.config['UPLOAD_FOLDER'])

  
    else:
        conn.close()
        flash("Your account role is invalid! Please contact admin.", "warning")
        return redirect(url_for('dashboard'))

@app.route("/ai_chat")
def ai_chat():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return render_template("chatbot.html")

@app.route("/ai_chat_api", methods=["POST"])
def ai_chat_api():
    try:
        data = request.get_json()
        user_message = data.get("message", "").strip()
        if not user_message:
            return {"reply": "Please type a message."}

        response = model.generate_content(user_message)
        return {"reply": response.text}

    except Exception as e:
        import traceback
        error_msg = traceback.format_exc()
        print("🔥 GEMINI ERROR:", error_msg)
        with open("error_log.txt", "w", encoding="utf-8") as f:
            f.write(str(error_msg))
        return {"reply": f"AI service error. Check server logs. Error: {str(e)}"}


if __name__ == "__main__":
    app.run(debug=True)  