# models.py (SQLAlchemy Core version)
from datetime import datetime
from sqlalchemy import Table, Column, Integer, String, Text, Float, Boolean, DateTime, ForeignKey, MetaData

metadata = MetaData()

users = Table(
    'users', metadata,
    Column('id', Integer, primary_key=True),
    Column('username', String(64), unique=True, nullable=False),
    Column('email', String(120), unique=True, nullable=False),
    Column('password_hash', String(256), nullable=False),
    Column('is_admin', Boolean, default=False),          # NEW for admin access
    Column('created_at', DateTime, default=datetime.utcnow),
    Column('last_login', DateTime, nullable=True),
)

analysis_history = Table(
    'analysis_history', metadata,
    Column('id', Integer, primary_key=True),
    Column('user_id', Integer, ForeignKey('users.id'), nullable=False),
    Column('input_text', Text, nullable=False),
    Column('sentiment_label', String(20)),
    Column('confidence_score', Float),
    Column('analysis_timestamp', DateTime, default=datetime.utcnow),
)

model_performance = Table(
    'model_performance', metadata,
    Column('id', Integer, primary_key=True),
    Column('model_version', String(20)),
    Column('accuracy', Float),
    Column('f1_score', Float),
    Column('training_date', DateTime),
    Column('is_active', Boolean, default=False),
)