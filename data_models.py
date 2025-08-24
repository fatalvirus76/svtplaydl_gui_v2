# data_models.py
import uuid
from dataclasses import dataclass, field
from enum import Enum

class JobStatus(Enum):
    """Represents the status of a download job."""
    QUEUED = "I kö"
    DOWNLOADING = "Laddar ner"
    COMPLETED = "Slutförd"
    FAILED = "Misslyckades"
    STOPPED = "Stoppad"

@dataclass
class DownloadJob:
    """Represents a single download job in the queue or history."""
    url: str
    status: JobStatus = JobStatus.QUEUED
    progress: int = 0
    filename: str = "Okänd"
    output_path: str = ""
    job_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    details: str = "" # To store output or error messages

@dataclass
class WatchlistItem:
    """Represents an item in the watchlist."""
    url: str
    title: str
    last_checked: str = "Aldrig"
    item_id: str = field(default_factory=lambda: str(uuid.uuid4()))

