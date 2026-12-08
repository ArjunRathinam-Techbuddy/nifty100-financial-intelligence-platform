"""Cached SQLite data access utilities for the Streamlit dashboard."""

from __future__ import annotations

import os
import sqlite3
import pandas as pd
import streamlit as st

DB_PATH = os.getenv("DB_PATH", "data/nifty100.db")


@st.cache_data(ttl=600)
def run_query(sql: str, params: tuple = ()) -> pd.DataFrame:
    """Execute a parameterised read-only SQL query and return a DataFrame."""
    with sqlite3.connect(DB_PATH) as conn:
        return pd.read_sql(sql, conn, params=params)
