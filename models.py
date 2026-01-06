from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

class User(UserMixin):
    def __init__(self, id, username, role, name):
        self.id = id
        self.username = username
        self.role = role
        self.name = name
    
    def get_id(self):
        return str(self.id)

def get_user_by_username(username, mysql):
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
    user = cursor.fetchone()
    cursor.close()
    
    if user:
        return User(user['id'], user['username'], user['role'], user['name'])
    return None

def get_user_by_id(user_id, mysql):
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
    user = cursor.fetchone()
    cursor.close()
    
    if user:
        return User(user['id'], user['username'], user['role'], user['name'])
    return None

def verify_password(username, password, mysql):
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
    user = cursor.fetchone()
    cursor.close()
    
    if user and check_password_hash(user['password_hash'], password):
        return User(user['id'], user['username'], user['role'], user['name'])
    return None