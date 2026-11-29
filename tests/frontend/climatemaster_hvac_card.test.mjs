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
    attachShadow() { return { innerHTML: "", querySelectorAll: () => [] }; }
  }
  const context = vm.createContext({
    HTMLElement: Element,
    customElements: { get: (name) => definitions.get(name), define: (name, klass) => definitions.set(name, klass) },
    window: { customCards },
    Date, Number, String, Math,
    document: { createElement: (tag) => ({ tagName: tag }) },
  });
  vm.runInContext(source, context, { filename: "climatemaster_hvac_card.js" });
  return { Card: definitions.get("climatemaster-hvac-card"), customCards };
}
const five = ["climate.synthetic_zone_1", "climate.synthetic_zone_2", "climate.synthetic_zone_3",
  "climate.synthetic_zone_4", "climate.synthetic_zone_5"];
const fresh = new Date().toISOString();
const climate = (id, temperature, humidity, target, action = "idle", stamp = fresh) => ({
  entity_id: id, state: "heat", last_updated: stamp, last_reported: stamp,
  attributes: { friendly_name: id.split(".").at(-1), current_temperature: temperature,
    current_humidity: humidity, temperature: target, temperature_unit: "°F", hvac_action: action },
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

test("renders five selected climate states read-only", () => {
  const { Card } = loadCard();
  const card = new Card();
  card.setConfig({ name: "Downstairs HVAC", zones: five });
  card.hass = { states: Object.fromEntries(five.map((id, index) =>
    [id, climate(id, 68 + index, 40 + index, 70 + index, index === 0 ? "heating" : "idle")])) };
  const html = card.shadowRoot.innerHTML;
  for (const id of five) assert.ok(html.includes(id.split(".").at(-1)));
  assert.match(html, /68°F/);
  assert.match(html, /Heating/);
  assert.match(html, /Read only/);
  assert.doesNotMatch(source, /callService\s*\(/);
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
  assert.doesNotMatch(html, /class="zone heat"/);
});

test("marks stale climate data and suppresses readings and animation", () => {
  const { Card } = loadCard();
  const card = new Card();
  card.setConfig({ zones: [five[0]] });
  card.hass = { states: { [five[0]]: climate(five[0], 71, 44, 72, "heating", "2020-01-01T00:00:00.000Z") } };
  const html = card.shadowRoot.innerHTML;
  assert.match(html, /Stale or unavailable/);
  assert.match(html, /class="zone muted"/);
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
  assert.match(html, /class="zone"/);
  assert.doesNotMatch(html, /class="zone heat"/);
});
