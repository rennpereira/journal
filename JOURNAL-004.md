## JOURNAL-004 — The checker that never downgrades "exposed"

**Date:** 2026-12-23

**Focus:** a local, read-only inventory checker for Cisco ASA/FTD exposure

## What I built

On 2026-12-16 Cisco disclosed CVE-2026-131524, a CVSS 10.0 remote code execution flaw in the ASA/FTD VPN web server, already exploited in the wild. That news sent me to build this.

I built a small checker that never touches a device. It reads a fictional inventory — model, version, VPN on or off — and sorts each device into exposed, fixed, not exposed, or manual review.

The rule I cared about most: missing or invalid data never reads as "safe". It reads as "manual review". A checker that guesses is worse than no checker.

The first version had a quiet flaw. Two devices sharing the same ID both went to manual review — including fw-matriz-01, affected version, SSL VPN on. The report no longer said "exposed". It said "check later", because of a duplicated name. An audit caught it: a confirmed exposure does not get downgraded by a typo or a duplicate ID. Now fw-matriz-01 stays exposed, and the duplicate is what gets flagged.

On 2026-12-23 I checked Cisco's advisory: first fixed releases include ASA 9.20.4.49 and FTD 7.4.8. Some hotfixes with higher numbers remain affected, which is exactly why this checker never guesses from version order. 17 tests pass, including under python -O.

Code: https://github.com/rennpereira/edge-inventory-checker

## Errors and gaps

- No CLI or exit codes yet.
- Empty inventory only warns.
- Companion SSL VPN flaws not covered.
- The inventory is fictional; no real device is touched.

## What comes next

Cover the companion SSL VPN flaws.
