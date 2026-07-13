import os
import psycopg2
from pathlib import Path
from dotenv import load_dotenv

# Ensure we load the environment variables from the container .env if needed
# But to be robust, we'll provide default fallbacks to the standard docker compose options.
container_env = Path(__file__).parent.parent / "container" / ".env"
load_dotenv(container_env)

def get_db_connection():
    """
    Returns a connection to the PostgreSQL database.
    """
    # Localhost connection settings
    db_host = os.getenv("POSTGRES_HOST", "localhost")
    db_port = os.getenv("POSTGRES_PORT", "5433") # Local host port from composing mapping: 5433:5432
    db_user = os.getenv("POSTGRES_USER", "admin")
    db_password = os.getenv("POSTGRES_PASSWORD", "admin")
    db_name = os.getenv("POSTGRES_DB", "postgres")
    
    return psycopg2.connect(
        host=db_host,
        port=db_port,
        user=db_user,
        password=db_password,
        database=db_name
    )

def init_database_schema():
    """
    Reads and runs persistence/cal_com_schema.sql to build required schemas and tables.
    """
    sql_file_path = Path(__file__).parent.parent / "persistence" / "cal_com_schema.sql"
    if not sql_file_path.exists():
        print(f"Warning: Schema file not found at {sql_file_path}")
        return
        
    print("Connecting to database to initialize schemas...")
    try:
        conn = get_db_connection()
        conn.autocommit = True
        
        with conn.cursor() as cursor:
            sql_content = sql_file_path.read_text(encoding="utf-8")
            cursor.execute(sql_content)
            
        conn.close()
        print("Database schema successfully initialized.")
    except Exception as e:
        print(f"Failed to initialize database schema: {e}")
        raise e

def save_session_data(session_id: str, voice_input_path: str, text_output: str):
    """
    Saves the session actual voice recording binary content and transcription output to the database.
    """
    print(f"Saving session {session_id} to database...")
    try:
        # Read the actual voice audio file binary content
        voice_binary_data = b""
        if os.path.exists(voice_input_path):
            with open(voice_input_path, "rb") as f:
                voice_binary_data = f.read()
        else:
            print(f"Warning: Audio file not found at {voice_input_path} to store as binary.")

        conn = get_db_connection()
        conn.autocommit = True
        
        with conn.cursor() as cursor:
            insert_query = """
                INSERT INTO session.cal_com_sessions (session_id, voice_input, text_output)
                VALUES (%s, %s, %s)
                ON CONFLICT (session_id) 
                DO UPDATE SET 
                    voice_input = EXCLUDED.voice_input,
                    text_output = EXCLUDED.text_output;
            """
            # Use psycopg2.Binary wrapper to bind the raw bytes properly into Postgres BYTEA
            cursor.execute(insert_query, (session_id, psycopg2.Binary(voice_binary_data), text_output))
            
        conn.close()
        print("Session data successfully saved to database.")
    except Exception as e:
        print(f"Failed to save session data to database: {e}")
        raise e
