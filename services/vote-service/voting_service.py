"""
voting_service.py
Handles song voting 
"""
import os, jwt
from fastapi import FastAPI, Request, HTTPException, Depends, Header
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from pydantic import BaseModel

# ------------- Config ------------- #
DATABASE_URL = os.getenv("DATABASE_URL")
database_engine = create_engine(DATABASE_URL)

app = FastAPI(title="Vote Service")

# Rate limiting
limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter

@app.exception_handler(RateLimitExceeded)
def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content={"detail": "Too many requests, please slow down"}
    )

# Web tokens 
JWT_SECRET = os.getenv("JWT_SECRET")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM")

class VoteRequest(BaseModel):
    prompt_id: int
    song_name: str
    song_id: str
    song_artist: str
    song_album: str
    song_spotify_uri: str

class RemoveVoteRequest(BaseModel):
    prompt_id: int

# ------------- Helper functions ------------- #
def verify_internal_jwt(authorization: str = Header(...)):
    """
    Verifies an internal jwt attached with a request.
    Will return a 401 error code if token is missing or invalid
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization header")
    
    token = authorization.split(" ")[1]
    try:
        decoded = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return decoded
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")
    
def check_if_song_metadata_exists(song_id: str) -> bool:
    """
    Checks if song metadata is stored in Postgres database using spotify song_id (same as db song_id)
    """
    try:
        with database_engine.connect() as conn:
            result = conn.execute(
                text("SELECT * FROM songs WHERE song_id = :song_id"),
                {"song_id": song_id}
            )
            row = result.mappings().first()
            return row is not None
    except SQLAlchemyError as e:
        print(f"SQL error in check_if_song_metadata_exists: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

def write_song_metadata(song_id: str, name: str, artist: str, album: str, spotify_uri: str) -> bool:
    """
    Writes song metadata to database songs table
    Returns true on sucess, raises 500 error on failure
    """
    try:
        with database_engine.connect() as conn:
            result = conn.execute(
                text("""
                    INSERT INTO songs (song_id, title, artist, album, spotify_uri)
                    VALUES (:song_id, :title, :artist, :album, :spotify_uri)
                    ON CONFLICT (song_id)
                    DO UPDATE SET
                        title = EXCLUDED.title,
                        artist = EXCLUDED.artist,
                        album = EXCLUDED.album,
                        spotify_uri = EXCLUDED.spotify_uri,
                        added_at = NOW()
                """),
                {
                    "song_id": song_id,
                    "title": name,
                    "artist": artist,
                    "album": album,
                    "spotify_uri": spotify_uri
                }
            )
            conn.commit()
            return result.rowcount > 0
    except SQLAlchemyError as e:
        print(f"SQL error in write_song_metadata function: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

def post_vote(prompt_id: int, user_id: str, song_id: str) -> bool:
    """
    Posts a user's vote for the given prompt_id 
    - Checks if prompt is taking votes (e.g. current_state = vote). If it isn't, a 403 error is raised
    - Returns true on success
    """
    try:
        with database_engine.begin() as conn:
            # Check that prompt exists and is accepting connections
            prompt_check_result = conn.execute(
                text("""
                    SELECT current_state 
                    FROM prompts
                    WHERE prompt_id = :prompt_id
                """),
                {"prompt_id": prompt_id}
            ).first()

            if not prompt_check_result:
                raise HTTPException(status_code=404, detail="Prompt not found")

            if prompt_check_result.current_state != "vote":
                raise HTTPException(status_code=403, detail="Prompt is not accepting votes")

            conn.execute(
                text("""
                    INSERT INTO votes (user_id, prompt_id, song_id)
                    VALUES (:user_id, :prompt_id, :song_id)
                    ON CONFLICT (user_id, prompt_id)
                    DO UPDATE SET
                        song_id = EXCLUDED.song_id,
                        created_at = NOW()
                """),
                {
                    "user_id": user_id,
                    "prompt_id": prompt_id,
                    "song_id": song_id,
                }
            )
            return True 
    except SQLAlchemyError as e:
        print(f"SQL Error in post_vote function: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# ------------- Health endpoint ------------- #
@app.get("/health")
def health_check():
    return {"status": 200}

# ------------- Vote endpoints ------------- #
@limiter.limit("30/minute") 
@app.post("/postVote")
def api_vote(request: Request, vote: VoteRequest, decoded_token: dict = Depends(verify_internal_jwt)):
    """
    Handles a user wanting to vote for a song 
    - Checks if song metadata is stored in postgres, if not it will be stored
    - Attempts to post vote data in database
    """
    user_id = decoded_token.get("sub")

    prompt_id = vote.prompt_id
    song_name = vote.song_name
    song_id = vote.song_id
    song_artist = vote.song_artist
    song_album = vote.song_album
    song_spotify_uri = vote.song_spotify_uri

    if not check_if_song_metadata_exists(song_id):
        if not write_song_metadata(song_id, song_name, song_artist, song_album, song_spotify_uri):
            raise HTTPException(status_code=500, detail="Failed to store song metadata")

    if post_vote(prompt_id, user_id, song_id):
        return {"status": 200}

    raise HTTPException(status_code=400, detail="Failed to cast vote")

@limiter.limit("30/minute") 
@app.post("/removeVote")
def api_remove_vote(request: Request, body: RemoveVoteRequest, decoded_token: dict = Depends(verify_internal_jwt)):
    """
    Removes a user vote for the current prompt 
    """
    user_id = decoded_token.get("sub")

    try:
        with database_engine.begin() as conn:
            result = conn.execute(
                text("""
                    DELETE FROM votes
                    WHERE user_id = :user_id
                    AND prompt_id = :prompt_id
                """),
                {"user_id": user_id, "prompt_id": body.prompt_id}
            )
            if result.rowcount > 0:
                return {"status": 200}
            else:
                raise HTTPException(status_code=404, detail="No vote found to remove")
    except SQLAlchemyError as e:
        raise HTTPException(status_code=500, detail=str(e))

@limiter.limit("120/minute") 
@app.get("/userHasVoted")
def api_get_user_voted(request: Request, decoded_token: dict = Depends(verify_internal_jwt)):
    """
    Returns true if a user has voted on the current prompt (active = true), false otherwise
    Song title and artist are also included if the user has voted
    """
    user_id = decoded_token.get("sub")

    try:
        with database_engine.connect() as conn:
            result = conn.execute(
                text("""SELECT s.title AS songTitle, s.artist AS songArtist FROM votes as V
                    JOIN songs AS S ON v.song_id = s.song_id
                    JOIN prompts AS P ON p.prompt_id = v.prompt_id
                    WHERE p.active = true AND v.user_id = :user_id"""),
                {
                    "user_id": user_id
                }
            )
            vote = result.mappings().first()
            if not vote:
                return {"status": 200, "voted": False}
            else:
                return {"status": 200, "voted": True, "song": vote['songtitle'], "artist": vote['songartist']}
    except SQLAlchemyError as e:
        raise HTTPException(status_code=500, detail=str(e))

