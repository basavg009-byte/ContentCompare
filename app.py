from flask import Flask, request, render_template, send_file, send_from_directory, redirect, url_for, flash, session
from flask_mail import Mail, Message
from apscheduler.schedulers.background import BackgroundScheduler
from urllib.parse import quote, unquote
import os
import pandas as pd
import requests
import requests_cache
from bs4 import BeautifulSoup
from difflib import SequenceMatcher, unified_diff
import difflib
import tempfile
import shutil
import concurrent.futures
import io
from time import time
import json
import hashlib
import secrets

# User management
USERS_FILE = 'users.json'
users = []

def load_users():
    global users
    try:
        if os.path.exists(USERS_FILE):
            with open(USERS_FILE, 'r') as f:
                users = json.load(f)
                print(f"Loaded {len(users)} users from {USERS_FILE}")
    except Exception as e:
        print(f"Error loading users: {e}")
        users = []

def save_users():
    try:
        with open(USERS_FILE, 'w') as f:
            json.dump(users, f, indent=2, default=str)
    except Exception as e:
        print(f"Error saving users: {e}")

def hash_password(password):
    salt = secrets.token_hex(8)
    hashed = hashlib.sha256((salt + password).encode()).hexdigest()
    return f"{salt}${hashed}"

def verify_password(stored, provided):
    try:
        salt, hashed = stored.split('$')
        return hashlib.sha256((salt + provided).encode()).hexdigest() == hashed
    except Exception:
        return False

def add_user(username, password, role):
    if any(u['username'] == username for u in users):
        return False, 'Username already exists.'
    if role not in ['demo', 'qa', 'business', 'admin']:
        return False, 'Invalid role.'
    user = {
        'username': username,
        'password': hash_password(password),
        'role': role
    }
    users.append(user)
    save_users()
    return True, 'User created.'

# Load users on startup
load_users()
from time import time
from datetime import datetime

# Install cache for HTTP requests
requests_cache.install_cache('content_compare_cache', expire_after=3600)  # Cache for 1 hour

# Admin data storage with JSON persistence
ADMIN_DATA_FILE = 'admin_data.json'
admin_data = []

def load_admin_data():
    """Load admin data from JSON file"""
    global admin_data
    try:
        if os.path.exists(ADMIN_DATA_FILE):
            with open(ADMIN_DATA_FILE, 'r') as f:
                admin_data = json.load(f)
                print(f"Loaded {len(admin_data)} admin records from {ADMIN_DATA_FILE}")
    except Exception as e:
        print(f"Error loading admin data: {e}")
        admin_data = []

def save_admin_data():
    """Save admin data to JSON file"""
    try:
        with open(ADMIN_DATA_FILE, 'w') as f:
            json.dump(admin_data, f, indent=2, default=str)
    except Exception as e:
        print(f"Error saving admin data: {e}")

# Load admin data on startup
load_admin_data()

# Scheduled jobs storage
SCHEDULED_JOBS_FILE = 'scheduled_jobs.json'
scheduled_jobs = {}

def load_scheduled_jobs():
    """Load scheduled jobs from JSON file"""
    global scheduled_jobs
    try:
        if os.path.exists(SCHEDULED_JOBS_FILE):
            with open(SCHEDULED_JOBS_FILE, 'r') as f:
                scheduled_jobs = json.load(f)
                print(f"Loaded {len(scheduled_jobs)} scheduled jobs")
    except Exception as e:
        print(f"Error loading scheduled jobs: {e}")
        scheduled_jobs = {}

def save_scheduled_jobs():
    """Save scheduled jobs to JSON file"""
    try:
        with open(SCHEDULED_JOBS_FILE, 'w') as f:
            json.dump(scheduled_jobs, f, indent=2, default=str)
    except Exception as e:
        print(f"Error saving scheduled jobs: {e}")

load_scheduled_jobs()

# Initialize background scheduler
scheduler = BackgroundScheduler()
scheduler.start()

# Store detailed comparison results
comparison_details = {}



from datetime import timedelta
app = Flask(__name__)
app.secret_key = secrets.token_hex(32)
# Set session to last 8 hours
app.permanent_session_lifetime = timedelta(hours=8)


# Login required decorator
from functools import wraps
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('user'):
            return redirect(url_for('login', next=request.path))
        return f(*args, **kwargs)
    return decorated_function

# Admin required decorator
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        user = session.get('user')
        if not user or user.get('role') != 'admin':
            flash('Admin access required.', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Login route
@app.route('/login', methods=['GET', 'POST'])
def login():
    error = ''
    load_users()  # Always reload users from file for latest credentials
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        user = next((u for u in users if u['username'] == username), None)
        if user and verify_password(user['password'], password):
            session['user'] = {'username': user['username'], 'role': user['role']}
            return redirect(request.args.get('next') or url_for('index'))
        else:
            error = 'Invalid username or password.'
    return render_template('login.html', error=error)

# Logout route
@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('login'))

# Email configuration - Update with your Gmail app password
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'your-email@gmail.com'  # Change to your Gmail
app.config['MAIL_PASSWORD'] = 'your-app-password'      # Change to your Gmail app password
app.config['MAIL_DEFAULT_SENDER'] = 'your-email@gmail.com'
mail = Mail(app)

# Use temporary directory for uploads in production
UPLOAD_FOLDER = os.path.join(tempfile.gettempdir(), 'content_compare_uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

def send_email_with_results(recipient_email, results_df):
    """Send comparison results via email as attachment"""
    try:
        # Create Excel file in memory
        excel_buffer = io.BytesIO()
        results_df.to_excel(excel_buffer, index=False)
        excel_buffer.seek(0)
        
        # Create email
        msg = Message(
            subject='Avnet Content Comparison Results',
            recipients=[recipient_email],
            body='Your content comparison results are ready. Please see the attached file for details.'
        )
        msg.attach('comparison_results.xlsx', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', excel_buffer.getvalue())
        
        # Send email
        mail.send(msg)
        return True
    except Exception as e:
        print(f'Error sending email: {e}')
        return False

@app.route('/', methods=['GET', 'POST'])
@login_required
def index():
    message = ""
    if request.method == 'POST':
        print("POST request received")
        file = request.files.get('file')
        email = request.form.get('email', '').strip()
        print(f"File: {file}, Email: {email}")
        if file:
            print(f"Filename: {file.filename}")
        if not file:
            message = "No file uploaded. Please select a file."
        elif not file.filename.lower().endswith(('.xlsx', '.xls')):
            message = "Please upload an Excel file (.xlsx or .xls)."
        else:
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
            file.save(filepath)
            print(f"File saved to {filepath}")
            try:
                start_time = time()
                results = process_excel(filepath)
                process_time = time() - start_time
                print(f"Processed {len(results)} rows in {process_time:.2f} seconds")
                
                summary = {
                    'pass': sum(1 for r in results if r['Result'] == 'PASS'),
                    'warning': sum(1 for r in results if r['Result'] == 'WARNING'),
                    'fail': sum(1 for r in results if r['Result'] == 'FAIL'),
                    'error': sum(1 for r in results if r['Result'] == 'ERROR')
                }
                output_excel = os.path.join(app.config['UPLOAD_FOLDER'], 'results.xlsx')
                output_csv = os.path.join(app.config['UPLOAD_FOLDER'], 'results.csv')
                df = pd.DataFrame(results)
                df.to_excel(output_excel, index=False)
                df.to_csv(output_csv, index=False)
                print("Results saved")
                
                # Send email if provided and processing took > 60 seconds
                if email and process_time > 60:
                    print(f"Sending results to {email}")
                    email_success = send_email_with_results(email, df)
                    print(f"Email sent: {email_success}")
                else:
                    email_success = False
                    print(f"No email sent - Email: {email}, Time: {process_time:.2f}s")
                
                # Log to admin data
                admin_entry = {
                    'timestamp': datetime.now().isoformat(),
                    'ip_address': request.remote_addr,
                    'email': email or 'N/A',
                    'filename': file.filename,
                    'links_count': len(results),
                    'process_time': process_time,
                    'summary': summary
                }
                admin_data.append(admin_entry)
                save_admin_data()
                print(f"Admin data logged: {len(admin_data)} total entries")
                
                # Store results in session for persistent results page
                session['results'] = results
                session['summary'] = summary
                session['process_time'] = process_time
                session['email_sent'] = email_success
                return redirect(url_for('results'))
            except Exception as e:
                print(f"Error processing file: {e}")
                message = f"Error processing file: {str(e)}"
    return render_template('upload.html', message=message)

# Persistent results page
@app.route('/results')
@login_required
def results():
    results = session.get('results')
    summary = session.get('summary')
    process_time = session.get('process_time')
    email_sent = session.get('email_sent')
    if not results or not summary or process_time is None:
        # If no results, redirect to upload
        return redirect(url_for('index'))
    return render_template('results.html', results=results, summary=summary, process_time=process_time, email_sent=email_sent)
@app.route('/download/<filename>')
@login_required
def download_file(filename):
    return send_file(os.path.join(app.config['UPLOAD_FOLDER'], filename), as_attachment=True)

@app.route('/download/template')
@login_required
def download_template():
    # serve the example Excel template from project root
    template_path = os.path.join(os.path.dirname(__file__), 'Template_file.xlsx')
    return send_file(template_path, as_attachment=True)

@app.route('/admin')
@login_required
@admin_required
def admin_dashboard():
    # Reload admin data and users on each request to ensure freshness
    global admin_data
    load_admin_data()
    load_users()
    
    # Calculate statistics
    total_comparisons = len(admin_data)
    total_links = sum(entry['links_count'] for entry in admin_data)
    total_time = sum(entry['process_time'] for entry in admin_data)
    unique_ips = len(set(entry['ip_address'] for entry in admin_data))
    unique_users = len(set(entry['email'] for entry in admin_data if entry['email']))
    
    print(f"Admin dashboard called - Data records: {len(admin_data)}, Total links: {total_links}")
    
    return render_template('admin.html', 
                         admin_data=admin_data,
                         total_comparisons=total_comparisons,
                         total_links=total_links,
                         total_time=total_time,
                         unique_ips=unique_ips,
                         unique_users=unique_users,
                         users=users)

# Route to add a user (admin only)
@app.route('/admin/add_user', methods=['POST'])
@login_required
@admin_required
def admin_add_user():
    username = request.form.get('username', '').strip()
    password = request.form.get('password', '').strip()
    role = request.form.get('role', '').strip()
    if not username or not password or not role:
        flash('All fields are required.', 'error')
        return redirect(url_for('admin_dashboard'))
    success, msg = add_user(username, password, role)
    if success:
        flash(f'User {username} created as {role}.', 'success')
    else:
        flash(msg, 'error')
    return redirect(url_for('admin_dashboard'))

@app.route('/schedule', methods=['GET', 'POST'])
@login_required
def schedule_comparison():
    message = ""
    current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    if request.method == 'POST':
        file = request.files.get('file')
        email = request.form.get('email', '').strip()
        schedule_date = request.form.get('schedule_date')
        schedule_time = request.form.get('schedule_time')
        
        if not file or not file.filename.lower().endswith(('.xlsx', '.xls')):
            message = "Please upload a valid Excel file."
        elif not schedule_date or not schedule_time:
            message = "Please select both date and time."
        else:
            # Save uploaded file
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], f"scheduled_{datetime.now().timestamp()}_{file.filename}")
            file.save(filepath)
            
            # Create job ID and store in scheduled_jobs
            job_id = f"job_{datetime.now().timestamp()}"
            scheduled_dt = f"{schedule_date}T{schedule_time}:00"
            
            scheduled_jobs[job_id] = {
                'id': job_id,
                'filename': file.filename,
                'filepath': filepath,
                'email': email,
                'scheduled_at': scheduled_dt,
                'status': 'PENDING',
                'created_at': datetime.now().isoformat()
            }
            save_scheduled_jobs()
            
            # Schedule the job
            try:
                scheduler.add_job(
                    func=execute_scheduled_comparison,
                    trigger='date',
                    run_date=scheduled_dt,
                    args=[job_id, filepath, email],
                    id=job_id,
                    replace_existing=True
                )
                message = f"✓ Comparison scheduled for {schedule_date} at {schedule_time}"
                print(f"Job {job_id} scheduled for {scheduled_dt}")
            except Exception as e:
                message = f"Error scheduling job: {str(e)}"
                print(f"Error scheduling job: {e}")
    
    # Get list of scheduled jobs
    load_scheduled_jobs()
    
    return render_template('schedule.html', message=message, scheduled_jobs=list(scheduled_jobs.values()), current_time=current_time)

@app.route('/schedule/cancel/<job_id>', methods=['POST'])
def cancel_scheduled_job(job_id):
    if job_id in scheduled_jobs:
        try:
            scheduler.remove_job(job_id)
            del scheduled_jobs[job_id]
            save_scheduled_jobs()
            return {'status': 'success', 'message': 'Job cancelled'}
        except Exception as e:
            return {'status': 'error', 'message': str(e)}
    return {'status': 'error', 'message': 'Job not found'}

@app.route('/details/<detail_id>')
@login_required
def view_comparison_details(detail_id):
    if detail_id not in comparison_details:
        return render_template('error.html', message='Comparison details not found'), 404
    
    details = comparison_details[detail_id]
    return render_template('details.html', details=details, detail_id=detail_id)


def process_excel(filepath):
    df = pd.read_excel(filepath)
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        results = list(executor.map(process_single_row, df.to_dict('records')))
    return results

def process_single_row(row):
    source_url = str(row['SourceURL']).strip()
    target_url = str(row['TargetURL']).strip()
    try:
        source_resp = requests.get(source_url, timeout=10)
        source_status = source_resp.status_code
        source_content = extract_text(source_resp.text) if source_resp.status_code == 200 else ''
        source_components = extract_components(source_resp.text) if source_resp.status_code == 200 else []
        error_source = ''
    except Exception as e:
        source_status = 'ERROR'
        source_content = ''
        source_components = []
        error_source = str(e)
    
    try:
        target_resp = requests.get(target_url, timeout=10)
        target_status = target_resp.status_code
        target_content = extract_text(target_resp.text) if target_resp.status_code == 200 else ''
        target_components = extract_components(target_resp.text) if target_resp.status_code == 200 else []
        error_target = ''
    except Exception as e:
        target_status = 'ERROR'
        target_content = ''
        target_components = []
        error_target = str(e)
    
    if source_content and target_content:
        similarity = calculate_similarity(source_content, target_content)
        if similarity >= 0.98:
            result = 'PASS'
        else:
            result = 'FAIL'
        error = ''
    else:
        similarity = 0
        result = 'ERROR'
        error = f'Source: {error_source}; Target: {error_target}'
    
    result_entry = {
        'SourceURL': source_url,
        'TargetURL': target_url,
        'SourceStatus': source_status,
        'TargetStatus': target_status,
        'SimilarityPercent': round(similarity * 100, 2),
        'Result': result,
        'ErrorDetails': error,
        'Timestamp': datetime.now().isoformat()
    }
    
    # Store detailed comparison content
    detail_id_raw = f"{source_url}_{target_url}_{datetime.now().timestamp()}"
    # Use hash for URL-safe detail_id
    detail_id = hashlib.md5(detail_id_raw.encode()).hexdigest()
    
    # Extract differences - compare data-component names considering order
    # Use difflib.Differ to detect differences including order changes
    differ = difflib.Differ()
    diff_result = list(differ.compare(source_components, target_components))
    
    # Components removed or moved (in source but missing/different in target)
    missing_in_target = [line[2:] for line in diff_result if line.startswith('- ')]
    # Components added or moved (in target but missing/different in source)
    extra_in_target = [line[2:] for line in diff_result if line.startswith('+ ')]
    
    comparison_details[detail_id] = {
        'source_url': source_url,
        'target_url': target_url,
        'source_content': source_content[:5000] if source_content else 'N/A',
        'target_content': target_content[:5000] if target_content else 'N/A',
        'similarity': similarity,
        'missing_in_target': missing_in_target[:20],  # Limit to 20 items
        'extra_in_target': extra_in_target[:20]
    }
    result_entry['detail_id'] = detail_id
    
    return result_entry

def extract_text(html):
    soup = BeautifulSoup(html, 'html.parser')
    
    # Remove header-container and its contents
    header = soup.find(id="header-container")
    if header:
        header.extract()
    
    # Remove all div.header elements and their contents
    for header_div in soup.find_all('div', class_='header'):
        header_div.extract()
    
    # Remove scripts and styles
    for script in soup(["script", "style"]):
        script.extract()
    
    text = soup.get_text()
    lines = (line.strip() for line in text.splitlines())
    chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
    text = ' '.join(chunk for chunk in chunks if chunk)
    # Remove unwanted phrases
    ignore_phrases = [
        'log in to use authoring capabilities',
        'open site menu',
        'sites'
    ]
    for phrase in ignore_phrases:
        text = text.replace(phrase, '')
    return text.lower()

def extract_components(html):
    """Extract data-component attribute values from div elements"""
    soup = BeautifulSoup(html, 'html.parser')
    
    # Remove headers before extracting components
    header = soup.find(id="header-container")
    if header:
        header.extract()
    
    for header_div in soup.find_all('div', class_='header'):
        header_div.extract()
    
    # Find all divs with data-component attribute
    components = []
    for div in soup.find_all('div', attrs={'data-component': True}):
        component_name = div.get('data-component', '').strip()
        if component_name:
            components.append(component_name)
    
    return components

def calculate_similarity(text1, text2):
    return SequenceMatcher(None, text1, text2).ratio()

def execute_scheduled_comparison(job_id, file_path, email):
    """Execute a scheduled comparison job"""
    try:
        with app.app_context():
            results = process_excel(file_path)
            process_time = 0
            summary = {
                'pass': sum(1 for r in results if r['Result'] == 'PASS'),
                'fail': sum(1 for r in results if r['Result'] == 'FAIL'),
                'error': sum(1 for r in results if r['Result'] == 'ERROR')
            }
            
            # Send results if email provided
            if email and email != 'N/A':
                df = pd.DataFrame(results)
                send_email_with_results(email, df)
            
            # Update job status
            if job_id in scheduled_jobs:
                scheduled_jobs[job_id]['status'] = 'COMPLETED'
                scheduled_jobs[job_id]['completed_at'] = datetime.now().isoformat()
                scheduled_jobs[job_id]['summary'] = summary
                save_scheduled_jobs()
            
            print(f"Scheduled job {job_id} completed successfully")
    except Exception as e:
        print(f"Error executing scheduled job {job_id}: {e}")
        if job_id in scheduled_jobs:
            scheduled_jobs[job_id]['status'] = 'FAILED'
            scheduled_jobs[job_id]['error'] = str(e)
            save_scheduled_jobs()

if __name__ == '__main__':
    # For local development
    app.run(host='0.0.0.0', debug=True)