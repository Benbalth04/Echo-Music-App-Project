"""
auth-service.py
Handles firebase auth, user signup and Spotify oauth 
"""
import os, psycopg2, firebase_admin, jwt, requests, secrets, redis, base64

from datetime import datetime, timedelta
from fastapi import FastAPI, Request, HTTPException, Depends, Header, Query
from fastapi.responses import JSONResponse, RedirectResponse
from firebase_admin import credentials, auth
from pydantic import BaseModel
from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from urllib.parse import urlparse

# Initialise the firebase backend communication using service account key
cred = credentials.Certificate("firebaseServiceAccountKey.json")
firebase_admin.initialize_app(cred)

# Initial config 
DATABASE_URL = os.getenv("DATABASE_URL")
REDIS_URL = os.getenv("REDIS_URL")
SPOTIFY_CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID")
SPOTIFY_CLIENT_SECRET = os.getenv("SPOTIFY_CLIENT_SECRET")
SPOTIFY_REDIRECT_URL = os.getenv("SPOTIFY_REDIRECT_URL")
SPOTIFY_SCOPES = os.getenv("SPOTIFY_SCOPES")
REDIS_PREFIX = "spotify_oauth_state:"

# Setup connection engines to postgres and redis
database_engine = create_engine(DATABASE_URL)
redis_client = redis.Redis.from_url(REDIS_URL, decode_responses=True)

# Fast API App definition
app = FastAPI(title="Auth Service")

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
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES"))

class SignupRequest(BaseModel):
    display_name: str

# ------------- Authorisation Helper functions ------------- #
def verify_firebase_token(request: Request):
    """
    Verifies if a firebase token passed in a request is valid.
    Returns decoded token if valid, or 401 error if token is not valid or not present in the request.
    """
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization header")
    
    token = auth_header.split(" ")[1]
    try:
        decoded_token = auth.verify_id_token(token)
        return decoded_token
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Error: {str(e)}")
    
def user_id_exists(user_id: str) -> bool:
    """
    Returns true if a user_id exists in Postgres, false otherwise
    """   
    try:
        with database_engine.begin() as conn:
            result = conn.execute(
                text("""
                    SELECT 1 FROM users
                    WHERE user_id = :user_id
                    LIMIT 1
                """),
                {"user_id": user_id}
            )
            row = result.first()
            return row is not None
    except SQLAlchemyError as e:
        raise HTTPException(status_code=500, detail=str(e))

def display_name_exists(display_name: str) -> bool:
    """
    Returns true if a display_name exists in Postgres, false otherwise
    """   
    try:
        with database_engine.begin() as conn:
            result = conn.execute(
                text("""
                    SELECT 1 FROM users
                    WHERE display_name = :display_name
                    LIMIT 1
                """),
                {"display_name": display_name}
            )
            row = result.first()
            return row is not None
    except SQLAlchemyError as e:
        raise HTTPException(status_code=500, detail=str(e))

def create_internal_jwt(user_id: str, email: str):
    """
    Checks if user_id exists in postgres database, and then returns a internal JWT token
    """
    if (not user_id_exists(user_id)):
        raise HTTPException(status_code=401, detail="Insufficient user details to create a session token")
    expire = datetime.utcnow() + timedelta(minutes=JWT_EXPIRE_MINUTES)
    payload = {
        "sub": user_id,
        "email": email,
        "exp": expire,
        "iat": datetime.utcnow(),
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return token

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

def store_user_in_db(user_id: str, email: str, display_name: str):
    """
    Inserts a new user into the database.
    Returns True if insert succeeds, or raises a 500 error if it fails
    """
    try:
        with database_engine.begin() as conn:
            conn.execute(
                text("""
                    INSERT INTO users (user_id, email, display_name)
                    VALUES (:user_id, :email, :display_name)
                """),
                {
                    "user_id": user_id,
                    "email": email,
                    "display_name": display_name
                }
            )
        return True
    except SQLAlchemyError as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

def safe_delete_firebase_user(user_id: str):
    """
    Attempts to safetly delete a user from firebase auth
    """
    try:
        auth.delete_user(user_id)
    except auth.UserNotFoundError:
        pass 
    except Exception as e:
        print(f"Failed to delete user {user_id}: {e}")

# ------------- Spotify Oauth Helper functions ------------- #
def get_spotify_auth_url(user_id: str):
    """
    Generates the request url to be sent to Spotify for Oauth 
    """
    scope = "user-read-private user-read-email playlist-modify-public playlist-modify-private"
    state = user_id
    auth_url = (
        "https://accounts.spotify.com/authorize"
        f"?response_type=code&client_id={SPOTIFY_CLIENT_ID}"
        f"&scope={scope.replace(' ', '%20')}"
        f"&redirect_uri={SPOTIFY_REDIRECT_URL}"
        f"&state={state}"
    )
    return RedirectResponse(auth_url)

def refresh_connection(user_id: str):
    """
    Attempt to refresh a user's spotify Oauth token 
    - Raises 404 error if user does not exist
    - Returns None if there is no stored refresh token
    - Will return the user's access token if it does not need a refresh, or it will refresh the token and then return it
    - Updated token credentials are persisted in the database
    """
    try:
        with database_engine.begin() as conn:
            # Get the user's current spotify connection details
            result = conn.execute(
                text("SELECT spotify_access_token, spotify_refresh_token, spotify_token_expires FROM users WHERE user_id = :user_id"),
                {"user_id": user_id}
            ).first()

            if not result:
                raise HTTPException(status_code=404, detail="User not found")

            access_token, refresh_token, expires_at = result
            if not refresh_token:
                # Return None if the user does not have a refresh token
                return None

            # Check if token is still valid, return access token if it is
            if expires_at and datetime.utcnow() < expires_at - timedelta(seconds=60):
                return access_token  

            # Need to refresh access token, construct request
            auth_header = base64.b64encode(f"{SPOTIFY_CLIENT_ID}:{SPOTIFY_CLIENT_SECRET}".encode()).decode()
            data = {
                "grant_type": "refresh_token",
                "refresh_token": refresh_token
            }
            headers = {"Authorization": f"Basic {auth_header}"}

            response = requests.post("https://accounts.spotify.com/api/token", data=data, headers=headers)
            if response.status_code != 200:
                # Spotify returned an invalid refresh response
                raise HTTPException(status_code=response.status_code, detail=f"Spotify refresh failed: {response.text}")

            tokens = response.json()
            new_access_token = tokens["access_token"]
            expires_in = tokens.get("expires_in", 3600)
            new_expires_at = datetime.utcnow() + timedelta(seconds=expires_in)

            # Store new access token and expiry details
            conn.execute(
                text("""
                    UPDATE users
                    SET spotify_access_token = :access_token,
                        spotify_token_expires = :expires_at
                    WHERE user_id = :user_id
                """),
                {"access_token": new_access_token, "expires_at": new_expires_at, "user_id": user_id}
            )

            return new_access_token

    except SQLAlchemyError as e:
        raise HTTPException(status_code=500, detail=str(e))

# ------------- Health Endpoints -------------
@app.get("/health")
def health_check():
    return {"status": 200}

@app.get("/health/postgres")
def postgres_health():
    try:
        result = urlparse(DATABASE_URL)
        conn = psycopg2.connect(
            dbname=result.path[1:],
            user=result.username,
            password=result.password,
            host=result.hostname,
            port=result.port
        )
        conn.close()
        return {"status": 200}
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Service Unavailable: {str(e)}")
    
# ------------- API Endpoints -------------
@app.post("/signup")
@limiter.limit("10/minute") 
def api_signup(request: Request, body: SignupRequest, decoded_token: dict = Depends(verify_firebase_token)):
    """
    The main signup endpoint that is called afer frontend creates a firebase user
    If the display name is valid (e.g. no user already has it), then details are stored in database and an internal token is returned
    If the display name is invalid, the firebase user will be deleted and a 401 error will be raised
    """
    user_id = decoded_token["uid"]
    email = decoded_token.get("email", "")
    display_name = body.display_name

    try:
        if display_name_exists(display_name):
            safe_delete_firebase_user(user_id)
            raise HTTPException(status_code=401, detail="User already exists")
        if not store_user_in_db(user_id, email, display_name):
            safe_delete_firebase_user(user_id)
            raise HTTPException(status_code=401, detail="User already exists")
        internal_token = create_internal_jwt(user_id, email)
        return JSONResponse({"status": 200, "token": internal_token})

    except HTTPException:
        raise
    except Exception as e:
        safe_delete_firebase_user(user_id)
        raise HTTPException(status_code=520, detail="Unable to execute signup")

@app.get("/login")
@limiter.limit("10/minute") 
def api_login(request: Request, decoded_token: dict = Depends(verify_firebase_token)):
    """
    Main login endpoint which verifies the firebase token and returns an internal JWT token on success
    """
    user_id = decoded_token["uid"]
    email = decoded_token.get("email", "")
    internal_token = create_internal_jwt(user_id, email)
    return JSONResponse({"status": 200, "token": internal_token})

@app.get("/userDetails")
@limiter.limit("20/minute") 
def api_login(request: Request, decoded_token: dict = Depends(verify_internal_jwt)):
    """
    Returns the user's display name 
    """
    user_id = decoded_token.get("sub")
    try:
        with database_engine.connect() as conn:
            result = conn.execute(
                text("SELECT display_name FROM users WHERE user_id = :user_id"),
                {"user_id": user_id}
            )
            row = result.mappings().first()
            if not row:
                raise HTTPException(status_code=404, detail="User details could not be found")
            return {"status": 200, "user": dict(row)}
    except SQLAlchemyError as e:
        raise HTTPException(status_code=500, detail=str(e))

@limiter.limit("10/minute") 
@app.get("/spotify/connect")
def spotify_connect(request: Request, decoded_token: dict = Depends(verify_internal_jwt)):
    """
    The first endpoint in the Spotify oath flow.
    Creates a state value and persists it in redis to prevent Cross-Site Request Forgery (CSRF) attacks
    Returns the request url to Spotify for the user to approve spotify connection.
    """
    user_id = decoded_token.get("sub")
    state_token = secrets.token_urlsafe(16)
    redis_key = f"{REDIS_PREFIX}{state_token}"
    redis_client.setex(redis_key, 300, user_id)

    return {"status": 200, "url": get_spotify_auth_url(state_token)}

@app.get("/spotify/callback")
def spotify_callback(code: str = Query(...), state: str = Query(...)):
    """
    The endpoint that users are redirected to after Spotify Oath approval 
    This endpoint 
        - Reads state paramater and cross checks with value in redis (CRSF protection)
        - Constructs access token request to Spotify using refresh token supplied by Spotify
        - Tests returned Spotify credentials by making basic request to Spotify (https://api.spotify.com/v1/me)
        - Upon sucess, spotify credentials (access_token, refresh_token, spotify_user_id, expires_at) are all stored in the database
    """
    try:
        redis_key = f"{REDIS_PREFIX}{state}"
        user_id = redis_client.get(redis_key)

        if not user_id:
            raise HTTPException(status_code=400, detail="Error: Invalid or expired state parameter")
        
        redis_client.delete(redis_key)

        auth_header = base64.b64encode(f"{SPOTIFY_CLIENT_ID}:{SPOTIFY_CLIENT_SECRET}".encode()).decode()
        data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": SPOTIFY_REDIRECT_URL
        }
        headers = {"Authorization": f"Basic {auth_header}"}
        response = requests.post("https://accounts.spotify.com/api/token", data=data, headers=headers)
        if response.status_code != 200:
            raise HTTPException(status_code=response.status_code, detail=f"Spotify token exchange failed: {response.text}")

        tokens = response.json()
        access_token = tokens["access_token"]
        refresh_token = tokens.get("refresh_token")
        expires_in = tokens["expires_in"]
        expires_at = datetime.utcnow() + timedelta(seconds=expires_in)

        profile_resp = requests.get(
            "https://api.spotify.com/v1/me",
            headers={"Authorization": f"Bearer {access_token}"}
        )
        if profile_resp.status_code != 200:
            raise HTTPException(status_code=profile_resp.status_code, detail="Failed to fetch Spotify user profile")
        spotify_user_id = profile_resp.json()["id"]

        try:
            with database_engine.begin() as conn:
                conn.execute(
                text("""
                    UPDATE users
                    SET spotify_access_token = :access_token,
                        spotify_refresh_token = :refresh_token,
                        spotify_user_id = :spotify_user_id,
                        spotify_token_expires = :expires_at
                    WHERE user_id = :user_id
                """),
                {
                    "access_token": access_token,
                    "refresh_token": refresh_token,
                    "spotify_user_id": spotify_user_id,
                    "expires_at": expires_at,
                    "user_id": user_id
                }
            )
        except SQLAlchemyError as e:
            raise HTTPException(status_code=500, detail=str(e))
        frontend_redirect = f"http://localhost:5173/home"
        return RedirectResponse(frontend_redirect)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Unknown error {str(e)}")

@limiter.limit("10/minute") 
@app.get("/spotify/refresh")
def spotify_refresh(request: Request, decoded_token: dict = Depends(verify_internal_jwt)):
    """
    Attempts to refresh a user's spotify connection
    """
    try:

        user_id = decoded_token.get("sub")
        access_token = refresh_connection(user_id)
        if not access_token:
            return {"status": 300}
        return {"status": 200}
    except Exception as e:
        raise HTTPException(status_code=520, detail=f"Internal server error")

@limiter.limit("10/minute") 
@app.get("/spotify/ready")
def spotify_ready(request: Request, decoded_token: dict = Depends(verify_internal_jwt)):
    """
    Returns whether the user's Spotify connection is ready to post queries.
    - Readiness is defined by Spotify credentials existing in the database, and the current time is less than the expires_at time
    """
    try:
        user_id = decoded_token.get("sub")
        if not user_id:
            raise HTTPException(status_code=400, detail="Missing user ID in token")

        with database_engine.begin() as conn:
            result = conn.execute(
                text("""
                    SELECT spotify_user_id, spotify_access_token, spotify_refresh_token, spotify_token_expires
                    FROM users
                    WHERE user_id = :user_id
                    LIMIT 1
                """),
                {"user_id": user_id}
            )
            row = result.first()

            # User not found
            if not row:
                raise HTTPException(status_code=404, detail="User not found")
            spotify_user_id, access_token, refresh_token, token_expires = row
            if not all([spotify_user_id, access_token, refresh_token, token_expires]):
                return {"status": 200, "ready": False, "needs_refresh": False}

            # Check token expiration
            now = datetime.utcnow()
            if now >= token_expires:
                return {"status": 200, "ready": False, "needs_refresh": True}
            else:
                return {"status": 200, "ready": True, "needs_refresh": False}

    except SQLAlchemyError as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=520, detail=f"Unexpected error: {str(e)}")
    
@limiter.limit("10/minute") 
@app.post("/spotify/revoke")
def spotify_revoke(request: Request, decoded_token: dict = Depends(verify_internal_jwt)):
    """
    Deletes Spotify connection details from the database.
    Application user details (e.g. display_name) are not changed
    """
    try:
        user_id = decoded_token.get("sub")
        if not user_id:
            raise HTTPException(status_code=400, detail="Missing user ID in token")

        with database_engine.begin() as conn:
            result = conn.execute(
                text("""
                    SELECT spotify_user_id FROM users
                    WHERE user_id = :user_id
                    LIMIT 1
                """),
                {"user_id": user_id}
            )
            row = result.first()
            if not row:
                raise HTTPException(status_code=404, detail="User not found")
            conn.execute(
                text("""
                    UPDATE users
                    SET spotify_user_id = NULL,
                        spotify_access_token = NULL,
                        spotify_refresh_token = NULL,
                        spotify_token_expires = NULL,
                        updated_at = NOW()
                    WHERE user_id = :user_id
                """),
                {"user_id": user_id}
            )
        return {"status": 200}

    except SQLAlchemyError as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=520, detail=f"Unexpected error: {str(e)}")


    