# config.py
import os

basedir = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-prod'
    
    # PostgreSQL connection string
    DB_USER = os.environ.get('DB_USER') or 'sentiment_user'
    DB_PASSWORD = os.environ.get('DB_PASSWORD') or 'yourpassword'
    DB_HOST = os.environ.get('DB_HOST') or 'localhost'
    DB_PORT = os.environ.get('DB_PORT') or '5432'
    DB_NAME = os.environ.get('DB_NAME') or 'sentiment_db'
    
    SQLALCHEMY_DATABASE_URI = f'postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY') or 'jwt-secret-change-me'
    JWT_TOKEN_LOCATION = ['cookies']
    JWT_COOKIE_SECURE = False          # Set True in production with HTTPS
    JWT_COOKIE_CSRF_PROTECT = False    # Enable in production
    JWT_ACCESS_TOKEN_EXPIRES = 3600    # 1 hour