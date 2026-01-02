import os, redis, json
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

# ------------- Config ------------- #
DATABASE_URL = os.getenv("DATABASE_URL")
database_engine = create_engine(DATABASE_URL)
REDIS_URL = os.getenv("REDIS_URL")
redis_client = redis.Redis.from_url(REDIS_URL, decode_responses=True)

# ------------- Job function ------------- #
def generate_leaderboard():
    """
    Aggregate votes from votes table and update leaderboards table
    Caches artist leaderboard in redis
    """
    try:
        # Deletes existing leaderboard for currrent prompt
        with database_engine.begin() as conn:
            conn.execute(text("""
                DELETE FROM leaderboards
                WHERE prompt_id IN (SELECT prompt_id FROM prompts WHERE active = true)
            """))

            # Update leaderboard
            conn.execute(text("""
                INSERT INTO leaderboards (prompt_id, song_id, votes_count, rank, generated_at)
                SELECT *
                FROM (
                    SELECT 
                        v.prompt_id, 
                        v.song_id, 
                        COUNT(*) AS votes_count,
                        RANK() OVER (PARTITION BY v.prompt_id ORDER BY COUNT(*) DESC) AS rank,
                        NOW() AS generated_at
                    FROM votes v
                    JOIN prompts p ON p.prompt_id = v.prompt_id
                    WHERE p.active = true
                    GROUP BY v.prompt_id, v.song_id
                ) sub
                WHERE rank <= 50;
            """))
            
            # Fetch updated leaderboard to cache
            artist_leaderboard_result = conn.execute(
                text("""
                     SELECT s.artist AS artist, SUM(L.votes_count) AS votes FROM leaderboards AS L
                     LEFT JOIN prompts AS P ON P.prompt_id = L.prompt_id 
                     LEFT JOIN songs AS S ON S.song_id = L.song_id 
                     WHERE P.active = true 
                     GROUP BY S.artist 
                     ORDER BY votes DESC, s.artist DESC 
                    """), )
            raw_data = [dict(row) for row in artist_leaderboard_result.mappings()]
            artist_votes = {}
            for row in raw_data:
                artists_field = row.get("artist") or ""
                votes = row.get("votes",0)
                artists = [a.strip() for a in artists_field.split(",") if a.strip()]
                for artist in artists:
                    artist_votes[artist] = artist_votes.get(artist, 0) + votes
            
            # Sort by votes, and return top 10
            sorted_artists = sorted(
                artist_votes.items(), key=lambda x: (-x[1], x[0])
            )[:10]

            artist_leaderboard_data = [
                {"artist": artist, "votes": votes}
                for artist, votes in sorted_artists
            ]
            # Store in Redis
            redis_client.set("leaderboard_cache:artists", json.dumps(artist_leaderboard_data), ex=600)
            print("Leaderboard data stored and cached")
            return None
    except SQLAlchemyError as e:
        print("Leaderboard generation failed:", e)
        return None