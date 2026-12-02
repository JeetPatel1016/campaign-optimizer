"""RQ jobs. The worker container runs `rq worker optimizer`; the API enqueues run_daily_job."""

from campopt.config import Settings
from campopt.db import models
from campopt.db.session import make_engine, make_sessions
from campopt.pipeline import run_daily

QUEUE = "optimizer"


def run_daily_job(run_id: int) -> int:
    """Run the daily pipeline for a run the API queued."""
    settings = Settings()
    with make_sessions(make_engine(settings.sqlalchemy_url))() as session:
        run = session.get(models.Run, run_id)
        if run is None:
            raise LookupError(f"run {run_id} not found")
        return run_daily(session, run.as_of, settings, run_id=run_id)
