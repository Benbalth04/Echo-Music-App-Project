"""
prompt_service.py
Handles weekly prompts and countdown timers
"""
import os, jwt
from fastapi import FastAPI, Request, HTTPException, Depends, Header
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

# ------------- Config ------------- #
DATABASE_URL = os.getenv("DATABASE_URL")
database_engine = create_engine(DATABASE_URL)

app = FastAPI(title="Prompt Service")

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
    
# ------------- Health ------------- #
@app.get("/health")
def health_check():
    return {"status": 200}

# ------------- Prompt endpoints ------------- #
@app.get("/current")
@limiter.limit("120/minute") 
def api_current_prompt(request: Request):
    """
    Returns details about the current prompt (WHERE active = true)
    - Returns 404 error if current prompt could not be found, or 500 error on SQL error
    """    
    try:
        with database_engine.connect() as conn:
            result = conn.execute(
                text("SELECT prompt_id, title, active, expired, vote_start_time, vote_end_time, results_start_time, created_at, updated_at, current_state FROM prompts WHERE active = true"),
            )
            prompt = result.mappings().first()
            if not prompt:
                raise HTTPException(status_code=404, detail="Current Prompt could not be found")
            return {"status": 200, "prompt": prompt}
    except SQLAlchemyError as e:
        raise HTTPException(status_code=500, detail=str(e))
