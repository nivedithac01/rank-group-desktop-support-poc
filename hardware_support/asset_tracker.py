"""
hardware_support/asset_tracker.py
Hardware fault tracking and escalation system for a gaming/entertainment venue environment.
Simulates 1st/2nd line desktop support workflows for The Rank Group IT team.
"""

from __future__ import annotations
import csv
import datetime
import io
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional


class FaultSeverity(Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"


class FaultStatus(Enum):
    OPEN = "Open"
    IN_PROGRESS = "In Progress"
    ESCALATED = "Escalated"
    RESOLVED = "Resolved"
    CLOSED = "Closed"


class AssetType(Enum):
    DESKTOP = "Desktop"
    LAPTOP = "Laptop"
    PRINTER = "Printer"
    MOBILE = "Mobile Device"
    AV_SYSTEM = "AV System"
    NETWORK_DEVICE = "Network Device"
    PERIPHERAL = "Peripheral"
    SERVER = "Server"


ESCALATION_THRESHOLDS = {
    FaultSeverity.CRITICAL: 1,   # hours before escalation
    FaultSeverity.HIGH: 4,
    FaultSeverity.MEDIUM: 8,
    FaultSeverity.LOW: 24,
}

SLA_TARGETS_HOURS = {
    FaultSeverity.CRITICAL: 2,
    FaultSeverity.HIGH: 8,
    FaultSeverity.MEDIUM: 24,
    FaultSeverity.LOW: 72,
}


@dataclass
class Asset:
    asset_id: str
    asset_type: AssetType
    hostname: str
    location: str          # e.g. "Grosvenor Casino - Kentish Town", "Mecca Bingo - Manchester"
    os_version: str
    assigned_user: Optional[str] = None
    serial_number: Optional[str] = None
    purchase_date: Optional[str] = None
    warranty_expiry: Optional[str] = None


@dataclass
class HardwareFault:
    fault_id: str
    asset: Asset
    description: str
    severity: FaultSeverity
    reported_by: str
    reported_at: datetime.datetime = field(default_factory=datetime.datetime.now)
    status: FaultStatus = FaultStatus.OPEN
    assigned_engineer: Optional[str] = None
    resolution_notes: Optional[str] = None
    resolved_at: Optional[datetime.datetime] = None

    def age_hours(self) -> float:
        """Return hours since fault was reported."""
        end = self.resolved_at or datetime.datetime.now()
        delta = end - self.reported_at
        return delta.total_seconds() / 3600

    def is_sla_breached(self) -> bool:
        """True if fault has exceeded its SLA target."""
        if self.status in (FaultStatus.RESOLVED, FaultStatus.CLOSED):
            return self.age_hours() > SLA_TARGETS_HOURS[self.severity]
        return self.age_hours() > SLA_TARGETS_HOURS[self.severity]

    def needs_escalation(self) -> bool:
        """True if fault should be escalated to 3rd line."""
        if self.status == FaultStatus.ESCALATED:
            return False
        return self.age_hours() > ESCALATION_THRESHOLDS[self.severity]

    def resolve(self, notes: str, engineer: str) -> None:
        self.resolution_notes = notes
        self.assigned_engineer = engineer
        self.resolved_at = datetime.datetime.now()
        self.status = FaultStatus.RESOLVED

    def escalate(self) -> None:
        self.status = FaultStatus.ESCALATED

    def to_dict(self) -> dict:
        return {
            "fault_id": self.fault_id,
            "asset_id": self.asset.asset_id,
            "asset_type": self.asset.asset_type.value,
            "hostname": self.asset.hostname,
            "location": self.asset.location,
            "description": self.description,
            "severity": self.severity.value,
            "status": self.status.value,
            "reported_by": self.reported_by,
            "reported_at": self.reported_at.isoformat(),
            "assigned_engineer": self.assigned_engineer or "",
            "age_hours": round(self.age_hours(), 2),
            "sla_breached": self.is_sla_breached(),
            "needs_escalation": self.needs_escalation(),
            "resolution_notes": self.resolution_notes or "",
        }


class HardwareFaultTracker:
    """
    Central hardware fault registry for a multi-venue gaming/entertainment operator.
    Supports 1st/2nd line triage, escalation management, and SLA compliance reporting.
    """

    def __init__(self) -> None:
        self._faults: List[HardwareFault] = []
        self._counter = 1

    def _next_id(self) -> str:
        fid = f"HW-{self._counter:04d}"
        self._counter += 1
        return fid

    def log_fault(
        self,
        asset: Asset,
        description: str,
        severity: FaultSeverity,
        reported_by: str,
    ) -> HardwareFault:
        """Register a new hardware fault."""
        fault = HardwareFault(
            fault_id=self._next_id(),
            asset=asset,
            description=description,
            severity=severity,
            reported_by=reported_by,
        )
        self._faults.append(fault)
        return fault

    def get_fault(self, fault_id: str) -> Optional[HardwareFault]:
        return next((f for f in self._faults if f.fault_id == fault_id), None)

    def open_faults(self) -> List[HardwareFault]:
        return [f for f in self._faults if f.status not in (FaultStatus.RESOLVED, FaultStatus.CLOSED)]

    def escalation_candidates(self) -> List[HardwareFault]:
        return [f for f in self.open_faults() if f.needs_escalation()]

    def sla_breaches(self) -> List[HardwareFault]:
        return [f for f in self._faults if f.is_sla_breached()]

    def faults_by_location(self, location: str) -> List[HardwareFault]:
        return [f for f in self._faults if location.lower() in f.asset.location.lower()]

    def faults_by_asset_type(self, asset_type: AssetType) -> List[HardwareFault]:
        return [f for f in self._faults if f.asset.asset_type == asset_type]

    def summary_report(self) -> dict:
        total = len(self._faults)
        open_count = len(self.open_faults())
        escalated = len([f for f in self._faults if f.status == FaultStatus.ESCALATED])
        resolved = len([f for f in self._faults if f.status == FaultStatus.RESOLVED])
        sla_breaches = len(self.sla_breaches())
        return {
            "total_faults": total,
            "open": open_count,
            "escalated": escalated,
            "resolved": resolved,
            "sla_breaches": sla_breaches,
            "escalation_pending": len(self.escalation_candidates()),
        }

    def export_csv(self) -> str:
        """Export all faults as CSV string."""
        if not self._faults:
            return ""
        output = io.StringIO()
        fieldnames = list(self._faults[0].to_dict().keys())
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        for f in self._faults:
            writer.writerow(f.to_dict())
        return output.getvalue()

    def process_escalations(self) -> List[str]:
        """Auto-escalate faults that exceed their escalation threshold. Returns list of escalated fault IDs."""
        escalated_ids = []
        for fault in self.open_faults():
            if fault.needs_escalation():
                fault.escalate()
                escalated_ids.append(fault.fault_id)
        return escalated_ids


def seed_demo_data(tracker: HardwareFaultTracker) -> None:
    """Populate tracker with representative gaming venue hardware faults."""
    assets = [
        Asset("ASSET-001", AssetType.DESKTOP,    "RANK-DESK-001", "Grosvenor Casino - Kentish Town", "Windows 10 Pro",  "J. Smith",   "SN-AA001"),
        Asset("ASSET-002", AssetType.LAPTOP,     "RANK-LAP-002",  "Mecca Bingo - Manchester",         "Windows 11 Pro",  "A. Patel",   "SN-BB002"),
        Asset("ASSET-003", AssetType.PRINTER,    "RANK-PRN-003",  "Grosvenor Casino - Glasgow",       "N/A",             None,         "SN-CC003"),
        Asset("ASSET-004", AssetType.AV_SYSTEM,  "RANK-AV-004",   "Mecca Bingo - Birmingham",         "N/A",             None,         "SN-DD004"),
        Asset("ASSET-005", AssetType.MOBILE,     "RANK-MOB-005",  "Rank Interactive - London HQ",     "iOS 17",          "M. Jones",   "SN-EE005"),
        Asset("ASSET-006", AssetType.NETWORK_DEVICE, "RANK-SW-006", "Grosvenor Casino - Kentish Town", "Cisco IOS",     None,         "SN-FF006"),
        Asset("ASSET-007", AssetType.DESKTOP,    "RANK-DESK-007", "Mecca Bingo - Leeds",              "Windows 10 Pro",  "C. Brown",   "SN-GG007"),
        Asset("ASSET-008", AssetType.LAPTOP,     "RANK-LAP-008",  "Rank Interactive - London HQ",     "Windows 11 Pro",  "D. Wilson",  "SN-HH008"),
    ]

    now = datetime.datetime.now()

    faults_data = [
        (assets[0], "Desktop fails to POST — black screen on boot, suspect faulty RAM", FaultSeverity.HIGH, "IT Helpdesk"),
        (assets[1], "Laptop keyboard unresponsive intermittently, possible driver issue", FaultSeverity.MEDIUM, "A. Patel"),
        (assets[2], "Printer offline — paper jam cleared but still not accepting print jobs", FaultSeverity.MEDIUM, "IT Helpdesk"),
        (assets[3], "AV system projector not displaying input from HDMI 2 — meeting room blocked", FaultSeverity.HIGH, "M. Jones"),
        (assets[4], "Mobile device unable to connect to corporate WiFi (Cisco Meraki SSID)", FaultSeverity.LOW, "M. Jones"),
        (assets[5], "Network switch port 12 showing amber — possible STP loop or bad cable", FaultSeverity.CRITICAL, "IT Helpdesk"),
        (assets[6], "Windows update KB5034441 stuck at 99% — endpoint not compliant", FaultSeverity.MEDIUM, "IT Helpdesk"),
        (assets[7], "Sophos Central agent not communicating — endpoint security gap", FaultSeverity.HIGH, "D. Wilson"),
    ]

    for i, (asset, desc, sev, reporter) in enumerate(faults_data):
        fault = tracker.log_fault(asset, desc, sev, reporter)
        # Backdate some faults to simulate aging
        if i in (0, 3, 5):
            fault.reported_at = now - datetime.timedelta(hours=6)
        elif i in (2, 6):
            fault.reported_at = now - datetime.timedelta(hours=30)


if __name__ == "__main__":
    tracker = HardwareFaultTracker()
    seed_demo_data(tracker)

    print("=" * 60)
    print("RANK GROUP — HARDWARE FAULT TRACKER")
    print("=" * 60)

    report = tracker.summary_report()
    print(f"\nSummary:")
    for k, v in report.items():
        print(f"  {k}: {v}")

    print(f"\nOpen Faults ({len(tracker.open_faults())}):")
    for f in tracker.open_faults():
        d = f.to_dict()
        flag = " [!ESCALATE]" if d["needs_escalation"] else ""
        sla  = " [SLA BREACH]" if d["sla_breached"] else ""
        print(f"  {d['fault_id']} | {d['severity']:8s} | {d['status']:12s} | {d['hostname']:20s} | {d['description'][:50]}{flag}{sla}")

    escalated = tracker.process_escalations()
    if escalated:
        print(f"\nAuto-escalated {len(escalated)} fault(s): {', '.join(escalated)}")

    print("\nDone.")
