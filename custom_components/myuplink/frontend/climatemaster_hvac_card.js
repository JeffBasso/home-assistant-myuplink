/* ClimateMaster card. Zone controls use native HA climate services; shared modes are coordinated by the native backend when configured. */
const CARD_TYPE = "climatemaster-hvac-card";
const MODE_REQUEST_TIMEOUT_MS = 12 * 60 * 1000;
const TARGET_TEMPERATURE_FEATURE = 1;
const TARGET_HUMIDITY_FEATURE = 4;
const FAN_MODE_FEATURE = 8;
const MAX_STALE_MS = 25 * 60 * 1000;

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
      const environment = writable && this._hass?.callService && (fanModes.length || humidityTarget)
        ? `<div class="environment">
          ${fanModes.length ? `<label>Fan <select class="environment-input" data-kind="fan_mode" data-entity="${this._escape(entityId)}" aria-label="${this._escape(name)} fan mode" ${environmentDisabled}>
            ${fanModes.includes(attrs.fan_mode) ? "" : '<option value="" selected disabled>Unknown</option>'}
            ${fanModes.map((item) => `<option value="${this._escape(item)}" ${item === attrs.fan_mode ? "selected" : ""}>${this._escape(item)}</option>`).join("")}
          </select></label>` : ""}
          ${humidityTarget ? `<label>Humidity target <input class="environment-input" data-kind="humidity" data-entity="${this._escape(entityId)}"
            aria-label="${this._escape(name)} humidity target" type="number" min="${humidityTarget.minimum}" max="${humidityTarget.maximum}"
            step="${humidityTarget.step}" value="${humidityTarget.target}" ${environmentDisabled}>%</label>` : ""}
        </div>` : "";
      const canAdjust = Boolean(writable && Number.isFinite(number(attrs.temperature)) &&
        Number.isFinite(features) && (features & TARGET_TEMPERATURE_FEATURE) &&
        Number.isFinite(Number(attrs.target_temp_step)) && Number(attrs.target_temp_step) > 0 &&
        Number.isFinite(Number(attrs.min_temp)) && Number.isFinite(Number(attrs.max_temp)));
      const canToggle = Boolean(writable && this._hass?.callService &&
        nativeModes.includes(climateMode === "off" ? equipmentMode : "off"));
      return `<article class="zone ${!available ? "muted" : operating}" data-entity="${this._escape(entityId || "")}">
        <div class="zone-name"><button class="details" data-entity="${this._escape(entityId || "")}" aria-label="Open ${this._escape(name)} thermostat details"><ha-icon icon="mdi:thermostat" aria-hidden="true"></ha-icon><span>${this._escape(name)}</span></button>
          ${entityId ? `<button class="zone-action power ${operating && available ? "pulse" : ""}" data-action="toggle" data-entity="${this._escape(entityId)}" aria-label="${powerLabel}: ${this._escape(name)}" ${canToggle && (!pending || pending.failed) ? "" : "disabled"}><ha-icon icon="${powerIcon}"></ha-icon></button>` : ""}</div>
        <span class="status" title="${this._escape(status)}"><i class="${operating && available ? "pulse" : ""}"></i>${this._escape(status)}</span>
        <span class="reading"><b>${renderedValue(current, unit)}</b><small>Room</small></span>
        <span class="reading"><b>${renderedValue(humidity, "%")}</b><small>RH</small></span>
        <span class="reading target"><button class="zone-action adjust" data-action="down" data-entity="${this._escape(entityId || "")}" aria-label="Decrease ${this._escape(name)} setpoint" ${canAdjust && (!pending || pending.failed) ? "" : "disabled"}>−</button><b>${renderedValue(target, unit)}</b><button class="zone-action adjust" data-action="up" data-entity="${this._escape(entityId || "")}" aria-label="Increase ${this._escape(name)} setpoint" ${canAdjust && (!pending || pending.failed) ? "" : "disabled"}>+</button><small>Setpoint</small></span>
        <span class="mode">${modeControl}</span>
        ${environment}
        ${pendingLabel ? `<small class="pending">${pendingLabel}</small>` : ""}
      </article>`;
    }).join("");
    this.shadowRoot.innerHTML = `<style>${ClimateMasterHvacCard.styles}</style><ha-card>
      <header><h1>${this._escape(model?.attributes?.equipment_name || cfg.name)}</h1>
      <span class="health ${online ? "online" : ""}">${standalone ? "Thermostats" : !modelFresh ? "Stale / unavailable" : state}</span></header>
      ${standalone ? "" : `<section class="summary" aria-label="Equipment status">
        <div><ha-icon icon="mdi:thermostat"></ha-icon><span><b>${this._escape(mode)}</b><small>Unit mode</small></span></div>
        <div><ha-icon class="${fanActive ? "fan-spin" : ""}" icon="mdi:fan"></ha-icon><span><b>${this._escape(fanText)}</b><small>Fan telemetry</small></span></div>
        <div><i class="gauge" style="--capacity:${capacity ?? 0}%"></i><span><b>${capacity === null ? "—" : capacity + "%"}</b><small>Utilization</small></span></div>
      </section>`}
      <div class="labels"><span>Zone</span><span>Activity</span><span>Temp</span><span>RH</span><span>Setpoint</span><span>Mode</span></div>
      <section class="zones">${rows || '<p class="empty">Choose an Equipment Model or thermostat in the card editor.</p>'}</section>
      <footer>Controls use each mapped Home Assistant thermostat. Pending requests remain separate from reported state.</footer></ha-card>`;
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
        else if (button.dataset.action === "toggle") {
          const current = String(this._state(entityId)?.state || "").toLowerCase();
          this._setZoneEnabled(entityId, current === "off", modeRecord?.value);
        }
      }));
  }
  static get styles() {
    return `
      :host{display:block;color:var(--primary-text-color);--edge:var(--divider-color,#344653);font-variant-numeric:tabular-nums}
      ha-card{display:block;box-sizing:border-box;max-width:100%;padding:clamp(10px,2vw,18px);background:var(--ha-card-background,var(--card-background-color,#0c1721))}
      header,.summary,.summary>div{display:flex;align-items:center}header{justify-content:space-between;gap:8px;margin-bottom:10px}
      h1{font-size:clamp(19px,3vw,25px);line-height:1.2;margin:0}.health{font-size:12px;text-transform:capitalize;color:var(--secondary-text-color)}
      .health:before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;background:#89939c;margin-right:6px}
      .health.online:before{background:#49c982}.summary{min-height:54px;border:1px solid var(--edge);border-radius:12px;margin-bottom:8px;background:var(--secondary-background-color,rgba(255,255,255,.035))}
      .summary>div{flex:1;justify-content:center;gap:7px;padding:6px;min-width:0}.summary>div+div{border-left:1px solid var(--edge)}
      .summary ha-icon{--mdc-icon-size:21px;color:var(--secondary-text-color)}b,small{display:block}
      small{font-size:10px;color:var(--secondary-text-color);margin-top:2px}.summary b{font-size:13px}
      .gauge{width:21px;height:21px;flex:none;border-radius:50%;background:conic-gradient(#60c999 var(--capacity),#46515a 0);position:relative}
      .gauge:after{content:"";position:absolute;inset:4px;border-radius:50%;background:var(--card-background-color,#0c1721)}
      .labels,.zone{display:grid;grid-template-columns:minmax(120px,1.3fr) minmax(78px,.8fr) repeat(3,minmax(68px,.65fr)) minmax(55px,.5fr);align-items:center;gap:7px}
      .labels{padding:3px 10px;color:var(--secondary-text-color);font-size:11px}
      .zone{box-sizing:border-box;width:100%;min-width:0;text-align:left;font:inherit;color:inherit;border:1px solid var(--edge);border-radius:10px;background:var(--secondary-background-color,rgba(255,255,255,.035));padding:8px 10px;margin:0 0 5px;min-height:54px}
      .zone:not(:disabled){cursor:pointer}.zone:focus-visible{outline:2px solid var(--primary-color)}.zone:disabled{opacity:.85}
      .zone-name{display:flex;align-items:center;gap:7px;font-weight:600;overflow-wrap:anywhere}.zone-name ha-icon{color:var(--secondary-text-color);--mdc-icon-size:19px}
      .details,.zone-action{font:inherit;color:inherit;border:0;background:transparent;cursor:pointer}.details{display:flex;align-items:center;gap:7px;text-align:left;min-width:0;font-weight:600}.zone-action:disabled{opacity:.45;cursor:default}.power{display:grid;place-items:center;flex:none;border:1px solid var(--edge);border-radius:50%;width:32px;height:32px}.power ha-icon{--mdc-icon-size:19px}.target{display:flex;align-items:center;justify-content:space-around;gap:3px}.target small{position:absolute;clip:rect(0 0 0 0)}.adjust{width:26px;height:28px;border-radius:7px;background:var(--secondary-background-color,#25333d);font-weight:700}.pending{grid-column:1/-1;color:var(--warning-color,#e3b55c);font-size:10px}
      .status{display:flex;align-items:center;gap:6px;font-size:12px;color:var(--secondary-text-color)}
      .status i{width:7px;height:7px;border-radius:50%;background:#9099a2;flex:none}
      .zone.heat .status i{background:#ed655f}.zone.cool .status i{background:#44bde9}.zone.muted{opacity:.7}
      .zone.heat .status{color:#ed817b}.zone.cool .status{color:#6ccdf1}.zone.heat .power{color:#ed655f}.zone.cool .power{color:#44bde9}.pulse{animation:cm-pulse 2s ease-in-out infinite}
      .fan-spin{animation:cm-fan-spin 2s linear infinite;transform-origin:center}
      .reading b{font-size:16px}.reading small{font-size:10px}.mode{font-size:12px;color:var(--secondary-text-color)}
      footer{font-size:10px;color:var(--secondary-text-color);padding:3px 2px}.empty{color:var(--secondary-text-color);padding:10px}
      @keyframes cm-pulse{0%,100%{box-shadow:0 0 1px currentColor}50%{box-shadow:0 0 7px currentColor}}
      .environment{grid-column:1/-1;display:flex;gap:12px;flex-wrap:wrap}
      .environment label{display:flex;gap:4px;align-items:center;font-size:12px}
      .environment input{max-width:65px}
      .environment-input,.mode-select{max-width:100%;font:inherit;color:inherit;background:var(--card-background-color,#0c1721);border:1px solid var(--edge);border-radius:4px}
      @keyframes cm-fan-spin{to{transform:rotate(360deg)}}
      @media(prefers-reduced-motion:reduce){.pulse,.fan-spin{animation:none}}
      @media(max-width:600px){.labels{display:none}.zone{grid-template-columns:minmax(78px,1fr) 42px minmax(45px,.55fr);gap:3px 5px;padding:4px 6px}
      .zone-name{grid-area:1/1}.status{grid-area:1/2/2/4;justify-self:end;font-size:10px}.zone .reading:nth-of-type(2){grid-area:2/1}.zone .reading:nth-of-type(3){grid-area:2/2}.zone .reading:nth-of-type(4){grid-area:2/3}.zone .mode{grid-area:3/3;justify-self:end}
      .reading{display:flex;align-items:baseline;gap:4px}.reading b{font-size:15px}.reading small{font-size:9px}
      .summary>div{gap:3px;padding:4px 2px}.summary ha-icon{--mdc-icon-size:16px}.summary b{font-size:11px}.summary small{font-size:9px}}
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
      return `<section><h2>${group}</h2>${rows
        ? `<div class="metrics">${rows}</div>`
        : '<p class="empty">No cached native data available.</p>'}</section>`;
    }).join("");
    const loop = attrs.loop_temperature_difference;
    const calculated = fresh && loop?.measurement_kind === "calculated" &&
      loop.freshness === "fresh" && Number.isFinite(loop.value)
      ? `${this._escape(loop.value)} ${this._escape(loop.unit)}` : "Unavailable";
    this.shadowRoot.innerHTML = `<style>${ClimateMasterDiagnosticsCard.styles}</style><ha-card>
      <header><h1>Equipment diagnostics</h1><span>${fresh ? this._escape(state.state) : "Stale / unavailable"}</span></header>
      ${groups}
      <section><h2>Calculated loop differential</h2><div>${calculated}</div></section>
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
  static get styles() { return `:host{display:block}ha-card{display:block;box-sizing:border-box;max-width:100%;padding:14px}header{display:flex;justify-content:space-between;align-items:center}
    h1{font-size:20px;margin:0}h2{font-size:14px;margin:14px 0 6px}.metrics{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px}
    .metric{font:inherit;text-align:left;color:inherit;border:1px solid var(--divider-color,#344653);border-radius:8px;padding:8px;background:var(--secondary-background-color,transparent)}
    .metric:not(:disabled){cursor:pointer}.metric:disabled{cursor:default;opacity:.75}
    .metric span,.metric small{display:block}.metric b{display:block;margin-top:4px}.metric small{font-size:10px;color:var(--secondary-text-color);margin-top:4px}
    .muted{opacity:.65}.empty{font-size:12px;color:var(--secondary-text-color);margin:4px 0}
    footer{font-size:10px;color:var(--secondary-text-color);margin-top:10px}
    @media(max-width:600px){.metrics{grid-template-columns:repeat(2,minmax(0,1fr))}}</style>`; }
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
    const tiles = (this._config.entities || []).map((id) => {
      const s = this._hass.states[id]; const a = s?.attributes || {};
      const stamp = Date.parse(s?.last_reported || s?.last_updated || "");
      const age = Date.now() - stamp;
      const current = s && Number.isFinite(stamp) && age >= -60000 && age <= MAX_STALE_MS &&
        !["unknown", "unavailable"].includes(s.state);
      const unit = a.temperature_unit || "°";
      return `<article class="${current ? "" : "muted"}"><h2>${this._escape(a.friendly_name || id)}</h2>
        <div class="values"><span><small>Water</small><b>${current && a.current_temperature != null ? this._escape(a.current_temperature + unit) : "—"}</b></span>
        <span><small>Target</small><b>${current && a.target_temperature != null ? this._escape(a.target_temperature + unit) : "—"}</b></span>
        <span><small>Operation</small><b>${current ? this._escape(a.current_operation || s.state) : "Unavailable"}</b></span></div>
        <small>${current ? "Native water heater entity" : "Stale / unavailable"}</small></article>`;
    }).join("");
    this.shadowRoot.innerHTML = `<style>${ClimateMasterDhwCard.styles}</style><ha-card>
      <header><h1>${this._escape(this._config.name || "Domestic hot water")}</h1></header>
      <div class="tiles">${tiles || "<p>Select supported native water heater entities in the card editor.</p>"}</div>
      <footer>Read only · Targets and write propagation are shown only through native entity state</footer></ha-card>`;
  }
  _escape(value) { return String(value ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]); }
  static get styles() { return `:host{display:block}ha-card{display:block;box-sizing:border-box;max-width:100%;padding:14px}header{display:flex;justify-content:space-between}
    h1{font-size:20px;margin:0}.tiles{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
    article{border:1px solid var(--divider-color,#344653);border-radius:9px;padding:10px;background:var(--secondary-background-color,transparent)}
    article h2{font-size:15px;margin:0 0 10px}.values{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px}
    .values small,article>small{display:block;color:var(--secondary-text-color);font-size:10px}.values b{display:block;margin-top:2px;font-size:16px}
    .muted{opacity:.65}footer{font-size:10px;color:var(--secondary-text-color);margin-top:10px}
    @media(max-width:600px){.tiles{grid-template-columns:1fr}}</style>`; }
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
