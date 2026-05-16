"""Shared test fixtures."""

import sys
import os
from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database import Base


@pytest.fixture
def db_engine():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(db_engine):
    connection = db_engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection)
    yield session
    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def synthetic_data_dir():
    return Path(__file__).parent.parent / "data" / "synthetic"


@pytest.fixture
def sample_sites_df():
    return pd.DataFrame([
        {"site_id": "SITE-001", "site_name": "Test Site A", "client_name": "Client A", "location": "London", "is_active": True},
        {"site_id": "SITE-002", "site_name": "Test Site B", "client_name": "Client B", "location": "Manchester", "is_active": True},
    ])


@pytest.fixture
def sample_workers_df():
    return pd.DataFrame([
        {"worker_id": "WRK-0001", "first_name": "John", "last_name": "Smith", "role": "Labourer", "email": None, "is_active": True},
        {"worker_id": "WRK-0002", "first_name": "Jane", "last_name": "Doe", "role": "Scaffolder", "email": None, "is_active": True},
    ])


@pytest.fixture
def sample_timesheets_df():
    return pd.DataFrame([
        {"timesheet_id": 1, "worker_id": "WRK-0001", "site_id": "SITE-001", "work_date": date(2025, 10, 1), "hours_worked": 10.0, "shift_type": "weekday"},
        {"timesheet_id": 2, "worker_id": "WRK-0002", "site_id": "SITE-001", "work_date": date(2025, 10, 1), "hours_worked": 8.0, "shift_type": "weekday"},
    ])


@pytest.fixture
def sample_pay_rates_df():
    return pd.DataFrame([
        {"rate_id": 1, "worker_id": "WRK-0001", "role": "Labourer", "site_id": "SITE-001", "hourly_rate": 18.50, "currency": "GBP", "valid_from": date(2025, 9, 1), "valid_to": date(2026, 4, 30)},
        {"rate_id": 2, "worker_id": "WRK-0002", "role": "Scaffolder", "site_id": "SITE-001", "hourly_rate": 22.00, "currency": "GBP", "valid_from": date(2025, 9, 1), "valid_to": date(2026, 4, 30)},
    ])
