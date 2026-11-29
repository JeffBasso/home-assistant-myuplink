# ClimateMaster HVAC UI Specification

**Status:** Owner-approved visual baseline; this document is the source of truth for implementation and visual acceptance.  
**Scope:** ClimateMaster HVAC, Diagnostics and Domestic Hot Water Home Assistant pages.  
**Revision:** 2026-11-29

Use this specification together with the approved HVAC images in [design references](references/README.md). The images establish the visual language. The rules below define responsive behavior, controls, state, data provenance and acceptance.

## 1. Product structure

- Present HVAC, Diagnostics and Domestic Hot Water as coordinated pages of one ClimateMaster application.
- Use Home Assistant’s normal dashboard views and navigation. Keep the three existing native card-picker entries and visual editors.
- HVAC is one reusable climatemaster-hvac-card that changes its layout at responsive breakpoints. Desktop and phone share the same equipment/zone model, telemetry, service calls, pending state and safety gates.
- Equipment selection uses a configured Equipment Model. When more than one valid model is available, offer a compact selector; changing it selects another model, it does not edit membership. Membership remains under the integration’s existing user-confirmed Options Flow.
- Keep current backend coordinator, equipment-mode synchronization, entity identity, capability inventory and command safety behavior. The UI must not bypass or replace these paths.

## 2. Visual language

Use the supplied HVAC images as the visual reference for all three pages.

- Dark navy to near-black layered panels, with subtle depth and restrained gradients.
- Rounded equipment panels and controls; thin cool-gray borders; compact spacing; legible high-contrast text using the Home Assistant sans-serif/Roboto family.
- Use warm red for heating, cyan/blue for cooling, bright green for active/idle and available indicators, and neutral gray for Off, unknown, stale or unavailable data.
- Use tabular numerals for temperatures, humidity, percentages and telemetry. Keep labels short and aligned.
- Use circular indicators for equipment availability, zone power and system utilization. The utilization ring has a dark inner disc and a green arc only when a fresh native percentage is available.
- Avoid decorative values, icons or status colors that suggest telemetry the equipment did not report.

## 3. Responsive HVAC layout

### Desktop (701 px and wider)

- Use available card width efficiently. Render one compact horizontal row per zone with aligned columns for zone name and power, activity, current temperature, current humidity, temperature setpoint, humidity setpoint and mode where applicable.
- Do not use oversized thermostat cards or waste width with large gutters. Keep equipment Heat/Cool controls, fan status and utilization together in the equipment summary.
- Show the equipment name, online status and equipment selector in the header. Show the native card editor only through Home Assistant’s normal edit flow.
- Keep all five expected zones visible without horizontal scrolling at the approved desktop viewport (1720 × 1050).

### Tablet (701–1100 px)

- Retain aligned horizontal zone rows while tightening columns and gaps.
- Keep controls operable and text readable. If a value cannot fit safely, wrap its label or content; never introduce horizontal page scrolling.

### Phone (700 px and narrower)

- Use a dedicated portrait row layout, not a scaled-down desktop table and not a stack of large individual thermostat cards.
- Each compact row has zone name and its own power button at the left; current temperature and current relative humidity stacked vertically in the center; temperature setpoint controls on the first control line and humidity setpoint controls on the second.
- Keep power targets 40–44 px and setpoint buttons at least 40 px where space allows. At narrow widths, preserve the touch target before reducing decoration or label size.
- Fit the five Glen Ellyn zones in the 390 × 844 phone viewport when the Home Assistant shell permits. Allow normal vertical page scrolling when the shell reduces the usable area. Never require horizontal scrolling.
- Keep the equipment Heat/Cool controls, animated fan indicator and utilization ring compact and visible above the zone list. Retain the equipment selector when multiple models are configured.
- Zone names may wrap. Temperatures and humidity must remain separately labeled and must not overlap controls.

## 4. Controls and capability rules

- Equipment Heat and Cool buttons send the existing native climate.set_hvac_mode request through a fresh, mapped, supported zone and the existing backend synchronization path. Disable a button when no eligible source, fresh supported modes or Home Assistant service is available.
- An individual power ring changes only that zone between its supported operating mode and Off. Enabling an Off zone uses the current verified equipment Heat/Cool mode. Keep other zones’ Off states and setpoints independent.
- Temperature decrement/increment uses only fresh native supported_features, temperature target, step and bounds. Send one native climate.set_temperature service; do not optimistically change reported values.
- Fan selection appears only for a fresh native fan-mode feature and valid advertised options. Animate the fan only when a fresh native fan telemetry value confirms fan activity.
- Humidity setpoint decrement/increment appears as a real control only when Home Assistant advertises target-humidity support and supplies valid current target, range and step. Disable it while the zone is Off. If support or current mode makes an adjustment unverified, keep the placeholder disabled and do not dispatch a service.
- Every action is disabled for stale/unavailable/unknown zones, absent services, unsupported capabilities, invalid ranges, an unresolved pending command or a backend rejection. A failed request is visible and can be retried under the existing pending/acknowledgment rules.
- Keep user intent, pending delivery and equipment acknowledgment separate from reported telemetry. Do not add equipment-wide Off or infer a physical command source from state changes.

## 5. Operating-state rules

| State | Ring / status | Behavior |
| --- | --- | --- |
| Heating | Red | 2-second breathing activity pulse; fan rotates only when independently confirmed running. |
| Cooling | Cyan/blue | 2-second breathing activity pulse; fan rotates only when independently confirmed running. |
| Idle, enabled | Green | No heating/cooling pulse. Power ring indicates enabled/idle. |
| Off | Neutral gray | No activity pulse; power ring indicates Off. Per-zone targets remain independent. |
| Unavailable or stale | Neutral gray, subdued | Suppress stale readings and disable commands. Label unavailable/stale; do not imply the last mode is current. |

- Preserve unknown/unavailable separately from Idle and Off.
- Equipment health uses a green indicator only for fresh online state. Telemetry ages independently according to the model’s existing freshness rules.
- Display system utilization only from a fresh native percent measurement within 0–100. Otherwise show an unavailable marker, not an estimated value.
- Respect prefers-reduced-motion by disabling pulses and rotation.

## 6. Diagnostics page

- Reuse the dark panels, typography, rounded borders, availability indicators, status colors and spacing above.
- Group verified native readings by the existing functional categories (operation, compressor, geothermal loop, air delivery, DHW, energy and faults).
- Preserve native source device, measured timestamp and unit. Display missing or stale values as unavailable.
- Keep calculated loop differential visually distinct and labeled as calculated with the documented formula/provenance.
- Enable Home Assistant history only for a configured native sensor. Leave unmapped, unverified or unsupported readings unavailable; do not create faux measurements or efficiency calculations.

## 7. Domestic Hot Water page

- Reuse the shared page header, dark panels, rounded measurement blocks, typography and availability indicators.
- Show only mapped native water-heater state, temperature, target and operation values. Preserve the read-only boundary until shared target ownership and write semantics are verified.
- Distinguish heat-pump and electric/resistance operation only when the native source exposes that distinction. Never infer the source from a label or temperature trend.
- Disable unsupported controls. Do not fabricate a setpoint or operating state.

## 8. Authenticated visual acceptance

Capture the actual authenticated Home Assistant frontend with synthetic equipment and mocked writes at:

- Desktop: 1720 × 1050.
- Tablet: 1024 × 1180.
- Phone: 390 × 844.

Capture each of the three pages at all three sizes. HVAC evidence must visibly cover Heating, Cooling, Idle, Off and Unavailable in a five-zone equipment view, with all five rows visible on the phone where practical. Exercise the native card picker/editor and at least one mocked supported control.

Review horizontal overflow, clipped labels, overlapping buttons, untappable controls, unsupported writes, optimistic telemetry and traceable browser errors. Record any unclassified Home Assistant harness events separately; do not misattribute them to the application. Mark authenticated screenshots and automated results synthetic. They are not physical equipment acceptance. Owner visual acceptance is a required gate before finalizing the release candidate. Production install, live commands and release remain separate owner gates.

## 9. Approved source images

The owner-provided originals belong in docs/design/references/ and must retain their original bytes and filenames:

- Downstairs HVAC Zone Control Dashboard.png — desktop design.
- Neon HVAC Zone Control Dashboard.png — portrait phone design.

Do not substitute generated or re-created images for these approved references.
