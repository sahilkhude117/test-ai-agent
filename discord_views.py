import discord
from datetime import datetime
from typing import List, Dict
from config import Config

class ServiceSelectView(discord.ui.View):
    def __init__(self, services: List[Dict], config: Config, callback_func, back_callback_func):
        super().__init__(timeout=config.VIEW_TIMEOUT)
        self.config = config
        self.callback_func = callback_func
        self.back_callback_func = back_callback_func
        
        for service in services:
            button = discord.ui.Button(
                label=f"{service['name']} - ${service['price']}",
                custom_id=f"service_{service['id']}",
                style=discord.ButtonStyle.primary
            )
            button.callback = self.service_callback
            self.add_item(button)

    async def service_callback(self, interaction: discord.Interaction):
        service_id = int(interaction.data["custom_id"].split("_")[1])
        await self.callback_func(interaction, service_id)

    @discord.ui.button(label="Back", style=discord.ButtonStyle.secondary, row=4)
    async def back_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.back_callback_func(interaction)

class ShopSelectView(discord.ui.View):
    def __init__(self, shops: List[Dict], config: Config, callback_func, back_callback_func):
        super().__init__(timeout=config.VIEW_TIMEOUT)
        self.config = config
        self.callback_func = callback_func
        self.back_callback_func = back_callback_func
        
        for shop in shops[:self.config.MAX_BUTTONS_PER_VIEW]:  # Discord limit of 25 buttons
            button = discord.ui.Button(
                label=f"{shop['name'][:40]}",  # Truncate long names
                custom_id=f"shop_{shop['id']}",
                style=discord.ButtonStyle.secondary
            )
            button.callback = self.shop_callback
            self.add_item(button)

    async def shop_callback(self, interaction: discord.Interaction):
        shop_id = int(interaction.data["custom_id"].split("_")[1])
        await self.callback_func(interaction, shop_id)

    @discord.ui.button(label="Back", style=discord.ButtonStyle.secondary, row=4)
    async def back_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.back_callback_func(interaction)

class DateSelectView(discord.ui.View):
    def __init__(self, available_dates: List[Dict], config: Config, callback_func, back_callback_func):
        super().__init__(timeout=config.VIEW_TIMEOUT)
        self.config = config
        self.callback_func = callback_func
        self.back_callback_func = back_callback_func
        
        for date_info in available_dates[:self.config.MAX_BUTTONS_PER_VIEW]:  # Discord limit
            date_obj = datetime.strptime(date_info['available_date'], '%Y-%m-%d')
            day_name = date_obj.strftime("%A")
            date_str = date_obj.strftime("%b %d")
            slots_count = date_info['available_slots_count']
            button = discord.ui.Button(
                label=f"{day_name}\n{date_str} ({slots_count} slots)",
                custom_id=f"date_{date_info['available_date']}",
                style=discord.ButtonStyle.success
            )
            button.callback = self.date_callback
            self.add_item(button)

    async def date_callback(self, interaction: discord.Interaction):
        selected_date = interaction.data["custom_id"].split("_")[1]
        await self.callback_func(interaction, selected_date)

    @discord.ui.button(label="Back", style=discord.ButtonStyle.secondary, row=4)
    async def back_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.back_callback_func(interaction)

class TimeSlotSelectView(discord.ui.View):
    def __init__(self, slots: List[Dict], config: Config, callback_func, back_callback_func):
        super().__init__(timeout=config.VIEW_TIMEOUT)
        self.config = config
        self.callback_func = callback_func
        self.back_callback_func = back_callback_func
        
        for slot in slots[:self.config.MAX_BUTTONS_PER_VIEW]:  # Discord limit
            # Parse time and format it
            start_time = datetime.strptime(slot['start_time'], '%H:%M:%S').strftime('%I:%M %p')
            end_time = datetime.strptime(slot['end_time'], '%H:%M:%S').strftime('%I:%M %p')
            button = discord.ui.Button(
                label=f"{start_time} - {end_time}",
                custom_id=f"slot_{slot['slot_id']}",
                style=discord.ButtonStyle.success
            )
            button.callback = self.slot_callback
            self.add_item(button)

    async def slot_callback(self, interaction: discord.Interaction):
        slot_id = int(interaction.data["custom_id"].split("_")[1])
        await self.callback_func(interaction, slot_id)

    @discord.ui.button(label="Back", style=discord.ButtonStyle.secondary, row=4)
    async def back_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.back_callback_func(interaction)

class AppointmentSelectView(discord.ui.View):
    def __init__(self, appointments: List[Dict], config: Config, callback_func, back_callback_func):
        super().__init__(timeout=config.VIEW_TIMEOUT)
        self.config = config
        self.callback_func = callback_func
        self.back_callback_func = back_callback_func
        
        for apt in appointments[:self.config.MAX_BUTTONS_PER_VIEW]:  # Discord limit of 25 buttons
            # Format date and time for button
            apt_date = datetime.strptime(apt['appointment_date'], '%Y-%m-%d').strftime('%b %d')
            apt_time = datetime.strptime(apt['appointment_time'], '%H:%M:%S').strftime('%I:%M %p')
            button = discord.ui.Button(
                label=f"{apt['service_name']}\n{apt_date} at {apt_time}",
                custom_id=f"apt_{apt['id']}",
                style=discord.ButtonStyle.primary
            )
            button.callback = self.appointment_callback
            self.add_item(button)

    async def appointment_callback(self, interaction: discord.Interaction):
        appointment_id = int(interaction.data["custom_id"].split("_")[1])
        await self.callback_func(interaction, appointment_id)

    @discord.ui.button(label="Back", style=discord.ButtonStyle.secondary, row=4)
    async def back_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.back_callback_func(interaction)

class CancelConfirmView(discord.ui.View):
    def __init__(self, appointment_id: int, config: Config, confirm_func, keep_func):
        super().__init__(timeout=config.VIEW_TIMEOUT)
        self.appointment_id = appointment_id
        self.config = config
        self.confirm_func = confirm_func
        self.keep_func = keep_func

    @discord.ui.button(label="Yes, Cancel", style=discord.ButtonStyle.danger)
    async def confirm_cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.confirm_func(interaction, self.appointment_id)

    @discord.ui.button(label="No, Keep", style=discord.ButtonStyle.success)
    async def keep_appointment(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.keep_func(interaction)

class RescheduleDateSelectView(discord.ui.View):
    def __init__(self, available_dates: List[Dict], config: Config, callback_func, back_callback_func):
        super().__init__(timeout=config.VIEW_TIMEOUT)
        self.config = config
        self.callback_func = callback_func
        self.back_callback_func = back_callback_func
        
        for date_info in available_dates[:self.config.MAX_BUTTONS_PER_VIEW]:  # Discord limit
            date_obj = datetime.strptime(date_info['available_date'], '%Y-%m-%d')
            day_name = date_obj.strftime("%A")
            date_str = date_obj.strftime("%b %d")
            slots_count = date_info['available_slots_count']
            button = discord.ui.Button(
                label=f"{day_name}\n{date_str} ({slots_count} slots)",
                custom_id=f"reschedule_date_{date_info['available_date']}",
                style=discord.ButtonStyle.success
            )
            button.callback = self.date_callback
            self.add_item(button)

    async def date_callback(self, interaction: discord.Interaction):
        selected_date = interaction.data["custom_id"].split("_")[2]
        await self.callback_func(interaction, selected_date)

    @discord.ui.button(label="Back", style=discord.ButtonStyle.secondary, row=4)
    async def back_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.back_callback_func(interaction)

class RescheduleTimeSlotSelectView(discord.ui.View):
    def __init__(self, slots: List[Dict], config: Config, callback_func, back_callback_func):
        super().__init__(timeout=config.VIEW_TIMEOUT)
        self.config = config
        self.callback_func = callback_func
        self.back_callback_func = back_callback_func
        
        for slot in slots[:self.config.MAX_BUTTONS_PER_VIEW]:  # Discord limit
            # Parse time and format it
            start_time = datetime.strptime(slot['start_time'], '%H:%M:%S').strftime('%I:%M %p')
            end_time = datetime.strptime(slot['end_time'], '%H:%M:%S').strftime('%I:%M %p')
            button = discord.ui.Button(
                label=f"{start_time} - {end_time}",
                custom_id=f"reschedule_slot_{slot['slot_id']}",
                style=discord.ButtonStyle.success
            )
            button.callback = self.slot_callback
            self.add_item(button)

    async def slot_callback(self, interaction: discord.Interaction):
        slot_id = int(interaction.data["custom_id"].split("_")[2])
        await self.callback_func(interaction, slot_id)

    @discord.ui.button(label="Back", style=discord.ButtonStyle.secondary, row=4)
    async def back_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.back_callback_func(interaction)

class AppointmentSelectViewForReschedule(discord.ui.View):
    def __init__(self, appointments: List[Dict], config: Config, callback_func, back_callback_func):
        super().__init__(timeout=config.VIEW_TIMEOUT)
        self.config = config
        self.callback_func = callback_func
        self.back_callback_func = back_callback_func
        
        for apt in appointments[:self.config.MAX_BUTTONS_PER_VIEW]:  # Discord limit of 25 buttons
            # Format date and time for button
            apt_date = datetime.strptime(apt['appointment_date'], '%Y-%m-%d').strftime('%b %d')
            apt_time = datetime.strptime(apt['appointment_time'], '%H:%M:%S').strftime('%I:%M %p')
            button = discord.ui.Button(
                label=f"{apt['service_name']}\n{apt_date} at {apt_time}",
                custom_id=f"reschedule_apt_{apt['id']}",
                style=discord.ButtonStyle.primary
            )
            button.callback = self.appointment_callback
            self.add_item(button)

    async def appointment_callback(self, interaction: discord.Interaction):
        appointment_id = int(interaction.data["custom_id"].split("_")[2])
        await self.callback_func(interaction, appointment_id)

    @discord.ui.button(label="Back", style=discord.ButtonStyle.secondary, row=4)
    async def back_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.back_callback_func(interaction)