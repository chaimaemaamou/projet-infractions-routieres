from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# Création du fichier SQLite directement à la racine de dashboard/
SQLALCHEMY_DATABASE_URL = "sqlite:///./infractions.db"

# connect_args={"check_same_thread": False} est requis pour SQLite avec FastAPI
engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

# Dépendance FastAPI pour ouvrir et fermer proprement une session BDD à chaque requête
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()