class TableManager:
    """Handles table existence checks, creation, and merging."""
    def __init__(self, conn):
        self.conn = conn

    def table_exists(self, table_name: str) -> bool:
        with self.conn.cursor() as cur:
            cur.execute("""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables
                    WHERE table_schema = 'public' AND table_name = %s
                );
            """, (table_name,))
            return cur.fetchone()[0]

    def create_table(self, ddl: str):
        with self.conn.cursor() as cur:
            cur.execute(ddl)
            self.conn.commit()
            print("Table created successfully.")

    def create_temp_clone(self, base_table: str) -> str:
        temp_table = f"{base_table}_temp"
        with self.conn.cursor() as cur:
            cur.execute(f"CREATE TABLE public.{temp_table} (LIKE public.{base_table} INCLUDING ALL);")
            self.conn.commit()
            print(f"Temporary table '{temp_table}' created.")
        return temp_table

    def merge_temp(self, temp_table: str, main_table: str):
        with self.conn.cursor() as cur:
            cur.execute(f"""
                INSERT INTO public.{main_table}
                SELECT * FROM public.{temp_table}
                ON CONFLICT DO NOTHING;
            """)
            cur.execute(f"DROP TABLE IF EXISTS public.{temp_table};")
            self.conn.commit()
            print(f"Data merged from '{temp_table}' into '{main_table}'.")
