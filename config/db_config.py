import os
import psycopg2
from dotenv import load_dotenv

class DBConfig:
    """Handles secure PostgreSQL connection with SSL support."""
    def __init__(self):
        load_dotenv()
        self.config = {
            "host": os.getenv("PG_HOST"),
            "port": os.getenv("PG_PORT"),
            "dbname": os.getenv("PG_DATABASE"),
            "user": os.getenv("PG_USER"),
            "password": os.getenv("PG_PASSWORD"),
            "sslmode": os.getenv("PG_SSLMODE", "prefer")
        }
        ssl_cert = os.getenv("PG_SSLROOTCERT")
        if ssl_cert and os.path.exists(ssl_cert):
            self.config["sslrootcert"] = ssl_cert

    def connect(self):
        try:
            conn = psycopg2.connect(**self.config)
            print("Secure connection established.")
            return conn
        except psycopg2.Error as e:
            print("Connection failed:", e)
            raise
