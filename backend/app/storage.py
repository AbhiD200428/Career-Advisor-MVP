
import os, json
import pandas as pd
from typing import Optional

DATA_DIR = os.getenv("DATA_DIR", "data")

class DataStore:
    def __init__(self, mode: str = "local"):
        self.mode = mode
        self.backend = os.getenv("BACKEND_DATA", "csv")  # "csv" or "bigquery"

        # BigQuery configuration
        self.bq_project = os.getenv("BQ_PROJECT") or os.getenv("GCP_PROJECT")
        self.bq_dataset = os.getenv("BQ_DATASET", "career_data")

        # Table names (override via env if needed)
        self.tbl_roles = os.getenv("BQ_TABLE_ROLES", "roles")
        self.tbl_skills = os.getenv("BQ_TABLE_SKILLS", "skills")
        self.tbl_role_skill = os.getenv("BQ_TABLE_ROLE_SKILL", "role_skill")
        self.tbl_courses = os.getenv("BQ_TABLE_COURSES", "courses")
        self.tbl_course_skill = os.getenv("BQ_TABLE_COURSE_SKILL", "course_skill")

        self._bq_client = None

    # Local CSVs
    def roles(self):
        if self.backend == "bigquery":
            return self._bq_read(self.tbl_roles)
        return pd.read_csv(f"{DATA_DIR}/roles.csv")

    def skills(self):
        if self.backend == "bigquery":
            return self._bq_read(self.tbl_skills)
        return pd.read_csv(f"{DATA_DIR}/skills.csv")

    def role_skill(self):
        if self.backend == "bigquery":
            return self._bq_read(self.tbl_role_skill)
        return pd.read_csv(f"{DATA_DIR}/Role_Skill.csv")

    def courses(self):
        if self.backend == "bigquery":
            return self._bq_read(self.tbl_courses)
        return pd.read_csv(f"{DATA_DIR}/Courses.csv")

    def course_skill(self):
        if self.backend == "bigquery":
            return self._bq_read(self.tbl_course_skill)
        return pd.read_csv(f"{DATA_DIR}/Course_Skill.csv")

    def role_by_id(self, role_id: str):
        df = self.roles()
        f = df[df["role_id"] == role_id]
        return None if f.empty else f.iloc[0]

    # --- Internal: BigQuery helpers ---
    def _bq(self):
        if self._bq_client is None:
            from google.cloud import bigquery
            self._bq_client = bigquery.Client(project=self.bq_project)
        return self._bq_client

    def _bq_read(self, table: str) -> pd.DataFrame:
        project = self.bq_project
        dataset = self.bq_dataset
        full = f"`{project}.{dataset}.{table}`"
        query = f"SELECT * FROM {full}"
        return self._bq().query(query).to_dataframe()
