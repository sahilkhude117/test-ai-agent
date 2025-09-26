import logging
import discord
from discord.ext import commands
from typing import Dict, List
from datetime import datetime
import json
from config import Config
from database import Database
from discord_views import (
    ServiceSelectView, ShopSelectView, DateSelectView, TimeSlotSelectView,
    AppointmentSelectView, CancelConfirmView, RescheduleDateSelectView,
    RescheduleTimeSlotSelectView, AppointmentSelectViewForReschedule
)
from openai import OpenAI

logger = logging.getLogger(__name__)

class DiscordAdapter:
    def __init__(self, config: Config, database: Database):
        self.config = config
        self.database = database
        self.openai_client = OpenAI(api_key=config.OPENAI_API_KEY)
        
        # In-memory user session storage (for demo - use Redis in production)
        self.user_sessions: Dict[str, Dict] = {}
        
        # Initialize bot
        intents = discord.Intents.default()
        intents.message_content = True
        self.bot = commands.Bot(command_prefix='!', intents=intents)
        
        # Register event handlers
        self.bot.event(self.on_ready)
        self.bot.event(self.on_message)
        
        # Register commands
        self.register_commands()

    async def on_ready(self):
        logger.info(f"Bot logged in as {self.bot.user}")

    def get_user_session(self, user_id: str) -> Dict:
        if user_id not in self.user_sessions:
            self.user_sessions[user_id] = {"step": "start", "data": {}}
        return self.user_sessions[user_id]

    def clear_user_session(self, user_id: str):
        if user_id in self.user_sessions:
            del self.user_sessions[user_id]

    async def get_ai_response(self, message: str, context: Dict = None) -> str:
        """Get AI response for natural language processing"""
        try:
            system_prompt = """You are a helpful appointment booking assistant. 
            Help users book appointments for services like haircuts, beard trims, etc.
            Keep responses concise and friendly. If a user wants to book an appointment,
            guide them through the process step by step."""
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": message}
            ]
            if context:
                messages.insert(-1, {
                    "role": "system", 
                    "content": f"Current booking context: {json.dumps(context)}"
                })
            response = self.openai_client.chat.completions.create(
                model=self.config.OPENAI_MODEL,
                messages=messages,
                max_tokens=self.config.OPENAI_MAX_TOKENS,
                temperature=self.config.OPENAI_TEMPERATURE
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"OpenAI API error: {e}")
            return "I'm having trouble processing your request. Please try again."

    # Callback functions for views
    async def service_callback(self, interaction: discord.Interaction, service_id: int):
        user_id = str(interaction.user.id)
        session = self.get_user_session(user_id)
        session["data"]["service_id"] = service_id
        session["step"] = "select_shop"
        logger.info(f"User {user_id} selected service {service_id}")
        
        try:
            shops = self.database.get_shops_by_service(service_id)
            if not shops:
                embed = discord.Embed(
                    title="❌ No Shops Available",
                    description="No shops offer this service currently.",
                    color=0xff0000
                )
                await interaction.response.edit_message(embed=embed, view=None)
                return
            
            embed = discord.Embed(title="Select a Shop", color=0x00ff00)
            view = ShopSelectView(shops, self.config, self.shop_callback, self.select_service_back_callback)
            await interaction.response.edit_message(embed=embed, view=view)
        except Exception as e:
            logger.error(f"Error getting shops: {e}")
            await interaction.response.send_message("Error loading shops. Please try again.", ephemeral=True)

    async def shop_callback(self, interaction: discord.Interaction, shop_id: int):
        user_id = str(interaction.user.id)
        session = self.get_user_session(user_id)
        session["data"]["shop_id"] = shop_id
        session["step"] = "select_date"
        logger.info(f"User {user_id} selected shop {shop_id}")
        
        try:
            service_id = session["data"]["service_id"]
            available_dates = self.database.get_available_dates(shop_id, service_id)
            if not available_dates:
                embed = discord.Embed(
                    title="❌ No Available Dates",
                    description="No dates are available for this service at this shop.",
                    color=0xff0000
                )
                await interaction.response.edit_message(embed=embed, view=None)
                return
            
            embed = discord.Embed(title="Select a Date", color=0x9932cc)
            view = DateSelectView(available_dates, self.config, self.date_callback, self.select_shop_back_callback)
            await interaction.response.edit_message(embed=embed, view=view)
        except Exception as e:
            logger.error(f"Error getting available dates: {e}")
            await interaction.response.send_message("Error loading dates. Please try again.", ephemeral=True)

    async def date_callback(self, interaction: discord.Interaction, selected_date: str):
        user_id = str(interaction.user.id)
        session = self.get_user_session(user_id)
        session["data"]["selected_date"] = selected_date
        session["step"] = "select_time"
        logger.info(f"User {user_id} selected date {selected_date}")
        
        try:
            service_id = session["data"]["service_id"]
            shop_id = session["data"]["shop_id"]
            available_slots = self.database.get_available_time_slots(shop_id, service_id, selected_date)
            if not available_slots:
                embed = discord.Embed(
                    title="❌ No Available Time Slots",
                    description=f"Sorry, no time slots are available for {selected_date}.",
                    color=0xff0000
                )
                await interaction.response.edit_message(embed=embed, view=None)
                return
            
            embed = discord.Embed(title="Select a Time Slot", color=0x0099ff)
            view = TimeSlotSelectView(available_slots, self.config, self.slot_callback, self.select_date_back_callback)
            await interaction.response.edit_message(embed=embed, view=view)
        except Exception as e:
            logger.error(f"Error getting time slots: {e}")
            await interaction.response.send_message("Error loading time slots. Please try again.", ephemeral=True)

    async def slot_callback(self, interaction: discord.Interaction, slot_id: int):
        user_id = str(interaction.user.id)
        session = self.get_user_session(user_id)
        logger.info(f"User {user_id} selected slot {slot_id}")
        
        try:
            slot = self.database.get_slot_by_id(slot_id)
            if not slot:
                embed = discord.Embed(
                    title="❌ Booking Failed",
                    description="Time slot not found. Please try again.",
                    color=0xff0000
                )
                await interaction.response.edit_message(embed=embed, view=None)
                return
            
            if not slot['is_available']:
                embed = discord.Embed(
                    title="❌ Booking Failed",
                    description="This time slot is no longer available. Please select another time.",
                    color=0xff0000
                )
                await interaction.response.edit_message(embed=embed, view=None)
                return
            
            appointment_data = {
                "user_id": user_id,
                "service_id": session["data"]["service_id"],
                "shop_id": session["data"]["shop_id"],
                "slot_id": slot_id,
                "appointment_date": slot['available_date'],
                "appointment_time": slot['start_time'],
                "status": "confirmed",
                "created_at": datetime.now().isoformat()
            }
            
            appointment = self.database.create_appointment(appointment_data)
            
            # Mark slot as unavailable
            self.database.update_time_slot(slot_id, {"is_available": False})
            
            # Get booking details for confirmation
            service = self.database.get_service_by_id(session["data"]["service_id"])
            shop = self.database.get_shop_by_id(session["data"]["shop_id"])
            
            # Format date and time for display
            appointment_date = datetime.strptime(slot['available_date'], '%Y-%m-%d').strftime('%B %d, %Y')
            start_time = datetime.strptime(slot['start_time'], '%H:%M:%S').strftime('%I:%M %p')
            end_time = datetime.strptime(slot['end_time'], '%H:%M:%S').strftime('%I:%M %p')
            
            embed = discord.Embed(
                title="✅ Appointment Booked Successfully!",
                description=f"**Service:** {service['name']} ({service['duration']} min)\n"
                          f"**Shop:** {shop['name']}\n"
                          f"**Address:** {shop['address']}\n"
                          f"**Phone:** {shop['phone']}\n"
                          f"**Date:** {appointment_date}\n"
                          f"**Time:** {start_time} - {end_time}\n"
                          f"**Price:** ${service['price']}\n"
                          f"**Booking ID:** {appointment['id']}",
                color=0x00ff00
            )
            self.clear_user_session(user_id)
            await interaction.response.edit_message(embed=embed, view=None)
        except Exception as e:
            logger.error(f"Booking error: {e}")
            embed = discord.Embed(
                title="❌ Booking Failed",
                description="Sorry, there was an error booking your appointment. Please try again.",
                color=0xff0000
            )
            await interaction.response.edit_message(embed=embed, view=None)

    # Back callback functions
    async def select_service_back_callback(self, interaction: discord.Interaction):
        user_id = str(interaction.user.id)
        session = self.get_user_session(user_id)
        session["step"] = "start"
        embed = discord.Embed(
            title="🏪 Book an Appointment",
            description="Please select a service:",
            color=0x0099ff
        )
        try:
            services = self.database.get_services()
            if not services:
                await interaction.response.send_message("❌ No services available currently.")
                return
            view = ServiceSelectView(services, self.config, self.service_callback, self.select_service_back_callback)
            await interaction.response.edit_message(embed=embed, view=view)
        except Exception as e:
            logger.error(f"Error in back button: {e}")
            await interaction.response.send_message("Sorry, there was an error. Please try again.", ephemeral=True)

    async def select_shop_back_callback(self, interaction: discord.Interaction):
        user_id = str(interaction.user.id)
        session = self.get_user_session(user_id)
        session["step"] = "select_service"
        embed = discord.Embed(
            title="🏪 Book an Appointment",
            description="Please select a service:",
            color=0x0099ff
        )
        try:
            services = self.database.get_services()
            if not services:
                await interaction.response.send_message("❌ No services available currently.")
                return
            view = ServiceSelectView(services, self.config, self.service_callback, self.select_service_back_callback)
            await interaction.response.edit_message(embed=embed, view=view)
        except Exception as e:
            logger.error(f"Error in back button: {e}")
            await interaction.response.send_message("Sorry, there was an error. Please try again.", ephemeral=True)

    async def select_date_back_callback(self, interaction: discord.Interaction):
        user_id = str(interaction.user.id)
        session = self.get_user_session(user_id)
        session["step"] = "select_shop"
        service_id = session["data"]["service_id"]
        try:
            shops = self.database.get_shops_by_service(service_id)
            if not shops:
                embed = discord.Embed(
                    title="❌ No Shops Available",
                    description="No shops offer this service currently.",
                    color=0xff0000
                )
                await interaction.response.edit_message(embed=embed, view=None)
                return
            
            embed = discord.Embed(title="Select a Shop", color=0x00ff00)
            view = ShopSelectView(shops, self.config, self.shop_callback, self.select_service_back_callback)
            await interaction.response.edit_message(embed=embed, view=view)
        except Exception as e:
            logger.error(f"Error in back button: {e}")
            await interaction.response.send_message("Sorry, there was an error. Please try again.", ephemeral=True)

    async def select_time_back_callback(self, interaction: discord.Interaction):
        user_id = str(interaction.user.id)
        session = self.get_user_session(user_id)
        session["step"] = "select_date"
        service_id = session["data"]["service_id"]
        shop_id = session["data"]["shop_id"]
        try:
            available_dates = self.database.get_available_dates(shop_id, service_id)
            if not available_dates:
                embed = discord.Embed(
                    title="❌ No Available Dates",
                    description="No dates are available for this service at this shop.",
                    color=0xff0000
                )
                await interaction.response.edit_message(embed=embed, view=None)
                return
            
            embed = discord.Embed(title="Select a Date", color=0x9932cc)
            view = DateSelectView(available_dates, self.config, self.date_callback, self.select_shop_back_callback)
            await interaction.response.edit_message(embed=embed, view=view)
        except Exception as e:
            logger.error(f"Error in back button: {e}")
            await interaction.response.send_message("Sorry, there was an error. Please try again.", ephemeral=True)

    # Cancel and reschedule callback functions
    async def appointment_callback(self, interaction: discord.Interaction, appointment_id: int):
        user_id = str(interaction.user.id)
        session = self.get_user_session(user_id)
        session["data"]["appointment_id"] = appointment_id
        session["step"] = "confirm_cancel"
        
        appointment = self.database.get_appointment_by_id(appointment_id)
        if not appointment:
            await interaction.response.send_message("Appointment not found", ephemeral=True)
            return
        
        service = self.database.get_service_by_id(appointment['service_id'])
        shop = self.database.get_shop_by_id(appointment['shop_id'])
        
        apt_date = datetime.strptime(appointment['appointment_date'], '%Y-%m-%d').strftime('%B %d, %Y')
        apt_time = datetime.strptime(appointment['appointment_time'], '%H:%M:%S').strftime('%I:%M %p')
        
        embed = discord.Embed(
            title="Confirm Cancellation",
            description=f"**Service:** {service['name']}\n"
                       f"**Shop:** {shop['name']}\n"
                       f"**Date:** {apt_date}\n"
                       f"**Time:** {apt_time}\n"
                       f"**Price:** ${service['price']}\n"
                       f"Are you sure you want to cancel this appointment?",
            color=0xff9900
        )
        view = CancelConfirmView(appointment_id, self.config, self.confirm_cancel, self.keep_appointment)
        await interaction.response.edit_message(embed=embed, view=view)

    async def confirm_cancel(self, interaction: discord.Interaction, appointment_id: int):
        user_id = str(interaction.user.id)
        try:
            appointment = self.database.get_user_appointment(appointment_id, user_id)
            if not appointment:
                await interaction.response.send_message("❌ Appointment not found or doesn't belong to you.", ephemeral=True)
                return
            
            if appointment['status'] != 'confirmed':
                await interaction.response.send_message(f"❌ Appointment is already {appointment['status']}.", ephemeral=True)
                return
            
            self.database.update_appointment_status(appointment_id, 'cancelled')
            self.database.update_time_slot(appointment['slot_id'], {'is_available': True})
            
            service = self.database.get_service_by_id(appointment['service_id'])
            shop = self.database.get_shop_by_id(appointment['shop_id'])
            apt_date = datetime.strptime(appointment['appointment_date'], '%Y-%m-%d').strftime('%B %d, %Y')
            apt_time = datetime.strptime(appointment['appointment_time'], '%H:%M:%S').strftime('%I:%M %p')
            
            embed = discord.Embed(
                title="✅ Appointment Cancelled",
                description=f"**Appointment ID:** {appointment_id}\n"
                           f"**Service:** {service['name']}\n"
                           f"**Shop:** {shop['name']}\n"
                           f"**Date:** {apt_date} at {apt_time}\n"
                           f"**Status:** Cancelled",
                color=0xff9900
            )
            self.clear_user_session(user_id)
            await interaction.response.edit_message(embed=embed, view=None)
        except Exception as e:
            logger.error(f"Error cancelling appointment: {e}")
            await interaction.response.send_message("❌ Error cancelling appointment.", ephemeral=True)

    async def keep_appointment(self, interaction: discord.Interaction):
        user_id = str(interaction.user.id)
        session = self.get_user_session(user_id)
        appointments = self.database.get_appointments_by_user(user_id)
        
        # Get service and shop names for each appointment
        appointments_with_names = []
        for apt in appointments:
            service = self.database.get_service_by_id(apt['service_id'])
            shop = self.database.get_shop_by_id(apt['shop_id'])
            apt['service_name'] = service['name']
            apt['shop_name'] = shop['name']
            appointments_with_names.append(apt)
        
        if not appointments_with_names:
            await interaction.response.send_message("No appointments found.", ephemeral=True)
            return
        
        embed = discord.Embed(title="Your Appointments", color=0x0099ff)
        view = AppointmentSelectView(appointments_with_names, self.config, self.appointment_callback, self.cancel_back_callback)
        await interaction.response.edit_message(embed=embed, view=view)

    # Reschedule callback functions
    async def reschedule_date_callback(self, interaction: discord.Interaction, selected_date: str):
        user_id = str(interaction.user.id)
        session = self.get_user_session(user_id)
        session["data"]["selected_date"] = selected_date
        session["step"] = "select_reschedule_time"
        logger.info(f"User {user_id} selected date {selected_date} for rescheduling")
        
        try:
            service_id = session["data"]["service_id"]
            shop_id = session["data"]["shop_id"]
            available_slots = self.database.get_available_time_slots(shop_id, service_id, selected_date)
            if not available_slots:
                embed = discord.Embed(
                    title="❌ No Available Time Slots",
                    description=f"Sorry, no time slots are available for {selected_date}.",
                    color=0xff0000
                )
                await interaction.response.edit_message(embed=embed, view=None)
                return
            
            embed = discord.Embed(title="Select a New Time Slot", color=0x0099ff)
            view = RescheduleTimeSlotSelectView(available_slots, self.config, self.reschedule_slot_callback, self.select_reschedule_date_back_callback)
            await interaction.response.edit_message(embed=embed, view=view)
        except Exception as e:
            logger.error(f"Error getting time slots: {e}")
            await interaction.response.send_message("Error loading time slots. Please try again.", ephemeral=True)

    async def reschedule_slot_callback(self, interaction: discord.Interaction, slot_id: int):
        slot = self.database.get_slot_by_id(slot_id)
        if not slot:
            embed = discord.Embed(
                title="❌ Rescheduling Failed",
                description="Time slot not found. Please try again.",
                color=0xff0000
            )
            await interaction.response.edit_message(embed=embed, view=None)
            return
        
        if not slot['is_available']:
            embed = discord.Embed(
                title="❌ Rescheduling Failed",
                description="This time slot is no longer available. Please select another time.",
                color=0xff0000
            )
            await interaction.response.edit_message(embed=embed, view=None)
            return
        
        user_id = str(interaction.user.id)
        session = self.get_user_session(user_id)
        original_apt_id = session["data"]["appointment_id"]
        original_apt = self.database.get_appointment_by_id(original_apt_id)
        if not original_apt:
            await interaction.response.send_message("Original appointment not found", ephemeral=True)
            return
        
        updated_apt = {
            "appointment_date": slot['available_date'],
            "appointment_time": slot['start_time'],
            "slot_id": slot_id
        }
        
        self.database.update_appointment(original_apt_id, updated_apt)
        self.database.update_time_slot(original_apt['slot_id'], {"is_available": True})
        self.database.update_time_slot(slot_id, {"is_available": False})
        
        service = self.database.get_service_by_id(session["data"]["service_id"])
        shop = self.database.get_shop_by_id(session["data"]["shop_id"])
        
        appointment_date = datetime.strptime(slot['available_date'], '%Y-%m-%d').strftime('%B %d, %Y')
        start_time = datetime.strptime(slot['start_time'], '%H:%M:%S').strftime('%I:%M %p')
        end_time = datetime.strptime(slot['end_time'], '%H:%M:%S').strftime('%I:%M %p')
        
        embed = discord.Embed(
            title="✅ Appointment Rescheduled Successfully!",
            description=f"**Service:** {service['name']} ({service['duration']} min)\n"
                      f"**Shop:** {shop['name']}\n"
                      f"**New Date:** {appointment_date}\n"
                      f"**New Time:** {start_time} - {end_time}\n"
                      f"**Price:** ${service['price']}\n"
                      f"**Booking ID:** {original_apt_id}",
            color=0x00ff00
        )
        self.clear_user_session(user_id)
        await interaction.response.edit_message(embed=embed, view=None)

    async def reschedule_appointment_callback(self, interaction: discord.Interaction, appointment_id: int):
        user_id = str(interaction.user.id)
        session = self.get_user_session(user_id)
        session["data"]["appointment_id"] = appointment_id
        session["step"] = "select_reschedule_date"
        
        appointment = self.database.get_appointment_by_id(appointment_id)
        if not appointment:
            await interaction.response.send_message("Appointment not found", ephemeral=True)
            return
        
        session["data"]["service_id"] = appointment['service_id']
        session["data"]["shop_id"] = appointment['shop_id']
        
        service = self.database.get_service_by_id(appointment['service_id'])
        shop = self.database.get_shop_by_id(appointment['shop_id'])
        
        apt_date = datetime.strptime(appointment['appointment_date'], '%Y-%m-%d').strftime('%B %d, %Y')
        apt_time = datetime.strptime(appointment['appointment_time'], '%H:%M:%S').strftime('%I:%M %p')
        
        embed = discord.Embed(
            title="Reschedule Appointment",
            description=f"**Service:** {service['name']}\n"
                       f"**Shop:** {shop['name']}\n"
                       f"**Current Date:** {apt_date}\n"
                       f"**Current Time:** {apt_time}\n"
                       f"Please select a new date:",
            color=0x0099ff
        )
        
        try:
            available_dates = self.database.get_available_dates(appointment['shop_id'], appointment['service_id'])
            if not available_dates:
                embed = discord.Embed(
                    title="❌ No Available Dates",
                    description="No dates are available for this service at this shop.",
                    color=0xff0000
                )
                await interaction.response.edit_message(embed=embed, view=None)
                return
            
            view = RescheduleDateSelectView(available_dates, self.config, self.reschedule_date_callback, self.reschedule_back_callback)
            await interaction.response.edit_message(embed=embed, view=view)
        except Exception as e:
            logger.error(f"Error getting available dates: {e}")
            await interaction.response.send_message("Error loading dates. Please try again.", ephemeral=True)

    # Back callback functions for reschedule
    async def cancel_back_callback(self, interaction: discord.Interaction):
        await interaction.response.send_message("Cancellation process cancelled.", ephemeral=True)

    async def reschedule_back_callback(self, interaction: discord.Interaction):
        await interaction.response.send_message("Rescheduling process cancelled.", ephemeral=True)

    async def select_reschedule_date_back_callback(self, interaction: discord.Interaction):
        user_id = str(interaction.user.id)
        session = self.get_user_session(user_id)
        appointments = self.database.get_appointments_by_user(user_id)
        
        appointments_with_names = []
        for apt in appointments:
            service = self.database.get_service_by_id(apt['service_id'])
            shop = self.database.get_shop_by_id(apt['shop_id'])
            apt['service_name'] = service['name']
            apt['shop_name'] = shop['name']
            appointments_with_names.append(apt)
        
        if not appointments_with_names:
            await interaction.response.send_message("No appointments found.", ephemeral=True)
            return
        
        embed = discord.Embed(title="Your Appointments", color=0x0099ff)
        view = AppointmentSelectViewForReschedule(appointments_with_names, self.config, self.reschedule_appointment_callback, self.reschedule_back_callback)
        await interaction.response.edit_message(embed=embed, view=view)

    def register_commands(self):
        @self.bot.command(name="book")
        async def book_appointment(ctx):
            user_id = str(ctx.author.id)
            self.clear_user_session(user_id)  # Start fresh
            session = self.get_user_session(user_id)
            session["step"] = "select_service"
            logger.info(f"User {user_id} started booking process")
            
            embed = discord.Embed(
                title="🏪 Book an Appointment",
                description="Please select a service:",
                color=0x0099ff
            )
            try:
                services = self.database.get_services()
                if not services:
                    await ctx.send("❌ No services available currently.")
                    return
                view = ServiceSelectView(services, self.config, self.service_callback, self.select_service_back_callback)
                await ctx.send(embed=embed, view=view)
            except Exception as e:
                logger.error(f"Error in book command: {e}")
                await ctx.send("Sorry, there was an error starting the booking process. Please try again.")

        @self.bot.command(name="my_appointments")
        async def my_appointments(ctx):
            user_id = str(ctx.author.id)
            try:
                appointments = self.database.get_appointments_by_user(user_id)
                if not appointments:
                    embed = discord.Embed(
                        title="📅 No Appointments",
                        description="You don't have any appointments booked.",
                        color=0xffaa00
                    )
                    await ctx.send(embed=embed)
                    return
                
                embed = discord.Embed(title="📅 Your Appointments", color=0x0099ff)
                for apt in appointments:
                    service = self.database.get_service_by_id(apt['service_id'])
                    shop = self.database.get_shop_by_id(apt['shop_id'])
                    
                    appointment_date = datetime.strptime(apt['appointment_date'], '%Y-%m-%d').strftime('%B %d, %Y')
                    appointment_time = datetime.strptime(apt['appointment_time'], '%H:%M:%S').strftime('%I:%M %p')
                    
                    embed.add_field(
                        name=f"#{apt['id']} - {service['name']} at {shop['name']}",
                        value=f"📅 {appointment_date} at {appointment_time}\n"
                              f"📍 {shop['address']}\n"
                              f"📞 {shop['phone']}\n"
                              f"💰 ${service['price']} ({service['duration']} min)\n"
                              f"Status: {apt['status'].title()}",
                        inline=False
                    )
                await ctx.send(embed=embed)
            except Exception as e:
                logger.error(f"Error fetching appointments: {e}")
                await ctx.send("❌ Error fetching your appointments.")

        @self.bot.command(name="cancel")
        async def cancel_appointment(ctx):
            """Cancel an appointment"""
            user_id = str(ctx.author.id)
            self.clear_user_session(user_id)  # Start fresh
            session = self.get_user_session(user_id)
            session["step"] = "select_appointment"
            try:
                appointments = self.database.get_appointments_by_user(user_id)
                
                appointments_with_names = []
                for apt in appointments:
                    service = self.database.get_service_by_id(apt['service_id'])
                    shop = self.database.get_shop_by_id(apt['shop_id'])
                    apt['service_name'] = service['name']
                    apt['shop_name'] = shop['name']
                    appointments_with_names.append(apt)
                
                if not appointments_with_names:
                    embed = discord.Embed(
                        title="📅 No Appointments",
                        description="You don't have any appointments booked.",
                        color=0xffaa00
                    )
                    await ctx.send(embed=embed)
                    return
                
                embed = discord.Embed(title="Select Appointment to Cancel", color=0x0099ff)
                view = AppointmentSelectView(appointments_with_names, self.config, self.appointment_callback, self.cancel_back_callback)
                await ctx.send(embed=embed, view=view)
            except Exception as e:
                logger.error(f"Error in cancel command: {e}")
                await ctx.send("❌ Error starting the cancellation process. Please try again.")

        @self.bot.command(name="reschedule")
        async def reschedule_appointment(ctx):
            """Reschedule an appointment"""
            user_id = str(ctx.author.id)
            self.clear_user_session(user_id)  # Start fresh
            session = self.get_user_session(user_id)
            session["step"] = "select_appointment_reschedule"
            try:
                appointments = self.database.get_appointments_by_user(user_id)
                
                appointments_with_names = []
                for apt in appointments:
                    service = self.database.get_service_by_id(apt['service_id'])
                    shop = self.database.get_shop_by_id(apt['shop_id'])
                    apt['service_name'] = service['name']
                    apt['shop_name'] = shop['name']
                    appointments_with_names.append(apt)
                
                if not appointments_with_names:
                    embed = discord.Embed(
                        title="📅 No Appointments",
                        description="You don't have any appointments booked.",
                        color=0xffaa00
                    )
                    await ctx.send(embed=embed)
                    return
                
                embed = discord.Embed(title="Select Appointment to Reschedule", color=0x0099ff)
                view = AppointmentSelectViewForReschedule(appointments_with_names, self.config, self.reschedule_appointment_callback, self.reschedule_back_callback)
                await ctx.send(embed=embed, view=view)
            except Exception as e:
                logger.error(f"Error in reschedule command: {e}")
                await ctx.send("❌ Error starting the rescheduling process. Please try again.")

    async def on_message(self, message):
        if message.author == self.bot.user:
            return
        
        await self.bot.process_commands(message)
        
        if message.content.startswith('!'):
            return
        
        booking_keywords = ['book', 'appointment', 'schedule', 'reserve', 'haircut', 'service']
        if any(keyword in message.content.lower() for keyword in booking_keywords):
            user_id = str(message.author.id)
            session = self.get_user_session(user_id)
            ai_response = await self.get_ai_response(message.content, session.get("data"))
            embed = discord.Embed(
                title="🤖 Assistant",
                description=f"{ai_response}\nUse `!book` to start booking an appointment!",
                color=0x9932cc
            )
            await message.reply(embed=embed)

    def start_bot(self):
        return self.bot.start(self.config.DISCORD_TOKEN)