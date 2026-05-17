from flask import Flask, request, jsonify
from flask_cors import CORS
import psycopg2
import bcrypt
import jwt
import os
import datetime
from functools import wraps

app = Flask(__name__)
CORS(app)

DATABASE_URL = os.environ.get('DATABASE_URL')
JWT_SECRET   = os.environ.get('JWT_SECRET', 'secret')

def get_db():
    return psycopg2.connect(DATABASE_URL)

def init_db():
    conn = get_db()
    cur  = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id SERIAL PRIMARY KEY,
            email VARCHAR(255) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id SERIAL PRIMARY KEY,
            user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
            title VARCHAR(255) NOT NULL,
            description TEXT,
            status VARCHAR(50) DEFAULT 'pending',
            due_date DATE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    cur.close()
    conn.close()

def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get('Authorization', '').replace('Bearer ', '')
        if not token:
            return jsonify({'error': 'Token required'}), 401
        try:
            data = jwt.decode(token, JWT_SECRET, algorithms=['HS256'])
            request.user_id = data['user_id']
        except jwt.ExpiredSignatureError:
            return jsonify({'error': 'Token expired'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'error': 'Invalid token'}), 401
        return f(*args, **kwargs)
    return decorated

# ── HEALTH ────────────────────────────────────────────────────────────────────
@app.route('/health')
def health():
    return jsonify({'status': 'ok'})

# ── AUTH ──────────────────────────────────────────────────────────────────────
@app.route('/register', methods=['POST'])
def register():
    data     = request.get_json()
    email    = data.get('email', '').strip().lower()
    password = data.get('password', '')

    if not email or not password:
        return jsonify({'error': 'Email and password required'}), 400
    if len(password) < 8:
        return jsonify({'error': 'Password must be at least 8 characters'}), 400

    password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

    conn = get_db()
    cur  = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO users (email, password_hash) VALUES (%s, %s) RETURNING id",
            (email, password_hash)
        )
        user_id = cur.fetchone()[0]
        conn.commit()
        return jsonify({'message': 'Account created', 'user_id': user_id}), 201
    except Exception as e:
        conn.rollback()
        if 'unique' in str(e).lower():
            return jsonify({'error': 'Email already registered'}), 409
        return jsonify({'error': 'Something went wrong'}), 500
    finally:
        cur.close()
        conn.close()

@app.route('/login', methods=['POST'])
def login():
    data     = request.get_json()
    email    = data.get('email', '').strip().lower()
    password = data.get('password', '')

    conn = get_db()
    cur  = conn.cursor()
    try:
        cur.execute(
            "SELECT id, password_hash FROM users WHERE email = %s",
            (email,)
        )
        user = cur.fetchone()
        if not user or not bcrypt.checkpw(password.encode(), user[1].encode()):
            return jsonify({'error': 'Invalid email or password'}), 401

        token = jwt.encode({
            'user_id': user[0],
            'exp':     datetime.datetime.utcnow() + datetime.timedelta(hours=24)
        }, JWT_SECRET, algorithm='HS256')

        return jsonify({'token': token, 'user_id': user[0]}), 200
    except Exception as e:
        return jsonify({'error': 'Something went wrong'}), 500
    finally:
        cur.close()
        conn.close()

# ── TASKS ─────────────────────────────────────────────────────────────────────
@app.route('/tasks', methods=['GET'])
@token_required
def get_tasks():
    status = request.args.get('status')
    conn   = get_db()
    cur    = conn.cursor()
    try:
        if status:
            cur.execute(
                "SELECT id, title, description, status, due_date, created_at FROM tasks WHERE user_id=%s AND status=%s ORDER BY created_at DESC",
                (request.user_id, status)
            )
        else:
            cur.execute(
                "SELECT id, title, description, status, due_date, created_at FROM tasks WHERE user_id=%s ORDER BY created_at DESC",
                (request.user_id,)
            )
        rows = cur.fetchall()
        tasks = [{
            'id':          r[0],
            'title':       r[1],
            'description': r[2],
            'status':      r[3],
            'due_date':    r[4].isoformat() if r[4] else None,
            'created_at':  r[5].isoformat() if r[5] else None
        } for r in rows]
        return jsonify(tasks), 200
    except Exception as e:
        return jsonify({'error': 'Something went wrong'}), 500
    finally:
        cur.close()
        conn.close()

@app.route('/tasks', methods=['POST'])
@token_required
def create_task():
    data        = request.get_json()
    title       = data.get('title', '').strip()
    description = data.get('description', '')
    due_date    = data.get('due_date')

    if not title:
        return jsonify({'error': 'Title is required'}), 400

    conn = get_db()
    cur  = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO tasks (user_id, title, description, due_date) VALUES (%s, %s, %s, %s) RETURNING id",
            (request.user_id, title, description, due_date)
        )
        task_id = cur.fetchone()[0]
        conn.commit()
        return jsonify({'message': 'Task created', 'task_id': task_id}), 201
    except Exception as e:
        conn.rollback()
        return jsonify({'error': 'Something went wrong'}), 500
    finally:
        cur.close()
        conn.close()

@app.route('/tasks/<int:task_id>', methods=['PUT'])
@token_required
def update_task(task_id):
    data        = request.get_json()
    title       = data.get('title', '').strip()
    description = data.get('description', '')
    status      = data.get('status', 'pending')
    due_date    = data.get('due_date')

    if not title:
        return jsonify({'error': 'Title is required'}), 400

    allowed = ['pending', 'in_progress', 'done']
    if status not in allowed:
        return jsonify({'error': f'Status must be one of: {", ".join(allowed)}'}), 400

    conn = get_db()
    cur  = conn.cursor()
    try:
        cur.execute(
            """
            UPDATE tasks SET title=%s, description=%s, status=%s, due_date=%s
            WHERE id=%s AND user_id=%s
            """,
            (title, description, status, due_date, task_id, request.user_id)
        )
        if cur.rowcount == 0:
            return jsonify({'error': 'Task not found'}), 404
        conn.commit()
        return jsonify({'message': 'Task updated'}), 200
    except Exception as e:
        conn.rollback()
        return jsonify({'error': 'Something went wrong'}), 500
    finally:
        cur.close()
        conn.close()

@app.route('/tasks/<int:task_id>', methods=['DELETE'])
@token_required
def delete_task(task_id):
    conn = get_db()
    cur  = conn.cursor()
    try:
        cur.execute(
            "DELETE FROM tasks WHERE id=%s AND user_id=%s",
            (task_id, request.user_id)
        )
        if cur.rowcount == 0:
            return jsonify({'error': 'Task not found'}), 404
        conn.commit()
        return jsonify({'message': 'Task deleted'}), 200
    except Exception as e:
        conn.rollback()
        return jsonify({'error': 'Something went wrong'}), 500
    finally:
        cur.close()
        conn.close()

if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=5000, debug=False)