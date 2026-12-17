-- Hotel Room Reservation Management System -- MySQL 8.0.16+ schema and sample data
-- Run with:  mysql -u root -p < schema.sql

CREATE DATABASE IF NOT EXISTS hotel_db CHARACTER SET utf8mb4;
USE hotel_db;

DROP TABLE IF EXISTS payments;
DROP TABLE IF EXISTS reservations;
DROP TABLE IF EXISTS rooms;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS users;

CREATE TABLE users (
    user_id        INT AUTO_INCREMENT PRIMARY KEY,
    username       VARCHAR(50)  NOT NULL UNIQUE,
    password_hash  CHAR(64)     NOT NULL,
    salt           CHAR(32)     NOT NULL,
    role           ENUM('Admin', 'Receptionist') NOT NULL DEFAULT 'Receptionist'
);

CREATE TABLE customers (
    customer_id  INT AUTO_INCREMENT PRIMARY KEY,
    first_name   VARCHAR(50)  NOT NULL,
    last_name    VARCHAR(50)  NOT NULL,
    email        VARCHAR(100) NOT NULL UNIQUE,
    phone        VARCHAR(20)  NOT NULL,
    address      VARCHAR(255),
    created_at   TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE rooms (
    room_id          INT AUTO_INCREMENT PRIMARY KEY,
    room_number      VARCHAR(10)   NOT NULL UNIQUE,
    room_type        VARCHAR(30)   NOT NULL,
    price_per_night  DECIMAL(10,2) NOT NULL,
    capacity         INT           NOT NULL,
    status           ENUM('Available', 'Maintenance') NOT NULL DEFAULT 'Available',
    CONSTRAINT chk_room_price    CHECK (price_per_night > 0),
    CONSTRAINT chk_room_capacity CHECK (capacity > 0)
);

CREATE TABLE reservations (
    reservation_id  INT AUTO_INCREMENT PRIMARY KEY,
    customer_id     INT           NOT NULL,
    room_id         INT           NOT NULL,
    check_in_date   DATE          NOT NULL,
    check_out_date  DATE          NOT NULL,
    status          ENUM('Pending', 'Confirmed', 'Cancelled', 'Completed') NOT NULL DEFAULT 'Pending',
    total_amount    DECIMAL(10,2) NOT NULL,
    created_at      TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_res_customer FOREIGN KEY (customer_id) REFERENCES customers (customer_id),
    CONSTRAINT fk_res_room     FOREIGN KEY (room_id)     REFERENCES rooms (room_id),
    CONSTRAINT chk_res_dates   CHECK (check_out_date > check_in_date),
    CONSTRAINT chk_res_total   CHECK (total_amount >= 0),
    INDEX idx_res_room_dates (room_id, check_in_date, check_out_date)
);

CREATE TABLE payments (
    payment_id      INT AUTO_INCREMENT PRIMARY KEY,
    reservation_id  INT           NOT NULL,
    amount          DECIMAL(10,2) NOT NULL,
    payment_date    DATE          NOT NULL,
    method          ENUM('Cash', 'Card', 'Mobile Money', 'Bank Transfer') NOT NULL,
    payment_status  ENUM('Paid', 'Refunded') NOT NULL DEFAULT 'Paid',
    CONSTRAINT fk_pay_reservation FOREIGN KEY (reservation_id) REFERENCES reservations (reservation_id),
    CONSTRAINT chk_pay_amount CHECK (amount > 0)
);

-- ---------------------------------------------------------------- sample data
-- (The first staff user is created by the app on first run, so passwords are hashed properly.)

INSERT INTO customers (first_name, last_name, email, phone, address) VALUES
 ('Amina',  'Hassan', 'amina.hassan@example.com', '+15550100001', '12 Palm Street'),
 ('Brian',  'Otieno', 'brian.otieno@example.com', '+15550100002', '48 Lake Road'),
 ('Clara',  'Mensah', 'clara.mensah@example.com', '+15550100003', '7 Hill Avenue'),
 ('David',  'Kim',    'david.kim@example.com',    '+15550100004', '90 River Lane'),
 ('Elena',  'Rossi',  'elena.rossi@example.com',  '+15550100005', '3 Market Square');

INSERT INTO rooms (room_number, room_type, price_per_night, capacity, status) VALUES
 ('101', 'Single', 80.00,  1, 'Available'),
 ('102', 'Single', 80.00,  1, 'Available'),
 ('201', 'Double', 120.00, 2, 'Available'),
 ('202', 'Double', 120.00, 2, 'Available'),
 ('203', 'Double', 120.00, 2, 'Maintenance'),
 ('301', 'Suite',  250.00, 4, 'Available'),
 ('302', 'Suite',  250.00, 4, 'Available'),
 ('401', 'Deluxe', 180.00, 3, 'Available');

INSERT INTO reservations (customer_id, room_id, check_in_date, check_out_date, status, total_amount) VALUES
 (1, 1, '2026-12-10', '2026-12-13', 'Completed', 240.00),
 (2, 3, '2026-12-14', '2026-12-17', 'Confirmed', 360.00),
 (3, 6, '2026-12-20', '2026-12-23', 'Confirmed', 750.00),
 (4, 2, '2026-12-15', '2026-12-16', 'Pending',    80.00),
 (5, 3, '2026-12-18', '2026-12-20', 'Cancelled', 240.00);

INSERT INTO payments (reservation_id, amount, payment_date, method, payment_status) VALUES
 (1, 240.00, '2026-12-10', 'Card',          'Paid'),
 (2, 200.00, '2026-12-08', 'Mobile Money',  'Paid'),
 (3, 300.00, '2026-12-09', 'Bank Transfer', 'Paid'),
 (5, 100.00, '2026-12-05', 'Cash',          'Refunded');
