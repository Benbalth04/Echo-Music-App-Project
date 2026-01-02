import os, json, redis, logging, pytz
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

# ------------- Config ------------- #
DATABASE_URL = os.getenv("DATABASE_URL")
database_engine = create_engine(DATABASE_URL)
REDIS_URL = os.getenv("REDIS_URL")
redis_client = redis.Redis.from_url(REDIS_URL, decode_responses=True)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
tz = pytz.timezone("Australia/Sydney")

# ------------- Functions ------------- #-
def publish_event(event_type: str, payload: dict):
    """
    Publishes a prompt_transition to redis prompt_events channel 
    """
    message = {"type": event_type, **payload}
    redis_client.publish("prompt_events", json.dumps(message))
    logger.info(f"Published event: {message}")

def set_results_state(prompt_id: int):
    """
    Transitions a prompt into results state (current_state = results) and published event to redis channel
    """
    try:
        with database_engine.begin() as conn:
            conn.execute(text("""
                UPDATE prompts
                SET current_state = 'results', updated_at = NOW()
                WHERE prompt_id = :id
            """), {"id": prompt_id})

        publish_event("prompt_transition", {"prompt_id": prompt_id, "new_state": "results"})
        logger.info(f"Prompt {prompt_id} transitioned to RESULTS mode.")
        return True
    except SQLAlchemyError as e:
        logger.exception(f"Failed to set prompt {prompt_id} to results: {e}")
        return False

def expire_prompt_and_activate_next():
    """
    Expires the current active prompt and immediately activates the next available prompt.
    Returns the new prompt_id, vote_minutes, results_minutes if successful.
    """
    try:
        with database_engine.begin() as conn:
            # Expire current active prompt
            conn.execute(text("""
                UPDATE prompts
                SET active = false,
                    expired = true,
                    current_state = 'expired',
                    updated_at = NOW() AT TIME ZONE 'UTC'
                WHERE active = true
            """))

            # Activate next available prompt
            result = conn.execute(text("""
                UPDATE prompts
                SET active = true,
                    current_state = 'vote',
                    vote_start_time = NOW() AT TIME ZONE 'UTC',
                    vote_end_time = NOW() AT TIME ZONE 'UTC' + (vote_minutes || ' minutes')::INTERVAL,
                    results_start_time = NOW() AT TIME ZONE 'UTC' + (vote_minutes || ' minutes')::INTERVAL,
                    results_end_time = NOW() AT TIME ZONE 'UTC' + ((vote_minutes + results_minutes) || ' minutes')::INTERVAL,
                    updated_at = NOW() AT TIME ZONE 'UTC'
                WHERE prompt_id = (
                    SELECT prompt_id
                    FROM prompts
                    WHERE active = false AND expired = false
                    ORDER BY prompt_id ASC
                    LIMIT 1
                )
                RETURNING prompt_id, vote_start_time, vote_end_time, results_end_time, vote_minutes, results_minutes;
            """))
            row = result.fetchone()

        if row:
            # Publish events
            new_id, vote_start, vote_end, results_end, vote_mins, results_mins = row
            publish_event("prompt_transition", {"prompt_id": new_id, "new_state": "vote"})
            logger.info(f"Prompt {new_id} activated (VOTE mode). Vote until {vote_end}, results until {results_end}")
            return new_id, vote_start, vote_end, results_end, vote_mins, results_mins
        else:
            logger.warning("No inactive prompt found to activate after expiration.")
            return None, None, None, None, None, None

    except SQLAlchemyError as e:
        logger.exception(f"Failed to expire and activate next prompt: {e}")
        return None, None, None, None, None, None
