import os
import sqlite3
from flask import send_from_directory
from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
import re, uuid
from datetime import datetime, timedelta

app = Flask(__name__, static_folder='../sky', static_url_path='')
CORS(app)

# DATABASE (easy)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# ================= DATABASE MODELS =================

class Admin(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100))
    email = db.Column(db.String(100), unique=True)
    password = db.Column(db.String(200))

#============opportunity model=================
class Opportunity(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    admin_id = db.Column(db.Integer)  # link to admin
    name = db.Column(db.String(200))
    duration = db.Column(db.String(50))
    start_date = db.Column(db.String(50))
    description = db.Column(db.Text)
    skills = db.Column(db.String(200))
    category = db.Column(db.String(50))
    future_opportunities = db.Column(db.String(200))
    max_applicants = db.Column(db.Integer)


def init_db():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS opportunities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            admin_id INTEGER,
            name TEXT,
            duration TEXT,
            start_date TEXT,
            description TEXT,
            skills TEXT,
            category TEXT,
            future_opportunities TEXT,
            max_applicants INTEGER
        )
    ''')

    conn.commit()
    conn.close()

init_db()

@app.route('/api/opportunities', methods=['POST'])
def add_opportunity():
    data = request.json

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    cursor.execute('''
        INSERT INTO opportunities
        (admin_id, name, duration, start_date, description, skills, category, future_opportunities, max_applicants)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        data.get('admin_id'),
        data.get('name'),
        data.get('duration'),
        data.get('start_date'),
        data.get('description'),
        data.get('skills'),
        data.get('category'),
        data.get('future_opportunities'),
        data.get('max_applicants')
    ))

    conn.commit()
    conn.close()

    return jsonify({"message": "Saved to database"})

@app.route('/api/opportunities', methods=['GET'])
def get_opportunities():

    print("Fetching admin_id:", request.args.get('admin_id'))  # 👈 ADD HERE

    admin_id = request.args.get('admin_id')

    if not admin_id:
        return jsonify([])

    opps = Opportunity.query.filter_by(admin_id=int(admin_id)).all()

    result = []
    for o in opps:
        result.append({
            "id": o.id,
            "name": o.name,
            "category": o.category,
            "duration": o.duration,
            "start_date": o.start_date,
            "description": o.description
        })

    return jsonify(result)

class PasswordReset(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(100))
    token = db.Column(db.String(200))
    expiry = db.Column(db.DateTime)

# ================= HELPER =================

def is_valid_email(email):
    return re.match(r"[^@]+@[^@]+\.[^@]+", email)

# ================= SIGNUP =================

@app.route('/api/signup', methods=['POST'])
def signup():
    data = request.json

    full_name = data.get('full_name')
    email = data.get('email')
    password = data.get('password')

    # frontend may send confirm or confirm_password
    confirm = data.get('confirm') or data.get('confirm_password')

    # VALIDATIONS
    if not full_name or not email or not password or not confirm:
        return jsonify({'error': 'All fields are required'}), 400

    if not is_valid_email(email):
        return jsonify({'error': 'Invalid email'}), 400

    if len(password) < 8:
        return jsonify({'error': 'Password must be at least 8 characters'}), 400

    if password != confirm:
        return jsonify({'error': 'Passwords do not match'}), 400

    if Admin.query.filter_by(email=email).first():
        return jsonify({'error': 'Account already exists'}), 400

    # SAVE
    hashed_pw = generate_password_hash(password)

    user = Admin(full_name=full_name, email=email, password=hashed_pw)
    db.session.add(user)
    db.session.commit()

    return jsonify({'message': 'Signup successful'})


# ================= LOGIN =================

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json

    email = data.get('email')
    password = data.get('password')

    # ⚠️ Make sure values exist
    if not email or not password:
        return jsonify({'error': 'Invalid email or password'}), 400

    user = Admin.query.filter_by(email=email).first()

    # ✅ Always return SAME error for login
    if not user:
        return jsonify({'error': 'Invalid email or password'}), 401

    if not check_password_hash(user.password, password):
        return jsonify({'error': 'Invalid email or password'}), 401

    return jsonify({
        'success': True,
        'admin_id': user.id
    })


# ================= FORGOT PASSWORD =================

@app.route('/api/forgot-password', methods=['POST'])
def forgot_password():
    data = request.json
    email = data.get('email')

    user = Admin.query.filter_by(email=email).first()

    if user:
        token = str(uuid.uuid4())
        expiry = datetime.utcnow() + timedelta(hours=1)

        reset = PasswordReset(email=email, token=token, expiry=expiry)
        db.session.add(reset)
        db.session.commit()

        # Just print (no email sending required)
        print(f"Reset link: http://localhost:5000/reset/{token}")

    # ALWAYS SAME RESPONSE
    return jsonify({
        'message': 'If the email exists, a reset link has been generated'
    })


# ================= RESET PASSWORD =================

@app.route('/api/reset/<token>', methods=['POST'])
def reset_password(token):
    data = request.json
    new_password = data.get('password')

    record = PasswordReset.query.filter_by(token=token).first()

    if not record:
        return jsonify({'error': 'Invalid link'}), 400

    if datetime.utcnow() > record.expiry:
        return jsonify({'error': 'Link expired'}), 400

    user = Admin.query.filter_by(email=record.email).first()
    user.password = generate_password_hash(new_password)

    db.session.commit()

    return jsonify({'message': 'Password reset successful'})


import os
from flask import send_file

@app.route('/')
def home():
    base_dir = os.path.dirname(os.path.abspath(__file__))

    file_path = os.path.join(base_dir, '..', 'sky', 'admin.html')

    print("Loading file from:", file_path)  # debug

    return app.send_static_file('admin.html')
# ================= RUN =================

if __name__ == "__main__":
    with app.app_context():
        db.create_all()  # creates database.db automatically
    app.run(debug=True)