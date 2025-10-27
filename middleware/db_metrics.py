import time
import logging
from contextlib import asynccontextmanager
from statsd import StatsClient

logger = logging.getLogger(__name__)

class DatabaseMetrics:
    """Helper class to track database query execution times."""
    
    def __init__(self, statsd_client: StatsClient):
        self.statsd = statsd_client
    
    @asynccontextmanager
    async def track_query(self, operation: str):
        """
        Context manager to track database query execution time.
        
        Usage:
            async with db_metrics.track_query("user.select"):
                result = await db.execute(select(User).where(...))
        """
        start_time = time.time()
        try:
            yield
        finally:
            duration_ms = (time.time() - start_time) * 1000
            self.statsd.timing(f"db.{operation}.duration", duration_ms)
            logger.debug(f"DB Query [{operation}]: {duration_ms:.2f}ms")