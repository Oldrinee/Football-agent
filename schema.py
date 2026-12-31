from pydantic import BaseModel
from typing import Optional

class UpcomingMatch(BaseModel):
    home_team: str
    away_team: str
    competition: str
    kickoff_eat: str          # East Africa Time (UTC+3)
    status: str               # "scheduled", "live", or "finished"
    score: Optional[str] = None
    venue: Optional[str] = None

class FixtureList(BaseModel):
    last_updated_eat: str
    matches: list[UpcomingMatch]
