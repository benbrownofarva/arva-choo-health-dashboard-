from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CdcSource:
    key: str
    dataset_id: str | None
    title: str
    cadence: str
    description: str
    base_url: str = "https://data.cdc.gov"
    endpoint_kind: str = "socrata"

    @property
    def api_views_url(self) -> str | None:
        if self.dataset_id is None:
            return None
        return f"{self.base_url}/api/views/{self.dataset_id}"

    @property
    def csv_url(self) -> str | None:
        if self.dataset_id is None:
            return None
        return f"{self.base_url}/resource/{self.dataset_id}.csv"

    @property
    def json_url(self) -> str | None:
        if self.dataset_id is None:
            return None
        return f"{self.base_url}/resource/{self.dataset_id}.json"


CDC_SOURCE_REGISTRY: dict[str, CdcSource] = {
    "nssp_ed_trajectories": CdcSource(
        key="nssp_ed_trajectories",
        dataset_id="rdmq-nq56",
        title="NSSP Emergency Department Visit Trajectories by State and Sub State Regions- COVID-19, Flu, RSV, Combined",
        cadence="weekly",
        description="Public weekly NSSP ED percentage trajectories by geography and pathogen.",
    ),
    "nssp_ed_respiratory_daily": CdcSource(
        key="nssp_ed_respiratory_daily",
        dataset_id="vjzj-u7u8",
        title="NSSP Emergency Department Respiratory Daily",
        cadence="daily",
        description="Public NSSP ED respiratory daily dataset for respiratory-virus monitoring.",
    ),
    "ari_activity_state": CdcSource(
        key="ari_activity_state",
        dataset_id="f3zz-zga5",
        title="Level of Acute Respiratory Illness (ARI) Activity by State",
        cadence="weekly",
        description="Weekly ARI level by geography; useful for external context and QC but not a direct numerator/denominator feed.",
    ),
    "resp_lens": CdcSource(
        key="resp_lens",
        dataset_id="ch5i-63ve",
        title="RESP-LENS",
        cadence="weekly",
        description="CDC respiratory situational-awareness dataset for contextual overlays and surveillance cross-checks.",
    ),
    "nhsn_hrd_metrics_by_jurisdiction": CdcSource(
        key="nhsn_hrd_metrics_by_jurisdiction",
        dataset_id="ua7e-t2fy",
        title="Weekly Hospital Respiratory Data (HRD) Metrics by Jurisdiction, National Healthcare Safety Network (NHSN)",
        cadence="weekly",
        description="Public weekly jurisdiction-level hospital respiratory metrics including admissions-related measures for COVID-19, influenza, and RSV.",
    ),
    "nhsn_hospital_respiratory": CdcSource(
        key="nhsn_hospital_respiratory",
        dataset_id=None,
        title="NHSN Hospital Respiratory Data",
        cadence="weekly",
        description="Hospital respiratory admissions/reporting source described by CDC NHSN HRD materials; use local CSV/API export mapped into the clean hospital schema.",
        endpoint_kind="external",
    ),
}


def get_cdc_source(key: str) -> CdcSource:
    try:
        return CDC_SOURCE_REGISTRY[key]
    except KeyError as exc:
        known = ", ".join(sorted(CDC_SOURCE_REGISTRY))
        raise KeyError(f"Unknown CDC source '{key}'. Known sources: {known}") from exc
