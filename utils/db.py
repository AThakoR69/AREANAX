import mysql.connector
from mysql.connector import pooling, Error
from config import Config
from utils.logger import error_logger, app_logger
from contextlib import contextmanager

# Global connection pool
_db_pool = None


def init_db_pool():
    """Initializes the MySQL connection pool."""
    global _db_pool
    try:
        _db_pool = pooling.MySQLConnectionPool(
            pool_name=Config.MYSQL_POOL_NAME,
            pool_size=Config.MYSQL_POOL_SIZE,
            pool_reset_session=True,
            host=Config.MYSQL_HOST,
            port=Config.MYSQL_PORT,
            user=Config.MYSQL_USER,
            password=Config.MYSQL_PASSWORD,
            database=Config.MYSQL_DATABASE,
            charset="utf8mb4",
            collation="utf8mb4_unicode_ci",
            autocommit=False
        )
        app_logger.info("MySQL connection pool initialized successfully.")
    except Error as e:
        error_logger.error(f"Error initializing MySQL connection pool: {e}")
        _db_pool = None


def get_raw_connection():
    """Returns a direct or pooled MySQL connection."""
    global _db_pool
    if _db_pool is None:
        init_db_pool()

    if _db_pool:
        try:
            return _db_pool.get_connection()
        except Error as e:
            error_logger.warning(f"Failed to get pooled connection, creating direct connection: {e}")

    # Fallback to direct connection if pooling fails
    return mysql.connector.connect(
        host=Config.MYSQL_HOST,
        port=Config.MYSQL_PORT,
        user=Config.MYSQL_USER,
        password=Config.MYSQL_PASSWORD,
        database=Config.MYSQL_DATABASE,
        charset="utf8mb4",
        collation="utf8mb4_unicode_ci",
        autocommit=False
    )


@contextmanager
def get_db_cursor(commit=False, dictionary=True):
    """
    Context manager for database transactions.
    Automatically handles connection closing, commit, and rollback on error.
    """
    conn = get_raw_connection()
    cursor = conn.cursor(dictionary=dictionary)
    try:
        yield cursor, conn
        if commit:
            conn.commit()
    except Exception as e:
        conn.rollback()
        error_logger.error(f"Database transaction rolled back due to error: {e}")
        raise e
    finally:
        try:
            cursor.close()
            conn.close()
        except Exception:
            pass


def query_db(query, args=(), one=False, dictionary=True):
    """
    Executes a SELECT query safely with parameters and returns dictionary rows.
    """
    with get_db_cursor(commit=False, dictionary=dictionary) as (cursor, _):
        cursor.execute(query, args)
        rv = cursor.fetchall()
        return (rv[0] if rv else None) if one else rv


def execute_db(query, args=(), commit=True):
    """
    Executes an INSERT, UPDATE, or DELETE query and returns (lastrowid, rowcount).
    """
    with get_db_cursor(commit=commit, dictionary=True) as (cursor, _):
        cursor.execute(query, args)
        return cursor.lastrowid, cursor.rowcount


def execute_many_db(query, seq_of_args=(), commit=True):
    """
    Executes executemany for batch operations.
    """
    with get_db_cursor(commit=commit, dictionary=True) as (cursor, _):
        cursor.executemany(query, seq_of_args)
        return cursor.rowcount
