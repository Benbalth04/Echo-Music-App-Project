"""
search_service.py
Handles making song search requests to Spotify
"""
import os, requests, redis, json, jwt
from fastapi import FastAPI, Request, HTTPException, Depends, Header
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
import jwt
from datetime import timedelta
from pydantic import BaseModel

# ------------- Config ------------- #
DATABASE_URL = os.getenv("DATABASE_URL")
REDIS_URL = os.getenv("REDIS_URL")
SPOTIFY_SEARCH_LIMIT = 10
SPOTIFY_BASE_URL = "https://api.spotify.com/v1"

database_engine = create_engine(DATABASE_URL)
redis_client = redis.Redis.from_url(REDIS_URL, decode_responses=True)

app = FastAPI(title="Search Service")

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

class SearchRequest(BaseModel):
    query: str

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
    
def get_user_spotify_token(user_id: str):
    """
    Get's a user's spotify access token from database 
    """
    try:
        with database_engine.connect() as conn:
            result = conn.execute(
                text("SELECT spotify_access_token FROM users WHERE user_id = :user_id"),
                {"user_id": user_id},
            )
            row = result.mappings().first()
            if not row or not row["spotify_access_token"]:
                raise HTTPException(status_code=404, detail="No Spotify access token found")
            return row["spotify_access_token"]
    except SQLAlchemyError as e:
        raise HTTPException(status_code=500, detail=str(e))

def cache_song(query: str, data: dict):
    """
    Caches the results of a song search in redis for 5 minutes
    """
    try:
        redis_client.setex(f"song_cache:{query.lower()}", timedelta(minutes=5), json.dumps(data))
    except Exception as e:
        print(f"Redis cache error: {e}")

def get_cached_song(query: str):
    """
    Checks if the results of a song query are cached in redis 
    Returns cached search results if they exist, otherwise None
    """
    try:
        cached = redis_client.get(f"song_cache:{query.lower()}")
        if cached:
            return json.loads(cached)
    except Exception as e:
        print(f"Redis read error: {e}")
    return None

# ------------- Health endpoints ------------- #
@app.get("/health")
def health_check():
    return {"status": 200}

@app.get("/health/redis")
def redis_health():
    try:
        r = redis.Redis.from_url(REDIS_URL)
        r.ping()
        return {"status": 200}
    except Exception as e:
        raise HTTPException(status_code=503, detail="Redis unavailable")
    
# ------------- API endpoints ------------- #
@app.post("/song")
@limiter.limit("30/minute")
def api_search_song(request: Request, body: SearchRequest, decoded_token: dict = Depends(verify_internal_jwt)):
    """
    Handles searching Spotify and redis cache for a song search request.
    - Checks user has a current Spotify access token stored in the database (raised 404 if not)
    - Checks redis cache for the same query 
    - If no cached results, constructs Spotify request to their /search endpoint
    - Returns results in json dictionary format, and caches any queries that were sent to Spotify
    """
    user_id = decoded_token.get("sub")
    token = get_user_spotify_token(user_id)
    query = body.query
    if not query:
        raise HTTPException(status_code=422, detail="No search query provided")

    # Check Redis cache
    cached = get_cached_song(query)
    if cached:
        return {"status": 200, "results": cached}

    # Construct request to spotify
    headers = {"Authorization": f"Bearer {token}"}
    params = {"q": query, "type": "track", "limit": SPOTIFY_SEARCH_LIMIT}

    response = requests.get(f"{SPOTIFY_BASE_URL}/search", headers=headers, params=params)
    if response.status_code != 200:
        if response.status_code == 401:
            raise HTTPException(status_code=402, detail=response.text)
        else:
            raise HTTPException(status_code=response.status_code, detail=response.text)

    data = response.json()
    items = data.get("tracks", {}).get("items", [])

    results = [
        {
            "name": track["name"],
            "id": track["id"],
            "artist": ", ".join(artist["name"] for artist in track["artists"]),
            "album": track["album"]["name"],
            "spotify_uri": track["uri"]
        }
        for track in items
    ]

    # Cache result
    cache_song(query, results)

    return {"status": 200, "results": results}
