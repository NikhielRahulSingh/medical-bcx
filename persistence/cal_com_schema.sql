-- Create schema for session segregation
CREATE SCHEMA IF NOT EXISTS session;

-- Table definition matching cal_com_sessions fields
CREATE TABLE IF NOT EXISTS session.cal_com_sessions (
    -- Unique session identifier (UUID)
    session_id UUID PRIMARY KEY,
    
    -- Binary data of the actual voice input audio file
    voice_input BYTEA NOT NULL,
    
    -- Transcribed output text string stored after the agent processes the WAV
    text_output TEXT NOT NULL,
    
    -- Creation timestamp
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);