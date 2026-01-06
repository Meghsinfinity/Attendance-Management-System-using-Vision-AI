# init_db.py - Database initialization with corrected names
from app import app, mysql
from werkzeug.security import generate_password_hash
import os

def init_database():
    """Initialize database with all tables and sample data"""
    with app.app_context():
        try:
            cursor = mysql.connection.cursor()
            
            # Create database if it doesn't exist
            cursor.execute("CREATE DATABASE IF NOT EXISTS attendance_system")
            cursor.execute("USE attendance_system")
            
            # Drop existing tables if they exist
            print("🗑️  Dropping existing tables...")
            cursor.execute("DROP TABLE IF EXISTS attendance_records")
            cursor.execute("DROP TABLE IF EXISTS students") 
            cursor.execute("DROP TABLE IF EXISTS users")
            
            # Create users table
            print("📊 Creating users table...")
            cursor.execute("""
                CREATE TABLE users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(80) UNIQUE NOT NULL,
                    password_hash VARCHAR(120) NOT NULL,
                    role ENUM('teacher', 'student') NOT NULL,
                    name VARCHAR(100) NOT NULL,
                    email VARCHAR(120),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Create students table
            print("📊 Creating students table...")
            cursor.execute("""
                CREATE TABLE students (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100) NOT NULL UNIQUE,
                    email VARCHAR(120),
                    status ENUM('active', 'inactive') DEFAULT 'active',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Create attendance_records table
            print("📊 Creating attendance_records table...")
            cursor.execute("""
                CREATE TABLE attendance_records (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100) NOT NULL,
                    time TIME,
                    status ENUM('Present', 'Absent', 'Unknown') NOT NULL,
                    date DATE NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_date (date),
                    INDEX idx_name_date (name, date),
                    UNIQUE KEY unique_attendance (name, date)
                )
            """)
            
            # Add default admin user
            print("👤 Creating admin user...")
            password_hash = generate_password_hash('admin123')
            cursor.execute(
                "INSERT IGNORE INTO users (username, password_hash, role, name, email) VALUES (%s, %s, %s, %s, %s)",
                ('admin', password_hash, 'teacher', 'Administrator', 'admin@example.com')
            )
            
            # Add ALL sample students with CORRECTED NAMES matching your dataset
            print("🎓 Adding all students")
            sample_students = [
                ('AMRUTHA','amrutha@example.com'),
                ('AMULYA', 'amulya@example.com'),
                ('AYEESHA BEE','ayeeshabee@example.com'),
                ('CHANDRIKA','chandrika@example.com'),
                ('DIVYA', 'divya@example.com'),
                ('HOLIKA', 'holika@example.com'),
                ('KAUSHIK', 'kaushik@example.com'),
                ('MANASA S', 'manasas@example.com'),
                ('MEGHANA M','meghana@example.com'),
                ('NEHA S', 'nehas@example.com'),
                ('NISARGA', 'nisarga@example.com'),
                ('POOJA', 'pooja@example.com'),
                ('PRAGNA', 'pragna@example.com'),
                ('RAKSHITHA','rakshitha@example.com'),
                ('RATHEEKSHA', 'ratheeksha@example.com'),
                ('RUQSAR', 'ruqsar@example.com'),
                ('SAHANA', 'sahana@example.com'),
                ('SANGEETHA', 'sangeetha@example.com'),
                ('SAPTHAMI','sapthami@example.com'),
                ('SHAMIKA SHETTY', 'shamika@example.com'),
                ('SHARON','sharon@example.com'),
                ('SHARON JESSY','sharonjessy@example.com'),
                ('SHREYA','shreya@example.com'),
                ('SHWETHA', 'shwetha@example.com'),
                ('SNEHA', 'sneha@example.com'),
                ('SRI CHANDANA', 'srichandana@example.com'),
                ('TANMAYI', 'tanmayi@example.com'),
                ('THILAK', 'thilak@example.com'),
                ('USHA RANI', 'usharani@example.com'),
                ('VAISHNAVI POOJA', 'vaishnavipooja@example.com'),
                ('VAISHNAVI SHASHIKANTH', 'vaishnavishashikanth@example.com'),
                ('VENNELA', 'vennela@example.com'),
                ('VISMITHA','vismitha@example.com'),
                ('YASHWANTHI', 'yashwanthi@example.com'),
                ]
            
            for name, email in sample_students:
                cursor.execute(
                    "INSERT IGNORE INTO students (name, email) VALUES (%s, %s)",
                    (name, email)
                )
                print(f"   ✅ Added: {name}")
            
            mysql.connection.commit()
            cursor.close()
            
            print("🎉 Database initialized successfully with CORRECTED sample data!")
            print("📋 Total students added:", len(sample_students))
            
        except Exception as e:
            print(f"❌ Error initializing database: {e}")
            return False
    
    return True

def cleanup_files():
    """Clean up CSV files and other data - but keep previous day files"""
    import os
    import shutil
    from datetime import datetime
    
    today = datetime.now().strftime("%Y-%m-%d")
    
    # Only clean today's CSV if exists (optional)
    today_csv = f"attendance/{today}.csv"
    if os.path.exists(today_csv):
        try:
            os.remove(today_csv)
            print(f"🗑️  Removed today's CSV: {today_csv}")
        except Exception as e:
            print(f"⚠️  Could not remove {today_csv}: {e}")
    
    # Clean unknown directory (keep only files older than 7 days)
    if os.path.exists("unknown"):
        for file in os.listdir("unknown"):
            file_path = os.path.join("unknown", file)
            try:
                # Only remove files from today during initialization
                if os.path.isfile(file_path) and today in file:
                    os.remove(file_path)
                    print(f"🗑️  Removed: {file_path}")
            except Exception as e:
                print(f"⚠️  Could not remove {file_path}: {e}")
    
    # Recreate directories if they don't exist
    os.makedirs("attendance", exist_ok=True)
    os.makedirs("unknown", exist_ok=True)
    os.makedirs("trained_model", exist_ok=True)
    os.makedirs("dataset", exist_ok=True)
    
    print("📁 File cleanup completed")

if __name__ == '__main__':
    print("=" * 60)
    print("🚀 COMPLETE DATABASE RECREATION SYSTEM")
    print("💡 Using CORRECTED student names matching dataset")
    print("=" * 60)
    
    # Clean up files first (preserves previous data)
    cleanup_files()
    
    # Initialize database
    with app.app_context():
        if init_database():
            print("\n✅ SUCCESS: System is ready to use!")
        else:
            print("\n❌ FAILED: Database initialization failed!")
    
    print("\n" + "=" * 60)