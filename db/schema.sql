-- 1. Invoices: original uploaded document and processing status
CREATE TABLE invoices (
    id SERIAL PRIMARY KEY,
    original_filename VARCHAR(255) NOT NULL,
    stored_filename VARCHAR(255) NOT NULL,
    file_path TEXT NOT NULL,
    file_size BIGINT NOT NULL,
    file_type VARCHAR(10) NOT NULL,

    upload_status VARCHAR(30) NOT NULL DEFAULT 'uploaded',
    extraction_status VARCHAR(30) NOT NULL DEFAULT 'pending',

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- 2. Invoice details: extracted vendor and invoice information
CREATE TABLE invoice_details (
    id SERIAL PRIMARY KEY,
    invoice_id INTEGER NOT NULL UNIQUE
        REFERENCES invoices(id) ON DELETE CASCADE,

    vendor_name VARCHAR(255),
    vendor_tax_id VARCHAR(100),
    vendor_email VARCHAR(255),
    vendor_phone VARCHAR(50),
    vendor_address TEXT,

    invoice_number VARCHAR(100),
    invoice_date DATE,
    due_date DATE,
    currency VARCHAR(10),

    subtotal NUMERIC(18, 2),
    tax_amount NUMERIC(18, 2),
    total_amount NUMERIC(18, 2)
);


-- 3. Invoice items: extracted line items
CREATE TABLE invoice_items (
    id SERIAL PRIMARY KEY,
    invoice_id INTEGER NOT NULL
        REFERENCES invoices(id) ON DELETE CASCADE,

    description TEXT,
    quantity NUMERIC(18, 4),
    unit_price NUMERIC(18, 4),
    line_total NUMERIC(18, 2)
);


-- 4. Index for retrieving invoice items efficiently
CREATE INDEX idx_invoice_items_invoice_id
ON invoice_items(invoice_id);