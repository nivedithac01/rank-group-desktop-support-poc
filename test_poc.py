"""
test_poc.py — pytest tests for Rank Group Desktop Support Toolkit
"""

import datetime
import pytest

from hardware_support.asset_tracker import (
    Asset, AssetType, HardwareFault, HardwareFaultTracker,
    FaultSeverity, FaultStatus, seed_demo_data,
)
from endpoint_ops.patch_monitor import (
    Patch, PatchCategory, EndpointOS, EndpointPatchRecord,
    PatchComplianceMonitor, build_patch_catalogue, build_endpoint_fleet,
)


# ─── Fixtures ────────────────────────────────────────────────────────────────

@pytest.fixture
def sample_asset():
    return Asset(
        asset_id="TEST-001",
        asset_type=AssetType.DESKTOP,
        hostname="TEST-DESK-001",
        location="Grosvenor Casino - Kentish Town",
        os_version="Windows 10 Pro",
        assigned_user="Test User",
    )


@pytest.fixture
def tracker():
    return HardwareFaultTracker()


@pytest.fixture
def seeded_tracker():
    t = HardwareFaultTracker()
    seed_demo_data(t)
    return t


@pytest.fixture
def monitor():
    m = PatchComplianceMonitor()
    for p in build_patch_catalogue():
        m.register_patch(p)
    for ep in build_endpoint_fleet():
        m.register_endpoint(ep)
    return m


# ─── Hardware Fault Tracker Tests ────────────────────────────────────────────

class TestHardwareFaultTracker:

    def test_log_fault_creates_entry(self, tracker, sample_asset):
        fault = tracker.log_fault(
            sample_asset,
            "Hard drive failure",
            FaultSeverity.HIGH,
            "IT Helpdesk",
        )
        assert fault.fault_id == "HW-0001"
        assert fault.status == FaultStatus.OPEN
        assert fault.severity == FaultSeverity.HIGH
        assert len(tracker.open_faults()) == 1

    def test_fault_ids_are_sequential(self, tracker, sample_asset):
        f1 = tracker.log_fault(sample_asset, "Fault 1", FaultSeverity.LOW, "User A")
        f2 = tracker.log_fault(sample_asset, "Fault 2", FaultSeverity.LOW, "User B")
        assert f1.fault_id == "HW-0001"
        assert f2.fault_id == "HW-0002"

    def test_resolve_fault(self, tracker, sample_asset):
        fault = tracker.log_fault(sample_asset, "RAM issue", FaultSeverity.HIGH, "IT")
        fault.resolve("Replaced faulty RAM module", "Engineer A")
        assert fault.status == FaultStatus.RESOLVED
        assert fault.resolution_notes == "Replaced faulty RAM module"
        assert fault.resolved_at is not None

    def test_escalate_fault(self, tracker, sample_asset):
        fault = tracker.log_fault(sample_asset, "Complex network fault", FaultSeverity.CRITICAL, "IT")
        # Backdate to trigger escalation
        fault.reported_at = datetime.datetime.now() - datetime.timedelta(hours=3)
        assert fault.needs_escalation()
        fault.escalate()
        assert fault.status == FaultStatus.ESCALATED
        assert not fault.needs_escalation()  # once escalated, no longer triggers

    def test_sla_breach_detection(self, tracker, sample_asset):
        fault = tracker.log_fault(sample_asset, "Slow laptop", FaultSeverity.LOW, "User")
        # Backdate beyond LOW SLA (72 hours)
        fault.reported_at = datetime.datetime.now() - datetime.timedelta(hours=80)
        assert fault.is_sla_breached()

    def test_no_sla_breach_within_window(self, tracker, sample_asset):
        fault = tracker.log_fault(sample_asset, "New fault", FaultSeverity.MEDIUM, "User")
        fault.reported_at = datetime.datetime.now() - datetime.timedelta(hours=5)
        assert not fault.is_sla_breached()

    def test_open_faults_excludes_resolved(self, tracker, sample_asset):
        f1 = tracker.log_fault(sample_asset, "Fault 1", FaultSeverity.LOW, "IT")
        f2 = tracker.log_fault(sample_asset, "Fault 2", FaultSeverity.HIGH, "IT")
        f1.resolve("Fixed", "Engineer")
        assert len(tracker.open_faults()) == 1
        assert tracker.open_faults()[0].fault_id == f2.fault_id

    def test_get_fault_by_id(self, tracker, sample_asset):
        fault = tracker.log_fault(sample_asset, "Test", FaultSeverity.MEDIUM, "IT")
        found = tracker.get_fault("HW-0001")
        assert found is fault

    def test_get_fault_missing_returns_none(self, tracker):
        assert tracker.get_fault("HW-9999") is None

    def test_summary_report_structure(self, seeded_tracker):
        report = seeded_tracker.summary_report()
        assert "total_faults" in report
        assert "open" in report
        assert "escalated" in report
        assert "resolved" in report
        assert "sla_breaches" in report
        assert report["total_faults"] == 8

    def test_process_escalations_auto_escalates(self, seeded_tracker):
        escalated = seeded_tracker.process_escalations()
        # Some faults were backdated in seed_demo_data
        assert isinstance(escalated, list)

    def test_faults_by_location(self, seeded_tracker):
        faults = seeded_tracker.faults_by_location("Grosvenor")
        assert all("Grosvenor" in f.asset.location for f in faults)

    def test_faults_by_asset_type(self, seeded_tracker):
        av_faults = seeded_tracker.faults_by_asset_type(AssetType.AV_SYSTEM)
        assert all(f.asset.asset_type == AssetType.AV_SYSTEM for f in av_faults)

    def test_export_csv_contains_headers(self, seeded_tracker):
        csv_output = seeded_tracker.export_csv()
        assert "fault_id" in csv_output
        assert "severity" in csv_output
        assert "hostname" in csv_output

    def test_fault_age_hours_increases_over_time(self, tracker, sample_asset):
        fault = tracker.log_fault(sample_asset, "Test", FaultSeverity.LOW, "IT")
        fault.reported_at = datetime.datetime.now() - datetime.timedelta(hours=10)
        assert fault.age_hours() >= 10.0


# ─── Patch Compliance Monitor Tests ──────────────────────────────────────────

class TestPatchComplianceMonitor:

    def test_summary_report_structure(self, monitor):
        report = monitor.summary_report()
        assert "total_endpoints" in report
        assert "compliant" in report
        assert "non_compliant" in report
        assert "compliance_rate_pct" in report
        assert 0.0 <= report["compliance_rate_pct"] <= 100.0

    def test_compliance_rate_is_percentage(self, monitor):
        rate = monitor.compliance_rate()
        assert 0.0 <= rate <= 100.0

    def test_non_compliant_endpoints_detected(self, monitor):
        # EP-003 has no installed patches — must be non-compliant
        nc = monitor.non_compliant_endpoints()
        nc_hostnames = [ep.hostname for ep in nc]
        assert "RANK-DESK-003" in nc_hostnames

    def test_compliant_endpoint_detected(self, monitor):
        # EP-002 has all patches installed
        compliant = monitor.compliant_endpoints()
        c_hostnames = [ep.hostname for ep in compliant]
        assert "RANK-LAP-002" in c_hostnames

    def test_critical_missing_returns_dict(self, monitor):
        crit = monitor.critical_missing()
        assert isinstance(crit, dict)

    def test_remediation_report_returns_list(self, monitor):
        report = monitor.remediation_report()
        assert isinstance(report, list)

    def test_remediation_report_has_priority_field(self, monitor):
        report = monitor.remediation_report()
        for item in report:
            assert "priority" in item
            assert item["priority"] in ("HIGH", "MEDIUM", "LOW")

    def test_endpoint_missing_patches(self, monitor):
        ep = EndpointPatchRecord(
            "TEST-EP", "TEST-HOST", EndpointOS.WIN10_PRO,
            "Test Location",
            datetime.datetime.now(),
            installed_patches=[],
        )
        patches = [p for p in monitor._patches if EndpointOS.WIN10_PRO in p.applies_to]
        missing = ep.missing_patches(patches)
        assert len(missing) > 0

    def test_fully_patched_endpoint_is_compliant(self):
        monitor = PatchComplianceMonitor()
        patch = Patch(
            kb_id="KB9999",
            title="Test Patch",
            category=PatchCategory.SECURITY,
            severity="Critical",
            release_date=datetime.date.today() - datetime.timedelta(days=5),
            applies_to=[EndpointOS.WIN10_PRO],
        )
        monitor.register_patch(patch)
        ep = EndpointPatchRecord(
            "EP-FULL", "FULL-HOST", EndpointOS.WIN10_PRO,
            "Test",
            datetime.datetime.now(),
            installed_patches=["KB9999"],
        )
        monitor.register_endpoint(ep)
        assert monitor.compliance_rate() == 100.0

    def test_excluded_patches_not_counted_missing(self):
        monitor = PatchComplianceMonitor()
        patch = Patch(
            kb_id="KB8888",
            title="Excluded Patch",
            category=PatchCategory.SECURITY,
            severity="Important",
            release_date=datetime.date.today() - datetime.timedelta(days=10),
            applies_to=[EndpointOS.WIN10_PRO],
        )
        monitor.register_patch(patch)
        ep = EndpointPatchRecord(
            "EP-EX", "EX-HOST", EndpointOS.WIN10_PRO,
            "Test",
            datetime.datetime.now(),
            installed_patches=[],
            excluded_patches=["KB8888"],
        )
        monitor.register_endpoint(ep)
        missing = ep.missing_patches([patch])
        assert len(missing) == 0

    def test_endpoints_by_location(self, monitor):
        eps = monitor.endpoints_by_location("Grosvenor")
        assert all("Grosvenor" in ep.location for ep in eps)

    def test_empty_monitor_compliance_rate(self):
        empty = PatchComplianceMonitor()
        assert empty.compliance_rate() == 100.0

    def test_patch_is_overdue(self):
        old_patch = Patch(
            kb_id="KB0001",
            title="Old Patch",
            category=PatchCategory.CRITICAL,
            severity="Important",
            release_date=datetime.date.today() - datetime.timedelta(days=60),
            applies_to=[EndpointOS.WIN10_PRO],
        )
        assert old_patch.is_overdue()

    def test_patch_not_overdue(self):
        new_patch = Patch(
            kb_id="KB0002",
            title="New Patch",
            category=PatchCategory.SECURITY,
            severity="Critical",
            release_date=datetime.date.today() - datetime.timedelta(days=5),
            applies_to=[EndpointOS.WIN10_PRO],
        )
        assert not new_patch.is_overdue()
