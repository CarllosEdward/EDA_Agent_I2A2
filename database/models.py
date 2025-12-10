from sqlalchemy import create_engine, Column, Integer, String, Text, Date, Boolean, JSON, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime

Base = declarative_base()

class APR(Base):
    __tablename__ = 'aprs'

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Header Information
    revision = Column(String)
    date = Column(String) # Keeping as string for flexibility in parsing
    action_type = Column(String) # Parada Programada, Fora de Parada, etc.
    description = Column(Text)
    executing_company = Column(String)
    start_date = Column(String)
    end_date = Column(String)
    location = Column(String)
    area_management = Column(String)
    os_number = Column(String)

    # Risks and Measures (stored as JSON)
    # Expected structure: [{"step": "...", "risks": "...", "measures": "..."}]
    risks_and_measures = Column(JSON)

    # Team (stored as JSON)
    # Expected structure: [{"name": "...", "id": "..."}]
    team = Column(JSON)

    # Additional info
    general_recommendations = Column(Text)

    # File info
    original_filename = Column(String)

    def to_dict(self):
        return {
            "id": self.id,
            "created_at": self.created_at,
            "revision": self.revision,
            "date": self.date,
            "action_type": self.action_type,
            "description": self.description,
            "executing_company": self.executing_company,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "location": self.location,
            "area_management": self.area_management,
            "os_number": self.os_number,
            "risks_and_measures": self.risks_and_measures,
            "team": self.team,
            "general_recommendations": self.general_recommendations,
            "original_filename": self.original_filename
        }

# Database Connection
DATABASE_URL = "sqlite:///apr_database.db"

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_db():
    Base.metadata.create_all(bind=engine)
