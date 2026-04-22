from sqlalchemy import create_engine

DATABASE_URL = "postgresql://postgres:test000d@localhost:5432/sentiment_db"

engine = create_engine(DATABASE_URL, echo=True)
