import pandas as pd
from psycopg2.extras import execute_batch

class DataLoader:
    """Handles chunked insertion of CSV data into PostgreSQL."""
    def __init__(self, conn, chunk_size=5000):
        self.conn = conn
        self.chunk_size = chunk_size

    def load_csv(self, csv_path: str, table_name: str):
        total_rows = 0
        for chunk in pd.read_csv(csv_path, chunksize=self.chunk_size):
            chunk.columns = [c.strip().lower().replace(" ", "_") for c in chunk.columns]
            cols = [f'"{c}"' for c in chunk.columns]
            sql = f"INSERT INTO public.{table_name} ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))});"
            data = [tuple(row) for row in chunk.to_numpy()]
            with self.conn.cursor() as cur:
                execute_batch(cur, sql, data, page_size=1000)
            self.conn.commit()
            total_rows += len(chunk)
            print(f"Inserted {total_rows} rows so far into {table_name}.")
        print(f"Done loading {total_rows} rows into {table_name}.")
