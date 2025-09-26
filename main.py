import os
import logging
import asyncio
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List, Dict
from config import Config
from database import Database
from discord_adapter import DiscordAdapter

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Pydantic models
class Service(BaseModel):
    id: int
    name: str
    duration: int  # in minutes
    price: float

class Shop(BaseModel):
    id: int
    name: str
    address: str
    phone: str
    email: str

class TimeSlot(BaseModel):
    id: int
    shop_id: int
    service_id: int
    available_date: str
    start_time: str
    end_time: str
    is_available: bool

class Appointment(BaseModel):
    id: Optional[int] = None
    user_id: str
    service_id: int
    shop_id: int
    slot_id: int
    appointment_date: str
    appointment_time: str
    status: str = 'confirmed'
    created_at: Optional[datetime] = None

# Initialize components
config = Config()
database = Database(config)
discord_adapter = DiscordAdapter(config, database)

# Initialize FastAPI app
app = FastAPI(title="Appointment Booking Bot")

@app.on_event("startup")
async def startup_event():
    # Start Discord bot in background task
    asyncio.create_task(discord_adapter.start_bot())

@app.get("/")
async def root():
    return {"message": "Appointment Booking Bot API is running!"}

@app.get("/services")
async def get_services():
    try:
        result = database.get_services()
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/shops")
async def get_shops():
    try:
        result = database.get_shops()
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/shop/{shop_id}/services")
async def get_shop_services(shop_id: int):
    try:
        result = database.get_shop_services(shop_id)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/appointments/{user_id}")
async def get_user_appointments(user_id: str):
    try:
        result = database.get_appointments_by_user(user_id)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/available_dates")
async def get_available_dates_api(shop_id: int, service_id: int):
    try:
        result = database.get_available_dates(shop_id, service_id)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/available_slots")
async def get_available_slots_api(shop_id: int, service_id: int, date: str):
    try:
        result = database.get_available_time_slots(shop_id, service_id, date)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/appointments")
async def create_appointment(appointment: Appointment):
    try:
        slot = database.get_slot_by_id(appointment.slot_id)
        if not slot:
            raise HTTPException(status_code=404, detail="Time slot not found")
        
        if not slot['is_available']:
            raise HTTPException(status_code=400, detail="Time slot is no longer available")
        
        appointment_data = appointment.dict(exclude_unset=True)
        appointment_data['appointment_date'] = slot['available_date']
        appointment_data['appointment_time'] = slot['start_time']
        
        result = database.create_appointment(appointment_data)
        
        database.update_time_slot(appointment.slot_id, {"is_available": False})
        
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)