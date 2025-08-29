from fastapi import FastAPI, APIRouter, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.websockets import WebSocketState
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
import json
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timezone
from enum import Enum

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# WebSocket connection manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}

    async def connect(self, websocket: WebSocket, responder_id: str):
        await websocket.accept()
        self.active_connections[responder_id] = websocket

    def disconnect(self, responder_id: str):
        if responder_id in self.active_connections:
            del self.active_connections[responder_id]

    async def send_personal_message(self, message: dict, responder_id: str):
        if responder_id in self.active_connections:
            websocket = self.active_connections[responder_id]
            if websocket.client_state == WebSocketState.CONNECTED:
                await websocket.send_text(json.dumps(message))

    async def broadcast(self, message: dict):
        disconnected_clients = []
        for responder_id, websocket in self.active_connections.items():
            try:
                if websocket.client_state == WebSocketState.CONNECTED:
                    await websocket.send_text(json.dumps(message))
            except Exception:
                disconnected_clients.append(responder_id)
        
        # Clean up disconnected clients
        for responder_id in disconnected_clients:
            self.disconnect(responder_id)

manager = ConnectionManager()

# Define Enums
class ResponderType(str, Enum):
    firefighter = "firefighter"
    paramedic = "paramedic"
    police = "police"

class ResponderStatus(str, Enum):
    available = "available"
    busy = "busy"
    responding = "responding"
    offline = "offline"

# Define Models
class Responder(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    badge_number: str
    responder_type: ResponderType
    phone: Optional[str] = None
    status: ResponderStatus = ResponderStatus.available
    current_latitude: Optional[float] = None
    current_longitude: Optional[float] = None
    last_location_update: Optional[datetime] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    is_active: bool = True

class ResponderCreate(BaseModel):
    name: str
    badge_number: str
    responder_type: ResponderType
    phone: Optional[str] = None

class LocationUpdate(BaseModel):
    responder_id: str
    latitude: float
    longitude: float
    accuracy: Optional[float] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class StatusUpdate(BaseModel):
    responder_id: str
    status: ResponderStatus
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class Incident(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    description: str
    incident_type: str
    latitude: float
    longitude: float
    status: str = "active"
    assigned_responders: List[str] = []
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    priority: str = "medium"

class IncidentCreate(BaseModel):
    title: str
    description: str
    incident_type: str
    latitude: float
    longitude: float
    priority: str = "medium"

# Helper functions
def prepare_for_mongo(data: dict) -> dict:
    """Prepare data for MongoDB storage by converting datetime objects"""
    if isinstance(data.get('created_at'), datetime):
        data['created_at'] = data['created_at'].isoformat()
    if isinstance(data.get('last_location_update'), datetime):
        data['last_location_update'] = data['last_location_update'].isoformat()
    if isinstance(data.get('timestamp'), datetime):
        data['timestamp'] = data['timestamp'].isoformat()
    return data

def parse_from_mongo(item: dict) -> dict:
    """Parse data from MongoDB by converting ISO strings back to datetime"""
    if isinstance(item.get('created_at'), str):
        item['created_at'] = datetime.fromisoformat(item['created_at'])
    if isinstance(item.get('last_location_update'), str):
        item['last_location_update'] = datetime.fromisoformat(item['last_location_update'])
    if isinstance(item.get('timestamp'), str):
        item['timestamp'] = datetime.fromisoformat(item['timestamp'])
    return item

# WebSocket endpoint
@app.websocket("/ws/{responder_id}")
async def websocket_endpoint(websocket: WebSocket, responder_id: str):
    await manager.connect(websocket, responder_id)
    try:
        while True:
            data = await websocket.receive_text()
            # Echo received data back to all connected clients
            message = json.loads(data)
            await manager.broadcast(message)
    except WebSocketDisconnect:
        manager.disconnect(responder_id)

# API Routes
@api_router.get("/")
async def root():
    return {"message": "Emergency Responder Tracking System"}

@api_router.post("/responders", response_model=Responder)
async def create_responder(input: ResponderCreate):
    # Check if badge number already exists
    existing = await db.responders.find_one({"badge_number": input.badge_number})
    if existing:
        raise HTTPException(status_code=400, detail="Badge number already exists")
    
    responder_dict = input.dict()
    responder = Responder(**responder_dict)
    responder_data = prepare_for_mongo(responder.dict())
    
    await db.responders.insert_one(responder_data)
    return responder

@api_router.get("/responders", response_model=List[Responder])
async def get_responders():
    responders = await db.responders.find({"is_active": True}).to_list(1000)
    return [Responder(**parse_from_mongo(responder)) for responder in responders]

@api_router.get("/responders/{responder_id}", response_model=Responder)
async def get_responder(responder_id: str):
    responder = await db.responders.find_one({"id": responder_id})
    if not responder:
        raise HTTPException(status_code=404, detail="Responder not found")
    return Responder(**parse_from_mongo(responder))

@api_router.post("/location-update")
async def update_location(location: LocationUpdate):
    # Update responder location in database
    update_data = {
        "current_latitude": location.latitude,
        "current_longitude": location.longitude,
        "last_location_update": location.timestamp.isoformat()
    }
    
    result = await db.responders.update_one(
        {"id": location.responder_id},
        {"$set": update_data}
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Responder not found")
    
    # Get updated responder info
    responder = await db.responders.find_one({"id": location.responder_id})
    if responder:
        responder_data = Responder(**parse_from_mongo(responder))
        
        # Broadcast location update to all connected clients
        broadcast_message = {
            "type": "location_update",
            "responder": responder_data.dict()
        }
        await manager.broadcast(broadcast_message)
    
    return {"message": "Location updated successfully"}

@api_router.post("/status-update")
async def update_status(status_update: StatusUpdate):
    result = await db.responders.update_one(
        {"id": status_update.responder_id},
        {"$set": {"status": status_update.status.value}}
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Responder not found")
    
    # Get updated responder info and broadcast
    responder = await db.responders.find_one({"id": status_update.responder_id})
    if responder:
        responder_data = Responder(**parse_from_mongo(responder))
        
        broadcast_message = {
            "type": "status_update",
            "responder": responder_data.dict()
        }
        await manager.broadcast(broadcast_message)
    
    return {"message": "Status updated successfully"}

@api_router.post("/incidents", response_model=Incident)
async def create_incident(input: IncidentCreate):
    incident_dict = input.dict()
    incident = Incident(**incident_dict)
    incident_data = prepare_for_mongo(incident.dict())
    
    await db.incidents.insert_one(incident_data)
    
    # Broadcast new incident to all connected clients
    broadcast_message = {
        "type": "new_incident",
        "incident": incident.dict()
    }
    await manager.broadcast(broadcast_message)
    
    return incident

@api_router.get("/incidents", response_model=List[Incident])
async def get_incidents():
    incidents = await db.incidents.find({"status": "active"}).to_list(1000)
    return [Incident(**parse_from_mongo(incident)) for incident in incidents]

@api_router.post("/incidents/{incident_id}/assign/{responder_id}")
async def assign_responder_to_incident(incident_id: str, responder_id: str):
    # Update incident with assigned responder
    result = await db.incidents.update_one(
        {"id": incident_id},
        {"$addToSet": {"assigned_responders": responder_id}}
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Incident not found")
    
    # Update responder status to responding
    await db.responders.update_one(
        {"id": responder_id},
        {"$set": {"status": "responding"}}
    )
    
    # Get updated incident and broadcast
    incident = await db.incidents.find_one({"id": incident_id})
    if incident:
        broadcast_message = {
            "type": "incident_assignment",
            "incident": Incident(**parse_from_mongo(incident)).dict(),
            "responder_id": responder_id
        }
        await manager.broadcast(broadcast_message)
    
    return {"message": "Responder assigned to incident successfully"}

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()