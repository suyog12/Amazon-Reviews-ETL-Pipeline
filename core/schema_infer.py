import pandas as pd

class SchemaInfer:
    """Infers PostgreSQL column types from a CSV sample."""
    def __init__(self, csv_path):
        self.csv_path = csv_path
        self.df_sample = pd.read_csv(csv_path, nrows=1000)

    @staticmethod
    def infer_type(series: pd.Series) -> str:
        """Infer PostgreSQL column type dynamically, with safe defaults."""
        if pd.api.types.is_integer_dtype(series):
            return "BIGINT"
        elif pd.api.types.is_float_dtype(series):
            return "DOUBLE PRECISION"
        elif pd.api.types.is_bool_dtype(series):
            return "BOOLEAN"
        elif pd.api.types.is_datetime64_any_dtype(series):
            return "TIMESTAMP"
        else:
            return "TEXT"


    def generate_ddl(self, table_name: str) -> str:
        columns = []
        for col in self.df_sample.columns:
            clean_name = col.strip().lower().replace(" ", "_")
            pg_type = self.infer_type(self.df_sample[col])
            columns.append(f'"{clean_name}" {pg_type}')
        ddl = f"CREATE TABLE public.{table_name} ({', '.join(columns)});"
        return ddl
