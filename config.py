import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'Meghana@274'
    MYSQL_HOST = os.environ.get('MYSQL_HOST') or 'localhost'
    MYSQL_USER = os.environ.get('MYSQL_USER') or 'attendance_user'
    MYSQL_PASSWORD = os.environ.get('MYSQL_PASSWORD') or 'attendance_password'
    MYSQL_DB = os.environ.get('MYSQL_DB') or 'attendance_system'