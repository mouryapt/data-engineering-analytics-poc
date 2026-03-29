import pytest
from engineering.pipeline_quality import (
    QualityDimension, AlertLevel, CheckFrequency, DataSource,
    QualityCheck, QualityProfile
)


# ── QualityCheck tests ────────────────────────────────────────────────────────

def make_check(cid="c1", dim=QualityDimension.COMPLETENESS, level=AlertLevel.CRITICAL):
    return QualityCheck(cid, "test-check", dim, DataSource.SNOWFLAKE, CheckFrequency.DAILY, level)

def test_check_not_evaluated_by_default():
    c = make_check()
    assert not c.is_evaluated

def test_check_mark_passed():
    c = make_check()
    c.mark_passed(1000)
    assert c.is_evaluated
    assert c.failure_rate() == 0.0

def test_check_mark_failed():
    c = make_check()
    c.mark_failed(50, 1000)
    assert c.is_evaluated
    assert c.failure_rate() == pytest.approx(0.05)

def test_check_failure_rate_zero_when_not_evaluated():
    c = make_check()
    assert c.failure_rate() == 0.0

def test_check_failure_rate_full_failure():
    c = make_check()
    c.mark_failed(100, 100)
    assert c.failure_rate() == 1.0

def test_check_is_blocker_level_critical():
    c = make_check(level=AlertLevel.CRITICAL)
    assert c.is_blocker_level()

def test_check_is_blocker_level_blocker():
    c = make_check(level=AlertLevel.BLOCKER)
    assert c.is_blocker_level()

def test_check_not_blocker_info():
    c = make_check(level=AlertLevel.INFO)
    assert not c.is_blocker_level()

def test_check_not_blocker_warning():
    c = make_check(level=AlertLevel.WARNING)
    assert not c.is_blocker_level()

def test_check_is_timeliness():
    c = make_check(dim=QualityDimension.TIMELINESS)
    assert c.is_timeliness_check()

def test_check_not_timeliness():
    c = make_check(dim=QualityDimension.COMPLETENESS)
    assert not c.is_timeliness_check()

def test_check_sources_all_enum_values():
    for src in DataSource:
        c = QualityCheck("cx", "n", QualityDimension.ACCURACY, src, CheckFrequency.HOURLY)
        assert c.source == src

def test_check_frequencies_all_enum_values():
    for freq in CheckFrequency:
        c = QualityCheck("cy", "n", QualityDimension.VALIDITY, DataSource.SQL_SERVER, freq)
        assert c.frequency == freq

def test_check_dimensions_all_enum_values():
    for dim in QualityDimension:
        c = make_check(dim=dim)
        assert c.dimension == dim

def test_check_mark_passed_multiple_times_overwrites():
    c = make_check()
    c.mark_passed(500)
    c.mark_passed(1000)
    assert c.failure_rate() == 0.0

def test_check_failure_rate_zero_rows_checked():
    c = make_check()
    c.mark_failed(0, 0)
    assert c.failure_rate() == 0.0


# ── QualityProfile tests ──────────────────────────────────────────────────────

def make_profile():
    return QualityProfile("prof1", "customers", 10000)

def test_profile_add_and_get_check():
    prof = make_profile()
    c = make_check("c1")
    prof.add_check(c)
    assert prof.get_check("c1") is c

def test_profile_duplicate_check_raises():
    prof = make_profile()
    c = make_check("c1")
    prof.add_check(c)
    with pytest.raises(ValueError):
        prof.add_check(c)

def test_profile_get_nonexistent_check():
    prof = make_profile()
    assert prof.get_check("nope") is None

def test_profile_passed_checks():
    prof = make_profile()
    c1 = make_check("c1")
    c1.mark_passed(100)
    c2 = make_check("c2")
    c2.mark_failed(5, 100)
    prof.add_check(c1)
    prof.add_check(c2)
    assert len(prof.passed_checks) == 1

def test_profile_failed_checks():
    prof = make_profile()
    c1 = make_check("c1")
    c1.mark_failed(10, 100)
    c2 = make_check("c2")
    c2.mark_passed(100)
    prof.add_check(c1)
    prof.add_check(c2)
    assert len(prof.failed_checks) == 1

def test_profile_blocker_failures():
    prof = make_profile()
    c1 = make_check("c1", level=AlertLevel.CRITICAL)
    c1.mark_failed(5, 100)
    c2 = make_check("c2", level=AlertLevel.WARNING)
    c2.mark_failed(2, 100)
    prof.add_check(c1)
    prof.add_check(c2)
    assert len(prof.blocker_failures) == 1

def test_profile_overall_score_all_pass():
    prof = make_profile()
    for i in range(4):
        c = make_check(f"c{i}")
        c.mark_passed(100)
        prof.add_check(c)
    assert prof.overall_score() == 1.0

def test_profile_overall_score_no_evaluated():
    prof = make_profile()
    prof.add_check(make_check("c1"))
    assert prof.overall_score() == 0.0

def test_profile_overall_score_half():
    prof = make_profile()
    c1 = make_check("c1")
    c1.mark_passed(100)
    c2 = make_check("c2")
    c2.mark_failed(10, 100)
    prof.add_check(c1)
    prof.add_check(c2)
    assert prof.overall_score() == pytest.approx(0.5)

def test_profile_empty_checks():
    prof = make_profile()
    assert prof.checks == []

def test_profile_summary_keys():
    prof = make_profile()
    s = prof.summary()
    assert "profile_id" in s
    assert "table_name" in s
    assert "overall_score" in s

def test_profile_summary_values():
    prof = make_profile()
    c = make_check("c1")
    c.mark_passed(100)
    prof.add_check(c)
    s = prof.summary()
    assert s["total_checks"] == 1
    assert s["passed_checks"] == 1
    assert s["overall_score"] == 1.0

def test_profile_blocker_only_from_failed():
    prof = make_profile()
    c1 = make_check("c1", level=AlertLevel.BLOCKER)
    c1.mark_passed(100)  # passed, so not a blocker failure
    prof.add_check(c1)
    assert len(prof.blocker_failures) == 0
