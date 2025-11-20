from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # Supabase Configuration
    supabase_url: str
    supabase_service_role_key: str
    
    # SQL Server Configuration
    sql_server_host: str
    sql_server_database: str
    sql_server_user: str
    sql_server_password: str
    sql_server_port: int = 1433
    sql_server_driver: str = "ODBC Driver 18 for SQL Server"
    
    # Connection Pool Configuration
    sql_server_pool_min: int = 5
    sql_server_pool_max: int = 20
    
    # Retry Configuration
    retry_max_attempts: int = 3
    retry_initial_delay: float = 1.0
    retry_max_delay: float = 60.0
    retry_exponential_base: float = 2.0
    
    # Application Configuration
    log_level: str = "INFO"
    
    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()