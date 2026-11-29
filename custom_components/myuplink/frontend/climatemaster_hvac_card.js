/* ClimateMaster card. Zone controls use native HA climate services; shared modes are coordinated by the native backend when configured. */
const CARD_TYPE = "climatemaster-hvac-card";
const MODE_REQUEST_TIMEOUT_MS = 12 * 60 * 1000;
const TARGET_TEMPERATURE_FEATURE = 1;
const TARGET_HUMIDITY_FEATURE = 4;
const FAN_MODE_FEATURE = 8;
const MAX_STALE_MS = 25 * 60 * 1000;
const SHARED_THEME = `
  :host{display:block;color:var(--primary-text-color,#f3f6fa);--edge:var(--divider-color,#344653);font-family:Roboto,"Noto Sans",sans-serif;font-variant-numeric:tabular-nums;max-width:100%}
  ha-card{display:block;box-sizing:border-box;width:100%;max-width:100%;overflow:hidden;padding:clamp(12px,1.5vw,22px);color:inherit;
    background:linear-gradient(145deg,#101f2b 0%,#08131d 72%,#061019 100%);border:1px solid #253744;border-radius:20px;
    box-shadow:0 8px 28px rgba(0,0,0,.28)}
  header{display:flex;align-items:center;justify-content:space-between;gap:10px;margin:0 0 12px}
  h1{margin:0;font-size:clamp(20px,2.4vw,30px);line-height:1.16;font-weight:650;letter-spacing:.01em}
  h2{font-size:clamp(15px,1.5vw,19px);line-height:1.2;font-weight:600}
  b{font-weight:650}
  small{display:block;color:var(--secondary-text-color,#b8c2cc);font-size:11px}
  footer{margin-top:12px;padding:4px 2px;color:var(--secondary-text-color,#b8c2cc);font-size:11px;line-height:1.4}
  .health,.page-status{display:inline-flex;align-items:center;gap:7px;color:var(--secondary-text-color,#b8c2cc);font-size:13px;text-transform:capitalize}
  .health:before,.page-status:before{content:"";width:10px;height:10px;flex:none;border-radius:50%;background:#83909b}
  .health.online:before,.page-status.online:before{background:#12ed38;box-shadow:0 0 10px rgba(18,237,56,.6)}
  .muted{opacity:.62}
  @media(prefers-reduced-motion:reduce){*,*:before,*:after{scroll-behavior:auto!important;animation:none!important;transition:none!important}}
`;

class ClimateMasterHvacCard extends HTMLElement {
  constructor() { super(); this.attachShadow({ mode: "open" }); this._pending = new Map(); }
  static getConfigElement() { return document.createElement("climatemaster-hvac-card-editor"); }
  static getStubConfig() { return { name: "ClimateMaster HVAC", zones: [] }; }
  setConfig(config) {
    if (!config || (!Array.isArray(config.zones) && !config.equipment_entity)) {
      throw new Error("Choose an Equipment Model or thermostat entities.");
    }
    this._config = { name: "ClimateMaster HVAC", ...config };
    this._render();
  }
  set hass(hass) { this._hass = hass; this._reconcilePending(); this._render(); }
  getCardSize() { return Math.max(4, (this._zones().length || 1) + 2); }
  _state(id) { return id && this._hass?.states?.[id]; }
  _fresh(state) {
    const stamp = state?.last_reported || state?.last_updated;
    const age = stamp ? Date.now() - Date.parse(stamp) : Infinity;
    return Number.isFinite(age) && age >= -60000 && age <= MAX_STALE_MS;
  }
  _escape(value) {
    return String(value ?? "").replace(/[&<>"']/g, (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  }
  _model() { return this._state(this._config?.equipment_entity); }
  _zones() {
    const model = this._model();
    const zones = model?.attributes?.zones;
    if (Array.isArray(zones)) return zones;
    return (this._config?.zones || []).map((entity_id) => ({ climate_entity_id: entity_id }));
  }
  _measurement(id) {
    const item = this._model()?.attributes?.measurements?.[String(id)];
    const model = this._model();
    return item && item.fresh && this._fresh(model) ? item : null;
  }
  _reconcilePending() {
    if (!this._hass) return;
    for (const [entityId, pending] of this._pending) {
      if (pending.failed) continue;
      if (pending.submitted && Date.now() - pending.issuedAt >= MODE_REQUEST_TIMEOUT_MS) {
        pending.failed = true;
        pending.timedOut = true;
        continue;
      }
      const state = this._state(entityId);
      const changedAt = Date.parse(state?.last_updated || state?.last_changed || "");
      if (!state || !Number.isFinite(changedAt) || changedAt < pending.issuedAt) continue;
      const actual = pending.kind === "mode"
        ? String(state.state || "").toLowerCase()
        : state.attributes?.[pending.kind];
      if (actual === pending.value) this._pending.delete(entityId);
    }
  }
  async _dispatchClimate(entityId, service, data, pending) {
    if (!this._hass?.callService) return false;
    const existing = this._pending.get(entityId);
    if (existing && !existing.failed) return false;
    if (existing?.failed) this._pending.delete(entityId);
    pending.issuedAt = Date.now();
    pending.failed = false;
    this._pending.set(entityId, pending);
    this._render();
    try {
      await this._hass.callService("climate", service, { entity_id: entityId, ...data });
      pending.submitted = true;
      this._render();
      return true;
    } catch (error) {
      pending.failed = true;
      this._render();
      return false;
    }
  }
  async _adjustTemperature(entityId, direction) {
    const state = this._state(entityId);
    if (!state || !this._fresh(state) || ["unknown", "unavailable"].includes(state.state)) return false;
    const attrs = state.attributes || {};
    const supported = Number(attrs.supported_features);
    if (attrs.temperature == null || !Number.isFinite(Number(attrs.temperature)) ||
        !Number.isFinite(supported) || !(supported & TARGET_TEMPERATURE_FEATURE)) return false;
    const step = Number(attrs.target_temp_step);
    const minimum = Number(attrs.min_temp);
    const maximum = Number(attrs.max_temp);
    if (!Number.isFinite(step) || step <= 0 || !Number.isFinite(minimum) ||
        !Number.isFinite(maximum) || minimum > maximum) return false;
    let value = Number(attrs.temperature) + (direction < 0 ? -step : step);
    if (Number.isFinite(minimum)) value = Math.max(minimum, value);
    if (Number.isFinite(maximum)) value = Math.min(maximum, value);
    if (value === Number(attrs.temperature)) return false;
    return this._dispatchClimate(entityId, "set_temperature", { temperature: value },
      { kind: "temperature", value });
  }
  async _adjustHumidity(entityId, direction) {
    const state = this._state(entityId);
    if (!state || !this._fresh(state) || ["unknown", "unavailable", "off"].includes(String(state.state).toLowerCase())) return false;
    const { humidity } = this._environmentCapabilities(state.attributes || {});
    if (!humidity) return false;
    const value = Math.max(humidity.minimum, Math.min(humidity.maximum,
      humidity.target + (direction < 0 ? -humidity.step : humidity.step)));
    if (value === humidity.target) return false;
    return this._setZoneEnvironment(entityId, "humidity", value);
  }
  _equipmentOptions() {
    return Object.entries(this._hass?.states || {})
      .filter(([id, state]) => id.startsWith("sensor.") &&
        state.attributes?.equipment_id && Array.isArray(state.attributes?.zones))
      .map(([entity_id, state]) => ({ entity_id, name: state.attributes.equipment_name || entity_id }))
      .sort((a, b) => a.name.localeCompare(b.name));
  }
  async _setZoneEnabled(entityId, enabled, equipmentMode) {
    const mode = enabled ? this._modeLabel(equipmentMode).toLowerCase() : "off";
    if (enabled && !["heat", "cool"].includes(mode)) return false;
    return this._setZoneMode(entityId, mode);
  }
  async _setZoneMode(entityId, mode) {
    const state = this._state(entityId);
    if (!state || !this._fresh(state) || ["unknown", "unavailable", mode].includes(state.state)) return false;
    const modes = state.attributes?.hvac_modes;
    if (!Array.isArray(modes) ||
        !modes.map((item) => String(item).toLowerCase()).includes(mode)) return false;
    return this._dispatchClimate(entityId, "set_hvac_mode", { hvac_mode: mode },
      { kind: "mode", value: mode });
  }
  _environmentCapabilities(attrs) {
    const features = Number(attrs.supported_features);
    const fanModes = (features & FAN_MODE_FEATURE) && Array.isArray(attrs.fan_modes)
      ? attrs.fan_modes.filter((item) => typeof item === "string" && item.length) : [];
    const values = [attrs.min_humidity, attrs.max_humidity, attrs.target_humidity_step, attrs.humidity];
    const [minimum, maximum, step, target] = values;
    const humidity = (features & TARGET_HUMIDITY_FEATURE) && values.every(Number.isFinite) &&
      minimum >= 0 && maximum <= 100 && maximum > minimum && step > 0 && target >= minimum && target <= maximum
      ? { minimum, maximum, step, target } : null;
    return { fanModes, humidity };
  }
  async _setZoneEnvironment(entityId, kind, value) {
    const state = this._state(entityId);
    if (!state || !this._fresh(state) || ["unknown", "unavailable"].includes(state.state)) return false;
    const attrs = state.attributes || {};
    const { fanModes, humidity } = this._environmentCapabilities(attrs);
    if (kind === "fan_mode" && fanModes.includes(value) && value !== attrs.fan_mode) {
      return this._dispatchClimate(entityId, "set_fan_mode", { fan_mode: value }, { kind, value });
    }
    if (kind === "humidity" && humidity && Number.isFinite(value) &&
        value >= humidity.minimum && value <= humidity.maximum && value !== humidity.target) {
      const steps = (value - humidity.minimum) / humidity.step;
      if (Math.abs(steps - Math.round(steps)) < 1e-8) {
        return this._dispatchClimate(entityId, "set_humidity", { humidity: value }, { kind, value });
      }
    }
    this._render();
    return false;
  }
  _modeLabel(value) {
    const normalized = String(value || "").toLowerCase();
    if (["heat", "heating"].includes(normalized)) return "Heat";
    if (["cool", "cooling"].includes(normalized)) return "Cool";
    if (["off", "idle"].includes(normalized)) return normalized === "off" ? "Off" : "Idle";
    return value || "—";
  }
  _render() {
    if (!this._config || !this._hass) return;
    const model = this._model();
    const modelFresh = Boolean(model && this._fresh(model));
    const cfg = this._config;
    const zones = this._zones();
    const modeRecord = this._measurement(960130);
    const mode = this._modeLabel(modeRecord?.value);
    const capacityRecord = this._measurement(960422);
    const capacity = capacityRecord && capacityRecord.unit === "%" &&
      capacityRecord.value != null && Number.isFinite(Number(capacityRecord.value)) &&
      Number(capacityRecord.value) >= 0 && Number(capacityRecord.value) <= 100
      ? Math.round(Number(capacityRecord.value)) : null;
    const fanRecord = this._measurement(960433);
    const fanActive = fanRecord && Number.isFinite(Number(fanRecord.value)) && Number(fanRecord.value) > 0;
    const fanText = fanRecord ? `${fanRecord.value ?? "—"} ${fanRecord.unit || ""}`.trim() : "—";
    const state = modelFresh ? model.state : "unavailable";
    const standalone = !cfg.equipment_entity;
    const online = modelFresh && state === "online";
    const equipmentOptions = this._equipmentOptions();
    const equipmentModeEntity = !standalone && modelFresh ? zones.map((zone) => {
      const entityId = typeof zone === "string" ? zone : zone.climate_entity_id;
      const climate = this._state(entityId);
      const modes = climate?.attributes?.hvac_modes || [];
      return entityId && zone.available !== false && climate && this._fresh(climate) &&
        !["unknown", "unavailable"].includes(climate.state) &&
        ["heat", "cool"].every((item) => modes.map((modeName) => String(modeName).toLowerCase()).includes(item))
        ? entityId : null;
    }).find(Boolean) : null;
    const rows = zones.map((zone) => {
      const entityId = typeof zone === "string" ? zone : zone.climate_entity_id;
      const climateState = this._state(entityId);
      const climateFresh = Boolean(climateState && this._fresh(climateState) &&
        !["unknown", "unavailable"].includes(climateState.state));
      const sourceFresh = (standalone || (modelFresh && zone.available)) &&
        (entityId ? climateFresh : !standalone);
      const stale = Boolean((model || entityId) && !sourceFresh);
      const attrs = climateFresh ? climateState.attributes || {} : {};
      const name = zone.name || attrs.friendly_name || entityId || zone.key || "Zone";
      const current = climateFresh ? attrs.current_temperature : zone.temperature;
      const humidity = climateFresh ? attrs.current_humidity : zone.humidity;
      const target = climateFresh ? attrs.temperature :
        (zone.mode === "heat" ? zone.heating_setpoint :
          zone.mode === "cool" ? zone.cooling_setpoint : zone.setpoint);
      const unit = attrs.temperature_unit || zone.temperature_unit || "°";
      const action = climateFresh ? String(attrs.hvac_action || "").toLowerCase() : "";
      const operating = climateFresh && climateState.state !== "off"
        ? (action === "heating" ? "heat" : action === "cooling" ? "cool" : "") : "";
      const available = sourceFresh && !stale;
      const status = !available ? (stale ? "Stale or unavailable" : "Unavailable") :
        operating ? (operating === "heat" ? "Heating" : "Cooling") :
          climateFresh && climateState.state === "off" ? "Off" :
          action === "idle" ? "Idle" : action === "fan" ? "Fan" :
            action === "drying" ? "Drying" : "Activity unavailable";
      const number = (value) => value !== null && value !== undefined &&
        Number.isFinite(Number(value)) ? Number(value) : null;
      const renderedValue = (value, suffix) => {
        const n = number(value);
        return !available || n === null ? "—" : `${n}${suffix}`;
      };
      const climateMode = climateFresh ? String(climateState.state).toLowerCase() : "";
      const powerIcon = climateMode === "off" ? "mdi:power-off" : "mdi:power";
      const powerLabel = climateMode === "off" ? "Enable zone" : "Disable zone";
      const pending = entityId && this._pending.get(entityId);
      const acknowledgment = {
        awaiting_telemetry: "Awaiting equipment telemetry",
        confirmed: "Equipment mode confirmed",
        uncertain: "Equipment mode delivery uncertain",
        partial_or_conflicting: "Equipment mode partially applied or conflicting",
        expired: "Equipment mode confirmation expired",
      }[attrs.equipment_mode_request?.status];
      const pendingLabel = acknowledgment || (pending ? (pending.failed
        ? (pending.timedOut ? "Confirmation timed out" : "Command failed")
        : pending.submitted ? "Awaiting thermostat update" : "Sending command…") : "");
      const features = Number(attrs.supported_features);
      const nativeModes = Array.isArray(attrs.hvac_modes)
        ? attrs.hvac_modes.map((item) => String(item).toLowerCase()) : [];
      const equipmentMode = this._modeLabel(modeRecord?.value).toLowerCase();
      const writable = climateFresh && (standalone || (modelFresh && zone.available));
      const canSelectMode = writable && this._hass?.callService && nativeModes.length > 1;
      const modeControl = canSelectMode
        ? `<select class="mode-select" data-entity="${this._escape(entityId)}" aria-label="${this._escape(name)} mode" ${pending && !pending.failed ? "disabled" : ""}>
          ${nativeModes.map((item) => `<option value="${this._escape(item)}" ${item === climateMode ? "selected" : ""}>${this._escape(this._modeLabel(item))}</option>`).join("")}
        </select>`
        : this._escape(this._modeLabel(climateFresh ? climateMode : zone.mode));
      const { fanModes, humidity: humidityTarget } = this._environmentCapabilities(attrs);
      const environmentDisabled = pending && !pending.failed ? "disabled" : "";
      const environment = writable && this._hass?.callService && fanModes.length
        ? `<div class="environment">
          ${fanModes.length ? `<label>Fan <select class="environment-input" data-kind="fan_mode" data-entity="${this._escape(entityId)}" aria-label="${this._escape(name)} fan mode" ${environmentDisabled}>
            ${fanModes.includes(attrs.fan_mode) ? "" : '<option value="" selected disabled>Unknown</option>'}
            ${fanModes.map((item) => `<option value="${this._escape(item)}" ${item === attrs.fan_mode ? "selected" : ""}>${this._escape(item)}</option>`).join("")}
          </select></label>` : ""}

        </div>` : "";
      const canAdjust = Boolean(writable && Number.isFinite(number(attrs.temperature)) &&
        Number.isFinite(features) && (features & TARGET_TEMPERATURE_FEATURE) &&
        Number.isFinite(Number(attrs.target_temp_step)) && Number(attrs.target_temp_step) > 0 &&
        Number.isFinite(Number(attrs.min_temp)) && Number.isFinite(Number(attrs.max_temp)));
      const humidityEnabled = Boolean(writable && this._hass?.callService && humidityTarget &&
        climateMode !== "off" && (!pending || pending.failed));
      const canToggle = Boolean(writable && this._hass?.callService &&
        nativeModes.includes(climateMode === "off" ? equipmentMode : "off"));
      const zoneState = !available ? "unavailable" : climateMode === "off" ? "off" :
        operating || (action === "idle" ? "idle" : "");
      const rhTarget = humidityTarget ? renderedValue(humidityTarget.target, "%") : "—";
      return `<article class="zone ${zoneState} ${!available ? "muted" : ""}" data-entity="${this._escape(entityId || "")}">
        <div class="zone-name">
          <button class="details" data-entity="${this._escape(entityId || "")}" aria-label="Open ${this._escape(name)} thermostat details">
            <ha-icon icon="mdi:thermostat" aria-hidden="true"></ha-icon><span>${this._escape(name)}</span></button>
          <button class="zone-action power ${operating && available ? "pulse" : ""}" data-action="toggle"
            data-entity="${this._escape(entityId || "")}" aria-label="${powerLabel}: ${this._escape(name)}"
            ${canToggle && (!pending || pending.failed) ? "" : "disabled"}><ha-icon icon="${powerIcon}"></ha-icon></button>
        </div>
        <span class="zone-status"><i class="${operating && available ? "pulse" : ""}"></i>${this._escape(status)}</span>
        <div class="current-stack">
          <span class="reading"><b>${renderedValue(current, unit)}</b><small>Temp</small></span>
          <span class="reading"><b>${renderedValue(humidity, "%")}</b><small>RH</small></span>
        </div>
        <div class="controls-stack">
          <span class="target temp-target">
            <small>Set</small>
            <button class="zone-action adjust" data-action="down" data-entity="${this._escape(entityId || "")}"
              aria-label="Decrease ${this._escape(name)} temperature setpoint" ${canAdjust && (!pending || pending.failed) ? "" : "disabled"}>−</button>
            <b>${renderedValue(target, unit)}</b>
            <button class="zone-action adjust" data-action="up" data-entity="${this._escape(entityId || "")}"
              aria-label="Increase ${this._escape(name)} temperature setpoint" ${canAdjust && (!pending || pending.failed) ? "" : "disabled"}>+</button>
          </span>
          <span class="target humidity-target">
            <small>RH</small>
            <button class="zone-action adjust" data-action="humidity-down" data-entity="${this._escape(entityId || "")}"
              aria-label="Decrease ${this._escape(name)} humidity setpoint" ${humidityEnabled ? "" : "disabled"}>−</button>
            <b>${rhTarget}</b>
            <button class="zone-action adjust" data-action="humidity-up" data-entity="${this._escape(entityId || "")}"
              aria-label="Increase ${this._escape(name)} humidity setpoint" ${humidityEnabled ? "" : "disabled"}>+</button>
          </span>
        </div>
        ${standalone ? `<span class="mode">${modeControl}</span>` : ""}
        ${environment}
        ${pendingLabel ? `<small class="pending">${pendingLabel}</small>` : ""}
      </article>`;
    }).join("");
    const equipmentSelector = equipmentOptions.length
      ? `<label class="equipment-picker" aria-label="Select equipment"><span class="visually-hidden">Equipment</span>
          <select class="equipment-select" aria-label="Equipment selection" ${equipmentOptions.length < 2 ? "disabled" : ""}>
            ${equipmentOptions.map((item) => `<option value="${this._escape(item.entity_id)}" ${item.entity_id === cfg.equipment_entity ? "selected" : ""}>${this._escape(item.name)}</option>`).join("")}
          </select></label>`
      : "";
    const equipmentModeControls = !standalone
      ? `<div class="equipment-mode-controls" aria-label="Equipment mode">
          <button class="equipment-mode heat ${mode.toLowerCase() === "heat" ? "active" : ""}" data-mode="heat"
            data-entity="${this._escape(equipmentModeEntity || "")}" aria-pressed="${mode.toLowerCase() === "heat"}"
            ${equipmentModeEntity && mode.toLowerCase() !== "heat" && this._hass?.callService ? "" : "disabled"}><ha-icon icon="mdi:fire"></ha-icon><span>Heat</span></button>
          <button class="equipment-mode cool ${mode.toLowerCase() === "cool" ? "active" : ""}" data-mode="cool"
            data-entity="${this._escape(equipmentModeEntity || "")}" aria-pressed="${mode.toLowerCase() === "cool"}"
            ${equipmentModeEntity && mode.toLowerCase() !== "cool" && this._hass?.callService ? "" : "disabled"}><ha-icon icon="mdi:snowflake"></ha-icon><span>Cool</span></button>
        </div>`
      : "";
    this.shadowRoot.innerHTML = `<style>${SHARED_THEME}${ClimateMasterHvacCard.styles}</style><ha-card class="hvac-page">
      <header><div class="title-group"><h1>${this._escape(model?.attributes?.equipment_name || cfg.name)}</h1>${equipmentSelector}</div>
      <span class="health ${online ? "online" : ""}">${standalone ? "Thermostats" : !modelFresh ? "Stale / unavailable" : state}</span></header>
      ${standalone ? "" : `<section class="summary" aria-label="Equipment status">
        ${equipmentModeControls}
        <div class="summary-metric"><ha-icon class="${fanActive ? "fan-spin" : ""}" icon="mdi:fan"></ha-icon><span><b>${this._escape(fanText)}</b><small>Fan telemetry</small></span></div>
        <div class="summary-metric utilization"><i class="gauge" style="--capacity:${capacity ?? 0}%"></i><span><b>${capacity === null ? "—" : capacity + "%"}</b><small>Utilization</small></span></div>
      </section>`}
      <div class="labels"><span>Zone</span><span>Activity</span><span>Temp</span><span>RH</span><span>Temp Set</span><span>RH Set</span><span>Mode</span></div>
      <section class="zones">${rows || '<p class="empty">Choose an Equipment Model or thermostat in the card editor.</p>'}</section>
      <footer>Controls use each mapped Home Assistant thermostat. Pending requests remain separate from reported state.</footer></ha-card>`;
    this.shadowRoot.querySelectorAll(".equipment-select").forEach((select) =>
      select.addEventListener("change", () => {
        if (this._equipmentOptions().some((item) => item.entity_id === select.value)) {
          this._config = { ...this._config, equipment_entity: select.value };
          this._render();
        }
      }));
    this.shadowRoot.querySelectorAll(".equipment-mode").forEach((button) =>
      button.addEventListener("click", () => this._setZoneMode(button.dataset.entity, button.dataset.mode)));
    this.shadowRoot.querySelectorAll(".details").forEach((button) =>
      button.addEventListener("click", () => this.dispatchEvent(new CustomEvent("hass-more-info", {
        bubbles: true, composed: true, detail: { entityId: button.dataset.entity },
      }))));
    this.shadowRoot.querySelectorAll(".environment-input").forEach((input) =>
      input.addEventListener("change", () => {
        const kind = input.dataset.kind;
        this._setZoneEnvironment(input.dataset.entity, kind, kind === "humidity" ? input.valueAsNumber : input.value);
      }));
    this.shadowRoot.querySelectorAll(".mode-select").forEach((select) =>
      select.addEventListener("change", () => this._setZoneMode(select.dataset.entity, select.value)));
    this.shadowRoot.querySelectorAll(".zone-action").forEach((button) =>
      button.addEventListener("click", () => {
        const entityId = button.dataset.entity;
        if (button.dataset.action === "up") this._adjustTemperature(entityId, 1);
        else if (button.dataset.action === "down") this._adjustTemperature(entityId, -1);
        else if (button.dataset.action === "humidity-up") this._adjustHumidity(entityId, 1);
        else if (button.dataset.action === "humidity-down") this._adjustHumidity(entityId, -1);
        else if (button.dataset.action === "toggle") {
          const current = String(this._state(entityId)?.state || "").toLowerCase();
          this._setZoneEnabled(entityId, current === "off", modeRecord?.value);
        }
      }));
  }
  static get styles() {
    return `
      .title-group{display:flex;align-items:center;gap:18px;min-width:0}
      .equipment-picker{display:flex;align-items:center;min-width:0}
      .equipment-select{max-width:min(45vw,330px);padding:8px 32px 8px 12px;color:inherit;font:inherit;font-size:15px;font-weight:550;
        background:linear-gradient(145deg,#172a38,#0b1721);border:1px solid #314450;border-radius:14px}
      .visually-hidden{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
      .summary{display:flex;align-items:center;gap:0;min-height:68px;margin:0 0 12px;padding:8px 12px;
        border:2px solid #fb254b;border-radius:17px;background:linear-gradient(90deg,rgba(111,10,25,.3),rgba(4,12,19,.86));
        box-shadow:inset 0 0 24px rgba(243,28,64,.13),0 0 12px rgba(243,28,64,.18)}
      .equipment-mode-controls{display:flex;align-items:center;gap:8px;flex:1;min-width:0}
      .equipment-mode{display:flex;align-items:center;justify-content:center;gap:8px;min-width:110px;min-height:46px;padding:7px 14px;
        border:1px solid #40515d;border-radius:15px;background:linear-gradient(145deg,#1c2b36,#111b23);
        color:#dce4ea;font:inherit;font-size:clamp(15px,1.5vw,20px);font-weight:650;cursor:pointer}
      .equipment-mode ha-icon{--mdc-icon-size:28px}.equipment-mode.heat ha-icon{color:#ff6d23}
      .equipment-mode.cool ha-icon{color:#0dd9ef}.equipment-mode.heat.active{border-color:#ff2545;background:linear-gradient(145deg,#c00a22,#640912);color:white}
      .equipment-mode.cool.active{border-color:#08cbea;background:linear-gradient(145deg,#064d70,#082634);color:white}
      .equipment-mode:disabled{opacity:.52;cursor:default}
      .equipment-mode-controls+.summary-metric,.summary-metric+.summary-metric{border-left:1px solid rgba(206,221,232,.38)}
      .summary-metric{display:flex;align-items:center;justify-content:center;gap:10px;min-width:100px;padding:4px 16px}
      .summary-metric ha-icon{--mdc-icon-size:27px;color:#10dfd8}.summary-metric b{font-size:17px}.summary-metric small{margin-top:1px}
      .gauge{position:relative;display:block;width:48px;height:48px;flex:none;border-radius:50%;
        background:conic-gradient(#18e82c var(--capacity),#68727a 0)}
      .gauge:after{position:absolute;content:"";inset:7px;border-radius:50%;background:#0a151e}
      .labels,.zone{display:grid;grid-template-columns:minmax(115px,1.35fr) minmax(92px,.9fr) minmax(68px,.65fr) minmax(44px,.4fr)
        minmax(128px,1.15fr) minmax(120px,1.05fr) minmax(68px,.55fr);align-items:center;gap:8px}
      .labels{padding:8px 12px;color:#c4ced7;font-size:clamp(12px,1.25vw,16px);font-weight:600}
      .zone{box-sizing:border-box;width:100%;min-width:0;min-height:68px;text-align:left;font:inherit;color:inherit;
        border:1px solid #344651;border-radius:16px;background:linear-gradient(145deg,#14232e,#08131c 78%);
        padding:7px 10px;margin:0 0 5px;box-shadow:0 3px 8px rgba(0,0,0,.22)}
      .zone.heat{border-color:#ff2045;background:linear-gradient(90deg,rgba(123,9,28,.78),rgba(32,12,19,.83));box-shadow:inset 0 0 17px rgba(255,32,69,.18),0 0 8px rgba(255,32,69,.14)}
      .zone.cool{border-color:#08c8ee;background:linear-gradient(90deg,rgba(0,72,106,.7),rgba(6,23,35,.9));box-shadow:inset 0 0 16px rgba(0,190,255,.16)}
      .zone.idle .zone-status{color:#14ec3c}.zone.off .zone-status{color:#adb7bf}
      .zone.unavailable,.zone.muted{opacity:.68;border-color:#56616a}
      .zone-name{display:flex;align-items:center;gap:7px;min-width:0}
      .details{display:flex;align-items:center;gap:8px;text-align:left;min-width:0;flex:1;font:inherit;font-size:clamp(13px,1.35vw,17px);font-weight:650;color:inherit;border:0;background:none;cursor:pointer}
      .details ha-icon{--mdc-icon-size:23px;flex:none;color:#ccd5dc}.details span{overflow-wrap:anywhere}
      .zone-action{font:inherit;color:inherit;border:0;cursor:pointer}
      .zone-action:disabled{opacity:.4;cursor:default}
      .power{display:grid;place-items:center;flex:none;width:42px;height:42px;border:2px solid #56646c;border-radius:50%;
        color:#edf2f5;background:radial-gradient(circle,#34434d 20%,#14222c 75%);box-shadow:0 0 9px rgba(190,206,216,.17)}
      .power ha-icon{--mdc-icon-size:27px}.zone.heat .power{color:#fff;border-color:#ff3549;background:radial-gradient(circle,#f32937,#8a0717);box-shadow:0 0 15px rgba(255,28,57,.6)}
      .zone.cool .power{color:#fff;border-color:#08caff;background:radial-gradient(circle,#04a8e0,#07527a);box-shadow:0 0 15px rgba(0,184,255,.55)}
      .zone.idle .power{color:#fff;border-color:#14eb38;background:radial-gradient(circle,#10d52a,#087319);box-shadow:0 0 14px rgba(15,230,49,.48)}
      .zone.off .power{color:#eef3f7;border-color:#53616b;background:radial-gradient(circle,#61707a,#26343d);box-shadow:0 0 7px rgba(190,206,216,.18)}
      .zone-status{display:flex;align-items:center;gap:7px;min-width:0;color:#bac4cd;font-size:clamp(11px,1.05vw,14px)}
      .zone-status i{width:9px;height:9px;flex:none;border-radius:50%;background:#98a4ad}
      .zone.heat .zone-status i{background:#ff2446}.zone.cool .zone-status i{background:#08c9f1}
      .zone.idle .zone-status i{background:#10ee36}.zone.off .zone-status i{background:#89949c}
      .reading{display:flex;align-items:baseline;gap:5px;min-width:0}
      .reading b{font-size:clamp(15px,1.5vw,21px);white-space:nowrap}.reading small,.target small{font-size:10px}
      .current-stack,.controls-stack{display:contents}
      .target{display:flex;align-items:center;justify-content:space-between;gap:4px;min-width:0}
      .target small{display:none}
      .target b{min-width:33px;text-align:center;font-size:clamp(14px,1.4vw,20px);white-space:nowrap}
      .adjust{display:grid;place-items:center;width:40px;height:40px;flex:none;border:1px solid #576772;border-radius:10px;
        background:linear-gradient(145deg,#4d5b65,#26333c 72%);box-shadow:0 3px 6px rgba(0,0,0,.32);font-weight:700}
      .adjust:focus-visible,.power:focus-visible,.equipment-mode:focus-visible,.equipment-select:focus-visible{outline:2px solid #31d9fc;outline-offset:2px}
      .mode{min-width:0;font-size:12px;color:var(--secondary-text-color)}
      .mode-select,.environment-input{max-width:100%;min-height:36px;padding:4px 7px;font:inherit;color:inherit;background:#101e28;border:1px solid #455864;border-radius:9px}
      .pending{grid-column:1/-1;color:var(--warning-color,#ffd06a);font-size:11px}
      .environment{grid-column:1/-1;display:flex;gap:12px;flex-wrap:wrap;padding:5px 0}
      .environment label{display:flex;gap:5px;align-items:center;font-size:12px}
      .environment input{max-width:65px}
      .zones{min-width:0}.empty{padding:10px;color:var(--secondary-text-color)}
      .pulse{animation:cm-pulse 2s ease-in-out infinite}
      .fan-spin{animation:cm-fan-spin 2s linear infinite;transform-origin:center}
      @keyframes cm-pulse{0%,100%{filter:drop-shadow(0 0 1px currentColor)}50%{filter:drop-shadow(0 0 8px currentColor)}}
      @keyframes cm-fan-spin{to{transform:rotate(360deg)}}
      @media(max-width:1100px) and (min-width:701px){
        .labels,.zone{grid-template-columns:minmax(105px,1.25fr) minmax(78px,.8fr) minmax(60px,.6fr) minmax(40px,.4fr)
          minmax(108px,1.1fr) minmax(105px,1fr) minmax(60px,.5fr);gap:5px}
        .adjust{width:38px;height:40px}.summary-metric{padding:4px 9px}
      }
      @media(max-width:700px){
        ha-card{padding:10px;border-radius:16px}
        header{margin-bottom:8px;gap:6px}.title-group{gap:8px;flex-wrap:wrap}h1{font-size:19px}
        .health{font-size:11px;white-space:nowrap}.equipment-select{max-width:52vw;padding:6px 23px 6px 9px;font-size:13px}
        .summary{min-height:52px;padding:5px 6px;border-width:2px;border-radius:14px;margin-bottom:8px}
        .equipment-mode-controls{gap:5px}.equipment-mode{min-width:75px;min-height:40px;padding:4px 7px;gap:4px;font-size:14px;border-radius:11px}
        .equipment-mode ha-icon{--mdc-icon-size:21px}.summary-metric{min-width:56px;gap:5px;padding:3px 6px}
        .summary-metric ha-icon{--mdc-icon-size:20px}.summary-metric b{font-size:13px}.summary-metric small{font-size:9px}
        .gauge{width:34px;height:34px}.gauge:after{inset:5px}
        .labels{display:none}
        .zone{grid-template-columns:minmax(0,1fr) 50px minmax(128px,1.15fr);grid-template-rows:40px 32px;gap:2px 6px;
          min-height:80px;padding:5px 7px;border-radius:13px;margin-bottom:4px}
        .zone-name{grid-area:1/1/2/2;gap:5px}.details{gap:5px;font-size:13px}.details ha-icon{--mdc-icon-size:18px}
        .power{width:44px;height:44px}.power ha-icon{--mdc-icon-size:25px}
        .current-stack{display:contents}
        .current-temp{grid-area:1/2}.current-rh{grid-area:2/2}
        .reading{justify-content:center;gap:3px;line-height:1}
        .reading b{font-size:14px}.reading small{font-size:9px}
        .controls-stack{display:contents}
        .temp-target{grid-area:1/3}.humidity-target{grid-area:2/3}
        .target{justify-content:space-between;gap:2px}
        .target small{display:block;width:16px;flex:none;color:var(--secondary-text-color);font-size:9px}
        .target b{min-width:29px;font-size:13px}
        .adjust{width:40px;height:40px;border-radius:9px;font-size:17px}
        .zone-status{grid-area:2/1;gap:5px;font-size:10px;white-space:nowrap}
        .zone-status i{width:7px;height:7px}.mode{grid-area:3/1/-1/-1;justify-self:end}
        .mode-select{min-height:34px;font-size:12px}
        .pending{font-size:9px}
        .environment{padding:2px 0}
        footer{font-size:9px;margin-top:7px}
      }
      @media(max-width:350px){
        .health{font-size:10px}.zone{grid-template-columns:minmax(0,1fr) 48px minmax(0,1.05fr);gap:2px 3px;padding:4px}
        .details{font-size:11px}.power{width:40px;height:40px}.adjust{width:36px;height:38px}
        .target b{min-width:24px;font-size:12px}
      }
    `;
  }

}

class ClimateMasterHvacCardEditor extends HTMLElement {
  setConfig(config) { this._config = config || {}; this._render(); }
  set hass(hass) { this._hass = hass; this._render(); }
  _render() {
    if (!this._config) return;
    if (!this._form) {
      this.innerHTML = "<ha-form></ha-form>";
      this._form = this.querySelector("ha-form");
      this._form.addEventListener("value-changed", (event) => {
        this.dispatchEvent(new CustomEvent("config-changed", {
          bubbles: true, composed: true,
          detail: { config: { ...this._config, ...event.detail.value } },
        }));
      });
    }
    this._form.hass = this._hass;
    this._form.data = {
      name: this._config.name || "ClimateMaster HVAC",
      equipment_entity: this._config.equipment_entity || "",
      zones: this._config.zones || [],
    };
    this._form.schema = [
      { name: "name", selector: { text: {} } },
      { name: "equipment_entity", selector: { entity: { domain: "sensor" } } },
      { name: "zones", selector: { entity: { multiple: true, domain: "climate" } } },
    ];
    this._form.computeLabel = (schema) => ({
      name: "Equipment name",
      equipment_entity: "Equipment Model entity (dynamic zones)",
      zones: "Standalone thermostat entities",
    })[schema.name];
  }
}

const DIAGNOSTIC_GROUPS = {
  "Equipment operation": ["960130", "960422", "960433"],
  "Geothermal loop": ["960442", "960445", "960446", "960447"],
  "Compressor": [],
  "Air delivery": ["960430"],
  "Domestic hot water": ["800145", "800150", "800148", "800457", "800458", "160142"],
  "Energy performance": [],
  "Faults": [],
};
const DIAGNOSTIC_NAMES = {
  "960130": "Operating mode", "960422": "Native unit capacity", "960433": "Central blower speed",
  "960442": "Loop flow rate", "960445": "Entering water temperature",
  "960446": "Leaving water temperature", "960447": "Loop water pressure",
  "960430": "Leaving air temperature", "800145": "DHW target", "800150": "DHW mode",
  "800148": "DHW efficiency mode", "800457": "DHW upper water temperature",
  "800458": "DHW lower water temperature", "160142": "DHW heating activity",
};

class ClimateMasterDiagnosticsCard extends HTMLElement {
  constructor() { super(); this.attachShadow({ mode: "open" }); }
  static getConfigElement() { return document.createElement("climatemaster-diagnostics-editor"); }
  static getStubConfig() { return { equipment_entity: "" }; }
  setConfig(config) { this._config = config || {}; this._render(); }
  set hass(hass) { this._hass = hass; this._render(); }
  getCardSize() { return 6; }
  _historyEntityForParameter(parameterId) {
    return (this._config?.history_entities || []).find((id) =>
      this._hass.states[id]?.attributes?.parameter_id === Number(parameterId));
  }
  _render() {
    if (!this._config || !this._hass) return;
    const state = this._hass.states[this._config.equipment_entity];
    const attrs = state?.attributes || {};
    const age = Date.now() - Date.parse(state?.last_reported || state?.last_updated || "");
    const fresh = Boolean(state && !["unknown", "unavailable"].includes(state.state) &&
      Number.isFinite(age) && age >= -60000 && age <= MAX_STALE_MS);
    const measurements = attrs.measurements || {};
    const groups = Object.entries(DIAGNOSTIC_GROUPS).map(([group, ids]) => {
      const rows = ids.filter((id) => measurements[id]).map((id) => {
        const metric = measurements[id];
        const current = fresh && metric.fresh && metric.value != null && metric.value !== "";
        const historyEntity = this._historyEntityForParameter(id);
        const provenance = [
          metric.source_device_id && `Device ${metric.source_device_id}`,
          metric.measured_at && `Measured ${metric.measured_at}`,
        ].filter(Boolean).join(" · ");
        return `<button class="metric ${current ? "" : "muted"}" data-id="${id}" aria-label="${DIAGNOSTIC_NAMES[id]}: ${current ? this._escape(metric.value) : "stale or unavailable"}" ${historyEntity ? "" : "disabled"}>
          <span>${DIAGNOSTIC_NAMES[id]}</span><b>${current ? this._escape(metric.value) : "—"} ${this._escape(metric.unit || "")}</b>
          <small>${metric.native ? "Native measurement" : "Unavailable"} · ${current ? "Current" : "Stale / unavailable"}${provenance ? ` · ${this._escape(provenance)}` : ""}</small></button>`;
      }).join("");
      return `<section class="diagnostic-group"><h2>${group}</h2>${rows
        ? `<div class="metrics">${rows}</div>`
        : '<p class="empty">No cached native data available.</p>'}</section>`;
    }).join("");
    const loop = attrs.loop_temperature_difference;
    const calculated = fresh && loop?.measurement_kind === "calculated" &&
      loop.freshness === "fresh" && Number.isFinite(loop.value)
      ? `${this._escape(loop.value)} ${this._escape(loop.unit)}` : "Unavailable";
    this.shadowRoot.innerHTML = `<style>${SHARED_THEME}${ClimateMasterDiagnosticsCard.styles}</style><ha-card>
      <header><h1>Equipment diagnostics</h1><span class="page-status ${fresh ? "online" : ""}">${fresh ? this._escape(state.state) : "Stale / unavailable"}</span></header>
      ${groups}
      <section class="diagnostic-group"><h2>Calculated loop differential</h2><div class="calculated"><i aria-hidden="true"></i><b>${calculated}</b></div></section>
      <footer>Select a metric to open Home Assistant history when its native entity is configured.</footer>
      </ha-card>`;
    this.shadowRoot.querySelectorAll(".metric:not(:disabled)").forEach((button) => button.addEventListener("click", () => {
      const entity = this._historyEntityForParameter(button.dataset.id);
      if (entity) this.dispatchEvent(new CustomEvent("hass-more-info", {
        bubbles: true, composed: true, detail: { entityId: entity },
      }));
    }));
  }
  _escape(value) { return String(value ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]); }
  static get styles() { return `
    :host{display:block}.page-status{margin-left:auto}
    .diagnostic-group{margin-top:15px}
    .metrics{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}
    .metric{min-width:0;text-align:left;color:inherit;border:1px solid #344651;border-radius:13px;padding:12px;
      background:linear-gradient(145deg,#14232e,#08131c)}
    .metric:not(:disabled){cursor:pointer}.metric:disabled{cursor:default;opacity:.72}
    .metric span,.metric small{display:block}.metric span{font-size:13px;color:#c6d0d8}
    .metric b{display:block;margin-top:7px;font-size:clamp(16px,1.6vw,22px)}
    .metric small{margin-top:6px;font-size:10px;line-height:1.35}
    .muted{opacity:.62}.empty{margin:5px 0;color:var(--secondary-text-color)}
    .calculated{display:flex;align-items:center;gap:12px;border:1px solid #344651;border-radius:13px;padding:12px;
      background:linear-gradient(145deg,#14232e,#08131c);font-size:18px}
    .calculated i{width:24px;height:24px;border:3px solid #10df39;border-radius:50%;box-shadow:0 0 10px rgba(16,223,57,.25)}
    @media(max-width:700px){.metrics{grid-template-columns:repeat(2,minmax(0,1fr));gap:6px}.metric{padding:9px}.metric small{font-size:9px}}
`; }
}

class ClimateMasterDiagnosticsEditor extends HTMLElement {
  setConfig(config) { this._config = config || {}; this._render(); }
  set hass(hass) { this._hass = hass; this._render(); }
  _render() {
    if (!this._config) return;
    if (!this._form) {
      this.innerHTML = "<ha-form></ha-form>";
      this._form = this.querySelector("ha-form");
      this._form.addEventListener("value-changed", (event) => this.dispatchEvent(new CustomEvent("config-changed", {
        bubbles: true, composed: true, detail: { config: { ...this._config, ...event.detail.value } },
      })));
    }
    this._form.hass = this._hass;
    this._form.data = { equipment_entity: this._config.equipment_entity || "", history_entities: this._config.history_entities || [] };
    this._form.schema = [
      { name: "equipment_entity", selector: { entity: { domain: "sensor" } } },
      { name: "history_entities", selector: { entity: { multiple: true, domain: "sensor" } } },
    ];
    this._form.computeLabel = (s) => s.name === "equipment_entity" ? "Equipment Model entity" : "Native diagnostic sensors for history links (optional)";
  }
}

class ClimateMasterDhwCard extends HTMLElement {
  constructor() { super(); this.attachShadow({ mode: "open" }); }
  static getConfigElement() { return document.createElement("climatemaster-dhw-editor"); }
  static getStubConfig() { return { entities: [] }; }
  setConfig(config) { this._config = config || {}; this._render(); }
  set hass(hass) { this._hass = hass; this._render(); }
  getCardSize() { return Math.max(2, (this._config?.entities?.length || 1) * 2); }
  _render() {
    if (!this._config || !this._hass) return;
    let availableCount = 0;
    const tiles = (this._config.entities || []).map((id) => {
      const s = this._hass.states[id]; const a = s?.attributes || {};
      const stamp = Date.parse(s?.last_reported || s?.last_updated || "");
      const age = Date.now() - stamp;
      const current = s && Number.isFinite(stamp) && age >= -60000 && age <= MAX_STALE_MS &&
        !["unknown", "unavailable"].includes(s.state);
      if (current) availableCount += 1;
      const unit = a.temperature_unit || "°";
      return `<article class="${current ? "" : "muted"}"><h2>${this._escape(a.friendly_name || id)}</h2>
        <div class="values"><span><small>Water</small><b>${current && a.current_temperature != null ? this._escape(a.current_temperature + unit) : "—"}</b></span>
        <span><small>Target</small><b>${current && a.target_temperature != null ? this._escape(a.target_temperature + unit) : "—"}</b></span>
        <span><small>Operation</small><b>${current ? this._escape(a.current_operation || s.state) : "Unavailable"}</b></span></div>
        <small>${current ? "Native water heater entity" : "Stale / unavailable"}</small></article>`;
    }).join("");
    this.shadowRoot.innerHTML = `<style>${SHARED_THEME}${ClimateMasterDhwCard.styles}</style><ha-card>
      <header><h1>${this._escape(this._config.name || "Domestic hot water")}</h1><span class="page-status ${tiles ? "online" : ""}">${!tiles ? "No mapped entities" : availableCount ? "Available" : "Stale / unavailable"}</span></header>
      <div class="tiles">${tiles || "<p>Select supported native water heater entities in the card editor.</p>"}</div>
      <footer><span class="dhw-readonly"><i aria-hidden="true"></i>Read only</span> Targets and operation are shown only from native water heater state</footer></ha-card>`;
  }
  _escape(value) { return String(value ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]); }
  static get styles() { return `
    :host{display:block}
    .tiles{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
    article{min-width:0;border:1px solid #344651;border-radius:15px;padding:14px;background:linear-gradient(145deg,#14232e,#08131c);
      box-shadow:0 3px 9px rgba(0,0,0,.2)}
    article h2{margin:0 0 12px;font-size:clamp(15px,1.5vw,19px)}
    .values{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;padding:10px 0;border-top:1px solid #334650;border-bottom:1px solid #334650}
    .values small,article>small{display:block;color:var(--secondary-text-color,#b8c2cc);font-size:11px}
    .values b{display:block;margin-top:5px;font-size:clamp(16px,1.8vw,23px)}
    article>small{margin-top:9px}
    .muted{opacity:.62}
    .dhw-readonly{display:inline-flex;align-items:center;gap:7px;border:1px solid #3a4d57;border-radius:999px;padding:7px 11px;color:#c3cdd5;font-size:11px}
    .dhw-readonly i{width:9px;height:9px;border-radius:50%;background:#10dd38}
    @media(max-width:700px){.tiles{grid-template-columns:1fr;gap:7px}article{padding:11px}.values{gap:5px}.values b{font-size:17px}.values small{font-size:10px}}
`; }
}
class ClimateMasterDhwEditor extends HTMLElement {
  setConfig(config) { this._config = config || {}; this._render(); }
  set hass(hass) { this._hass = hass; this._render(); }
  _render() {
    if (!this._config) return;
    if (!this._form) {
      this.innerHTML = "<ha-form></ha-form>";
      this._form = this.querySelector("ha-form");
      this._form.addEventListener("value-changed", (event) => this.dispatchEvent(new CustomEvent("config-changed", {
        bubbles: true, composed: true, detail: { config: { ...this._config, ...event.detail.value } },
      })));
    }
    this._form.hass = this._hass;
    this._form.data = { name: this._config.name || "Domestic hot water", entities: this._config.entities || [] };
    this._form.schema = [
      { name: "name", selector: { text: {} } },
      { name: "entities", selector: { entity: { multiple: true, domain: "water_heater" } } },
    ];
    this._form.computeLabel = (s) => s.name === "name" ? "Display name" : "Supported native water heater entities";
  }
}

const CARD_DEFINITIONS = [
  [CARD_TYPE, ClimateMasterHvacCard, "climatemaster-hvac-card-editor", ClimateMasterHvacCardEditor,
    "ClimateMaster HVAC", "Responsive equipment status and dynamically discovered thermostat zones."],
  ["climatemaster-diagnostics-card", ClimateMasterDiagnosticsCard, "climatemaster-diagnostics-editor",
    ClimateMasterDiagnosticsEditor, "ClimateMaster Diagnostics", "Shared native equipment diagnostics and history links."],
  ["climatemaster-dhw-card", ClimateMasterDhwCard, "climatemaster-dhw-editor", ClimateMasterDhwEditor,
    "ClimateMaster Domestic Hot Water", "Read-only view of native Home Assistant water heater entities."],
];
window.customCards = window.customCards || [];
for (const [type, card, editor, editorClass, name, description] of CARD_DEFINITIONS) {
  if (!customElements.get(type)) customElements.define(type, card);
  if (!customElements.get(editor)) customElements.define(editor, editorClass);
  if (!window.customCards.some((item) => item.type === type)) window.customCards.push({ type, name, description });
}
