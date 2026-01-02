"""
leaderboard_service.py
Aggregates votes, generates daily leaderboard and activates new prompts
"""
import os, jwt, redis, json
from fastapi import FastAPI, Request, HTTPException, Depends, Header
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

# ------------- Config ------------- #
REDIS_URL = os.getenv("REDIS_URL")
redis_client = redis.Redis.from_url(REDIS_URL, decode_responses=True)

app = FastAPI(title="Leaderboard Service")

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
    
# ------------- Health endpoint ------------- #
@app.get("/health")
def health_check():
    return {"status": 200}

# ------------- Leaderboard endpoints ------------- #
@limiter.limit("120/minute") 
@app.get("/current/artists")
def api_get_artist_leaderboards(request: Request, decoded_token: dict = Depends(verify_internal_jwt)):
    """
    Returns the current artist leaderboard (top 10) from redis cache
    """
    try:
        if not redis_client.ping():
            raise HTTPException(status_code=503, detail="Cache service unavailable")
    except redis.exceptions.RedisError:
        raise HTTPException(status_code=503, detail="Cache service unavailable")

    cached = redis_client.get("leaderboard_cache:artists")
    if cached:
        return {"status": 200, "leaderboard": json.loads(cached)}
    else:
        raise HTTPException(status_code=404, detail="No artist leaderboard found") 
    