# backend/db.py
from sqlalchemy import create_engine, Column, Integer, String, Boolean, JSON, Float, DateTime, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os, datetime
from config import DB_PATH

Base = declarative_base()

class Match(Base):
    __tablename__ = "matches"
    match_id = Column(Integer, primary_key=True, index=True)
    start_time = Column(Integer, index=True)
    radiant_team = Column(Integer, index=True)
    dire_team = Column(Integer, index=True)
    radiant_win = Column(Boolean, index=True)
    duration = Column(Integer)
    raw = Column(JSON)  # store raw JSON for reference

class Player(Base):
    __tablename__ = "players"
    id = Column(Integer, primary_key=True, autoincrement=True)
    match_id = Column(Integer, index=True)
    account_id = Column(Integer, index=True)
    player_slot = Column(Integer)
    hero_id = Column(Integer, index=True)
    kills = Column(Integer)
    deaths = Column(Integer)
    assists = Column(Integer)
    gpm = Column(Integer, nullable=True)
    xpm = Column(Integer, nullable=True)
    item_purchases = Column(JSON)      # list of {itemId, time}
    ability_upgrades = Column(JSON)    # ability upgrade array
    raw = Column(JSON)

class Team(Base):
    __tablename__ = "teams"
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=True)
    region = Column(String, nullable=True)
    raw = Column(JSON)

# engine and session creation
def init_db():
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    return engine

engine = init_db()
Session = sessionmaker(bind=engine)

# helper: insert match (dedupe)
def insert_match_normalized(match_obj):
    """
    match_obj expected normalized dict with keys:
    {match_id, start_time, radiant_team, dire_team, radiant_win, duration, raw, players: [...]}
    """
    session = Session()
    try:
        existing = session.query(Match).filter(Match.match_id == match_obj["match_id"]).first()
        if existing:
            return False  # already present
        m = Match(
            match_id = match_obj["match_id"],
            start_time = match_obj.get("start_time"),
            radiant_team = match_obj.get("radiant_team"),
            dire_team = match_obj.get("dire_team"),
            radiant_win = match_obj.get("radiant_win"),
            duration = match_obj.get("duration"),
            raw = match_obj.get("raw")
        )
        session.add(m)
        session.flush()
        # insert players
        for p in match_obj.get("players", []):
            pl = Player(
                match_id = match_obj["match_id"],
                account_id = p.get("account_id"),
                player_slot = p.get("player_slot"),
                hero_id = p.get("hero_id"),
                kills = p.get("kills"),
                deaths = p.get("deaths"),
                assists = p.get("assists"),
                gpm = p.get("gpm"),
                xpm = p.get("xpm"),
                item_purchases = p.get("item_purchases"),
                ability_upgrades = p.get("ability_upgrades"),
                raw = p
            )
            session.add(pl)
        session.commit()
        return True
    except Exception as e:
        session.rollback()
        raise
    finally:
        session.close()