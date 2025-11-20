import pyodbc
import logging
from typing import Optional
from contextlib import contextmanager
from queue import Queue
from threading import Lock
from config import settings

logger = logging.getLogger(__name__)


class SQLServerConnectionPool:
    """Connection pool for SQL Server using pyodbc"""
    
    def __init__(self, min_connections: int = 5, max_connections: int = 20):
        self.min_connections = min_connections
        self.max_connections = max_connections
        self.connection_string = self._build_connection_string()
        self.pool: Queue = Queue(maxsize=max_connections)
        self.lock = Lock()
        self.current_connections = 0
        
        # Initialize minimum connections
        self._initialize_pool()
    
    def _build_connection_string(self) -> str:
        """Build SQL Server connection string with driver 18"""
        return (
            f"DRIVER={{{settings.sql_server_driver}}};"
            f"SERVER={settings.sql_server_host},{settings.sql_server_port};"
            f"DATABASE={settings.sql_server_database};"
            f"UID={settings.sql_server_user};"
            f"PWD={settings.sql_server_password};"
            f"TrustServerCertificate=yes;"
            f"Encrypt=yes;"
        )
    
    def _create_connection(self):
        """Create a new database connection"""
        try:
            conn = pyodbc.connect(self.connection_string, timeout=10)
            # Test the connection
            conn.execute("SELECT 1")
            return conn
        except Exception as e:
            logger.error(f"Failed to create SQL Server connection: {str(e)}")
            raise
    
    def _initialize_pool(self):
        """Initialize the connection pool with minimum connections"""
        for _ in range(self.min_connections):
            try:
                conn = self._create_connection()
                self.pool.put(conn)
                self.current_connections += 1
            except Exception as e:
                logger.warning(f"Failed to initialize connection in pool: {str(e)}")
    
    @contextmanager
    def get_connection(self):
        """Get a connection from the pool"""
        conn = None
        try:
            # Try to get connection from pool (non-blocking)
            try:
                conn = self.pool.get_nowait()
            except:
                # Pool is empty, create new connection if under max
                with self.lock:
                    if self.current_connections < self.max_connections:
                        conn = self._create_connection()
                        self.current_connections += 1
                        logger.debug(f"Created new connection. Pool size: {self.current_connections}")
                    else:
                        # Wait for a connection to become available
                        logger.warning("Connection pool exhausted, waiting for available connection...")
                        conn = self.pool.get(timeout=30)  # Wait up to 30 seconds
            
            yield conn
            
        except Exception as e:
            logger.error(f"Error with connection: {str(e)}")
            # If connection is bad, don't return it to pool
            if conn:
                try:
                    conn.close()
                except:
                    pass
                with self.lock:
                    self.current_connections -= 1
            raise
        finally:
            # Return connection to pool if it's still valid
            if conn:
                try:
                    # Test if connection is still alive
                    conn.execute("SELECT 1")
                    self.pool.put(conn)
                except:
                    # Connection is dead, don't return to pool
                    try:
                        conn.close()
                    except:
                        pass
                    with self.lock:
                        self.current_connections -= 1
                        # Try to create a replacement
                        if self.current_connections < self.min_connections:
                            try:
                                new_conn = self._create_connection()
                                self.pool.put(new_conn)
                                self.current_connections += 1
                            except:
                                pass
    
    def close_all(self):
        """Close all connections in the pool"""
        while not self.pool.empty():
            try:
                conn = self.pool.get_nowait()
                conn.close()
            except:
                pass
        self.current_connections = 0


# Global connection pool instance
_connection_pool: Optional[SQLServerConnectionPool] = None


def get_connection_pool() -> SQLServerConnectionPool:
    """Get or create the global connection pool"""
    global _connection_pool
    if _connection_pool is None:
        _connection_pool = SQLServerConnectionPool(
            min_connections=settings.sql_server_pool_min,
            max_connections=settings.sql_server_pool_max
        )
    return _connection_pool


class SupabaseClient:
    """Supabase client for PostgreSQL queries"""
    
    def __init__(self):
        from supabase import create_client, Client
        self.client: Client = create_client(
            settings.supabase_url,
            settings.supabase_service_role_key
        )
    
    def get_candidate_data(self, cand_id: int) -> Optional[dict]:
        """Fetch candidate data from auto_apply_cand table"""
        try:
            response = self.client.table("auto_apply_cand").select(
                "cand_id, disability_id, veteran_disclosure_id, ethnicity_id, race_id, gender_id"
            ).eq("cand_id", cand_id).execute()
            
            if response.data and len(response.data) > 0:
                return response.data[0]
            return None
        except Exception as e:
            logger.error(f"Error fetching candidate data for cand_id {cand_id}: {str(e)}")
            raise
    
    def insert_application_tracking(
        self, 
        cand_id: int, 
        requirement_id: str, 
        matching_id: int, 
        similarity_score: float
    ) -> Optional[dict]:
        """
        Insert or update application tracking record
        
        Uses upsert to handle unique constraint on (cand_id, requirement_id)
        """
        try:
            from datetime import datetime, timezone
            from postgrest.exceptions import APIError
            
            tracking_data = {
                "cand_id": cand_id,
                "requirement_id": requirement_id,
                "matching_id": matching_id,
                "similarity_score": similarity_score,
                "application_status": "MATCHED",
                "applied_at": datetime.now(timezone.utc).isoformat()
            }
            
            # Use upsert to handle unique constraint
            # This will insert if not exists, or update if exists
            response = self.client.table("job_application_tracking").upsert(
                tracking_data,
                on_conflict="cand_id,requirement_id"
            ).execute()
            
            if response.data and len(response.data) > 0:
                logger.info(f"Application tracking record inserted/updated: application_id={response.data[0].get('application_id')}")
                return response.data[0]
            
            logger.warning("Application tracking record insert returned no data")
            return None
            
        except APIError as e:
            # APIError from postgrest - extract error info safely
            error_code = None
            error_message = str(e)
            error_details = None
            
            # Try to extract from args - check if it's a dict
            if e.args and len(e.args) > 0:
                if isinstance(e.args[0], dict):
                    error_code = e.args[0].get('code')
                    error_message = e.args[0].get('message', error_message)
                    error_details = e.args[0].get('details')
                elif isinstance(e.args[0], str):
                    # If it's a string, use it as the message
                    error_message = e.args[0]
            
            if error_code == '23503':  # Foreign key violation
                if error_details:
                    if 'matching_id' in error_details:
                        logger.warning(f"Foreign key constraint violation: matching_id {matching_id} may not exist in cand_job_matching table. {error_message}")
                    elif 'requirement_id' in error_details:
                        logger.warning(f"Foreign key constraint violation: requirement_id {requirement_id} may not exist in parsed_requirements table. {error_message}")
                    else:
                        logger.warning(f"Foreign key constraint violation: {error_message}. Details: {error_details}")
                else:
                    logger.warning(f"Foreign key constraint violation: {error_message}")
            else:
                logger.error(f"Supabase API error inserting application tracking record: {error_message}")
            raise
        except Exception as e:
            logger.error(f"Error inserting application tracking record: {str(e)}")
            raise


class SQLServerConnection:
    """SQL Server connection handler using connection pool"""
    
    def __init__(self):
        self.pool = get_connection_pool()
    
    def execute_stored_procedure(self, params: dict) -> Optional[int]:
        """Execute Usp_SC_JobSeeker_IU_ApplyJob stored procedure"""
        with self.pool.get_connection() as conn:
            cursor = conn.cursor()
            try:
                # Prepare the stored procedure call
                sql = """
                EXEC Usp_SC_JobSeeker_IU_ApplyJob
                    @CandidateID = ?,
                    @RequirementID = ?,
                    @DisabilityID = ?,
                    @VeteranDisclosureID = ?,
                    @EthnicityID = ?,
                    @HumanRaceID = ?,
                    @GenderID = ?,
                    @FileName = ?,
                    @FileExtension = ?,
                    @FileType = ?,
                    @FileContent = ?,
                    @ResumeID = ?,
                    @ServedAsTxnsJson = ?,
                    @ReqTalentChannelID = ?
                """
                
                # Execute with parameters
                cursor.execute(sql, (
                    params.get('CandidateID', 0),
                    params.get('RequirementID', 0),
                    params.get('DisabilityID', 0),
                    params.get('VeteranDisclosureID', 0),
                    params.get('EthnicityID', 0),
                    params.get('HumanRaceID', 0),
                    params.get('GenderID', 0),
                    params.get('FileName'),
                    params.get('FileExtension'),
                    params.get('FileType'),
                    params.get('FileContent'),
                    params.get('ResumeID', 0),
                    params.get('ServedAsTxnsJson'),
                    params.get('ReqTalentChannelID', 0)
                ))
                
                # Commit the transaction
                conn.commit()
                
                # Try to fetch result if stored procedure returns SelectionID
                try:
                    result = cursor.fetchone()
                    if result:
                        return result[0] if result[0] else None
                except:
                    # Some stored procedures don't return results via fetch
                    pass
                
                return None
                
            except Exception as e:
                conn.rollback()
                logger.error(f"Error executing stored procedure: {str(e)}")
                raise
            finally:
                cursor.close()