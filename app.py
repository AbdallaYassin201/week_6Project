# app.py
from flask import Flask, render_template, request, redirect, url_for, flash
from datetime import datetime, timedelta, timezone
from jwt import JWT, jwk_from_dict
from config import Config
from db import engine
from sqlalchemy import select, insert, update, func
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.security import generate_password_hash, check_password_hash
import base64

# Import table definitions (SQLAlchemy Core tables)
from models import users, analysis_history

app = Flask(__name__)
app.config.from_object(Config)

# JWT setup
JWT_SECRET = app.config['SECRET_KEY']
JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=1)


def base64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("utf-8")

encoded_secret = base64url_encode(JWT_SECRET.encode())

jwt_instance = JWT()
jwt_key = jwk_from_dict({"k": encoded_secret, "kty": "oct"})
# ---------------------------
# Helper: JWT cookie handling
# ---------------------------

def create_token(payload):
    key = jwk_from_dict({
        "k": JWT_SECRET,
        "kty": "oct"
    })

    instance = JWT()
    return instance.encode(payload, key, alg="HS256")


def decode_token(token):
    """Decode and validate token, return payload or None"""
    try:
        return jwt_instance.decode(token, jwt_key, do_verify=True)
    except Exception:
        return None


def create_access_token(data: dict, expires_delta: timedelta = None):
    """Create a signed JWT access token"""

    payload = data.copy()

    # Set expiration
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=15)

    payload.update({
        "exp": int(expire.timestamp()),  # required as UNIX timestamp
        "iat": int(datetime.now(timezone.utc).timestamp())
    })

    token = jwt_instance.encode(payload, jwt_key, alg="HS256")
    return token

def set_access_cookies(response, token):
    """Set JWT as an HttpOnly cookie"""
    response.set_cookie('access_token', token, httponly=True, secure=False, samesite='Lax')
    return response

def unset_jwt_cookies(response):
    """Delete the JWT cookie"""
    response.set_cookie('access_token', '', expires=0)
    return response

def get_jwt_identity_from_request():
    """Extract user_id from cookie token"""
    token = request.cookies.get('access_token')
    if not token:
        return None
    payload = decode_token(token)
    return payload.get('sub') if payload else None

def jwt_required(view_func):
    """Custom decorator to protect routes"""
    from functools import wraps
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        user_id = get_jwt_identity_from_request()
        if user_id is None:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('login'))
        request.current_user_id = int(user_id)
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
# Database helper functions (SQLAlchemy Core)
# ---------------------------
def get_user_by_username_or_email(username_or_email):
    with engine.connect() as conn:
        try:
            stmt = select(users).where(
                (users.c.username == username_or_email) |
                (users.c.email == username_or_email)
            )
            result = conn.execute(stmt).first()
            return dict(result._mapping) if result else None
        except SQLAlchemyError:
            conn.rollback()
            raise

def get_user_by_id(user_id):
    with engine.connect() as conn:
        try:
            stmt = select(users).where(users.c.id == user_id)
            result = conn.execute(stmt).first()
            return dict(result._mapping) if result else None
        except SQLAlchemyError:
            conn.rollback()
            raise

def create_user(username, email, password):
    password_hash = generate_password_hash(password)
    with engine.connect() as conn:
        try:
            stmt = insert(users).values(
                username=username,
                email=email,
                password_hash=password_hash,
                created_at=datetime.utcnow()
            )
            result = conn.execute(stmt)
            conn.commit()
            return result.inserted_primary_key[0]
        except SQLAlchemyError:
            conn.rollback()
            raise

def update_last_login(user_id):
    with engine.connect() as conn:
        try:
            stmt = update(users).where(users.c.id == user_id).values(
                last_login=datetime.utcnow()
            )
            conn.execute(stmt)
            conn.commit()
        except SQLAlchemyError:
            conn.rollback()
            raise

def user_exists(username, email):
    with engine.connect() as conn:
        try:
            stmt = select(users).where(
                (users.c.username == username) | (users.c.email == email)
            )
            result = conn.execute(stmt).first()
            return result is not None
        except SQLAlchemyError:
            conn.rollback()
            raise

def save_analysis(user_id, text, label, confidence):
    with engine.connect() as conn:
        try:
            stmt = insert(analysis_history).values(
                user_id=user_id,
                input_text=text,
                sentiment_label=label,
                confidence_score=confidence,
                analysis_timestamp=datetime.utcnow()
            )
            conn.execute(stmt)
            conn.commit()
        except SQLAlchemyError:
            conn.rollback()
            raise

def get_user_analyses(user_id, sentiment_filter='all'):
    with engine.connect() as conn:
        try:
            stmt = select(analysis_history).where(analysis_history.c.user_id == user_id)
            if sentiment_filter != 'all':
                stmt = stmt.where(analysis_history.c.sentiment_label == sentiment_filter)
            stmt = stmt.order_by(analysis_history.c.analysis_timestamp.desc())
            result = conn.execute(stmt)
            return [dict(row._mapping) for row in result]
        except SQLAlchemyError:
            conn.rollback()
            raise

def get_analysis_stats(user_id):
    with engine.connect() as conn:
        try:
            count_stmt = select(func.count()).select_from(analysis_history).where(
                analysis_history.c.user_id == user_id
            )
            total = conn.execute(count_stmt).scalar()
            last_stmt = select(analysis_history).where(
                analysis_history.c.user_id == user_id
            ).order_by(analysis_history.c.analysis_timestamp.desc()).limit(1)
            last_row = conn.execute(last_stmt).first()
            last = dict(last_row._mapping) if last_row else None
            return total, last
        except SQLAlchemyError:
            conn.rollback()
            raise

def get_recent_analyses(user_id, limit=5):
    with engine.connect() as conn:
        try:
            stmt = select(analysis_history).where(
                analysis_history.c.user_id == user_id
            ).order_by(analysis_history.c.analysis_timestamp.desc()).limit(limit)
            result = conn.execute(stmt)
            return [dict(row._mapping) for row in result]
        except SQLAlchemyError:
            conn.rollback()
            raise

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
            response = redirect(url_for('analyze'))
            set_access_cookies(response, access_token)
            return response
        else:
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
        response = redirect(url_for('analyze'))
        set_access_cookies(response, access_token)
        return response
    return render_template('register.html')

@app.route('/logout')
def logout():
    response = redirect(url_for('login'))
    unset_jwt_cookies(response)
    flash('You have been logged out.', 'info')
    return response

@app.route('/analyze', methods=['GET', 'POST'])
@jwt_required
def analyze():
    current_user_id = request.current_user_id
    user = get_user_by_id(current_user_id)

    if request.method == 'POST':
        text = request.form.get('text')
        label, confidence = analyze_sentiment(text)
        save_analysis(current_user_id, text, label, confidence)
        return render_template('analyze.html', user=user, result={
            'label': label,
            'confidence': confidence,
            'text': text
        })
    return render_template('analyze.html', user=user)

@app.route('/history')
@jwt_required
def history():
    current_user_id = request.current_user_id
    user = get_user_by_id(current_user_id)
    filter_sentiment = request.args.get('sentiment', 'all')
    analyses = get_user_analyses(current_user_id, filter_sentiment)
    return render_template('history.html', user=user, analyses=analyses, filter_sentiment=filter_sentiment)

@app.route('/profile')
@jwt_required
def profile():
    current_user_id = request.current_user_id
    user = get_user_by_id(current_user_id)
    total_analyses, last_analysis = get_analysis_stats(current_user_id)
    recent = get_recent_analyses(current_user_id, 5)
    return render_template('profile.html',
                           user=user,
                           total_analyses=total_analyses,
                           last_analysis=last_analysis,
                           recent_analyses=recent)

@app.errorhandler(401)
def unauthorized(e):
    flash('Please log in to access this page.', 'warning')
    return redirect(url_for('login'))

# ---------------------------
# Create default user if table is empty
# ---------------------------
with engine.connect() as conn:
    try:
        count_stmt = select(func.count()).select_from(users)
        user_count = conn.execute(count_stmt).scalar()
        if user_count == 0:
            default_password = 'password123'
            password_hash = generate_password_hash(default_password)
            stmt = insert(users).values(
                username='admin',
                email='admin@example.com',
                password_hash=password_hash,
                created_at=datetime.utcnow()
            )
            conn.execute(stmt)
            conn.commit()
            print("Created default user: admin / password123")
    except SQLAlchemyError as e:
        print(f"Error creating default user: {e}")
        conn.rollback()

# ---------------------------
# Run the App
# ---------------------------
if __name__ == '__main__':
    app.run(debug=True)