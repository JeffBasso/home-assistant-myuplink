import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";
import test from "node:test";

const source = readFileSync(
  new URL("../../custom_components/myuplink/frontend/climatemaster_hvac_card.js", import.meta.url),
  "utf8"
);
function loadCard() {
  const definitions = new Map();
  const customCards = [];
  class Element {
    attachShadow() { this.shadowRoot = { innerHTML: "", querySelectorAll: () => [] }; return this.shadowRoot; }
  }
  const context = vm.createContext({
    HTMLElement: Element,
    customElements: { get: (name) => definitions.get(name), define: (name, klass) => definitions.set(name, klass) },
    window: { customCards },
    Date, Number, String, Math,
    document: { createElement: (tag) => ({ tagName: tag }) },
  });
  vm.runInContext(source, context, { filename: "climatemaster_hvac_card.js" });
  return { Card: definitions.get("climatemaster-hvac-card"), Diagnostics: definitions.get("climatemaster-diagnostics-card"), customCards };
}
const five = ["climate.synthetic_zone_1", "climate.synthetic_zone_2", "climate.synthetic_zone_3",
  "climate.synthetic_zone_4", "climate.synthetic_zone_5"];
const fresh = new Date().toISOString();
const climate = (id, temperature, humidity, target, action = "idle", stamp = fresh) => ({
  entity_id: id, state: "heat", last_updated: stamp, last_reported: stamp,
  attributes: { friendly_name: id.split(".").at(-1), current_temperature: temperature,
    current_humidity: humidity, temperature: target, temperature_unit: "°F", hvac_action: action, supported_features: 1,
    target_temp_step: 0.5, min_temp: 50, max_temp: 90, hvac_modes: ["off", "heat", "cool"] },
});
const modelState = (zones, measurements = {}) => ({
  state: "online", last_reported: fresh,
  attributes: { equipment_name: "Downstairs HVAC", zones, measurements },
});

test("registers one native card picker item and visual editor", () => {
  const { Card, customCards } = loadCard();
  assert.equal(typeof Card.getConfigElement, "function");
  assert.equal(customCards.filter((item) => item.type === "climatemaster-hvac-card").length, 1);
});

test("renders five selected climate states with native per-zone controls", () => {
  const { Card } = loadCard();
  const card = new Card();
  card.setConfig({ name: "Downstairs HVAC", zones: five });
  card.hass = { states: Object.fromEntries(five.map((id, index) =>
    [id, climate(id, 68 + index, 40 + index, 70 + index, index === 0 ? "heating" : "idle")])) };
  const html = card.shadowRoot.innerHTML;
  for (const id of five) assert.ok(html.includes(id.split(".").at(-1)));
  assert.match(html, /68°F/);
  assert.match(html, /Heating/);
  assert.match(html, /class="zone-action power(?: pulse)?"/);
  assert.match(html, /class="zone-action power pulse"/);
  assert.match(html, /class="zone-action adjust"/);
  assert.match(html, /Controls use each mapped Home Assistant thermostat/);
  assert.doesNotMatch(source, /fetch\s*\(/);
});

test("discovers all zones and native telemetry from the Equipment Model", () => {
  const { Card } = loadCard();
  const card = new Card();
  const zoneRecords = five.map((entity, index) => ({
    key: `synthetic-device:${index + 1}`, name: `Zone ${index + 1}`,
    climate_entity_id: entity, available: true, mode: "heat", temperature: 68 + index,
    humidity: 40 + index, heating_setpoint: 70 + index, cooling_setpoint: 75 + index,
    setpoint: 70 + index, temperature_unit: "°F",
  }));
  card.setConfig({ equipment_entity: "sensor.synthetic_equipment_model" });
  card.hass = { states: {
    "sensor.synthetic_equipment_model": modelState(zoneRecords, {
      "960130": { value: "Heat", unit: "", fresh: true },
      "960422": { value: 42, unit: "%", fresh: true },
      "960433": { value: 800, unit: "rpm", fresh: true },
    }),
    ...Object.fromEntries(five.map((id, index) =>
      [id, climate(id, 68 + index, 40 + index, 70 + index, index === 0 ? "heating" : "idle")])),
  }};
  const html = card.shadowRoot.innerHTML;
  for (let i = 1; i <= 5; i++) assert.ok(html.includes(`Zone ${i}`));
  assert.match(html, /42%/);
  assert.match(html, /800 rpm/);
  assert.match(html, /class="fan-spin"/);
  assert.match(html, /68°F/);
  assert.match(html, /Heating/);
  assert.match(html, /Downstairs HVAC/);
});

test("uses cached zone readings when no climate entity is bound and does not infer activity", () => {
  const { Card } = loadCard();
  const card = new Card();
  card.setConfig({ equipment_entity: "sensor.synthetic_equipment_model" });
  card.hass = { states: {
    "sensor.synthetic_equipment_model": modelState([{
      key: "synthetic-device:1", name: "Synthetic Room", climate_entity_id: null,
      available: true, mode: "heat", temperature: 69, humidity: 41,
      setpoint: 71, heating_setpoint: 71, cooling_setpoint: 75,
      temperature_unit: "°F",
    }], {}),
  }};
  const html = card.shadowRoot.innerHTML;
  assert.match(html, /69°F/);
  assert.match(html, /41%/);
  assert.match(html, /71°F/);
  assert.match(html, /Activity unavailable/);
  assert.doesNotMatch(html, /class="fan-spin"/);
  assert.doesNotMatch(html, /class="zone heat"/);
});

test("marks stale climate data and suppresses readings and animation", () => {
  const { Card } = loadCard();
  const card = new Card();
  card.setConfig({ zones: [five[0]] });
  card.hass = { states: { [five[0]]: climate(five[0], 71, 44, 72, "heating", "2020-01-01T00:00:00.000Z") } };
  const html = card.shadowRoot.innerHTML;
  assert.match(html, /Stale or unavailable/);
  assert.match(html, /class="zone unavailable muted"/);
  assert.doesNotMatch(html, /class="zone heat"/);
  assert.match(html, /<b>—<\/b>/);
});

test("hides capacity unless a fresh native percentage is available", () => {
  const { Card } = loadCard();
  const card = new Card();
  card.setConfig({ equipment_entity: "sensor.synthetic_equipment_model" });
  card.hass = { states: { "sensor.synthetic_equipment_model": modelState([], {
    "960422": { value: 42, unit: "rpm", fresh: true },
  }) }};
  assert.doesNotMatch(card.shadowRoot.innerHTML, /42%/);
});

test("does not show active heating for an Off climate zone", () => {
  const { Card } = loadCard();
  const card = new Card();
  card.setConfig({ zones: [five[0]] });
  card.hass = { states: { [five[0]]: { ...climate(five[0], 71, 44, 72, "heating"), state: "off" } } };
  const html = card.shadowRoot.innerHTML;
  assert.match(html, /class="zone\s/);
  assert.doesNotMatch(html, /class="zone heat"/);
});


test("restores the approved responsive layout and common dark application theme", () => {
  const { Card } = loadCard();
  const styles = Card.styles;
  for (const required of [
    "grid-template-columns:minmax(115px,1.35fr)", ".current-stack,.controls-stack{display:contents}",
    "@container (max-width:760px)", "grid-template-columns:repeat(2,minmax(0,1fr))",
    ".adjust{width:44px;height:44px", "cm-pulse 2s", "cm-fan-spin 2s",
  ]) assert.ok(styles.includes(required), required);
  assert.doesNotMatch(styles, /overflow-x:\\s*auto/);
});

test("renders explicit operating-state rings for heat, cool, idle, off, and unavailable", () => {
  const { Card } = loadCard();
  const card = new Card();
  const ids = five.slice(0, 5);
  card.setConfig({ zones: ids });
  const states = ids.map((id, index) => {
    const state = climate(id, 68 + index, 40 + index, 70 + index,
      ["heating", "cooling", "idle", "off", "idle"][index]);
    if (index === 3) state.state = "off";
    if (index === 4) state.state = "unavailable";
    return [id, state];
  });
  card.hass = { states: Object.fromEntries(states) };
  const html = card.shadowRoot.innerHTML;
  for (const state of ["heat", "cool", "idle", "off", "unavailable"]) {
    assert.match(html, new RegExp(`class="zone ${state}`));
  }
});

test("humidity target steppers follow advertised support and disable while Off", async () => {
  const { Card } = loadCard();
  const card = new Card();
  const id = five[0];
  const calls = [];
  const state = climate(id, 70, 42, 71);
  Object.assign(state.attributes, {
    supported_features: 13, humidity: 45, min_humidity: 30, max_humidity: 65,
    target_humidity_step: 5,
  });
  card.setConfig({ zones: [id] });
  const hass = { states: { [id]: state }, callService: async (...args) => calls.push(args) };
  card.hass = hass;
  assert.match(card.shadowRoot.innerHTML, /data-action="humidity-up"/);
  assert.equal(await card._adjustHumidity(id, 1), true);
  assert.deepEqual(calls[0].slice(0, 2), ["climate", "set_humidity"]);
  assert.equal(calls[0][2].humidity, 50);
  state.state = "off";
  state.attributes.humidity = 50;
  state.last_updated = new Date().toISOString();
  card._pending.clear();
  card.hass = hass;
  assert.match(card.shadowRoot.innerHTML, /class="zone-action adjust"[^>]*data-action="humidity-up"[^>]*disabled/);
  assert.equal(await card._adjustHumidity(id, 1), false);
  assert.equal(calls.length, 1);
});

test("registers shared diagnostics and domestic hot water card picker components", () => {
  const { customCards } = loadCard();
  assert.ok(customCards.some((item) => item.type === "climatemaster-diagnostics-card"));
  assert.ok(customCards.some((item) => item.type === "climatemaster-dhw-card"));
});

test("diagnostics card shows native provenance and only enables configured history links", () => {
  const { Card: HvacCard } = loadCard();
  const definitions = new Map();
  const customCards = [];
  class Element {
    attachShadow() { this.shadowRoot = { innerHTML: "", querySelectorAll: () => [] }; return this.shadowRoot; }
  }
  const context = vm.createContext({
    HTMLElement: Element,
    customElements: { get: (name) => definitions.get(name), define: (name, klass) => definitions.set(name, klass) },
    window: { customCards }, Date, Number, String, Math,
    document: { createElement: (tag) => ({ tagName: tag }) },
  });
  vm.runInContext(source, context);
  const Diagnostics = definitions.get("climatemaster-diagnostics-card");
  const card = new Diagnostics();
  card.setConfig({ equipment_entity: "sensor.synthetic_model" });
  card.hass = { states: { "sensor.synthetic_model": {
    state: "online", last_reported: fresh,
    attributes: { measurements: {
      "960422": { value: 42, unit: "%", native: true, fresh: true,
        source_device_id: "synthetic-device", measured_at: "2026-11-29T12:00:00Z" },
      "960445": { value: 18.5, unit: "°F", native: true, fresh: false },
    }},
  }}};
  assert.match(card.shadowRoot.innerHTML, /Native unit capacity/);
  assert.match(card.shadowRoot.innerHTML, /42 %/);
  assert.match(card.shadowRoot.innerHTML, /Device synthetic-device · Measured 2026-11-29T12:00:00Z/);
  assert.match(card.shadowRoot.innerHTML, /class="metric " data-id="960422"[^>]*disabled/);
  assert.match(card.shadowRoot.innerHTML, /Entering water temperature/);
  assert.match(card.shadowRoot.innerHTML, /Stale \/ unavailable/);
});

test("diagnostics history tiles are enabled only for configured native sensors", () => {
  const { Diagnostics } = loadCard();
  const card = new Diagnostics();
  card.setConfig({ equipment_entity: "sensor.equipment", history_entities: ["sensor.capacity"] });
  const state = modelState([], { "960422": { value: 42, unit: "%", native: true, fresh: true } });
  card.hass = { states: {
    "sensor.equipment": state,
    "sensor.capacity": { attributes: { parameter_id: 960422 } },
  }};
  assert.equal(card._historyEntityForParameter("960422"), "sensor.capacity");
  assert.match(card.shadowRoot.innerHTML, /class="metric " data-id="960422"[^>]*aria-label="Native unit capacity: 42"(?![^>]*disabled)/);
});

test("domestic hot water card renders native states responsively and remains read-only", () => {
  const definitions = new Map();
  class Element { attachShadow() { this.shadowRoot = { innerHTML: "", querySelectorAll: () => [] }; return this.shadowRoot; } }
  const context = vm.createContext({
    HTMLElement: Element,
    customElements: { get: (name) => definitions.get(name), define: (name, klass) => definitions.set(name, klass) },
    window: { customCards: [] }, Date, Number, String, Math,
    document: { createElement: (tag) => ({ tagName: tag }) },
  });
  vm.runInContext(source, context);
  const Card = definitions.get("climatemaster-dhw-card");
  const card = new Card();
  card.setConfig({ entities: ["water_heater.synthetic_tank"] });
  card.hass = { states: { "water_heater.synthetic_tank": {
    state: "eco", last_reported: fresh,
    attributes: { friendly_name: "Synthetic DHW", current_temperature: 118,
      target_temperature: 125, temperature_unit: "°F", current_operation: "heat_pump" },
  }}};
  assert.match(card.shadowRoot.innerHTML, /Synthetic DHW/);
  assert.match(card.shadowRoot.innerHTML, /118°F/);
  assert.match(card.shadowRoot.innerHTML, /125°F/);
  assert.match(card.shadowRoot.innerHTML, /Read only/);
});

test("DHW card treats future-dated telemetry as stale", () => {
  const definitions = new Map();
  class Element { attachShadow() { this.shadowRoot = { innerHTML: "", querySelectorAll: () => [] }; return this.shadowRoot; } }
  const context = vm.createContext({
    HTMLElement: Element,
    customElements: { get: (name) => definitions.get(name), define: (name, klass) => definitions.set(name, klass) },
    window: { customCards: [] }, Date, Number, String, Math,
    document: { createElement: (tag) => ({ tagName: tag }) },
  });
  vm.runInContext(source, context);
  const Card = definitions.get("climatemaster-dhw-card");
  const card = new Card();
  card.setConfig({ entities: ["water_heater.future"] });
  const future = new Date(Date.now() + 60 * 60 * 1000).toISOString();
  card.hass = { states: { "water_heater.future": {
    state: "heat", last_reported: future,
    attributes: { current_temperature: 50, target_temperature: 55, current_operation: "heating" },
  }}};
  assert.match(card.shadowRoot.innerHTML, /Stale \/ unavailable/);
  assert.doesNotMatch(card.shadowRoot.innerHTML, /50°/);
});


test("renders one, three, five, ten and twenty dynamically discovered zones", () => {
  const { Card } = loadCard();
  for (const count of [1, 3, 5, 10, 20]) {
    const card = new Card();
    const zones = Array.from({ length: count }, (_, index) => ({
      key: `synthetic:${index}`, name: `Synthetic Zone ${index + 1}`,
      climate_entity_id: null, available: true, mode: "off",
      temperature: 68, humidity: 40, setpoint: 70, temperature_unit: "°F",
    }));
    card.setConfig({ equipment_entity: "sensor.synthetic_model" });
    card.hass = { states: { "sensor.synthetic_model": modelState(zones) } };
    const rendered = card.shadowRoot.innerHTML.match(/class="zone /g) || [];
    assert.equal(rendered.length, count);
    assert.ok(card.shadowRoot.innerHTML.includes(`Synthetic Zone ${count}`));
  }
});

test("setpoint increment dispatches one native climate service using supported step and bounds", async () => {
  const { Card } = loadCard();
  const card = new Card();
  const calls = [];
  card.setConfig({ zones: [five[0]] });
  card.hass = { states: { [five[0]]: climate(five[0], 70, 42, 71) },
    callService: async (...args) => calls.push(args) };
  assert.equal(await card._adjustTemperature(five[0], 1), true);
  assert.equal(calls.length, 1);
  assert.equal(calls[0][0], "climate");
  assert.equal(calls[0][1], "set_temperature");
  assert.equal(calls[0][2].entity_id, five[0]);
  assert.equal(calls[0][2].temperature, 71.5);
  assert.ok(card.shadowRoot.innerHTML.includes("Awaiting thermostat update"));
});

test("zone power changes only the selected climate entity and uses equipment mode when enabling", async () => {
  const { Card } = loadCard();
  const card = new Card();
  const calls = [];
  card.setConfig({ zones: [five[0]] });
  const off = { ...climate(five[0], 70, 42, 71), state: "off" };
  card.hass = { states: { [five[0]]: off }, callService: async (...args) => calls.push(args) };
  assert.equal(await card._setZoneEnabled(five[0], true, "Heat"), true);
  assert.equal(calls[0][0], "climate");
  assert.equal(calls[0][1], "set_hvac_mode");
  assert.equal(calls[0][2].entity_id, five[0]);
  assert.equal(calls[0][2].hvac_mode, "heat");
  assert.equal(await card._setZoneEnabled(five[0], false, "heat"), false);
  assert.equal(calls.length, 1);
});

test("stale states and duplicate pending requests never dispatch", async () => {
  const { Card } = loadCard();
  const card = new Card();
  const calls = [];
  card.setConfig({ zones: [five[0]] });
  card.hass = { states: { [five[0]]: climate(five[0], 70, 42, 71, "idle",
    "2020-01-01T00:00:00.000Z") }, callService: async (...args) => calls.push(args) };
  assert.equal(await card._adjustTemperature(five[0], 1), false);
  assert.equal(calls.length, 0);
  card.hass = { states: { [five[0]]: climate(five[0], 70, 42, 71) },
    callService: async (...args) => calls.push(args) };
  assert.equal(await card._adjustTemperature(five[0], 1), true);
  assert.equal(await card._adjustTemperature(five[0], 1), false);
  assert.equal(calls.length, 1);
});

test("failed native service remains visibly failed and does not claim state changed", async () => {
  const { Card } = loadCard();
  const card = new Card();
  card.setConfig({ zones: [five[0]] });
  card.hass = { states: { [five[0]]: climate(five[0], 70, 42, 71) },
    callService: async () => { throw new Error("mock service failure"); } };
  assert.equal(await card._adjustTemperature(five[0], 1), false);
  assert.ok(card.shadowRoot.innerHTML.includes("Command failed"));
  assert.match(card.shadowRoot.innerHTML, /71°F/);
});

test("unsupported climate features suppress actions and dispatch no service", async () => {
  const { Card } = loadCard();
  const card = new Card();
  const calls = [];
  const unsupported = climate(five[0], 70, 42, 71);
  delete unsupported.attributes.supported_features;
  delete unsupported.attributes.hvac_modes;
  card.setConfig({ zones: [five[0]] });
  card.hass = { states: { [five[0]]: unsupported }, callService: async (...args) => calls.push(args) };
  assert.equal(await card._adjustTemperature(five[0], 1), false);
  assert.equal(await card._setZoneEnabled(five[0], false, "heat"), false);
  assert.equal(calls.length, 0);
  assert.match(card.shadowRoot.innerHTML, /class="zone-action adjust[^"]*"[^>]*disabled/);
});

test("failed native climate calls can be retried without optimistic state changes", async () => {
  const { Card } = loadCard();
  const card = new Card();
  let attempts = 0;
  let fail = true;
  card.setConfig({ zones: [five[0]] });
  card.hass = { states: { [five[0]]: climate(five[0], 70, 42, 71) },
    callService: async () => { attempts += 1; if (fail) throw new Error("temporary"); } };
  assert.equal(await card._adjustTemperature(five[0], 1), false);
  assert.match(card.shadowRoot.innerHTML, /Command failed/);
  fail = false;
  assert.equal(await card._adjustTemperature(five[0], 1), true);
  assert.equal(attempts, 2);
  assert.match(card.shadowRoot.innerHTML, /Awaiting thermostat update/);
  assert.match(card.shadowRoot.innerHTML, /71°F/);
});

test("standalone thermostat offers native mode selection without equipment telemetry", async () => {
  const { Card } = loadCard();
  const card = new Card();
  const calls = [];
  card.setConfig({ zones: [five[0]] });
  card.hass = { states: { [five[0]]: climate(five[0], 70, 42, 71) },
    callService: async (...args) => calls.push(args) };
  assert.match(card.shadowRoot.innerHTML, /class="mode-select"/);
  assert.doesNotMatch(card.shadowRoot.innerHTML, /aria-label="Equipment status"/);
  assert.equal(await card._setZoneMode(five[0], "auto"), false);
  assert.equal(await card._setZoneMode(five[0], "cool"), true);
  assert.equal(calls.length, 1);
  assert.equal(calls[0][2].hvac_mode, "cool");
  card._pending.get(five[0]).issuedAt -= 13 * 60 * 1000;
  card.hass = card._hass;
  assert.match(card.shadowRoot.innerHTML, /Confirmation timed out/);
});

test("diagnostics renders calculated loop difference separately from native points", () => {
  const { Diagnostics } = loadCard();
  const card = new Diagnostics();
  card.setConfig({ equipment_entity: "sensor.equipment" });
  const state = modelState([], { "960445": { value: 19, unit: "°C", native: true, fresh: true } });
  state.attributes.loop_temperature_difference = {
    value: 4, unit: "°C", measurement_kind: "calculated", freshness: "fresh",
  };
  card.hass = { states: { "sensor.equipment": state } };
  assert.match(card.shadowRoot.innerHTML, /Calculated loop differential<\/h2><div class="calculated"><i aria-hidden="true"><\/i><b>4 °C/);
  state.state = "unavailable";
  card.hass = { states: { "sensor.equipment": state } };
  assert.match(card.shadowRoot.innerHTML, /Calculated loop differential<\/h2><div class="calculated"><i aria-hidden="true"><\/i><b>Unavailable/);
});

test("fan and humidity use only advertised native capabilities and ranges", async () => {
  const { Card } = loadCard();
  const card = new Card();
  const id = five[0];
  const calls = [];
  const state = climate(id, 70, 42, 71);
  card.setConfig({ zones: [id] });
  const hass = { states: { [id]: state }, callService: async (...args) => calls.push(args) };
  card.hass = hass;
  assert.doesNotMatch(card.shadowRoot.innerHTML, /data-kind="fan_mode"/);
  state.attributes = { ...state.attributes, supported_features: 13, fan_mode: "auto",
    fan_modes: ["auto", "high"], humidity: 45, min_humidity: 30, max_humidity: 65,
    target_humidity_step: 5 };
  card.hass = hass;
  assert.match(card.shadowRoot.innerHTML, /data-kind="fan_mode"/);
  assert.match(card.shadowRoot.innerHTML, /data-action="humidity-up"/);
  assert.equal(await card._setZoneEnvironment(id, "fan_mode", "unknown"), false);
  assert.equal(await card._setZoneEnvironment(id, "humidity", 46), false);
  assert.equal(await card._setZoneEnvironment(id, "humidity", 70), false);
  assert.equal(await card._setZoneEnvironment(id, "fan_mode", "high"), true);
  state.attributes.fan_mode = "high";
  state.last_updated = new Date().toISOString();
  card.hass = hass;
  assert.equal(await card._setZoneEnvironment(id, "humidity", 50), true);
  assert.deepEqual(calls.map(([domain, service]) => [domain, service]), [
    ["climate", "set_fan_mode"], ["climate", "set_humidity"],
  ]);
});

test("renders backend mode acknowledgment without a new user action", () => {
  const { Card } = loadCard();
  const card = new Card();
  const id = five[0];
  card.setConfig({ zones: [id] });
  const state = climate(id, 70, 42, 71);
  state.attributes.equipment_mode_request = { status: "confirmed" };
  card.hass = { states: { [id]: state } };
  assert.match(card.shadowRoot.innerHTML, /Equipment mode confirmed/);
  state.attributes.equipment_mode_request = { status: "expired" };
  card.hass = { states: { [id]: state } };
  assert.match(card.shadowRoot.innerHTML, /Equipment mode confirmation expired/);
});
