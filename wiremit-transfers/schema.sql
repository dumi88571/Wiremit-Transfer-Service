CREATE DATABASE IF NOT EXISTS wiremit_transfers;
USE wiremit_transfers;

DROP TABLE IF EXISTS transfers;
DROP TABLE IF EXISTS recipients;
DROP TABLE IF EXISTS customers;

CREATE TABLE customers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    phone VARCHAR(30) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE recipients (
    id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    phone VARCHAR(30) NOT NULL,
    country VARCHAR(80) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_recipients_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
        ON DELETE CASCADE
);

CREATE TABLE transfers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    recipient_id INT NOT NULL,
    amount DECIMAL(10, 2) NOT NULL,
    fee DECIMAL(10, 2) NOT NULL,
    total DECIMAL(10, 2) NOT NULL,
    status ENUM('PENDING', 'PAID', 'FAILED', 'CANCELLED') NOT NULL DEFAULT 'PENDING',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_transfers_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id),
    CONSTRAINT fk_transfers_recipient
        FOREIGN KEY (recipient_id) REFERENCES recipients(id),
    CONSTRAINT chk_transfer_amount
        CHECK (amount >= 10.00 AND amount <= 1000.00),
    CONSTRAINT chk_transfer_fee
        CHECK (fee >= 2.00),
    CONSTRAINT chk_transfer_total
        CHECK (total = amount + fee)
);

CREATE INDEX idx_transfers_customer_created ON transfers (customer_id, created_at DESC);
CREATE INDEX idx_transfers_status_created ON transfers (status, created_at);

INSERT INTO customers (full_name, email, phone) VALUES
    ('Tinashe Moyo', 'tinashe.moyo@example.com', '+263770001001'),
    ('Rutendo Chikwanda', 'rutendo.c@example.com', '+263770001002'),
    ('Farai Ndlovu', 'farai.ndlovu@example.com', '+263770001003'),
    ('Chido Mutasa', 'chido.mutasa@example.com', '+263770001004');

INSERT INTO recipients (customer_id, full_name, phone, country) VALUES
    (1, 'Tendai Moyo', '+27820001101', 'South Africa'),
    (1, 'Nyasha Dube', '+447700900112', 'United Kingdom'),
    (2, 'Kudzai Sibanda', '+27820002202', 'South Africa'),
    (3, 'Rumbidzai Ncube', '+26771003303', 'Botswana'),
    (4, 'Tatenda Mutasa', '+263770004404', 'Zimbabwe');

-- Mix of statuses and dates; customer 4 (Chido) is left with zero transfers
INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status, created_at) VALUES
    (1, 1, 100.00, 3.00, 103.00, 'PAID',      DATE_FORMAT(CURDATE(), '%Y-%m-01 09:15:00')),
    (1, 2, 250.00, 7.50, 257.50, 'PAID',      DATE_FORMAT(CURDATE(), '%Y-%m-01 11:40:00')),
    (1, 1, 50.00,  2.00, 52.00,  'PENDING',   NOW() - INTERVAL 3 HOUR),
    (1, 2, 66.67,  2.00, 68.67,  'PENDING',   NOW() - INTERVAL 20 MINUTE),
    (1, 1, 400.00, 12.00, 412.00, 'CANCELLED', DATE_FORMAT(CURDATE(), '%Y-%m-01 14:10:00')),
    (2, 3, 1000.00, 30.00, 1030.00, 'PAID',   DATE_FORMAT(CURDATE(), '%Y-%m-01 10:05:00')),
    (2, 3, 150.00, 4.50, 154.50, 'PENDING',   NOW() - INTERVAL 5 HOUR),
    (2, 3, 10.00,  2.00, 12.00,  'FAILED',    DATE_FORMAT(CURDATE(), '%Y-%m-01 16:20:00')),
    (3, 4, 200.00, 6.00, 206.00, 'PAID',      DATE_FORMAT(CURDATE(), '%Y-%m-01 12:30:00')),
    (3, 4, 35.00,  2.00, 37.00,  'PENDING',   NOW() - INTERVAL 2 DAY),
    (1, 1, 500.00, 15.00, 515.00, 'PAID',     DATE_SUB(DATE_FORMAT(CURDATE(), '%Y-%m-01 10:00:00'), INTERVAL 1 MONTH)),
    (2, 3, 750.00, 22.50, 772.50, 'PAID',     DATE_SUB(DATE_FORMAT(CURDATE(), '%Y-%m-01 15:45:00'), INTERVAL 1 MONTH));
