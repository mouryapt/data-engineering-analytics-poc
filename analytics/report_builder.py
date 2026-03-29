from enum import Enum
from dataclasses import dataclass, field
from typing import List, Dict, Optional
from datetime import datetime, timezone


class ReportType(Enum):
    OPERATIONAL = "operational"
    ANALYTICAL = "analytical"
    EXECUTIVE = "executive"
    REGULATORY = "regulatory"
    AD_HOC = "ad_hoc"


class DeliveryMethod(Enum):
    EMAIL = "email"
    SLACK = "slack"
    DASHBOARD = "dashboard"
    API = "api"
    SFTP = "sftp"
    SCHEDULED_JOB = "scheduled_job"


class RefreshFrequency(Enum):
    REAL_TIME = "real_time"
    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"


class DatasetType(Enum):
    CACHED = "cached"
    LIVE = "live"
    INCREMENTAL = "incremental"
    FULL_REFRESH = "full_refresh"


@dataclass
class ReportDataset:
    dataset_id: str
    dataset_name: str
    dataset_type: DatasetType
    row_count: int
    last_refreshed: Optional[datetime] = None

    def is_cached(self) -> bool:
        return self.dataset_type == DatasetType.CACHED

    def is_live(self) -> bool:
        return self.dataset_type == DatasetType.LIVE

    def is_stale(self) -> bool:
        if self.last_refreshed is None:
            return True
        now = datetime.now(timezone.utc)
        last = self.last_refreshed
        if last.tzinfo is None:
            last = last.replace(tzinfo=timezone.utc)
        hours_old = (now - last).total_seconds() / 3600
        return hours_old > 24

    def is_large(self) -> bool:
        return self.row_count >= 1_000_000

    def needs_refresh(self) -> bool:
        return self.is_stale()


@dataclass
class Report:
    report_id: str
    report_name: str
    report_type: ReportType
    delivery_method: DeliveryMethod
    refresh_frequency: RefreshFrequency
    _datasets: Dict[str, ReportDataset] = field(default_factory=dict)

    def add_dataset(self, ds: ReportDataset) -> None:
        if ds.dataset_id in self._datasets:
            raise ValueError(f"Dataset {ds.dataset_id} already exists in report")
        self._datasets[ds.dataset_id] = ds

    def get_dataset(self, dataset_id: str) -> Optional[ReportDataset]:
        return self._datasets.get(dataset_id)

    @property
    def datasets(self) -> List[ReportDataset]:
        return list(self._datasets.values())

    @property
    def stale_datasets(self) -> List[ReportDataset]:
        return [d for d in self._datasets.values() if d.is_stale()]

    def is_regulatory(self) -> bool:
        return self.report_type == ReportType.REGULATORY

    def is_operational(self) -> bool:
        return self.report_type == ReportType.OPERATIONAL

    def is_executive(self) -> bool:
        return self.report_type == ReportType.EXECUTIVE

    def is_daily_refresh(self) -> bool:
        return self.refresh_frequency == RefreshFrequency.DAILY

    def has_live_datasets(self) -> bool:
        return any(d.is_live() for d in self._datasets.values())


@dataclass
class ReportPortfolio:
    portfolio_id: str
    _reports: Dict[str, Report] = field(default_factory=dict)

    def register_report(self, report: Report) -> None:
        if report.report_id in self._reports:
            raise ValueError(f"Report {report.report_id} already registered")
        self._reports[report.report_id] = report

    def get_report(self, report_id: str) -> Optional[Report]:
        return self._reports.get(report_id)

    @property
    def reports(self) -> List[Report]:
        return list(self._reports.values())

    @property
    def regulatory_reports(self) -> List[Report]:
        return [r for r in self._reports.values() if r.is_regulatory()]

    @property
    def operational_reports(self) -> List[Report]:
        return [r for r in self._reports.values() if r.is_operational()]

    @property
    def reports_with_stale_data(self) -> List[Report]:
        return [r for r in self._reports.values() if r.stale_datasets]

    @property
    def daily_refresh_reports(self) -> List[Report]:
        return [r for r in self._reports.values() if r.is_daily_refresh()]

    def summary(self) -> dict:
        return {
            "portfolio_id": self.portfolio_id,
            "total_reports": len(self._reports),
            "regulatory_reports": len(self.regulatory_reports),
            "operational_reports": len(self.operational_reports),
            "reports_with_stale_data": len(self.reports_with_stale_data),
            "daily_refresh_reports": len(self.daily_refresh_reports),
        }
