from config.db_config import DBConfig
from core.schema_infer import SchemaInfer
from core.table_manager import TableManager
from core.data_loader import DataLoader

def run_etl():
    # Connect to DB
    conn = DBConfig().connect()
    table_manager = TableManager(conn)

    csv_path = input("Enter full CSV path: ").strip('"')
    table_name = input("Enter desired table name: ").strip().lower()

    # Infer schema
    schema_infer = SchemaInfer(csv_path)

    if table_manager.table_exists(table_name):
        print(f"Table '{table_name}' exists. Creating temporary staging table.")
        temp_table = table_manager.create_temp_clone(table_name)
        DataLoader(conn).load_csv(csv_path, temp_table)
        table_manager.merge_temp(temp_table, table_name)
    else:
        print(f"Creating new table '{table_name}' from CSV...")
        ddl = schema_infer.generate_ddl(table_name)
        table_manager.create_table(ddl)
        DataLoader(conn).load_csv(csv_path, table_name)

    conn.close()
    print("ETL completed successfully.")

if __name__ == "__main__":
    run_etl()
