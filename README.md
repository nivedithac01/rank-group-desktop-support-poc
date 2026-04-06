# Rank Group Desktop Support Toolkit

A Python toolkit demonstrating 1st/2nd line desktop support operations for a gaming and entertainment company — built as a proof-of-concept for a Desktop Support Engineer role at **The Rank Group** (Mecca Bingo, Grosvenor Casinos, Rank Interactive).

## What It Demonstrates

| Skill | Module |
|---|---|
| Hardware fault tracking and escalation management | `hardware_support/asset_tracker.py` |
| Windows patch compliance monitoring (SCCM/MDT-style) | `endpoint_ops/patch_monitor.py` |
| SLA management and breach detection | Both modules |
| Multi-venue IT estate management | Both modules |
| 1st/2nd line incident workflows | `hardware_support/asset_tracker.py` |
| Endpoint security posture (Sophos Central / patch gaps) | `endpoint_ops/patch_monitor.py` |

## Project Structure

```
rank-group-desktop-support-poc/
├── hardware_support/
│   ├── __init__.py
│   └── asset_tracker.py      # Hardware fault tracking + escalation system
├── endpoint_ops/
│   ├── __init__.py
│   └── patch_monitor.py      # Windows patch compliance monitoring
├── main.py                   # Entry point — runs all modules
├── test_poc.py               # pytest test suite (28 tests)
├── requirements.txt
└── README.md
```

## Key Features

### Hardware Fault Tracker (`hardware_support/asset_tracker.py`)
- Log hardware faults across Grosvenor Casino, Mecca Bingo, and HQ venues
- Severity levels: Critical, High, Medium, Low with SLA targets
- Auto-escalation engine: flags faults exceeding escalation thresholds
- Fault lifecycle: Open → In Progress → Escalated → Resolved → Closed
- CSV export for IT Manager reporting
- Multi-asset support: desktops, laptops, AV systems, mobile devices, network devices

### Patch Compliance Monitor (`endpoint_ops/patch_monitor.py`)
- Tracks Windows 10, Windows 11, and Windows Server patch compliance
- Identifies missing security and critical patches per endpoint
- Compliance rate calculation across the estate
- Remediation priority list sorted by severity
- Supports excluded patches (pre-approved deferrals)

## Running the Toolkit

```bash
# Install dependencies
pip install -r requirements.txt

# Run full demo
python main.py

# Run tests
pytest test_poc.py -v
```

## Sample Output

```
RANK GROUP — DESKTOP SUPPORT TOOLKIT
Demonstrating 1st/2nd Line Support Workflows

=================================================================
MODULE 1: HARDWARE FAULT TRACKER
=================================================================

  Total faults logged : 8
  Open                : 8
  SLA breaches        : 3
  Pending escalation  : 2

  Open Faults:
    HW-0001 | High     | RANK-DESK-001      | Desktop fails to POST — black screen...  [ESCALATE]
    HW-0004 | High     | RANK-AV-004        | AV system projector not displaying...    [ESCALATE]
    HW-0006 | Critical | RANK-SW-006        | Network switch port 12 amber...

=================================================================
MODULE 2: WINDOWS PATCH COMPLIANCE MONITOR
=================================================================

  Endpoints monitored : 6
  Compliant           : 2
  Non-compliant       : 4
  Compliance rate     : 33.3%
```

## Technology Alignment

This toolkit aligns directly with The Rank Group Desktop Support Engineer requirements:

- **Windows 10/11 & Server support** — endpoint models cover full Windows estate
- **Active Directory / O365** — user lifecycle referenced in fault context
- **Group Policy / DNS / DHCP** — network fault categories included
- **SCCM / MDT / WDS** — patch monitoring mirrors SCCM compliance reporting
- **Sophos Central** — endpoint security gap detection in patch module
- **Cisco Meraki / VPN** — network device asset types and WiFi fault categories
- **AV systems** — AV_SYSTEM asset type with meeting room fault tracking
- **Mobile devices** — iOS/Android support represented in asset types
- **SLA management** — per-severity SLA targets with breach detection
- **IT documentation** — CSV export and structured reporting throughout
