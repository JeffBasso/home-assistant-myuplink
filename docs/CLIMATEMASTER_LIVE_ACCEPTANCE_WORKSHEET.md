# Glen Ellyn live equipment acceptance worksheets

Copy the tables to the owner's private staging record. Use sanitized aliases and source references in any public evidence. Every row starts **Not executed**. Physical writes, firmware changes and live access require separate approval.

## Equipment and thermostat membership

| Equipment | Verified API system and device identities | Manufacturer and model | Firmware and source | Confirmation evidence and reviewer | Status |
|---|---|---|---|---|---|
| Downstairs | | | | | Not executed |
| Upstairs | | | Firmware gate applies | | Not executed |

For each thermostat record stable device ID plus native zone ID, the source of association, firmware, supported modes and readable or writable parameters, current entity/unique IDs, any external climate binding and verified write owner. Do not use names, duplicate telemetry or co-occurrence in an account as membership evidence.

| Equipment | Zone slot | Native IDs and membership evidence | Firmware and capabilities | Existing HA binding and write owner | Status |
|---|---:|---|---|---|---|
| Downstairs | 1 | | | | Not executed |
| Downstairs | 2 | | | | Not executed |
| Downstairs | 3 | | | | Not executed |
| Downstairs | 4 | | | | Not executed |
| Downstairs | 5 | | | | Not executed |
| Upstairs | 1 | | | | Not executed |
| Upstairs | 2 | | | | Not executed |
| Upstairs | 3 | | | | Not executed |
| Upstairs | 4 | | | | Not executed |
| Upstairs | 5 | | | | Not executed |

| Scenario | Expected behavior | Evidence to capture after approval | Status |
|---|---|---|---|
| HA Heat/Cool from each supported native thermostat | Same-group active writable zones converge. Other Off zones, independent setpoints and the other equipment group stay unchanged. | Pre/post native modes, setpoints, request status, eventual telemetry and source timestamps. | Not executed |
| Individual Off | Only the initiating zone changes. | Compare both groups and zone targets. | Not executed |
| Equipment-level Off | No group-wide software Off command. Factory equipment retains its operating protections. | Confirm the native equipment Off interface and semantics before proposing any control. | Not executed |
| Physical iGate or myUplink app change | Observe state only while source, intent and command IDs are unavailable. | Record sanitized before/after responses, source metadata and timestamp ordering. Include conflicting changes. | Not executed |
| Partial, stale or conflicting result | No replay, rollback write or fan-out. Acknowledgment shows uncertainty, conflict or expiration. | Compare attempted targets with fresh confirmed telemetry while leaving setpoints unchanged. | Not executed |

## Domestic hot water

| Check | Evidence | Status |
|---|---|---|
| Native water heater and equipment owner | Stable native IDs, native entity and source point IDs. | Not executed |
| Target and supported operating modes | Writable flag, range/step or enum, owner, passive state, and read/write permissions. | Not executed |
| Shared target propagation | Observe both equipment groups and the water heater before/after a separately authorized command. Record the writing owner and actual propagation. | Not executed |
| Heat pump vs. electric heat | Record manufacturer definitions and corroborating native activity values. Mark ambiguous source unavailable. | Not executed |

## Diagnostics

| Measurement | Evidence to capture | Status |
|---|---|---|
| Operating mode, capacity and blower | Native source device, point ID, unit, timestamp, operating context and availability. | Not executed |
| Loop flow, entering/leaving temperature and pressure | Native source IDs, expected units and direction. Record both temperature timestamps and the separate calculated differential. | Not executed |
| Compressor, energy and faults | Obtain manufacturer/API evidence for point ownership, units and enumerations. Keep unmapped fields unavailable. | Not executed |
| Efficiency | Only evaluate after reliable paired thermal and electrical measurements are verified. | Not executed |
