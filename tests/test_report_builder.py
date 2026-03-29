import pytest
from datetime import datetime, timezone, timedelta
from analytics.report_builder import (
    ReportType, DeliveryMethod, RefreshFrequency, DatasetType,
    ReportDataset, Report, ReportPortfolio
)


# ── ReportDataset tests ────────────────────────────────────────────────────────

def make_dataset(did="d1", dtype=DatasetType.CACHED, rows=500, last_refreshed=None):
    return ReportDataset(did, "sales-data", dtype, rows, last_refreshed)

def test_dataset_is_cached():
    d = make_dataset(dtype=DatasetType.CACHED)
    assert d.is_cached()
    assert not d.is_live()

def test_dataset_is_live():
    d = make_dataset(dtype=DatasetType.LIVE)
    assert d.is_live()
    assert not d.is_cached()

def test_dataset_is_stale_no_refresh():
    d = make_dataset()
    assert d.is_stale()

def test_dataset_is_stale_old_refresh():
    old = datetime.now(timezone.utc) - timedelta(hours=25)
    d = make_dataset(last_refreshed=old)
    assert d.is_stale()

def test_dataset_not_stale_recent_refresh():
    recent = datetime.now(timezone.utc) - timedelta(hours=1)
    d = make_dataset(last_refreshed=recent)
    assert not d.is_stale()

def test_dataset_is_large():
    d = make_dataset(rows=1_000_000)
    assert d.is_large()

def test_dataset_not_large():
    d = make_dataset(rows=999_999)
    assert not d.is_large()

def test_dataset_needs_refresh_stale():
    d = make_dataset()
    assert d.needs_refresh()

def test_dataset_not_needs_refresh():
    recent = datetime.now(timezone.utc) - timedelta(hours=2)
    d = make_dataset(last_refreshed=recent)
    assert not d.needs_refresh()

def test_dataset_incremental_type():
    d = make_dataset(dtype=DatasetType.INCREMENTAL)
    assert not d.is_cached()
    assert not d.is_live()

def test_dataset_full_refresh_type():
    d = make_dataset(dtype=DatasetType.FULL_REFRESH)
    assert not d.is_cached()
    assert not d.is_live()

def test_dataset_naive_datetime_treated_as_utc():
    recent_naive = datetime.now() - timedelta(hours=1)
    d = make_dataset(last_refreshed=recent_naive)
    assert not d.is_stale()


# ── Report tests ──────────────────────────────────────────────────────────────

def make_report(rid="r1", rtype=ReportType.OPERATIONAL):
    return Report(rid, "Daily Report", rtype, DeliveryMethod.EMAIL, RefreshFrequency.DAILY)

def test_report_add_and_get_dataset():
    r = make_report()
    d = make_dataset("d1")
    r.add_dataset(d)
    assert r.get_dataset("d1") is d

def test_report_duplicate_dataset_raises():
    r = make_report()
    d = make_dataset("d1")
    r.add_dataset(d)
    with pytest.raises(ValueError):
        r.add_dataset(d)

def test_report_stale_datasets():
    r = make_report()
    d1 = make_dataset("d1")  # no refresh = stale
    recent = datetime.now(timezone.utc) - timedelta(hours=1)
    d2 = make_dataset("d2", last_refreshed=recent)
    r.add_dataset(d1)
    r.add_dataset(d2)
    assert len(r.stale_datasets) == 1

def test_report_is_regulatory():
    r = make_report(rtype=ReportType.REGULATORY)
    assert r.is_regulatory()
    assert not r.is_operational()

def test_report_is_operational():
    r = make_report(rtype=ReportType.OPERATIONAL)
    assert r.is_operational()

def test_report_is_executive():
    r = make_report(rtype=ReportType.EXECUTIVE)
    assert r.is_executive()

def test_report_is_daily_refresh():
    r = Report("r1", "daily", ReportType.ANALYTICAL, DeliveryMethod.SLACK, RefreshFrequency.DAILY)
    assert r.is_daily_refresh()

def test_report_not_daily_refresh():
    r = Report("r1", "weekly", ReportType.ANALYTICAL, DeliveryMethod.SLACK, RefreshFrequency.WEEKLY)
    assert not r.is_daily_refresh()

def test_report_has_live_datasets():
    r = make_report()
    d = make_dataset("d1", dtype=DatasetType.LIVE)
    r.add_dataset(d)
    assert r.has_live_datasets()

def test_report_no_live_datasets():
    r = make_report()
    d = make_dataset("d1", dtype=DatasetType.CACHED)
    r.add_dataset(d)
    assert not r.has_live_datasets()

def test_report_datasets_property():
    r = make_report()
    r.add_dataset(make_dataset("d1"))
    r.add_dataset(make_dataset("d2"))
    assert len(r.datasets) == 2


# ── ReportPortfolio tests ─────────────────────────────────────────────────────

def make_portfolio():
    return ReportPortfolio("port1")

def test_portfolio_register_and_get_report():
    port = make_portfolio()
    r = make_report("r1")
    port.register_report(r)
    assert port.get_report("r1") is r

def test_portfolio_duplicate_report_raises():
    port = make_portfolio()
    r = make_report("r1")
    port.register_report(r)
    with pytest.raises(ValueError):
        port.register_report(r)

def test_portfolio_get_nonexistent():
    port = make_portfolio()
    assert port.get_report("nope") is None

def test_portfolio_regulatory_reports():
    port = make_portfolio()
    port.register_report(make_report("r1", ReportType.REGULATORY))
    port.register_report(make_report("r2", ReportType.OPERATIONAL))
    assert len(port.regulatory_reports) == 1

def test_portfolio_operational_reports():
    port = make_portfolio()
    port.register_report(make_report("r1", ReportType.OPERATIONAL))
    port.register_report(make_report("r2", ReportType.OPERATIONAL))
    port.register_report(make_report("r3", ReportType.EXECUTIVE))
    assert len(port.operational_reports) == 2

def test_portfolio_reports_with_stale_data():
    port = make_portfolio()
    r1 = make_report("r1")
    d_stale = make_dataset("d1")  # stale
    r1.add_dataset(d_stale)
    port.register_report(r1)
    r2 = make_report("r2")
    recent = datetime.now(timezone.utc) - timedelta(hours=1)
    r2.add_dataset(make_dataset("d2", last_refreshed=recent))
    port.register_report(r2)
    assert len(port.reports_with_stale_data) == 1

def test_portfolio_daily_refresh_reports():
    port = make_portfolio()
    port.register_report(Report("r1", "n", ReportType.ANALYTICAL, DeliveryMethod.EMAIL, RefreshFrequency.DAILY))
    port.register_report(Report("r2", "n", ReportType.ANALYTICAL, DeliveryMethod.EMAIL, RefreshFrequency.WEEKLY))
    assert len(port.daily_refresh_reports) == 1

def test_portfolio_summary_keys():
    port = make_portfolio()
    s = port.summary()
    assert "portfolio_id" in s
    assert "total_reports" in s
    assert "regulatory_reports" in s

def test_portfolio_summary_values():
    port = make_portfolio()
    port.register_report(make_report("r1", ReportType.REGULATORY))
    s = port.summary()
    assert s["total_reports"] == 1
    assert s["regulatory_reports"] == 1

def test_portfolio_reports_property():
    port = make_portfolio()
    port.register_report(make_report("r1"))
    port.register_report(make_report("r2"))
    assert len(port.reports) == 2
