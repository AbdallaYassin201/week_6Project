# app.py
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from datetime import datetime, timedelta, timezone
from jwt import JWT, jwk_from_dict
from config import Config
from db import engine
from sqlalchemy import select, insert, update, func
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.security import generate_password_hash, check_password_hash
import base64
from functools import wraps

from models import users, analysis_history

app = Flask(__name__)
app.config.from_object(Config)

JWT_SECRET = app.config['SECRET_KEY']
JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=1)

def base64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("utf-8")

encoded_secret = base64url_encode(JWT_SECRET.encode())
jwt_instance = JWT()
jwt_key = jwk_from_dict({"k": encoded_secret, "kty": "oct"})

def create_access_token(data: dict, expires_delta: timedelta = None):
    payload = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=15)
    payload.update({"exp": int(expire.timestamp()), "iat": int(datetime.now(timezone.utc).timestamp())})
    return jwt_instance.encode(payload, jwt_key, alg="HS256")

def set_access_cookies(response, token):
    response.set_cookie('access_token', token, httponly=True, secure=False, samesite='Lax')
    return response

def unset_jwt_cookies(response):
    response.set_cookie('access_token', '', expires=0)
    return response

def decode_token(token):
    try:
        return jwt_instance.decode(token, jwt_key, do_verify=True)
    except Exception:
        return None

def get_jwt_identity_from_request():
    token = request.cookies.get('access_token')
    if not token:
        return None
    payload = decode_token(token)
    return payload.get('sub') if payload else None

def is_api_request():
    return request.path.startswith('/api/')

def jwt_required(view_func):
    """Custom decorator to protect routes"""
    from functools import wraps
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        user_id = get_jwt_identity_from_request()
        if user_id is None:
            if is_api_request():
                return jsonify({'error': 'Unauthorized'}), 401
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('login'))
        request.current_user_id = int(user_id)
        return view_func(*args, **kwargs)
    return wrapper

def admin_required(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        user_id = get_jwt_identity_from_request()
        if user_id is None:
            flash('Please log in.', 'warning')
            return redirect(url_for('login'))
        user = get_user_by_id(int(user_id))
        if not user or not user.get('is_admin'):
            flash('Admin access required.', 'danger')
            return redirect(url_for('analyze'))
        request.current_user_id = int(user_id)
        request.current_user = user
        return view_func(*args, **kwargs)
    return wrapper

# ---------------------------
# Helper: Sentiment analysis (simple rule‑based)
# ---------------------------
def analyze_sentiment(text):
    if not text.strip():
        return "neutral", 0.0
    positive_words = ['good', 'great', 'excellent', 'happy', 'love', 'amazing']
    negative_words = ['bad', 'terrible', 'sad', 'hate', 'awful', 'poor']
    text_lower = text.lower()
    pos_count = sum(word in text_lower for word in positive_words)
    neg_count = sum(word in text_lower for word in negative_words)
    if pos_count > neg_count:
        label = "positive"
        confidence = 0.7 + (pos_count * 0.1)
    elif neg_count > pos_count:
        label = "negative"
        confidence = 0.7 + (neg_count * 0.1)
    else:
        label = "neutral"
        confidence = 0.5
    confidence = min(confidence, 0.99)
    return label, round(confidence, 2)

# ---------------------------
# Database helpers
# ---------------------------
def get_user_by_username_or_email(username_or_email):
    with engine.connect() as conn:
        stmt = select(users).where((users.c.username == username_or_email) | (users.c.email == username_or_email))
        result = conn.execute(stmt).first()
        return dict(result._mapping) if result else None

def get_user_by_id(user_id):
    with engine.connect() as conn:
        stmt = select(users).where(users.c.id == user_id)
        result = conn.execute(stmt).first()
        return dict(result._mapping) if result else None

def create_user(username, email, password):
    password_hash = generate_password_hash(password)
    with engine.connect() as conn:
        stmt = insert(users).values(username=username, email=email, password_hash=password_hash, created_at=datetime.utcnow())
        result = conn.execute(stmt)
        conn.commit()
        return result.inserted_primary_key[0]

def update_last_login(user_id):
    with engine.connect() as conn:
        stmt = update(users).where(users.c.id == user_id).values(last_login=datetime.utcnow())
        conn.execute(stmt)
        conn.commit()

def user_exists(username, email):
    with engine.connect() as conn:
        stmt = select(users).where((users.c.username == username) | (users.c.email == email))
        result = conn.execute(stmt).first()
        return result is not None

def save_analysis(user_id, text, label, confidence):
    with engine.connect() as conn:
        stmt = insert(analysis_history).values(user_id=user_id, input_text=text, sentiment_label=label, confidence_score=confidence, analysis_timestamp=datetime.utcnow())
        conn.execute(stmt)
        conn.commit()

def get_user_analyses(user_id, sentiment_filter='all'):
    with engine.connect() as conn:
        stmt = select(analysis_history).where(analysis_history.c.user_id == user_id)
        if sentiment_filter != 'all':
            stmt = stmt.where(analysis_history.c.sentiment_label == sentiment_filter)
        stmt = stmt.order_by(analysis_history.c.analysis_timestamp.desc())
        result = conn.execute(stmt)
        return [dict(row._mapping) for row in result]

def get_analysis_stats(user_id):
    with engine.connect() as conn:
        total = conn.execute(select(func.count()).select_from(analysis_history).where(analysis_history.c.user_id == user_id)).scalar()
        last_row = conn.execute(select(analysis_history).where(analysis_history.c.user_id == user_id).order_by(analysis_history.c.analysis_timestamp.desc()).limit(1)).first()
        last = dict(last_row._mapping) if last_row else None
        return total, last

def get_recent_analyses(user_id, limit=5):
    with engine.connect() as conn:
        stmt = select(analysis_history).where(analysis_history.c.user_id == user_id).order_by(analysis_history.c.analysis_timestamp.desc()).limit(limit)
        result = conn.execute(stmt)
        return [dict(row._mapping) for row in result]

# ---------------------------
# Routes
# ---------------------------
@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username_or_email = request.form.get('username')
        password = request.form.get('password')
        user = get_user_by_username_or_email(username_or_email)
        if user and check_password_hash(user['password_hash'], password):
            update_last_login(user['id'])
            access_token = create_access_token({"sub": str(user['id'])})
            response = redirect(url_for('analyze_page'))
            set_access_cookies(response, access_token)
            return response
        flash('Invalid username/email or password', 'danger')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        if user_exists(username, email):
            flash('Username or email already taken', 'warning')
            return redirect(url_for('register'))
        user_id = create_user(username, email, password)
        access_token = create_access_token({"sub": str(user_id)})
        response = redirect(url_for('analyze_page'))
        set_access_cookies(response, access_token)
        return response
    return render_template('register.html')

@app.route('/logout')
def logout():
    response = redirect(url_for('login'))
    unset_jwt_cookies(response)
    flash('You have been logged out.', 'info')
    return response

@app.route('/analyze')
@jwt_required
def analyze_page():
    user = get_user_by_id(request.current_user_id)
    if not user:
        flash('User not found. Please log in again.', 'danger')
        return redirect(url_for('logout'))
    print(f"Rendering analyze for user: {user['username']}")
    return render_template('analyze.html', user=user)

@app.route('/history')
@jwt_required
def history_page():
    user = get_user_by_id(request.current_user_id)
    if not user:
        flash('User not found. Please log in again.', 'danger')
        return redirect(url_for('logout'))
    return render_template('history.html', user=user)

@app.route('/profile')
@jwt_required
def profile_page():
    user = get_user_by_id(request.current_user_id)
    if not user:
        flash('User not found. Please log in again.', 'danger')
        return redirect(url_for('logout'))
    return render_template('profile.html', user=user)

@app.route('/admin')
@admin_required
def admin_dashboard():
    return render_template('admin.html', user=request.current_user)

# ---------------------------
# API Endpoints
# ---------------------------
@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    user = get_user_by_username_or_email(username)
    if user and check_password_hash(user['password_hash'], password):
        update_last_login(user['id'])
        access_token = create_access_token({"sub": str(user['id'])})
        response = jsonify({'message': 'Login successful', 'redirect': url_for('analyze_page')})
        set_access_cookies(response, access_token)
        return response
    return jsonify({'error': 'Invalid credentials'}), 401

@app.route('/api/register', methods=['POST'])
def api_register():
    data = request.get_json()
    username = data.get('username')
    email = data.get('email')
    password = data.get('password')
    if user_exists(username, email):
        return jsonify({'error': 'Username or email taken'}), 400
    user_id = create_user(username, email, password)
    access_token = create_access_token({"sub": str(user_id)})
    response = jsonify({'message': 'Registration successful', 'redirect': url_for('analyze_page')})
    set_access_cookies(response, access_token)
    return response

@app.route('/api/analyze', methods=['POST'])
@jwt_required
def api_analyze():
    data = request.get_json()
    if not data or 'text' not in data:
        return jsonify({'error': 'Missing text field'}), 400
    text = data['text'].strip()
    if not text:
        return jsonify({'error': 'Text cannot be empty'}), 400

    label, confidence = analyze_sentiment(text)
    scores = {'positive': 0.0, 'neutral': 0.0, 'negative': 0.0}
    scores[label] = confidence
    remaining = 1.0 - confidence
    other_labels = [l for l in scores.keys() if l != label]
    if other_labels:
        scores[other_labels[0]] = remaining * 0.6
        scores[other_labels[1]] = remaining * 0.4

    save_analysis(request.current_user_id, text, label, confidence)
    with engine.connect() as conn:
        analysis_id = conn.execute(select(analysis_history.c.id).where(analysis_history.c.user_id == request.current_user_id).order_by(analysis_history.c.analysis_timestamp.desc()).limit(1)).scalar()
    return jsonify({'sentiment': label, 'confidence': confidence, 'scores': scores, 'analysis_id': analysis_id})

@app.route('/api/history')
@jwt_required
def api_history():
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 10, type=int)
    sentiment = request.args.get('sentiment', 'all')
    offset = (page - 1) * limit
    with engine.connect() as conn:
        stmt = select(analysis_history).where(analysis_history.c.user_id == request.current_user_id)
        if sentiment != 'all':
            stmt = stmt.where(analysis_history.c.sentiment_label == sentiment)
        total = conn.execute(select(func.count()).select_from(stmt.subquery())).scalar()
        stmt = stmt.order_by(analysis_history.c.analysis_timestamp.desc()).limit(limit).offset(offset)
        analyses = [dict(row._mapping) for row in conn.execute(stmt)]
    return jsonify({'analyses': analyses, 'total': total, 'page': page, 'pages': (total + limit - 1) // limit})

@app.route('/api/analytics')
@jwt_required
def api_analytics():
    user_id = request.current_user_id
    total, _ = get_analysis_stats(user_id)
    with engine.connect() as conn:
        dist_rows = conn.execute(select(analysis_history.c.sentiment_label, func.count()).where(analysis_history.c.user_id == user_id).group_by(analysis_history.c.sentiment_label)).fetchall()
        dist = {'positive': 0, 'neutral': 0, 'negative': 0}
        for label, cnt in dist_rows:
            dist[label] = cnt
        avg_conf = conn.execute(select(func.avg(analysis_history.c.confidence_score)).where(analysis_history.c.user_id == user_id)).scalar()
    return jsonify({'total_analyses': total, 'sentiment_distribution': dist, 'average_confidence': float(avg_conf) if avg_conf else 0.0})

@app.route('/api/admin/stats')
@admin_required
def api_admin_stats():
    with engine.connect() as conn:
        total_users = conn.execute(select(func.count()).select_from(users)).scalar()
        total_analyses = conn.execute(select(func.count()).select_from(analysis_history)).scalar()
        today_start = datetime.combine(datetime.utcnow().date(), datetime.min.time())
        analyses_today = conn.execute(select(func.count()).select_from(analysis_history).where(analysis_history.c.analysis_timestamp >= today_start)).scalar()
    return jsonify({'total_users': total_users, 'total_analyses': total_analyses, 'analyses_today': analyses_today, 'model_accuracy': 0.87})

@app.route('/api/admin/chart-data')
@admin_required
def api_admin_chart_data():
    with engine.connect() as conn:
        dist_rows = conn.execute(select(analysis_history.c.sentiment_label, func.count()).group_by(analysis_history.c.sentiment_label)).fetchall()
        dist = {'positive': 0, 'neutral': 0, 'negative': 0}
        for label, cnt in dist_rows:
            dist[label] = cnt
        # Simulated usage over time
        usage = [{'date': '2026-04-01', 'count': 12}, {'date': '2026-04-02', 'count': 19}]
    return jsonify({'distribution': dist, 'usage': usage})

@app.route('/api/admin/retrain', methods=['POST'])
@admin_required
def api_retrain():
    import time; time.sleep(1)
    return jsonify({'message': 'Model retraining started'})

# ---------------------------
# Create default admin user if empty
# ---------------------------
with engine.connect() as conn:
    try:
        if conn.execute(select(func.count()).select_from(users)).scalar() == 0:
            password_hash = generate_password_hash('password123')
            conn.execute(insert(users).values(username='admin', email='admin@example.com', password_hash=password_hash, is_admin=True, created_at=datetime.utcnow()))
            conn.commit()
            print("Created default admin: admin / password123")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == '__main__':
    app.run(debug=True)