"""
main.py — Rank Group Desktop Support Toolkit
Entry point demonstrating the full POC capability:
  1. Hardware fault tracking and escalation
  2. Windows patch compliance monitoring
"""

import sys

from hardware_support.asset_tracker import (
    HardwareFaultTracker,
    seed_demo_data,
)
from endpoint_ops.patch_monitor import (
    PatchComplianceMonitor,
    build_patch_catalogue,
    build_endpoint_fleet,
)

DIVIDER = "=" * 65


def run_hardware_module() -> None:
    print(DIVIDER)
    print("MODULE 1: HARDWARE FAULT TRACKER")
    print(DIVIDER)

    tracker = HardwareFaultTracker()
    seed_demo_data(tracker)

    report = tracker.summary_report()
    print(f"\n  Total faults logged : {report['total_faults']}")
    print(f"  Open                : {report['open']}")
    print(f"  Escalated           : {report['escalated']}")
    print(f"  Resolved            : {report['resolved']}")
    print(f"  SLA breaches        : {report['sla_breaches']}")
    print(f"  Pending escalation  : {report['escalation_pending']}")

    print(f"\n  Open Faults:")
    for f in tracker.open_faults():
        d = f.to_dict()
        flags = ""
        if d["needs_escalation"]: flags += " [ESCALATE]"
        if d["sla_breached"]:     flags += " [SLA BREACH]"
        print(f"    {d['fault_id']} | {d['severity']:8s} | {d['hostname']:18s} | {d['description'][:45]}{flags}")

    auto_escalated = tracker.process_escalations()
    if auto_escalated:
        print(f"\n  Auto-escalated: {', '.join(auto_escalated)}")


def run_patch_module() -> None:
    print(f"\n{DIVIDER}")
    print("MODULE 2: WINDOWS PATCH COMPLIANCE MONITOR")
    print(DIVIDER)

    monitor = PatchComplianceMonitor()
    for patch in build_patch_catalogue():
        monitor.register_patch(patch)
    for endpoint in build_endpoint_fleet():
        monitor.register_endpoint(endpoint)

    report = monitor.summary_report()
    print(f"\n  Endpoints monitored : {report['total_endpoints']}")
    print(f"  Compliant           : {report['compliant']}")
    print(f"  Non-compliant       : {report['non_compliant']}")
    print(f"  Failed patches      : {report['failed']}")
    print(f"  Compliance rate     : {report['compliance_rate_pct']}%")

    print(f"\n  Remediation Priorities:")
    for item in monitor.remediation_report():
        print(
            f"    [{item['priority']:6s}] {item['hostname']:18s} | "
            f"{item['missing_patches']} missing ({item['critical_missing']} critical) | "
            f"{item['location']}"
        )

    crit = monitor.critical_missing()
    if crit:
        print(f"\n  Critical/Security Gaps:")
        for hostname, kbs in crit.items():
            print(f"    {hostname}: {kbs}")


def main() -> int:
    print("\nRANK GROUP — DESKTOP SUPPORT TOOLKIT")
    print("Demonstrating 1st/2nd Line Support Workflows\n")
    run_hardware_module()
    run_patch_module()
    print(f"\n{DIVIDER}")
    print("All modules completed successfully.")
    print(DIVIDER)
    return 0


if __name__ == "__main__":
    sys.exit(main())
