
-- Services table
CREATE TABLE services (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    duration INTEGER NOT NULL, -- in minutes
    price DECIMAL(10,2) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Shops table
CREATE TABLE shops (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    address TEXT NOT NULL,
    phone VARCHAR(20),
    email VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Shop Services junction table (many-to-many relationship)
CREATE TABLE shop_services (
    id SERIAL PRIMARY KEY,
    shop_id INTEGER REFERENCES shops(id) ON DELETE CASCADE,
    service_id INTEGER REFERENCES services(id) ON DELETE CASCADE,
    UNIQUE(shop_id, service_id)
);

-- Available dates table (to manage which dates are available for booking)
CREATE TABLE available_dates (
    id SERIAL PRIMARY KEY,
    shop_id INTEGER REFERENCES shops(id) ON DELETE CASCADE,
    available_date DATE NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(shop_id, available_date)
);

-- Time slots table (now with date separation)
CREATE TABLE time_slots (
    id SERIAL PRIMARY KEY,
    shop_id INTEGER REFERENCES shops(id) ON DELETE CASCADE,
    service_id INTEGER REFERENCES services(id) ON DELETE CASCADE,
    available_date DATE NOT NULL,
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    is_available BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(shop_id, service_id, available_date, start_time)
);

-- Appointments table
CREATE TABLE appointments (
    id SERIAL PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL, -- Discord user ID
    service_id INTEGER REFERENCES services(id) ON DELETE CASCADE,
    shop_id INTEGER REFERENCES shops(id) ON DELETE CASCADE,
    slot_id INTEGER REFERENCES time_slots(id) ON DELETE CASCADE,
    appointment_date DATE NOT NULL,
    appointment_time TIME NOT NULL,
    status VARCHAR(50) DEFAULT 'confirmed', -- confirmed, cancelled, completed
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for better performance
CREATE INDEX idx_shop_services_shop ON shop_services(shop_id);
CREATE INDEX idx_shop_services_service ON shop_services(service_id);
CREATE INDEX idx_available_dates_shop ON available_dates(shop_id);
CREATE INDEX idx_available_dates_date ON available_dates(available_date);
CREATE INDEX idx_time_slots_shop_service_date ON time_slots(shop_id, service_id, available_date);
CREATE INDEX idx_time_slots_available ON time_slots(is_available);
CREATE INDEX idx_time_slots_date ON time_slots(available_date);
CREATE INDEX idx_appointments_user ON appointments(user_id);
CREATE INDEX idx_appointments_date ON appointments(appointment_date);
CREATE INDEX idx_appointments_slot ON appointments(slot_id);

-- Insert seed data for services
INSERT INTO services (id, name, duration, price) VALUES
(1, 'Haircut', 30, 25.00),
(2, 'Hair Wash', 15, 10.00),
(3, 'Beard Trim', 20, 15.00),
(4, 'Full Service', 60, 45.00),
(5, 'Hair Color', 90, 75.00),
(6, 'Styling', 45, 35.00);

-- Insert seed data for shops
INSERT INTO shops (id, name, address, phone, email) VALUES
(1, 'Style Masters', '123 Main St, Downtown', '+1-555-0101', 'info@stylemasters.com'),
(2, 'Quick Cuts', '456 Oak Ave, Midtown', '+1-555-0102', 'contact@quickcuts.com'),
(3, 'Beard Bros', '789 Pine Rd, Uptown', '+1-555-0103', 'hello@beardbros.com'),
(4, 'Elite Salon', '321 Elm St, Downtown', '+1-555-0104', 'bookings@elitesalon.com');

-- Insert shop-service relationships
INSERT INTO shop_services (shop_id, service_id) VALUES
-- Style Masters (offers all services)
(1, 1), (1, 2), (1, 3), (1, 4), (1, 5), (1, 6),
-- Quick Cuts (basic services only)
(2, 1), (2, 2), (2, 3),
-- Beard Bros (specializes in cuts and beard)
(3, 1), (3, 3), (3, 4),
-- Elite Salon (premium services)
(4, 1), (4, 4), (4, 5), (4, 6);

-- Insert available dates (September 26-29, 2025 for all shops)
INSERT INTO available_dates (shop_id, available_date) VALUES
-- Style Masters
(1, '2025-09-26'), (1, '2025-09-27'), (1, '2025-09-28'), (1, '2025-09-29'),
-- Quick Cuts  
(2, '2025-09-26'), (2, '2025-09-27'), (2, '2025-09-28'), (2, '2025-09-29'),
-- Beard Bros
(3, '2025-09-26'), (3, '2025-09-27'), (3, '2025-09-28'), (3, '2025-09-29'),
-- Elite Salon
(4, '2025-09-26'), (4, '2025-09-27'), (4, '2025-09-28'), (4, '2025-09-29');

-- Insert time slots for all combinations
-- This creates slots for each shop, each service they offer, each available date, and each time slot
INSERT INTO time_slots (shop_id, service_id, available_date, start_time, end_time) 
SELECT 
    ss.shop_id, 
    ss.service_id, 
    ad.available_date, 
    (time_slot || ':00')::TIME as start_time, 
    ((time_slot || ':00')::TIME + (s.duration || ' minutes')::INTERVAL)::TIME as end_time 
FROM 
    shop_services ss 
    JOIN services s 
    ON ss.service_id = s.id 
    JOIN available_dates ad ON ss.shop_id = ad.shop_id 
    CROSS JOIN ( VALUES ('09:00'), ('10:00'), ('11:00'), ('12:00'), ('13:00'), ('14:00'), ('15:00'), ('16:00'), ('17:00'), ('18:00') )
     AS times(time_slot) 
WHERE ad.is_active = true;

-- Create a view for easier querying of available slots
CREATE OR REPLACE VIEW available_slots_view AS
SELECT 
    ts.id,
    ts.shop_id,
    s.name as shop_name,
    s.address as shop_address,
    ts.service_id,
    srv.name as service_name,
    srv.price as service_price,
    srv.duration as service_duration,
    ts.available_date,
    ts.start_time,
    ts.end_time,
    ts.is_available
FROM time_slots ts
JOIN shops s ON ts.shop_id = s.id
JOIN services srv ON ts.service_id = srv.id
WHERE ts.is_available = true
ORDER BY ts.available_date, ts.start_time;

-- Create a view for shop services
CREATE OR REPLACE VIEW shop_services_view AS
SELECT 
    s.id as shop_id,
    s.name as shop_name,
    s.address,
    s.phone,
    s.email,
    srv.id as service_id,
    srv.name as service_name,
    srv.duration,
    srv.price
FROM shops s
JOIN shop_services ss ON s.id = ss.shop_id
JOIN services srv ON ss.service_id = srv.id
ORDER BY s.name, srv.name;

-- Create a view for available dates by shop
CREATE OR REPLACE VIEW shop_available_dates_view AS
SELECT 
    s.id as shop_id,
    s.name as shop_name,
    ad.available_date,
    ad.is_active,
    COUNT(ts.id) as total_slots,
    COUNT(CASE WHEN ts.is_available = true THEN 1 END) as available_slots
FROM shops s
JOIN available_dates ad ON s.id = ad.shop_id
LEFT JOIN time_slots ts ON ad.shop_id = ts.shop_id AND ad.available_date = ts.available_date
WHERE ad.is_active = true
GROUP BY s.id, s.name, ad.available_date, ad.is_active
ORDER BY s.name, ad.available_date;

-- Function to get available dates for a shop and service
CREATE OR REPLACE FUNCTION get_available_dates(p_shop_id INTEGER, p_service_id INTEGER)
RETURNS TABLE(available_date DATE, available_slots_count BIGINT) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        ts.available_date,
        COUNT(*) as available_slots_count
    FROM time_slots ts
    WHERE ts.shop_id = p_shop_id 
      AND ts.service_id = p_service_id 
      AND ts.is_available = true
    GROUP BY ts.available_date
    ORDER BY ts.available_date;
END;
$$ LANGUAGE plpgsql;

-- Function to get available time slots for a specific date, shop, and service
CREATE OR REPLACE FUNCTION get_available_time_slots(
    p_shop_id INTEGER, 
    p_service_id INTEGER, 
    p_date DATE
)
RETURNS TABLE(
    slot_id INTEGER,
    start_time TIME,
    end_time TIME,
    service_name VARCHAR,
    service_price DECIMAL
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        ts.id as slot_id,
        ts.start_time,
        ts.end_time,
        s.name as service_name,
        s.price as service_price
    FROM time_slots ts
    JOIN services s ON ts.service_id = s.id
    WHERE ts.shop_id = p_shop_id 
      AND ts.service_id = p_service_id 
      AND ts.available_date = p_date
      AND ts.is_available = true
    ORDER BY ts.start_time;
END;
$$ LANGUAGE plpgsql;

-- Trigger to automatically update appointment details when booking
CREATE OR REPLACE FUNCTION update_appointment_details()
RETURNS TRIGGER AS $$
BEGIN
    -- Update appointment with date and time from the slot
    UPDATE appointments 
    SET 
        appointment_date = (SELECT available_date FROM time_slots WHERE id = NEW.slot_id),
        appointment_time = (SELECT start_time FROM time_slots WHERE id = NEW.slot_id),
        updated_at = CURRENT_TIMESTAMP
    WHERE id = NEW.id;
    
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_update_appointment_details
    AFTER INSERT ON appointments
    FOR EACH ROW
    EXECUTE FUNCTION update_appointment_details();
