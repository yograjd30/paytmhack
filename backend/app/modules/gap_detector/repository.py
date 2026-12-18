"""Gap event repository (DB access only)."""

from sqlalchemy.orm import Session

from app.modules.gap_detector.models import GapEvent


class GapEventRepository:
    """Data-access layer for gap events."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, event: GapEvent) -> GapEvent:
        """Persist a gap event."""
        self.db.add(event)
        self.db.flush()
        return event

    def get_by_id(self, gap_event_id: str) -> GapEvent | None:
        """Fetch gap event by ID."""
        return self.db.get(GapEvent, gap_event_id)
