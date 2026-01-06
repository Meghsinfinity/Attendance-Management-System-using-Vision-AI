from flask import Flask, render_template, request, jsonify, send_file, redirect, url_for, session, Response
from flask_mysqldb import MySQL
from datetime import datetime, date, timedelta
import os
import csv
import pandas as pd
import glob
from werkzeug.security import generate_password_hash, check_password_hash
import json
from io import StringIO, BytesIO
import numpy as np

app = Flask(__name__)
app.config['SECRET_KEY'] = 'Meghana@274'

# MySQL Configuration
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'attendance_user'
app.config['MYSQL_PASSWORD'] = 'attendance_password'
app.config['MYSQL_DB'] = 'attendance_system'
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'

mysql = MySQL(app)

@app.route('/')
def index():
    if 'loggedin' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        cursor = mysql.connection.cursor()
        cursor.execute('SELECT * FROM users WHERE username = %s', (username,))
        account = cursor.fetchone()
        
        if account and check_password_hash(account['password_hash'], password):
            session['loggedin'] = True
            session['id'] = account['id']
            session['username'] = account['username']
            session['role'] = account['role']
            session['name'] = account['name']
            return redirect(url_for('dashboard'))
        else:
            return render_template('login.html', error='Invalid username or password')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        name = request.form['name']
        email = request.form.get('email', '')
        role = request.form['role']
        
        hashed_password = generate_password_hash(password)
        
        cursor = mysql.connection.cursor()
        cursor.execute('SELECT * FROM users WHERE username = %s', (username,))
        existing_user = cursor.fetchone()
        
        if existing_user:
            return render_template('register.html', error='Username already exists')
        
        cursor.execute(
            'INSERT INTO users (username, password_hash, name, email, role) VALUES (%s, %s, %s, %s, %s)',
            (username, hashed_password, name, email, role)
        )
        mysql.connection.commit()
        cursor.close()
        
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/logout')
def logout():
    session.pop('loggedin', None)
    session.pop('id', None)
    session.pop('username', None)
    session.pop('role', None)
    session.pop('name', None)
    return redirect(url_for('login'))

def get_available_dates():
    """Generate dates for the last 30 days including today and check which have CSV files"""
    dates = []
    today = datetime.now().strftime('%Y-%m-%d')
    
    # Always include today
    dates.append(today)
    
    # Check for CSV files for previous days
    for i in range(1, 30):
        day = datetime.now() - timedelta(days=i)
        date_str = day.strftime('%Y-%m-%d')
        csv_path = f"attendance/{date_str}.csv"
        
        # Only include dates that have CSV files
        if os.path.exists(csv_path):
            dates.append(date_str)
    
    return dates

@app.route('/dashboard')
def dashboard():
    if 'loggedin' in session:
        # Get available dates (today + previous days with CSV files)
        dates = get_available_dates()
        return render_template('dashboard.html', username=session['username'], name=session['name'], available_dates=dates)
    return redirect(url_for('login'))

def read_attendance_from_csv(date_str):
    """Read attendance data from CSV file"""
    csv_path = f"attendance/{date_str}.csv"
    attendance_data = []
    
    if os.path.exists(csv_path):
        try:
            df = pd.read_csv(csv_path)
            for _, row in df.iterrows():
                attendance_data.append({
                    'Name': row['Name'],
                    'Time': row['Time'] if 'Time' in row and pd.notna(row['Time']) else '',
                    'Status': row['Status'],
                    'Date': date_str
                })
            print(f"📁 Loaded {len(attendance_data)} records from CSV for {date_str}")
        except Exception as e:
            print(f"❌ Error reading CSV for {date_str}: {e}")
    
    return attendance_data

def write_attendance_to_csv(date_str, attendance_data):
    """Write attendance data to CSV file"""
    csv_path = f"attendance/{date_str}.csv"
    try:
        # Convert to DataFrame and save
        df = pd.DataFrame(attendance_data)
        df.to_csv(csv_path, index=False)
        print(f"💾 Saved {len(attendance_data)} records to CSV for {date_str}")
        return True
    except Exception as e:
        print(f"❌ Error writing CSV for {date_str}: {e}")
        return False

def get_all_students():
    """Get list of all active students from database"""
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT name FROM students WHERE status = 'active' ORDER BY name")
    students = [student['name'] for student in cursor.fetchall()]
    return students

@app.route('/attendance/<date_str>')
def get_attendance(date_str):
    if 'loggedin' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    try:
        today = datetime.now().strftime('%Y-%m-%d')
        
        if date_str == today:
            # For today, use database and ensure CSV is synced
            return get_attendance_from_database(date_str)
        else:
            # For previous days, use CSV files and ensure all students are included
            return get_attendance_from_csv_with_absent(date_str)
            
    except Exception as e:
        print(f"Error in get_attendance: {e}")
        return jsonify({'error': str(e)}), 500

def get_attendance_from_database(date_str):
    """Get attendance data from database (for today) and ensure CSV is synced"""
    cursor = mysql.connection.cursor()
    
    # Get all active students
    all_students = get_all_students()
    
    attendance_data = []
    present_students = set()
    
    # Get records from database
    cursor.execute("SELECT name, time, status, date FROM attendance_records WHERE date = %s", (date_str,))
    db_records = cursor.fetchall()
    
    for record in db_records:
        attendance_data.append({
            'Name': record['name'],
            'Time': str(record['time']) if record['time'] else '',
            'Status': record['status'],
            'Date': str(record['date'])
        })
        if record['status'] == 'Present':
            present_students.add(record['name'])
    
    # Add absent records ONLY for students who don't have any record for this date
    for student in all_students:
        # Check if student already has ANY record (Present/Absent/Unknown) for this date
        student_has_any_record = any(record['Name'] == student for record in attendance_data)
        if not student_has_any_record:
            attendance_data.append({
                'Name': student,
                'Time': '',
                'Status': 'Absent',
                'Date': date_str
            })
    
    # Ensure CSV file is synced with database
    write_attendance_to_csv(date_str, attendance_data)
    
    print(f"📊 Loaded {len(attendance_data)} records from database for {date_str}")
    return jsonify(attendance_data)

def get_attendance_from_csv_with_absent(date_str):
    """Get attendance data from CSV file and ensure all students are included with Absent status if missing"""
    # Read existing CSV data
    csv_data = read_attendance_from_csv(date_str)
    
    # Get all active students
    all_students = get_all_students()
    
    # Create a dictionary of existing records by student name
    existing_records = {record['Name']: record for record in csv_data}
    
    attendance_data = []
    
    # Add all students, using existing records or creating absent records
    for student in all_students:
        if student in existing_records:
            # Use existing record from CSV
            attendance_data.append(existing_records[student])
        else:
            # Create absent record for missing student
            attendance_data.append({
                'Name': student,
                'Time': '',
                'Status': 'Absent',
                'Date': date_str
            })
    
    print(f"📁 Loaded {len(attendance_data)} records (including absent) from CSV for {date_str}")
    return jsonify(attendance_data)

@app.route('/download_csv/<date_str>')
def download_csv(date_str):
    if 'loggedin' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    try:
        today = datetime.now().strftime('%Y-%m-%d')
        
        if date_str == today:
            # For today, get from database
            return download_csv_from_database(date_str)
        else:
            # For previous days, generate CSV with all students (including absent)
            return download_csv_with_absent(date_str)
            
    except Exception as e:
        print(f"Error in download_csv: {e}")
        return jsonify({'error': str(e)}), 500

def download_csv_from_database(date_str):
    """Download CSV from database data (for today)"""
    # Get attendance data
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT name, time, status, date FROM attendance_records WHERE date = %s", (date_str,))
    records = cursor.fetchall()
    
    # Create CSV content
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(['Name', 'Time', 'Status', 'Date'])
    
    for record in records:
        writer.writerow([
            record['name'], 
            record['time'] or '', 
            record['status'], 
            record['date']
        ])
    
    # Add absent students who don't have any record
    all_students = get_all_students()
    students_with_records = [record['name'] for record in records]
    
    for student in all_students:
        if student not in students_with_records:
            writer.writerow([student,'','Absent', date_str])
    
    # Create response
    response = Response(
        output.getvalue(),
        mimetype='text/csv',
        headers={
            'Content-Disposition': f'attachment; filename=attendance_{date_str}.csv',
            'Content-Type': 'text/csv; charset=utf-8'
        }
    )
    
    return response

def download_csv_with_absent(date_str):
    """Generate CSV for previous days including absent students"""
    # Get attendance data with absent students included
    attendance_data = get_attendance_from_csv_with_absent(date_str).get_json()
    
    # Create CSV content
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(['Name', 'Time', 'Status', 'Date'])
    
    for record in attendance_data:
        writer.writerow([
            record['Name'], 
            record['Time'], 
            record['Status'], 
            record['Date']
        ])
    
    # Create response
    response = Response(
        output.getvalue(),
        mimetype='text/csv',
        headers={
            'Content-Disposition': f'attachment; filename=attendance_{date_str}.csv',
            'Content-Type': 'text/csv; charset=utf-8'
        }
    )
    
    return response

def update_csv_for_date(date_str, name, status, time_str):
    """Update CSV file for a specific date with new attendance record"""
    csv_path = f"attendance/{date_str}.csv"
    
    # Read existing CSV or create new one
    if os.path.exists(csv_path):
        df = pd.read_csv(csv_path)
    else:
        df = pd.DataFrame(columns=['Name', 'Time', 'Status', 'Date'])
    
    # Update or add record
    mask = (df['Name'] == name) & (df['Date'] == date_str)
    if mask.any():
        # Update existing record
        df.loc[mask, 'Time'] = time_str
        df.loc[mask, 'Status'] = status
    else:
        # Add new record
        new_record = pd.DataFrame({
            'Name': [name],
            'Time': [time_str],
            'Status': [status],
            'Date': [date_str]
        })
        df = pd.concat([df, new_record], ignore_index=True)
    
    # Write back to CSV
    df.to_csv(csv_path, index=False)
    print(f"💾 Updated CSV for {date_str}: {name} -> {status} at {time_str}")

@app.route('/mark_attendance', methods=['POST'])
def mark_attendance():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No JSON data received'}), 400
            
        name = data.get('name')
        status = data.get('status', 'Present')
        date_str = data.get('date', datetime.now().strftime('%Y-%m-%d'))
        time_str = data.get('time', datetime.now().strftime('%H:%M:%S'))
        
        if not name:
            return jsonify({'error': 'Name is required'}), 400
        
        cursor = mysql.connection.cursor()
        
        # Check if record exists
        cursor.execute(
            "SELECT id, status FROM attendance_records WHERE name = %s AND date = %s",
            (name, date_str)
        )
        existing = cursor.fetchone()
        
        if existing:
            # Only update if the new status is Present (don't override Present with Unknown/Absent)
            if status == 'Present' or existing['status'] != 'Present':
                cursor.execute(
                    "UPDATE attendance_records SET time = %s, status = %s WHERE id = %s",
                    (time_str, status, existing['id'])
                )
                action = "updated"
            else:
                action = "skipped (already Present)"
        else:
            # Insert new record
            cursor.execute(
                "INSERT INTO attendance_records (name, time, status, date) VALUES (%s, %s, %s, %s)",
                (name, time_str, status, date_str)
            )
            action = "added"
        
        mysql.connection.commit()
        
        # Always update CSV file for the date
        update_csv_for_date(date_str, name, status, time_str)
        
        return jsonify({'success': True, 'message': f'Attendance {action} for {name} as {status}'})
    except Exception as e:
        print(f"Error in mark_attendance: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/mark_absent', methods=['POST'])
def mark_absent():
    # Remove authentication check for API calls from attendance.py
    try:
        data = request.get_json()
        date_str = data.get('date')
        names = data.get('names', [])
        
        if not date_str:
            return jsonify({'error': 'Date is required'}), 400
        
        cursor = mysql.connection.cursor()
        marked_absent = []
        
        for name in names:
            # Check if record exists
            cursor.execute(
                "SELECT id, status FROM attendance_records WHERE name = %s AND date = %s",
                (name, date_str)
            )
            existing = cursor.fetchone()
            
            if existing:
                # Only mark as absent if not already Present
                if existing['status'] != 'Present':
                    cursor.execute(
                        "UPDATE attendance_records SET status = 'Absent', time = NULL WHERE id = %s",
                        (existing['id'],)
                    )
                    marked_absent.append(name)
                    # Update CSV
                    update_csv_for_date(date_str, name, 'Absent', '')
            else:
                # Insert new absent record
                cursor.execute(
                    "INSERT INTO attendance_records (name, status, date) VALUES (%s, %s, %s)",
                    (name, 'Absent', date_str)
                )
                marked_absent.append(name)
                # Update CSV
                update_csv_for_date(date_str, name, 'Absent', '')
        
        mysql.connection.commit()
        
        return jsonify({
            'success': True,
            'marked_absent': marked_absent,
            'message': f'Successfully marked {len(marked_absent)} students as absent'
        })
    except Exception as e:
        print(f"Error in mark_absent: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/mark_all_remaining_absent', methods=['POST'])
def mark_all_remaining_absent():
    """Mark all students as absent who don't have any attendance record for the date"""
    # Remove authentication check for API calls from attendance.py
    try:
        data = request.get_json()
        date_str = data.get('date')
        
        if not date_str:
            return jsonify({'error': 'Date is required'}), 400
        
        cursor = mysql.connection.cursor()
        
        # Get all active students
        all_students = get_all_students()
        
        # Get students who already have records for this date
        cursor.execute("SELECT name FROM attendance_records WHERE date = %s", (date_str,))
        students_with_records = [row['name'] for row in cursor.fetchall()]
        
        # Find students without any record
        students_without_records = [student for student in all_students if student not in students_with_records]
        
        # Mark them as absent
        marked_count = 0
        for student in students_without_records:
            cursor.execute(
                "INSERT INTO attendance_records (name, status, date) VALUES (%s, %s, %s)",
                (student, 'Absent', date_str)
            )
            # Update CSV
            update_csv_for_date(date_str, student, 'Absent', '')
            marked_count += 1
        
        mysql.connection.commit()
        
        return jsonify({
            'success': True,
            'message': f'Marked {marked_count} students as absent who had no attendance record'
        })
        
    except Exception as e:
        print(f"Error in mark_all_remaining_absent: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/students')
def get_students():
    if 'loggedin' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    try:
        all_students = get_all_students()
        return jsonify(all_students)
    except Exception as e:
        print(f"Error in get_students: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/get_known_students')
def get_known_students():
    # Remove authentication for API calls
    try:
        all_students = get_all_students()
        return jsonify(all_students)
    except Exception as e:
        print(f"Error in get_known_students: {e}")
        return jsonify({'error': str(e)}), 500

# New route to get scatter plot data
@app.route('/attendance_plot_data')
def attendance_plot_data():
    if 'loggedin' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    try:
        # Get all available dates
        dates = get_available_dates()
        all_students = get_all_students()
        
        plot_data = {
            'dates': [],
            'present_count': [],
            'absent_count': [],
            'attendance_rate': [],
            'student_attendance': {}
        }
        
        # Initialize student attendance tracking
        for student in all_students:
            plot_data['student_attendance'][student] = {
                'dates': [],
                'status': []
            }
        
        # Process each date
        for date_str in sorted(dates):
            if date_str == datetime.now().strftime('%Y-%m-%d'):
                # For today, get from database
                attendance_data = get_attendance_from_database(date_str).get_json()
            else:
                # For previous days, get from CSV
                attendance_data = get_attendance_from_csv_with_absent(date_str).get_json()
            
            present_count = sum(1 for record in attendance_data if record['Status'] == 'Present')
            absent_count = sum(1 for record in attendance_data if record['Status'] == 'Absent')
            total_count = len(attendance_data)
            attendance_rate = (present_count / total_count * 100) if total_count > 0 else 0
            
            plot_data['dates'].append(date_str)
            plot_data['present_count'].append(present_count)
            plot_data['absent_count'].append(absent_count)
            plot_data['attendance_rate'].append(round(attendance_rate, 2))
            
            # Track individual student attendance
            for student in all_students:
                student_record = next((record for record in attendance_data if record['Name'] == student), None)
                if student_record:
                    plot_data['student_attendance'][student]['dates'].append(date_str)
                    plot_data['student_attendance'][student]['status'].append(student_record['Status'])
        
        return jsonify(plot_data)
        
    except Exception as e:
        print(f"Error in attendance_plot_data: {e}")
        return jsonify({'error': str(e)}), 500

# Add a route to check system status
@app.route('/system_status')
def system_status():
    if 'loggedin' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    # Check for CSV files in attendance directory
    csv_files = []
    if os.path.exists('attendance'):
        csv_files = [f for f in os.listdir('attendance') if f.endswith('.csv')]
    
    status = {
        'database_connected': False,
        'trained_model_exists': os.path.exists('trained_model/encodings.pkl'),
        'attendance_dir_exists': os.path.exists('attendance'),
        'unknown_dir_exists': os.path.exists('unknown'),
        'dataset_dir_exists': os.path.exists('dataset'),
        'csv_files_count': len(csv_files),
        'csv_files': csv_files[:10],  # Show first 10 files
        'server_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }
    
    try:
        cursor = mysql.connection.cursor()
        cursor.execute("SELECT 1")
        status['database_connected'] = True
    except Exception as e:
        status['database_error'] = str(e)
    
    return jsonify(status)

# New route to get available dates - returns today + previous days with CSV files
@app.route('/available_dates')
def available_dates():
    if 'loggedin' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    try:
        dates = get_available_dates()
        return jsonify(dates)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    # Ensure required directories exist
    os.makedirs("attendance", exist_ok=True)
    os.makedirs("trained_model", exist_ok=True)
    os.makedirs("unknown", exist_ok=True)
    os.makedirs("dataset", exist_ok=True)
    
    print("🚀 Starting Attendance System...")
    print("📊 Dashboard: http://localhost:5000")
    
    app.run(debug=True, host='0.0.0.0', port=5000)