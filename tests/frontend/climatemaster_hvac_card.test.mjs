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
    attachShadow() {
      return { innerHTML: "", querySelectorAll: () => [] };
    }
  }
  const context = vm.createContext({
    HTMLElement: Element,
    customElements: {
      get: (name) => definitions.get(name),
      define: (name, klass) => definitions.set(name, klass),
    },
    window: { customCards },
    Date,
    Number,
    String,
    Math,
    document: { createElement: (tag) => ({ tagName: tag }) },
  });
  vm.runInContext(source, context, { filename: "climatemaster_hvac_card.js" });
  return { Card: definitions.get("climatemaster-hvac-card"), customCards };
}

const five = [
  "climate.climatemaster_basement_landing",
  "climate.climatemaster_atrium",
  "climate.climatemaster_family_room",
  "climate.climatemaster_front_room",
  "climate.climatemaster_office",
];
const fresh = new Date().toISOString();
const climate = (name, temperature, humidity, target, action = "idle", stamp = fresh) => ({
  entity_id: name,
  state: "heat",
  last_updated: stamp,
  last_reported: stamp,
  attributes: {
    friendly_name: name.split(".").at(-1),
    current_temperature: temperature,
    current_humidity: humidity,
    temperature: target,
    temperature_unit: "°F",
    hvac_action: action,
  },
});

test("registers one card picker item and visual editor", () => {
  const { Card, customCards } = loadCard();
  assert.equal(typeof Card.getConfigElement, "function");
  assert.equal(customCards.filter((item) => item.type === "climatemaster-hvac-card").length, 1);
});

test("renders five selected zone states read-only with native activity and telemetry", () => {
  const { Card } = loadCard();
  const card = new Card();
  card.setConfig({
    name: "Downstairs HVAC",
    zones: five,
    availability_entity: "binary_sensor.unit_online",
    mode_entity: "sensor.unit_mode",
    fan_entity: "sensor.fan_speed",
    capacity_entity: "sensor.unit_capacity",
  });
  card.hass = {
    states: {
      "binary_sensor.unit_online": { state: "on", last_reported: fresh },
      "sensor.unit_mode": { state: "Heating", last_reported: fresh },
      "sensor.fan_speed": { state: "850", last_reported: fresh },
      "sensor.unit_capacity": {
        state: "42",
        last_reported: fresh,
        attributes: { unit_of_measurement: "%" },
      },
      ...Object.fromEntries(five.map((id, index) =>
        [id, climate(id, 68 + index, 40 + index, 70 + index, index === 0 ? "heating" : "idle")]
      )),
    },
  };

  const html = card.shadowRoot.innerHTML;
  for (const id of five) assert.ok(html.includes(id.split(".").at(-1)));
  assert.match(html, /42%/);
  assert.match(html, /Heating/);
  assert.match(html, /Running/);
  assert.match(html, /68°F/);
  assert.match(html, /Heating<\/span>/);
  assert.match(html, /Read only/);
  assert.doesNotMatch(source, /callService\s*\(/);
});

test("marks stale thermostat data and withholds its readings and active styling", () => {
  const { Card } = loadCard();
  const card = new Card();
  card.setConfig({ zones: five.slice(0, 1) });
  const stale = "2020-01-01T00:00:00.000Z";
  card.hass = { states: {
    [five[0]]: climate(five[0], 71, 44, 72, "heating", stale),
  }};
  const html = card.shadowRoot.innerHTML;
  assert.match(html, /Stale data/);
  assert.match(html, /class="zone muted"/);
  assert.doesNotMatch(html, /class="zone heat"/);
  assert.match(html, /<b>—<\/b>/);
});

test("hides capacity unless a fresh native percentage is available", () => {
  const { Card } = loadCard();
  const card = new Card();
  card.setConfig({ zones: [], capacity_entity: "sensor.capacity" });
  card.hass = { states: {
    "sensor.capacity": {
      state: "42",
      last_reported: fresh,
      attributes: { unit_of_measurement: "rpm" },
    },
  }};
  assert.match(card.shadowRoot.innerHTML, /<b>—<\/b>/);
});

test("does not show active heating for an Off zone", () => {
  const { Card } = loadCard();
  const card = new Card();
  card.setConfig({ zones: [five[0]] });
  card.hass = { states: {
    [five[0]]: {
      ...climate(five[0], 71, 44, 72, "heating"),
      state: "off",
    },
  }};
  const html = card.shadowRoot.innerHTML;
  assert.match(html, /class="zone"/);
  assert.doesNotMatch(html, /class="zone heat"/);
});
