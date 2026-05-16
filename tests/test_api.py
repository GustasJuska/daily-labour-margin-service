"""Tests for the API endpoints."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


class TestSitesEndpoint:

    def test_returns_all_sites(self):
        r = client.get("/api/sites")
        assert r.status_code == 200
        data = r.json()
        assert len(data) == 15
        assert "site_id" in data[0]
        assert "site_name" in data[0]
        assert "status" in data[0]

    def test_site_has_margin_data(self):
        r = client.get("/api/sites")
        site = r.json()[0]
        assert site["latest_margin_pct"] is not None
        assert site["latest_worker_count"] > 0
        assert site["status"] in ("green", "amber", "red")


class TestMarginsEndpoint:

    def test_returns_margins_for_site(self):
        r = client.get("/api/margins/SITE-001")
        assert r.status_code == 200
        data = r.json()
        assert len(data) > 0
        assert "work_date" in data[0]
        assert "margin_pct" in data[0]

    def test_date_filter(self):
        r = client.get("/api/margins/SITE-001?start=2025-10-01&end=2025-10-05")
        data = r.json()
        for row in data:
            assert row["work_date"] >= "2025-10-01"
            assert row["work_date"] <= "2025-10-05"

    def test_nonexistent_site_returns_empty(self):
        r = client.get("/api/margins/FAKE-SITE")
        assert r.status_code == 200
        assert r.json() == []


class TestCompareEndpoint:

    def test_compares_two_sites(self):
        r = client.get("/api/margins/compare?sites=SITE-001,SITE-002&start=2025-10-01&end=2025-10-05")
        assert r.status_code == 200
        data = r.json()
        # Keys should be site names, not IDs
        assert len(data) == 2
        assert "Riverside Office Complex" in data
        assert "Northern Distribution Centre" in data

    def test_each_site_has_margin_data(self):
        r = client.get("/api/margins/compare?sites=SITE-001,SITE-002&start=2025-10-01&end=2025-10-05")
        data = r.json()
        for site_id, rows in data.items():
            assert len(rows) > 0
            assert "margin_pct" in rows[0]


class TestQualityEndpoint:

    def test_returns_quality_data(self):
        r = client.get("/api/quality")
        assert r.status_code == 200
        data = r.json()
        assert "total_quarantined" in data
        assert "total_processed" in data
        assert "records" in data

    def test_quarantine_count_matches(self):
        r = client.get("/api/quality")
        data = r.json()
        assert data["total_quarantined"] == len(data["records"])
