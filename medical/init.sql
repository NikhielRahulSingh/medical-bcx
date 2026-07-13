CREATE TABLE patients (
    patient_id SERIAL PRIMARY KEY,

    -- Personal Information (PII)
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    date_of_birth DATE NOT NULL,
    gender VARCHAR(20),

    national_id VARCHAR(20) UNIQUE,
    phone VARCHAR(20),
    email VARCHAR(255),
    address TEXT,

    emergency_contact_name VARCHAR(150),
    emergency_contact_phone VARCHAR(20),

    -- Medical Information
    blood_type VARCHAR(5),
    allergies TEXT,
    chronic_conditions TEXT,
    current_medications TEXT,

    height_cm INTEGER,
    weight_kg DECIMAL(5,2),

    insurance_provider VARCHAR(100),
    insurance_number VARCHAR(50),

    -- AI Consent
    ai_processing_consent BOOLEAN NOT NULL DEFAULT FALSE,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);