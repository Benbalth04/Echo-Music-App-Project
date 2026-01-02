"""
scheduler_service.py

Handles the automated scheduling of prompt transititions and leaderboard updates
The leaderboard schedule:
- Runs every minute 
- Deletes the existing leaderboard for the current prompt and replaces it with the updated leaderboard (top 10 songs by vote count)
- Splits any song artist strings on "," and saves a top 10 artist count in redis (cached for 10 minutes with prefix leaderboard_artists:)

The prompt schedule:
- Waits 15 seconds on startup to allow db to start
- Sets prompt with lowest prompt_id to be active 
    - current_state is set to active
    - vote_start_time is set to Now()
    - vote_end_time is set to Now() + vote_minutes 
        - A prompt_transition -> results job is scheduled for this time
    - results_start_time = vote_end_time
    - results_end_time = vote_end_time + results_minutes
        - A prompt_transition -> vote job is scheduled for this time, which then activates the next prompt (start loop again)
- Visually

        Startup (wait 15 seconds) -> Active next prompt (lowest ID where expired != true) -> Schedule and run prompt_transition job to resulsts state -> Schedule and run prompt_transtion job to vote |
                                        ^                                                                                                                                                              |
                                        \ ---------------------------------------------------------------------------------------------------------------------------------------------------------- < /
"""

import logging, os, pytz, time, redis
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.date import DateTrigger
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError, OperationalError
from datetime import datetime, timezone

from leaderboard_schedule import generate_leaderboard
from prompt_schedule import  set_results_state, expire_prompt_and_activate_next, publish_event

# ------------- Config ------------- #
DATABASE_URL = os.getenv("DATABASE_URL")
database_engine = create_engine(DATABASE_URL)
REDIS_URL = os.getenv("REDIS_URL")
redis_client = redis.Redis.from_url(REDIS_URL, decode_responses=True)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

logger.info("Starting scheduler...")
sched = BlockingScheduler(timezone=pytz.timezone("Australia/Sydney"))

# ------------- Connection Waiters ------------- #
def wait_for_redis():
    while True:
        try:
            r = redis.Redis.from_url(REDIS_URL, decode_responses=True)
            r.ping()
            logger.info("Connected to Redis")
            return r
        except redis.exceptions.ConnectionError as e:
            logger.warning(f"Redis not ready: {e}. Retrying in 10 seconds...")
            time.sleep(10)

def wait_for_database():
    """Wait for PostgreSQL to be ready before continuing."""
    while True:
        try:
            engine = create_engine(DATABASE_URL)
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            logger.info("Connected to Database")
            return engine
        except OperationalError as e:
            logger.warning(f"Database not ready: {e}. Retrying in 10 seconds...")
            time.sleep(10)


# ------------- Schedule job definitons ------------- #
def leaderboard_job():
    try:
        logger.info("Running leaderboard job")
        generate_leaderboard()
    except Exception as e:
        logger.exception("Leaderboard job failed")

def prompt_transition_job(prompt_id=None, vote_start=None, vote_end=None, results_end=None):
    now = datetime.now(timezone.utc)

    if prompt_id is None:
        # Will activate for all prompts other than the first one
        prompt_id, vote_start, vote_end, results_end, vote_mins, results_mins = expire_prompt_and_activate_next()
        if not prompt_id:
            logger.warning("No new prompt activated")
            return
        logger.info(f"Activated new prompt {prompt_id} (vote {vote_mins} mins / results {results_mins} mins)")

    if vote_end and vote_end > now:
        # Schedule transition to results state 
        sched.add_job(
            set_results_state,
            DateTrigger(run_date=vote_end),
            args=[prompt_id],
            id=f"prompt_{prompt_id}_results"
        )
        logger.info(f"Prompt {prompt_id} results scheduled for {vote_end}")

    if results_end and results_end > now:
        # Schedule expiry of prompt and activation of next one
        sched.add_job(
            prompt_transition_job,
            DateTrigger(run_date=results_end),
            id=f"prompt_{prompt_id}_expire"
        )
        logger.info(f"Prompt {prompt_id} expiration scheduled for {results_end}")

    logger.info(f"Prompt {prompt_id} scheduled for:")
    logger.info(f" - Votes at {vote_start}")
    logger.info(f" - Results at {vote_end}")
    logger.info(f" - Expiry at {results_end}")

def initialize_first_prompt():
    """
    Activate the first available prompt and return its ID and durations.
    """
    time.sleep(15)  # allow DB to start
    try:
        with database_engine.begin() as conn:
            result = conn.execute(text("""
                UPDATE prompts
                SET 
                    active = true,
                    current_state = 'vote',
                    vote_start_time = NOW() AT TIME ZONE 'UTC',
                    vote_end_time = NOW() AT TIME ZONE 'UTC' + (vote_minutes || ' minutes')::INTERVAL,
                    results_start_time = NOW() AT TIME ZONE 'UTC' + (vote_minutes || ' minutes')::INTERVAL,
                    results_end_time = NOW() AT TIME ZONE 'UTC' + ((vote_minutes + results_minutes) || ' minutes')::INTERVAL,
                    updated_at = NOW() AT TIME ZONE 'UTC'
                WHERE prompt_id = (
                    SELECT prompt_id FROM prompts
                    WHERE active = false AND expired = false
                    ORDER BY prompt_id ASC
                    LIMIT 1
                )
                RETURNING prompt_id, vote_start_time, vote_end_time, results_end_time, vote_minutes, results_minutes;
            """))
            row = result.fetchone()
        if row:
            prompt_id, vote_start, vote_end, results_end, vote_mins, results_mins = row
            # Publish transition event to redis
            publish_event("prompt_transition", {"prompt_id": prompt_id, "new_state": "vote"})
            logger.info(f"Initialized first prompt {prompt_id} (vote {vote_mins} mins / results {results_mins} mins)")
            return prompt_id, vote_start, vote_end, results_end, vote_mins, results_mins
        else:
            logger.warning("No available prompt found")
            return None, None, None, None, None, None
    except SQLAlchemyError as e:
        logger.exception(f"Failed to initialize first prompt: {e}")
        return None, None, None, None, None, None

# ------------- Runtime ------------- #
wait_for_redis()
wait_for_database()
first_id, first_vote_start, first_vote_end, first_results_end, first_vote_mins, first_results_mins = initialize_first_prompt()
if first_id:
    prompt_transition_job(first_id, first_vote_start, first_vote_end, first_results_end)

sched.add_job(leaderboard_job, "interval", minutes=1)
sched.start()