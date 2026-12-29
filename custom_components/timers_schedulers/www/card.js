/* Dashboard card of the Timers & Schedulers integration. */
const DOMAIN = "timers_schedulers";
const DEFAULT_ENTITY = `sensor.${DOMAIN}_active`;

const TEXTS = {
  en: {
    title: "Timers & schedules",
    timer: "Timer",
    schedule: "Schedule",
    timers: ["timer", "timers"],
    schedules: ["schedule", "schedules"],
    hours: "Hours",
    minutes: "Minutes",
    date: "Date (optional)",
    time: "Time",
    message: "Message",
    target: "Send to",
    both: "Phone and speakers",
    phone: "Phone only",
    start: "Start timer",
    save: "Schedule",
    empty: "No timers or schedules.",
    cancel: "Cancel",
    confirm: "Confirm?",
    left: "left",
    delivering: "delivering…",
    needDuration: "Enter the hours and/or minutes.",
    needTime: "Enter the time.",
    needMessage: "Enter the message.",
    missing: "Integration unavailable. Entity not found: ",
    entity: "Entity",
    cardTitle: "Title",
    description: "Create, follow and cancel timers and schedules.",
  },
  pt: {
    title: "Timers e agendamentos",
    timer: "Timer",
    schedule: "Agendar",
    timers: ["timer", "timers"],
    schedules: ["agendamento", "agendamentos"],
    hours: "Horas",
    minutes: "Minutos",
    date: "Data (opcional)",
    time: "Horário",
    message: "Mensagem",
    target: "Receber em",
    both: "Celular e caixas de som",
    phone: "Só no celular",
    start: "Iniciar timer",
    save: "Agendar",
    empty: "Nenhum timer ou agendamento.",
    cancel: "Cancelar",
    confirm: "Confirmar?",
    left: "restantes",
    delivering: "entregando…",
    needDuration: "Informe as horas e/ou os minutos.",
    needTime: "Informe o horário.",
    needMessage: "Informe a mensagem.",
    missing: "Integração indisponível. Entidade não encontrada: ",
    entity: "Entidade",
    cardTitle: "Título",
    description: "Crie, acompanhe e cancele timers e agendamentos.",
  },
};

const textsFor = (language) =>
  (language || navigator.language).toLowerCase().startsWith("pt")
    ? TEXTS.pt
    : TEXTS.en;

const STYLE = `
  ha-card { padding: 16px; }
  h2 { margin: 0; font-size: 1.25rem; font-weight: 500; }
  .counts { display: flex; flex-wrap: wrap; gap: 8px; margin: 12px 0; }
  .count { display: flex; align-items: center; gap: 6px; padding: 4px 12px;
    border-radius: 16px; background: var(--secondary-background-color); }
  .count b { font-size: 1.1rem; }
  ha-icon { --mdc-icon-size: 20px; color: var(--secondary-text-color); }
  .tabs { display: flex; border: 1px solid var(--divider-color);
    border-radius: 8px; overflow: hidden; }
  .tabs button { flex: 1; border-radius: 0; background: none;
    color: var(--primary-text-color); }
  .tabs button[aria-pressed="true"], .submit {
    background: var(--primary-color); color: var(--text-primary-color); }
  button { font: inherit; min-height: 40px; padding: 0 16px; border: 0;
    border-radius: 8px; cursor: pointer; }
  button:disabled { opacity: 0.5; cursor: default; }
  button:focus-visible, input:focus-visible, select:focus-visible {
    outline: 2px solid var(--primary-color); outline-offset: 2px; }
  form { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-top: 12px; }
  label { display: grid; gap: 4px; min-width: 0; font-size: 0.85rem;
    color: var(--secondary-text-color); }
  .wide { grid-column: 1 / -1; }
  input, select { font: inherit; font-size: 1rem; box-sizing: border-box; width: 100%;
    min-width: 0; height: 40px; padding: 0 10px; border-radius: 8px;
    border: 1px solid var(--divider-color); color: var(--primary-text-color);
    background: var(--card-background-color); }
  [hidden] { display: none !important; }
  .error { color: var(--error-color); }
  ul { list-style: none; margin: 16px 0 0; padding: 0; }
  li { display: flex; align-items: center; gap: 12px; padding: 10px 0;
    border-top: 1px solid var(--divider-color); }
  .info { flex: 1; min-width: 0; }
  .message { overflow-wrap: anywhere; }
  .detail { font-size: 0.85rem; color: var(--secondary-text-color);
    font-variant-numeric: tabular-nums; }
  .cancel { background: none; color: var(--error-color); padding: 0 8px; }
  .empty { margin: 16px 0 0; color: var(--secondary-text-color); }
`;

class TimersSchedulersCard extends HTMLElement {
  static getStubConfig() {
    return {};
  }

  static getConfigForm() {
    const texts = textsFor(document.documentElement.lang);
    return {
      schema: [
        { name: "title", selector: { text: {} } },
        {
          name: "entity",
          selector: { entity: { integration: DOMAIN, domain: "sensor" } },
        },
      ],
      computeLabel: (field) =>
        field.name === "title" ? texts.cardTitle : texts.entity,
    };
  }

  setConfig(config) {
    this._config = config;
    this._mode = this._mode || "timer";
    this._built = false;
    if (this._hass) this.hass = this._hass;
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._config) return;
    if (!this._built) this._build();
    const state = hass.states[this._entityId];
    // hass changes on every state change in the house; redraw only for ours.
    if (this._drawn && state === this._state) return;
    this._state = state;
    this._drawn = true;
    this._drawList();
  }

  get _entityId() {
    return this._config.entity || DEFAULT_ENTITY;
  }

  connectedCallback() {
    this._interval = setInterval(() => this._tick(), 1000);
    this._tick();
  }

  disconnectedCallback() {
    clearInterval(this._interval);
  }

  getCardSize() {
    return 6 + (this._state?.attributes.items?.length || 0);
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  _build() {
    const t = (this._t = textsFor(this._hass.language));
    const root = this.shadowRoot || this.attachShadow({ mode: "open" });
    root.innerHTML = `
      <style>${STYLE}</style>
      <ha-card>
        <h2></h2>
        <div class="counts">
          <span class="count"><ha-icon icon="mdi:timer-outline"></ha-icon><span id="timers"></span></span>
          <span class="count"><ha-icon icon="mdi:calendar-clock"></ha-icon><span id="schedules"></span></span>
        </div>
        <div class="tabs">
          <button type="button" data-mode="timer">${t.timer}</button>
          <button type="button" data-mode="schedule">${t.schedule}</button>
        </div>
        <form novalidate>
          <label data-for="timer">${t.hours}<input name="hours" type="number" inputmode="numeric" min="0" max="8760" step="1" placeholder="0"></label>
          <label data-for="timer">${t.minutes}<input name="minutes" type="number" inputmode="numeric" min="0" max="525600" step="1" placeholder="0"></label>
          <label data-for="schedule">${t.date}<input name="date" type="date"></label>
          <label data-for="schedule">${t.time}<input name="time" type="time"></label>
          <label class="wide">${t.message}<input name="message" type="text" autocomplete="off"></label>
          <label class="wide">${t.target}<select name="target">
            <option value="both">${t.both}</option>
            <option value="phone">${t.phone}</option>
          </select></label>
          <div class="wide error" role="alert" hidden></div>
          <button class="wide submit" type="submit"></button>
        </form>
        <p class="empty"></p>
        <ul></ul>
      </ha-card>`;
    this._$ = (selector) => root.querySelector(selector);
    this._$("h2").textContent = this._config.title || t.title;
    for (const tab of root.querySelectorAll(".tabs button")) {
      tab.addEventListener("click", () => this._setMode(tab.dataset.mode));
    }
    this._$("form").addEventListener("submit", (event) => {
      event.preventDefault();
      this._submit();
    });
    this._setMode(this._mode);
    this._built = true;
    this._drawn = false;
  }

  _setMode(mode) {
    this._mode = mode;
    for (const tab of this.shadowRoot.querySelectorAll(".tabs button")) {
      tab.setAttribute("aria-pressed", String(tab.dataset.mode === mode));
    }
    for (const label of this.shadowRoot.querySelectorAll("[data-for]")) {
      label.hidden = label.dataset.for !== mode;
    }
    this._$(".submit").textContent =
      mode === "timer" ? this._t.start : this._t.save;
    this._showError("");
  }

  _showError(text) {
    this._$(".error").textContent = text;
    this._$(".error").hidden = !text;
  }

  async _submit() {
    const fields = this._$("form").elements;
    const data = {
      message: fields.message.value.trim(),
      speakers: fields.target.value === "both",
    };
    let service;
    if (this._mode === "timer") {
      service = "start_timer";
      data.hours = Number(fields.hours.value);
      data.minutes = Number(fields.minutes.value);
      if (!(data.hours + data.minutes > 0))
        return this._showError(this._t.needDuration);
    } else {
      service = "schedule";
      data.time = fields.time.value;
      if (!data.time) return this._showError(this._t.needTime);
      if (fields.date.value) data.date = fields.date.value;
    }
    if (!data.message) return this._showError(this._t.needMessage);

    this._showError("");
    this._$(".submit").disabled = true;
    try {
      await this._hass.callService(DOMAIN, service, data, undefined, false);
      this._$("form").reset();
    } catch (err) {
      this._showError(await this._describe(err));
    } finally {
      this._$(".submit").disabled = false;
    }
  }

  async _describe(err) {
    if (err.translation_domain === DOMAIN) {
      const localize = await this._hass.loadBackendTranslation(
        "exceptions",
        DOMAIN
      );
      const text = localize(
        `component.${DOMAIN}.exceptions.${err.translation_key}.message`
      );
      if (text) return text;
    }
    return err.message || String(err);
  }

  async _cancel(id) {
    try {
      await this._hass.callService(DOMAIN, "cancel", { id }, undefined, false);
    } catch (err) {
      this._showError(await this._describe(err));
    }
  }

  _drawList() {
    const t = this._t;
    const items = this._state?.attributes.items || [];
    const timers = items.filter((item) => item.kind === "timer").length;
    const count = (selector, number, [one, many]) => {
      const bold = document.createElement("b");
      bold.textContent = number;
      this._$(selector).replaceChildren(bold, ` ${number === 1 ? one : many}`);
    };
    count("#timers", timers, t.timers);
    count("#schedules", items.length - timers, t.schedules);

    const missing = !this._state || this._state.state === "unavailable";
    this._$(".empty").hidden = items.length > 0;
    this._$(".empty").textContent = missing
      ? t.missing + this._entityId
      : t.empty;

    // Keep existing rows, so a cancel being confirmed is not interrupted.
    const list = this._$("ul");
    const rows = new Map([...list.children].map((row) => [row.dataset.id, row]));
    list.replaceChildren(
      ...items.map((item) => rows.get(item.id) || this._createRow(item))
    );
    this._tick();
  }

  _createRow(item) {
    const row = document.createElement("li");
    row.dataset.id = item.id;
    row.innerHTML = `<ha-icon></ha-icon>
      <div class="info"><div class="message"></div>
      <div class="detail"><span class="due"></span> · <span class="left"></span></div>
      <div class="detail target"></div></div>
      <button type="button" class="cancel"></button>`;
    row
      .querySelector("ha-icon")
      .setAttribute(
        "icon",
        item.kind === "timer" ? "mdi:timer-outline" : "mdi:calendar-clock"
      );
    // textContent: the message is typed by people and must not become HTML.
    row.querySelector(".message").textContent = item.message;
    row.querySelector(".target").textContent = item.speakers
      ? this._t.both
      : this._t.phone;
    row.querySelector(".due").textContent = new Date(item.due).toLocaleString(
      this._hass.language,
      {
        weekday: "short",
        day: "2-digit",
        month: "2-digit",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        // The integration works in the time zone of the house.
        timeZone: this._hass.config.time_zone,
      }
    );
    row.querySelector(".left").dataset.due = Date.parse(item.due);

    const button = row.querySelector(".cancel");
    button.textContent = this._t.cancel;
    button.addEventListener("click", () => {
      if (button.dataset.armed) {
        this._cancel(item.id);
        return;
      }
      button.dataset.armed = "1";
      button.textContent = this._t.confirm;
      setTimeout(() => {
        delete button.dataset.armed;
        button.textContent = this._t.cancel;
      }, 4000);
    });
    return row;
  }

  _tick() {
    if (!this._built) return;
    for (const element of this.shadowRoot.querySelectorAll(".left")) {
      const seconds = Math.ceil((element.dataset.due - Date.now()) / 1000);
      if (seconds <= 0) {
        element.textContent = this._t.delivering;
        continue;
      }
      const days = Math.floor(seconds / 86400);
      const clock = [
        Math.floor(seconds / 3600) % 24,
        Math.floor(seconds / 60) % 60,
        seconds % 60,
      ]
        .map((part) => String(part).padStart(2, "0"))
        .join(":");
      element.textContent = `${days ? `${days}d ` : ""}${clock} ${this._t.left}`;
    }
  }
}

window.customCards = window.customCards || [];
window.customCards.push({
  type: "timers-schedulers-card",
  name: "Timers & Schedulers",
  description: textsFor(navigator.language).description,
  preview: true,
});

// Home Assistant replaces window.customElements while it boots, and this file
// may load first. Anything defined before the replacement is lost, so wait for
// the app itself (hc-main on Cast) and only then define the card.
Promise.race(
  ["home-assistant", "hc-main"].map((tag) => customElements.whenDefined(tag))
).then(() => {
  if (!window.customElements.get("timers-schedulers-card")) {
    window.customElements.define("timers-schedulers-card", TimersSchedulersCard);
  }
});
