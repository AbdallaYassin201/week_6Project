# models.py (SQLAlchemy Core version)
from datetime import datetime
from sqlalchemy import Table, Column, Integer, String, Text, Float, Boolean, DateTime, ForeignKey, MetaData
# Metadata holds all table definitions
metadata = MetaData()

# Define users table
users = Table(
    'users', metadata,
    Column('id', Integer, primary_key=True),
    Column('username', String(64), unique=True, nullable=False),
    Column('email', String(120), unique=True, nullable=False),
    Column('password_hash', String(256), nullable=False),
    Column('created_at', DateTime, default=datetime.utcnow),
    Column('last_login', DateTime, nullable=True),
)

# Define analysis_history table
analysis_history = Table(
    'analysis_history', metadata,
    Column('id', Integer, primary_key=True),
    Column('user_id', Integer, ForeignKey('users.id'), nullable=False),
    Column('input_text', Text, nullable=False),
    Column('sentiment_label', String(20)),
    Column('confidence_score', Float),
    Column('analysis_timestamp', DateTime, default=datetime.utcnow),
)

# Define model_performance table
model_performance = Table(
    'model_performance', metadata,
    Column('id', Integer, primary_key=True),
    Column('model_version', String(20)),
    Column('accuracy', Float),
    Column('f1_score', Float),
    Column('training_date', DateTime),
    Column('is_active', Boolean, default=False),
)