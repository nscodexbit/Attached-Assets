import asyncio
import signal
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from ..utils.logger import get_logger

logger = get_logger(__name__)

_scheduler: AsyncIOScheduler | None = None


async def start_scheduler(pipeline_fn, interval_hours: int = 6) -> None:
    global _scheduler

    _scheduler = AsyncIOScheduler()
    _scheduler.add_job(
        _wrapped_run,
        trigger=IntervalTrigger(hours=interval_hours),
        id="main_pipeline",
        max_instances=1,
        misfire_grace_time=300,
        args=[pipeline_fn],
    )
    _scheduler.start()

    logger.info(
        "Scheduler started",
        interval_hours=interval_hours,
        next_run=str(_scheduler.get_job("main_pipeline").next_run_time),
    )

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, _shutdown)

    logger.info("Running pipeline immediately on startup")
    await _wrapped_run(pipeline_fn)

    try:
        while _scheduler.running:
            await asyncio.sleep(60)
    except asyncio.CancelledError:
        pass
    finally:
        if _scheduler.running:
            _scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped")


async def _wrapped_run(pipeline_fn) -> None:
    try:
        logger.info("Pipeline run starting")
        await pipeline_fn()
        logger.info("Pipeline run complete")
    except Exception as e:
        logger.error("Pipeline run failed with unhandled exception", error=str(e), exc_info=True)


def _shutdown() -> None:
    global _scheduler
    logger.info("Shutdown signal received")
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
    tasks = asyncio.all_tasks()
    for task in tasks:
        task.cancel()
