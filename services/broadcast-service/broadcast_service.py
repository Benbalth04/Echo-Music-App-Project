"""
broadcast-service.py
Keeps websocket connections with all front end clients
Listens for updates in the prompt_events redis channel and publishes details to web socket
"""
from fastapi import FastAPI, WebSocket
import asyncio, json, redis, os, time, threading

# ------------- Config ------------- #
app = FastAPI(title="Broadcast Service")
REDIS_URL = os.getenv("REDIS_URL")
redis_client = redis.Redis.from_url(REDIS_URL, decode_responses=True)
active_connections = set()

# ------------- Redis Helpers ------------- #
def get_redis_connection():
    """Attempt to connect to Redis, retrying every 30s until successful."""
    while True:
        try:
            client = redis.Redis.from_url(REDIS_URL, decode_responses=True)
            client.ping()
            print("Redis Connected successfully")
            return client
        except redis.exceptions.ConnectionError:
            print("Redis Connection failed. Retrying in 30 seconds...")
            time.sleep(30)

def redis_listener(loop):
    """Listen to Redis pubsub channel and broadcast messages."""
    while True:
        redis_client = get_redis_connection()
        pubsub = redis_client.pubsub(ignore_subscribe_messages=True)
        try:
            pubsub.subscribe("prompt_events")
            print("[Redis] Subscribed to prompt_events channel")

            for message in pubsub.listen():
                if message is None:
                    continue
                if message["type"] == "message":
                    data = json.loads(message["data"])
                    asyncio.run_coroutine_threadsafe(broadcast(data), loop)

        except redis.exceptions.ConnectionError:
            print("[Redis] Lost connection to Redis. Reconnecting in 30 seconds...")
            time.sleep(30)
        except Exception as e:
            print(f"[Redis] Unexpected error: {e}. Reconnecting in 30 seconds...")
            time.sleep(30)

# ------------- Health ------------- #
@app.get("/health")
def health_check():
    return {"status": 200}
    
# ------------- Websocket ------------- #
@app.websocket("/ws")
async def websocket(websocket: WebSocket):
    """
    Creates a websocket connection 
    - Stores connection is active_connections set
    - Checks every 60 seconds that connection is still active
    """
    await websocket.accept()
    active_connections.add(websocket)
    try:
        while True:
            await asyncio.sleep(60)
    except Exception:
        active_connections.remove(websocket)

async def broadcast(message: dict):
    """
    Sends message to every active websocket connection
    If any messages fail, remove the websocket from active connections
    """
    for websocket in list(active_connections):
        try:
            await websocket.send_json(message)
        except Exception:
            active_connections.remove(websocket)

@app.on_event("startup")
async def startup_event():
    """
    Run redis_listener in a loop
    - Waits for changes to prompt_events channel and publishes them on broadcast channel
    """
    loop = asyncio.get_running_loop()
    thread = threading.Thread(target=redis_listener, args=(loop,), daemon=True)
    thread.start()
    print("Redis listener started")
