import logging
from typing import List, Dict, Optional
from datetime import datetime
from supabase import create_client, Client
from config import Config

logger = logging.getLogger(__name__)

class Database:
    def __init__(self, config: Config):
        self.config = config
        try:
            self.client: Client = create_client(config.SUPABASE_URL, config.SUPABASE_KEY)
            # Test the connection
            test_result = self.client.table(config.SERVICES_TABLE).select("*").limit(1).execute()
            logger.info("Supabase connection successful")
        except Exception as e:
            logger.error(f"Failed to connect to Supabase: {e}")
            raise

    def get_services(self) -> List[Dict]:
        """Get all services from the database"""
        result = self.client.table(self.config.SERVICES_TABLE).select("*").order('name').execute()
        return result.data

    def get_shops(self) -> List[Dict]:
        """Get all shops from the database"""
        result = self.client.table(self.config.SHOPS_TABLE).select("*").order('name').execute()
        return result.data

    def get_shop_by_id(self, shop_id: int) -> Optional[Dict]:
        """Get a specific shop by ID"""
        result = self.client.table(self.config.SHOPS_TABLE).select("*").eq('id', shop_id).execute()
        if result.data:
            return result.data[0]
        return None

    def get_service_by_id(self, service_id: int) -> Optional[Dict]:
        """Get a specific service by ID"""
        result = self.client.table(self.config.SERVICES_TABLE).select("*").eq('id', service_id).execute()
        if result.data:
            return result.data[0]
        return None

    def get_shops_by_service(self, service_id: int) -> List[Dict]:
        """Get shops that offer a specific service"""
        result = self.client.table(self.config.SHOP_SERVICES_VIEW).select("*").eq(
            'service_id', service_id
        ).execute()
        if not result.data:
            return []
        
        # Remove duplicates based on shop_id
        unique_shops = {}
        for shop in result.data:
            if shop['shop_id'] not in unique_shops:
                unique_shops[shop['shop_id']] = {
                    'id': shop['shop_id'],
                    'name': shop['shop_name'],
                    'address': shop['address'],
                    'phone': shop['phone'],
                    'email': shop['email']
                }
        return list(unique_shops.values())

    def get_available_dates(self, shop_id: int, service_id: int) -> List[Dict]:
        """Get available dates for a specific shop and service"""
        result = self.client.rpc(self.config.GET_AVAILABLE_DATES_RPC, {
            'p_shop_id': shop_id,
            'p_service_id': service_id
        }).execute()
        return result.data

    def get_available_time_slots(self, shop_id: int, service_id: int, date: str) -> List[Dict]:
        """Get available time slots for a specific date, shop, and service"""
        result = self.client.rpc(self.config.GET_AVAILABLE_TIME_SLOTS_RPC, {
            'p_shop_id': shop_id,
            'p_service_id': service_id,
            'p_date': date
        }).execute()
        return result.data

    def get_slot_by_id(self, slot_id: int) -> Optional[Dict]:
        """Get a specific time slot by ID"""
        result = self.client.table(self.config.TIME_SLOTS_TABLE).select("*").eq("id", slot_id).execute()
        if result.data:
            return result.data[0]
        return None

    def get_appointments_by_user(self, user_id: str) -> List[Dict]:
        """Get all appointments for a specific user"""
        result = self.client.table(self.config.APPOINTMENTS_TABLE).select(
            "id, service_id, shop_id, appointment_date, appointment_time, status"
        ).eq("user_id", user_id).eq("status", "confirmed").order("appointment_date", desc=False).execute()
        return result.data

    def get_appointment_by_id(self, appointment_id: int) -> Optional[Dict]:
        """Get a specific appointment by ID"""
        result = self.client.table(self.config.APPOINTMENTS_TABLE).select("*").eq('id', appointment_id).execute()
        if result.data:
            return result.data[0]
        return None

    def create_appointment(self, appointment_data: Dict) -> Dict:
        """Create a new appointment"""
        result = self.client.table(self.config.APPOINTMENTS_TABLE).insert(appointment_data).execute()
        return result.data[0]

    def update_appointment(self, appointment_id: int, update_data: Dict) -> Dict:
        """Update an existing appointment"""
        result = self.client.table(self.config.APPOINTMENTS_TABLE).update(update_data).eq('id', appointment_id).execute()
        return result.data[0]

    def update_time_slot(self, slot_id: int, update_data: Dict):
        """Update a time slot"""
        self.client.table(self.config.TIME_SLOTS_TABLE).update(update_data).eq("id", slot_id).execute()

    def update_appointment_status(self, appointment_id: int, status: str):
        """Update appointment status"""
        self.client.table(self.config.APPOINTMENTS_TABLE).update({'status': status}).eq('id', appointment_id).execute()

    def get_user_appointment(self, appointment_id: int, user_id: str) -> Optional[Dict]:
        """Get a specific appointment for a user"""
        result = self.client.table(self.config.APPOINTMENTS_TABLE).select("*").eq('id', appointment_id).eq('user_id', user_id).execute()
        if result.data:
            return result.data[0]
        return None

    def get_shop_services(self, shop_id: int) -> List[Dict]:
        """Get services offered by a specific shop"""
        result = self.client.table(self.config.SHOP_SERVICES_VIEW).select("*").eq('shop_id', shop_id).execute()
        return result.data