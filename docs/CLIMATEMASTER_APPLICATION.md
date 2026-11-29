# ClimateMaster application — development cards

**Candidate state:** development-only. The HVAC card provides individually targeted controls through native Home Assistant climate services; the DHW and diagnostics cards remain read-only. The cards do not call myUplink directly. Do not install into production before review and approval.

## Components

| Card type | Picker name | Configuration |
|---|---|---|
| `custom:climatemaster-hvac-card` | ClimateMaster HVAC | Select the Equipment Model sensor to populate zones dynamically. Choose standalone climate entities when an Equipment Model is unnecessary. |
| `custom:climatemaster-dhw-card` | ClimateMaster Domestic Hot Water | Select native `water_heater` entities. Only states provided by each entity are shown. No shared target behavior is assumed. |
| `custom:climatemaster-diagnostics-card` | ClimateMaster Diagnostics | Select the Equipment Model sensor. Optionally select native diagnostic sensors to enable Home Assistant More Info/history navigation. |

The integration registers the frontend module from `frontend.py`; the URL includes the candidate version to bust browser caches. The visual card editors are intended for use through Home Assistant's card picker. No mandatory YAML or blueprint import is required.

## Equipment model setup

1. Install the development package only into an isolated/test Home Assistant instance for initial review.
2. Configure the integration's Options Flow → equipment groups.
3. Choose the equipment's display name and the already discovered devices. These selections are local; the form uses cached coordinator data and does not make additional cloud calls.
4. Confirm zone-to-climate bindings only when the physical association is known. A binding may be left empty. The UI does not map by room name.
5. Save the options. The config entry reload listener re-creates entities from the in-memory coordinator data. Preserve currently deployed Template Climate entities during migration.
6. Add cards from the native picker and select the Equipment Model entity in the visual editor.

The model is idempotent for the same local group definition. A device assigned to exactly one group receives a Home Assistant parent-device link to that HVAC Equipment Device. A device assigned to conflicting groups gets no parent link until the conflict is resolved. Temporarily unavailable device identifiers are retained.

## Data behavior and limits

- Zone readings come from cached Smart Home Zones response objects. If a climate entity is explicitly bound, its current values and native `hvac_action` are used. Unbound zone activity remains unavailable rather than inferred.
- Fresh climate entities offer native per-zone mode controls. Temperature buttons require the target feature, valid bounds and a native step. The Equipment Model links integration-owned climates using exact registry identity, and explicit external bindings take precedence. The card keeps pending calls separate from observed state and offers retry after service failures or a confirmation timeout.
- System utilization appears only for fresh native point 960422 carrying percent units. The known native point is tagged percent if its API unit string is empty.
- The fan rotates only while fresh point 960433 reports a positive numeric speed. Reduced-motion preference disables animation.
- Loop differential is calculated entering water temperature minus leaving water temperature and labeled calculated.
- DHW card shows only the selected native Water Heater entities and is read-only. Shared setpoint propagation, command ownership and source switching are unverified.
- Diagnostics groups with no known cached native points say no cached data. Compressor, energy performance and fault point mappings remain incomplete.
- Shared Heat/Cool coordination runs in the native myUplink climate backend for uniquely associated, fresh groups whose writable zones are all integration-owned. Other Off zones and targets are preserved. Groups with external bindings require verified write ownership before shared requests are permitted. Fan and humidity actions use explicitly advertised Home Assistant capabilities. The myUplink zone platform does not advertise unverified fan or humidity writes.

## Synthetic browser demo

The fixtures under `demo/climatemaster_hvac.html` and `demo/climatemaster_diagnostics_dhw.html` are visibly labeled synthetic and contain no production identifiers. The HVAC fixture provides an in-memory mock climate-service function that only mutates sample state. The Actions job runs Playwright at desktop and portrait-mobile sizes for HVAC, diagnostics and DHW, then uploads `climatemaster-synthetic-screenshots`. The current workflow also asserts mode and setpoint interaction and viewport fit in Chromium. Demonstrations use simulated states. See the handoff for separate isolated Core and browser results.

## Validation and production gate

At implementation commit `d61e4a302beba19d088e2b348ae8ed0654973106`, the Python/frontend workflow passed 40 Python and 17 frontend tests, hassfest passed, and the screenshot workflow captured HVAC plus diagnostics/DHW desktop/mobile images. See [Python/frontend validation](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46299644764), [hassfest](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46299644820), and [synthetic screenshots](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46299644825). HACS validation failed only on repository administration metadata [run 46299644761](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46299644761). These exact source results do not imply live HA validation.

HACS validation currently fails because of repository topic/issues metadata, which requires an owner with repository administration privileges. This is separate from application tests. No repository administration setting was changed.

Production installation remains gated on exact-commit CI, code review, backup/rollback verification, and explicit approval for installation/restart. No physical equipment command is authorized by this development card documentation.

## Dashboard placement

Use the standard Home Assistant dashboard editor for storage-mode dashboards. To dedicate a dashboard to ClimateMaster, create it through **Settings → Dashboards**, open it, add a view, then choose the ClimateMaster cards from **Add card**. For an existing dashboard, edit the desired view and add the cards individually. Save after checking the preview. Select the Equipment Model for HVAC and diagnostics, or choose climate entities for a standalone HVAC card. Select native water heater entities for DHW. Existing cards and views stay in place when adding individual cards.

For a dashboard you manage in YAML, add only the desired card blocks to the appropriate view's card list. Replace the illustrative IDs using the editor or the entity registry.

```yaml
- type: custom:climatemaster-hvac-card
  equipment_entity: sensor.example_equipment_model
- type: custom:climatemaster-diagnostics-card
  equipment_entity: sensor.example_equipment_model
- type: custom:climatemaster-dhw-card
  entities:
    - water_heater.example
```

Confirm the card picker, entity selections and desktop/mobile behavior in an isolated dashboard before applying any production layout change. Use the same editor to remove only the new cards if needed.

## Visual design authority

Use [HVAC UI Specification](design/HVAC_UI_SPECIFICATION.md) as the source of truth for the shared application design, desktop and phone HVAC behavior, diagnostics/DHW presentation, state colors, capability-gated controls and visual acceptance. The HVAC reference images govern the design language for all three pages. The reusable HVAC card and all page controls continue to use the existing coordinator, native Home Assistant services, capability inventory, freshness and acknowledgment safety paths.
