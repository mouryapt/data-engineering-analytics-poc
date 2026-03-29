from enum import Enum
from dataclasses import dataclass, field
from typing import List, Dict, Optional


class QualityDimension(Enum):
    COMPLETENESS = "completeness"
    ACCURACY = "accuracy"
    CONSISTENCY = "consistency"
    TIMELINESS = "timeliness"
    UNIQUENESS = "uniqueness"
    VALIDITY = "validity"


class AlertLevel(Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"
    BLOCKER = "blocker"


class CheckFrequency(Enum):
    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"


class DataSource(Enum):
    SNOWFLAKE = "snowflake"
    DATABRICKS = "databricks"
    SQL_SERVER = "sql_server"
    POSTGRESQL = "postgresql"
    REST_API = "rest_api"
    FLAT_FILE = "flat_file"


@dataclass
class QualityCheck:
    check_id: str
    check_name: str
    dimension: QualityDimension
    source: DataSource
    frequency: CheckFrequency
    alert_level: AlertLevel = AlertLevel.CRITICAL
    _rows_checked: int = 0
    _rows_failed: int = 0
    _evaluated: bool = False

    def mark_passed(self, rows_checked: int) -> None:
        self._rows_checked = rows_checked
        self._rows_failed = 0
        self._evaluated = True

    def mark_failed(self, rows_failed: int, rows_checked: int) -> None:
        self._rows_failed = rows_failed
        self._rows_checked = rows_checked
        self._evaluated = True

    @property
    def is_evaluated(self) -> bool:
        return self._evaluated

    def failure_rate(self) -> float:
        if not self._evaluated or self._rows_checked == 0:
            return 0.0
        return self._rows_failed / self._rows_checked

    def is_blocker_level(self) -> bool:
        return self.alert_level in (AlertLevel.CRITICAL, AlertLevel.BLOCKER)

    def is_timeliness_check(self) -> bool:
        return self.dimension == QualityDimension.TIMELINESS


@dataclass
class QualityProfile:
    profile_id: str
    table_name: str
    total_rows: int
    _checks: Dict[str, QualityCheck] = field(default_factory=dict)

    def add_check(self, check: QualityCheck) -> None:
        if check.check_id in self._checks:
            raise ValueError(f"Check {check.check_id} already exists in profile")
        self._checks[check.check_id] = check

    def get_check(self, check_id: str) -> Optional[QualityCheck]:
        return self._checks.get(check_id)

    @property
    def checks(self) -> List[QualityCheck]:
        return list(self._checks.values())

    @property
    def passed_checks(self) -> List[QualityCheck]:
        return [c for c in self._checks.values() if c.is_evaluated and c.failure_rate() == 0.0]

    @property
    def failed_checks(self) -> List[QualityCheck]:
        return [c for c in self._checks.values() if c.is_evaluated and c.failure_rate() > 0.0]

    @property
    def blocker_failures(self) -> List[QualityCheck]:
        return [c for c in self.failed_checks if c.is_blocker_level()]

    def overall_score(self) -> float:
        evaluated = [c for c in self._checks.values() if c.is_evaluated]
        if not evaluated:
            return 0.0
        passed = [c for c in evaluated if c.failure_rate() == 0.0]
        return len(passed) / len(evaluated)

    def summary(self) -> dict:
        return {
            "profile_id": self.profile_id,
            "table_name": self.table_name,
            "total_rows": self.total_rows,
            "total_checks": len(self._checks),
            "passed_checks": len(self.passed_checks),
            "failed_checks": len(self.failed_checks),
            "blocker_failures": len(self.blocker_failures),
            "overall_score": self.overall_score(),
        }
