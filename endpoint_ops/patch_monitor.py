"""
endpoint_ops/patch_monitor.py
Windows patch compliance monitoring for The Rank Group IT estate.
Simulates SCCM/MDT-style patch tracking across gaming venue endpoints.
"""

from __future__ import annotations
import datetime
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional


class PatchStatus(Enum):
    COMPLIANT     = "Compliant"
    PENDING       = "Pending"
    FAILED        = "Failed"
    EXCLUDED      = "Excluded"
    NOT_APPLICABLE = "Not Applicable"


class PatchCategory(Enum):
    SECURITY       = "Security"
    CRITICAL       = "Critical Update"
    FEATURE        = "Feature Update"
    DRIVER         = "Driver"
    DEFINITION     = "Definition Update"


class EndpointOS(Enum):
    WIN10_PRO  = "Windows 10 Pro"
    WIN11_PRO  = "Windows 11 Pro"
    WIN_SERVER_2019 = "Windows Server 2019"
    WIN_SERVER_2016 = "Windows Server 2016"
    WIN_SERVER_2012 = "Windows Server 2012 R2"
    MACOS      = "macOS"


COMPLIANCE_THRESHOLD_DAYS = 30  # endpoints must apply patches within 30 days of release


@dataclass
class Patch:
    kb_id: str
    title: str
    category: PatchCategory
    severity: str          # Critical / Important / Moderate / Low
    release_date: datetime.date
    applies_to: List[EndpointOS]
    size_mb: float = 0.0
    cve_ids: List[str] = field(default_factory=list)
    supersedes: Optional[str] = None   # KB ID of patch this supersedes

    def is_overdue(self) -> bool:
        """True if patch release is older than compliance threshold."""
        age = (datetime.date.today() - self.release_date).days
        return age > COMPLIANCE_THRESHOLD_DAYS


@dataclass
class EndpointPatchRecord:
    endpoint_id: str
    hostname: str
    os: EndpointOS
    location: str
    last_scan: datetime.datetime
    installed_patches: List[str] = field(default_factory=list)  # KB IDs
    failed_patches: List[str] = field(default_factory=list)
    excluded_patches: List[str] = field(default_factory=list)

    def compliance_status(self, available_patches: List[Patch]) -> PatchStatus:
        """Determine overall patch compliance for this endpoint."""
        applicable = [
            p for p in available_patches
            if self.os in p.applies_to
        ]
        if not applicable:
            return PatchStatus.COMPLIANT

        for patch in applicable:
            if patch.kb_id in self.failed_patches:
                return PatchStatus.FAILED
            if patch.kb_id not in self.installed_patches and patch.kb_id not in self.excluded_patches:
                if patch.is_overdue():
                    return PatchStatus.FAILED
                return PatchStatus.PENDING

        return PatchStatus.COMPLIANT

    def missing_patches(self, available_patches: List[Patch]) -> List[Patch]:
        applicable = [p for p in available_patches if self.os in p.applies_to]
        return [
            p for p in applicable
            if p.kb_id not in self.installed_patches
            and p.kb_id not in self.excluded_patches
        ]

    def to_dict(self, available_patches: List[Patch]) -> dict:
        status = self.compliance_status(available_patches)
        missing = self.missing_patches(available_patches)
        return {
            "endpoint_id": self.endpoint_id,
            "hostname": self.hostname,
            "os": self.os.value,
            "location": self.location,
            "last_scan": self.last_scan.isoformat(),
            "installed_count": len(self.installed_patches),
            "failed_count": len(self.failed_patches),
            "missing_count": len(missing),
            "compliance_status": status.value,
            "missing_kbs": [p.kb_id for p in missing],
        }


class PatchComplianceMonitor:
    """
    Monitors Windows patch compliance across The Rank Group's endpoint estate.
    Covers desktops, laptops, and servers across casino and bingo hall venues.
    """

    def __init__(self) -> None:
        self._patches: List[Patch] = []
        self._endpoints: List[EndpointPatchRecord] = []

    def register_patch(self, patch: Patch) -> None:
        self._patches.append(patch)

    def register_endpoint(self, endpoint: EndpointPatchRecord) -> None:
        self._endpoints.append(endpoint)

    def non_compliant_endpoints(self) -> List[EndpointPatchRecord]:
        return [
            ep for ep in self._endpoints
            if ep.compliance_status(self._patches) in (PatchStatus.FAILED, PatchStatus.PENDING)
        ]

    def compliant_endpoints(self) -> List[EndpointPatchRecord]:
        return [
            ep for ep in self._endpoints
            if ep.compliance_status(self._patches) == PatchStatus.COMPLIANT
        ]

    def compliance_rate(self) -> float:
        if not self._endpoints:
            return 100.0
        return len(self.compliant_endpoints()) / len(self._endpoints) * 100

    def critical_missing(self) -> Dict[str, List[str]]:
        """Return dict of hostname -> list of critical/security KBs missing."""
        result = {}
        critical_patches = [
            p for p in self._patches
            if p.category in (PatchCategory.SECURITY, PatchCategory.CRITICAL)
        ]
        for ep in self._endpoints:
            missing = [
                p.kb_id for p in critical_patches
                if self.ep_os_matches(ep, p)
                and p.kb_id not in ep.installed_patches
                and p.kb_id not in ep.excluded_patches
            ]
            if missing:
                result[ep.hostname] = missing
        return result

    @staticmethod
    def ep_os_matches(ep: EndpointPatchRecord, patch: Patch) -> bool:
        return ep.os in patch.applies_to

    def endpoints_by_location(self, location: str) -> List[EndpointPatchRecord]:
        return [ep for ep in self._endpoints if location.lower() in ep.location.lower()]

    def summary_report(self) -> dict:
        total = len(self._endpoints)
        compliant = len(self.compliant_endpoints())
        non_compliant = len(self.non_compliant_endpoints())
        failed = len([ep for ep in self._endpoints if ep.compliance_status(self._patches) == PatchStatus.FAILED])
        return {
            "total_endpoints": total,
            "compliant": compliant,
            "non_compliant": non_compliant,
            "failed": failed,
            "compliance_rate_pct": round(self.compliance_rate(), 1),
            "critical_missing_endpoints": len(self.critical_missing()),
        }

    def remediation_report(self) -> List[dict]:
        """Produce a prioritised list of endpoints requiring patch remediation."""
        items = []
        for ep in self.non_compliant_endpoints():
            status = ep.compliance_status(self._patches)
            missing = ep.missing_patches(self._patches)
            critical_count = sum(
                1 for p in missing
                if p.category in (PatchCategory.SECURITY, PatchCategory.CRITICAL)
            )
            items.append({
                "hostname": ep.hostname,
                "location": ep.location,
                "os": ep.os.value,
                "status": status.value,
                "missing_patches": len(missing),
                "critical_missing": critical_count,
                "priority": "HIGH" if critical_count > 0 or status == PatchStatus.FAILED else "MEDIUM",
            })
        # Sort by priority then critical count descending
        return sorted(items, key=lambda x: (x["priority"] != "HIGH", -x["critical_missing"]))


def build_patch_catalogue() -> List[Patch]:
    """Representative Windows patches relevant to The Rank Group estate."""
    today = datetime.date.today()
    return [
        Patch(
            kb_id="KB5034441",
            title="2024-01 Cumulative Update for Windows 10",
            category=PatchCategory.SECURITY,
            severity="Critical",
            release_date=today - datetime.timedelta(days=45),
            applies_to=[EndpointOS.WIN10_PRO],
            size_mb=512.0,
            cve_ids=["CVE-2024-20674", "CVE-2024-20666"],
        ),
        Patch(
            kb_id="KB5034123",
            title="2024-01 Cumulative Update for Windows 11",
            category=PatchCategory.SECURITY,
            severity="Critical",
            release_date=today - datetime.timedelta(days=45),
            applies_to=[EndpointOS.WIN11_PRO],
            size_mb=480.0,
            cve_ids=["CVE-2024-20674"],
        ),
        Patch(
            kb_id="KB5034765",
            title="2024-01 Security Update for Windows Server 2019",
            category=PatchCategory.SECURITY,
            severity="Important",
            release_date=today - datetime.timedelta(days=45),
            applies_to=[EndpointOS.WIN_SERVER_2019],
            size_mb=380.0,
        ),
        Patch(
            kb_id="KB5035512",
            title="2024-02 Cumulative Update for Windows 10",
            category=PatchCategory.CRITICAL,
            severity="Important",
            release_date=today - datetime.timedelta(days=20),
            applies_to=[EndpointOS.WIN10_PRO],
            size_mb=256.0,
        ),
        Patch(
            kb_id="KB5035111",
            title="2024-02 Cumulative Update for Windows 11",
            category=PatchCategory.CRITICAL,
            severity="Important",
            release_date=today - datetime.timedelta(days=20),
            applies_to=[EndpointOS.WIN11_PRO],
            size_mb=240.0,
        ),
        Patch(
            kb_id="KB5035882",
            title="Defender Definition Update",
            category=PatchCategory.DEFINITION,
            severity="Low",
            release_date=today - datetime.timedelta(days=3),
            applies_to=[EndpointOS.WIN10_PRO, EndpointOS.WIN11_PRO, EndpointOS.WIN_SERVER_2019],
            size_mb=12.0,
        ),
    ]


def build_endpoint_fleet() -> List[EndpointPatchRecord]:
    """Representative endpoint fleet for The Rank Group gaming estate."""
    now = datetime.datetime.now()
    fleet = [
        EndpointPatchRecord(
            "EP-001", "RANK-DESK-001", EndpointOS.WIN10_PRO, "Grosvenor Casino - Kentish Town",
            now - datetime.timedelta(hours=2),
            installed_patches=["KB5034441", "KB5035882"],
            failed_patches=["KB5035512"],
        ),
        EndpointPatchRecord(
            "EP-002", "RANK-LAP-002", EndpointOS.WIN11_PRO, "Mecca Bingo - Manchester",
            now - datetime.timedelta(hours=12),
            installed_patches=["KB5034123", "KB5035111", "KB5035882"],
        ),
        EndpointPatchRecord(
            "EP-003", "RANK-DESK-003", EndpointOS.WIN10_PRO, "Grosvenor Casino - Glasgow",
            now - datetime.timedelta(days=3),
            installed_patches=[],  # No patches — non-compliant
        ),
        EndpointPatchRecord(
            "EP-004", "RANK-SRV-001", EndpointOS.WIN_SERVER_2019, "Rank Interactive - London HQ",
            now - datetime.timedelta(hours=1),
            installed_patches=["KB5034765", "KB5035882"],
        ),
        EndpointPatchRecord(
            "EP-005", "RANK-LAP-005", EndpointOS.WIN11_PRO, "Mecca Bingo - Birmingham",
            now - datetime.timedelta(hours=6),
            installed_patches=["KB5034123"],
            # Missing KB5035111 and KB5035882
        ),
        EndpointPatchRecord(
            "EP-006", "RANK-DESK-006", EndpointOS.WIN10_PRO, "Grosvenor Casino - Kentish Town",
            now - datetime.timedelta(days=1),
            installed_patches=["KB5034441", "KB5035512", "KB5035882"],
        ),
    ]
    return fleet


if __name__ == "__main__":
    monitor = PatchComplianceMonitor()

    for patch in build_patch_catalogue():
        monitor.register_patch(patch)
    for endpoint in build_endpoint_fleet():
        monitor.register_endpoint(endpoint)

    print("=" * 60)
    print("RANK GROUP — WINDOWS PATCH COMPLIANCE MONITOR")
    print("=" * 60)

    report = monitor.summary_report()
    print(f"\nEstate Summary:")
    for k, v in report.items():
        print(f"  {k}: {v}")

    print(f"\nCompliance Rate: {report['compliance_rate_pct']}%")

    print(f"\nNon-Compliant Endpoints ({len(monitor.non_compliant_endpoints())}):")
    for ep in monitor.non_compliant_endpoints():
        d = ep.to_dict(monitor._patches)
        print(f"  {d['hostname']:22s} | {d['os']:22s} | {d['compliance_status']:10s} | Missing: {d['missing_kbs']}")

    print(f"\nRemediation Priority List:")
    for item in monitor.remediation_report():
        print(
            f"  [{item['priority']:6s}] {item['hostname']:22s} | {item['location']:35s} | "
            f"Missing: {item['missing_patches']} patches ({item['critical_missing']} critical)"
        )

    crit = monitor.critical_missing()
    if crit:
        print(f"\nCritical/Security Patches Missing:")
        for hostname, kbs in crit.items():
            print(f"  {hostname}: {kbs}")

    print("\nDone.")
