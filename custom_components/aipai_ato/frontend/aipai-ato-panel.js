/* AIPAI Smart ATO – sidebar panel for Home Assistant (no build step). */

const MODES = { timer: "Timer", traditional: "Schwimmer" };
const STATUS = {
  running: ["Aktiv", "ok"],
  pumping: ["Pumpe läuft", "info"],
  stopped: ["Gestoppt", "warn"],
  fault: ["Wassermangel / Pumpenfehler", "err"],
  unknown: ["Unbekannt", "warn"],
};

const STYLE = `
  :host { display:block; min-height:100vh; }
  header { display:flex; align-items:center; gap:12px; min-height:64px; padding:8px 16px; box-sizing:border-box;
           border-bottom:1px solid var(--aq-border); }
  header .title { flex:1; min-width:0; }
  header strong { display:block; font-size:19px; letter-spacing:-.02em; }
  header small { display:block; color:var(--aq-accent); font-size:13px; letter-spacing:.1em; text-transform:uppercase; }
  .wrap { max-width:1280px; margin:0 auto; padding:16px; display:grid; gap:16px;
          grid-template-columns:repeat(auto-fill, minmax(min(340px, 100%), 1fr)); }
  .card { padding:16px; display:flex; flex-direction:column; gap:12px; }
  .card h2 { margin:0; display:flex; align-items:center; gap:8px; flex-wrap:wrap; }
  .card h2 ha-icon { --mdc-icon-size:20px; color:var(--aq-accent); }
  .wide { grid-column:1 / -1; }
  .row { display:flex; align-items:center; justify-content:space-between; gap:8px; min-height:44px; }
  .row label { color:var(--aq-secondary); }
  .big { font-size:40px; font-weight:650; line-height:1; letter-spacing:-.025em; font-variant-numeric:tabular-nums; }
  .unit { font-size:18px; color:var(--aq-secondary); }
  .chip { padding:4px 12px; border-radius:999px; font-size:13px; font-weight:600; white-space:nowrap;
          border:1px solid currentColor; background:transparent; }
  .chip.ok { color:var(--aq-success); }
  .chip.info { color:var(--aq-accent); }
  .chip.warn { color:var(--aq-warning); }
  .chip.err { color:var(--aq-danger); }
  button { cursor:pointer; display:inline-flex; align-items:center; gap:6px; }
  button ha-icon { --mdc-icon-size:18px; }
  .btns { display:flex; flex-wrap:wrap; gap:8px; }
  input[type=number], select.in { width:120px; }
  .stats { display:grid; grid-template-columns:repeat(4, 1fr); gap:8px; text-align:center; }
  .stats div b { display:block; font-size:28px; font-weight:650; font-variant-numeric:tabular-nums; }
  .stats div span { font-size:13px; color:var(--aq-secondary); }
  .tankbox { display:flex; gap:16px; align-items:center; }
  .tankinfo { flex:1; display:flex; flex-direction:column; gap:6px; }
  .muted { color:var(--aq-secondary); font-size:13px; }
  .note { font-size:13px; color:var(--aq-secondary); background:var(--aq-bg); border:1px solid var(--aq-border);
          padding:8px 12px; border-radius:10px; }
  .note:empty { display:none; }
  .alert { font-size:14px; padding:8px 12px; border-radius:10px; border:1px solid var(--aq-danger); color:var(--aq-danger);
           background:color-mix(in srgb, var(--aq-danger) 10%, transparent); }
  .switch { position:relative; width:52px; height:32px; flex:none; }
  .switch input { opacity:0; width:0; height:0; }
  .switch .slider { position:absolute; inset:0; border-radius:16px; background:var(--aq-border); transition:.2s; cursor:pointer; }
  .switch .slider:before { content:""; position:absolute; height:24px; width:24px; left:4px; top:4px; border-radius:50%;
                           background:var(--aq-card); transition:.2s; }
  .switch input:checked + .slider { background:var(--aq-accent); }
  .switch input:checked + .slider:before { transform:translateX(20px); }
  .switch input:focus-visible + .slider { outline:3px solid var(--aq-accent); outline-offset:3px; }
  svg text { fill:var(--aq-secondary); font-size:10px; }
  .bar { fill:var(--aq-accent); opacity:.45; }
  .bar.today { opacity:1; }
  .pump-anim { animation:spin 1s linear infinite; transform-origin:center; }
  @keyframes spin { to { transform:rotate(360deg); } }
  .wave { animation:wave 3s ease-in-out infinite; }
  @keyframes wave { 0%,100% { transform:translateX(0); } 50% { transform:translateX(-20px); } }
  .steps { display:flex; gap:6px; }
  .steps span { flex:1; height:4px; border-radius:2px; background:var(--aq-border); }
  .steps span.on { background:var(--aq-accent); }
  .empty { margin:16px; padding:48px; text-align:center; border:1px solid var(--aq-border); border-radius:16px; }
  .seg { display:inline-flex; border:1px solid var(--aq-border); border-radius:10px; overflow:hidden; }
  .seg button { border:none; border-radius:0; background:transparent; color:var(--aq-secondary); padding:6px 12px; }
  .seg button.on, .seg button.on:hover:enabled { background:var(--aq-accent); color:var(--aq-on-accent); }
  .tline { fill:none; stroke:var(--aq-accent); stroke-width:2; vector-effect:non-scaling-stroke; }
  .tarea { fill:var(--aq-accent); opacity:.12; }
  .grid { stroke:var(--aq-border); stroke-width:1; vector-effect:non-scaling-stroke; }
  .logbox { max-height:360px; overflow:auto; border:1px solid var(--aq-border); border-radius:10px; }
  .logrow { display:grid; grid-template-columns:150px 22px 1fr; gap:8px; padding:6px 10px; font-size:13px;
            border-bottom:1px solid var(--aq-border); align-items:start; }
  .logrow:last-child { border-bottom:none; }
  .logrow .t { color:var(--aq-secondary); font-variant-numeric:tabular-nums; white-space:nowrap; }
  .logrow ha-icon { --mdc-icon-size:18px; }
  .lv-info ha-icon { color:var(--aq-accent); }
  .lv-warning ha-icon { color:var(--aq-warning); }
  .lv-error ha-icon { color:var(--aq-danger); }
  .lv-error { background:color-mix(in srgb, var(--aq-danger) 6%, transparent); }
  .tstats { display:flex; gap:18px; flex-wrap:wrap; font-size:14px; }
  .tstats b { font-weight:650; }
  @media (max-width:599px) {
    .wrap { padding:12px; }
    .stats div b { font-size:22px; }
    .logrow { grid-template-columns:22px 1fr; }
    .logrow .t { grid-column:1 / -1; }
  }
`;

// BEGIN AQUARIUM DESIGN
const AQUARIUM_DESIGN_CSS = "/* Aquarium Studio 0.2.0. Layout and device behavior stay with each component. */\n:host {\n  --aq-background:#f3f7f8;--aq-surface:#ffffff;--aq-text:#17323a;--aq-muted:#526970;\n  --aq-accent:#087b85;--aq-on-accent:#ffffff;--aq-border:#d4e1e5;\n  --aq-success:#176b50;--aq-warning:#805000;--aq-danger:#b52e43;\n  color-scheme:light;\n}\n@media(prefers-color-scheme:dark){:host(:not([data-aquarium-theme=\"light\"])) {\n  --aq-background:#0b151b;--aq-surface:#12232c;--aq-text:#eaf3f5;--aq-muted:#a1b4bc;\n  --aq-accent:#59d6cf;--aq-on-accent:#0b151b;--aq-border:#34505c;\n  --aq-success:#76d5b0;--aq-warning:#f5c56b;--aq-danger:#ff9bab;color-scheme:dark;\n}}\n:host([data-aquarium-theme=\"dark\"]) {\n  --aq-background:#0b151b;--aq-surface:#12232c;--aq-text:#eaf3f5;--aq-muted:#a1b4bc;\n  --aq-accent:#59d6cf;--aq-on-accent:#0b151b;--aq-border:#34505c;\n  --aq-success:#76d5b0;--aq-warning:#f5c56b;--aq-danger:#ff9bab;color-scheme:dark;\n}\n:host {\n  --aq-bg:var(--primary-background-color,var(--aq-background));\n  --aq-card:var(--card-background-color,var(--aq-surface));\n  --aq-fg:var(--primary-text-color,var(--aq-text));\n  --aq-secondary:var(--secondary-text-color,var(--aq-muted));\n  --reef:var(--aq-accent);--ink:var(--aq-fg);--text:var(--aq-fg);\n  --muted:var(--aq-secondary);--sub:var(--aq-secondary);--blue:var(--aq-accent);\n  --line:var(--aq-border);--card:var(--aq-card);\n  display:block;color:var(--aq-fg);background:var(--aq-bg);\n  font:400 16px/1.5 -apple-system,BlinkMacSystemFont,\"Segoe UI\",sans-serif;\n}\n*{box-sizing:border-box}\n.app,main{background:var(--aq-bg)}\nheader,.head{background:var(--aq-bg);border-color:var(--aq-border);color:var(--aq-fg)}\nmain{max-width:1280px;margin-inline:auto}\nh1{font-size:clamp(30px,4vw,44px);line-height:1.15;letter-spacing:-.035em;font-weight:650}\nh2,.card h2,.box h2,.panel h2{font-size:18px;line-height:1.35;letter-spacing:-.015em;font-weight:650}\nh3{font-size:15px}.eyebrow,.brand small{color:var(--aq-accent);font-size:13px;letter-spacing:.1em}\np,small,footer,.muted,.subtle,.intro,.section-note,.hero-caption,\n.metric small,.metric-head,.metric-foot,.value small,.metric .value small,\n.toolbar label,.field,.range,.range-label,.active-scene,.chart h3 small,\n.dial small,.dial-inner small,.range-row small,.mode-note span,.firmware-lamp dt{\n  color:var(--aq-secondary);font-size:13px;line-height:1.5;\n}\n.card,.panel,.box,.metric,.editor,article,ha-card,.control-tile,.summary,.transfer-card{\n  color:var(--aq-fg);background:var(--aq-card);border:1px solid var(--aq-border);\n  border-radius:16px;box-shadow:none;backdrop-filter:none;\n}\n.metric:before{background:var(--aq-accent)}\n.value,.aq-value,.dial b,.dial-value,.summary-number{color:var(--aq-fg);font-variant-numeric:tabular-nums;font-weight:650}\n.value{font-size:36px;letter-spacing:-.025em}.summary .eyebrow{color:var(--aq-accent)}.summary .subtle{color:var(--aq-secondary)}\nbutton,select,input:not([type=range]):not([type=checkbox]):not([type=radio]){\n  min-height:44px;border:1px solid var(--aq-border);border-radius:10px;\n  background:var(--aq-card);color:var(--aq-fg);font:inherit;padding:10px 14px;\n}\nbutton{font-size:14px;font-weight:600;box-shadow:none}\nbutton:hover:enabled{background:var(--aq-bg);border-color:var(--aq-accent);transform:none}\nbutton.primary,.tabs button[aria-pressed=true],.tabs .selected,.period .active{\n  color:var(--aq-on-accent);background:var(--aq-accent);border-color:var(--aq-accent);box-shadow:none;\n}\nbutton.primary:hover:enabled{color:var(--aq-on-accent);background:var(--aq-accent)}\n.secondary,.tabs,.period{background:var(--aq-bg);border-color:var(--aq-border)}\n.tabs button{color:var(--aq-secondary);background:transparent}\n.tabs button[aria-pressed=true],.tabs button.selected{color:var(--aq-on-accent);background:var(--aq-accent)}\nnav{border-color:var(--aq-border)}nav .active{color:var(--aq-accent);border-color:var(--aq-accent)}\n.point-list button[aria-pressed=true]{background:var(--aq-bg);color:var(--aq-accent);border-color:var(--aq-accent)}\nbutton:disabled,select:disabled,input:disabled{opacity:.55;cursor:not-allowed}\n:focus-visible,input:focus-visible,select:focus-visible,button:focus-visible,summary:focus-visible{\n  outline:3px solid var(--aq-accent);outline-offset:3px;\n}\ninput[type=range]{accent-color:var(--c,var(--aq-accent));min-height:44px}\n:host(jebao-studio-panel) input[type=range]{height:44px;background:transparent}\n:host(jebao-studio-panel) input[type=range]::-webkit-slider-runnable-track{height:5px;border-radius:8px;background:linear-gradient(90deg,var(--aq-accent) var(--value),var(--aq-border) var(--value))}\n:host(jebao-studio-panel) input[type=range]::-webkit-slider-thumb{margin-top:-7.5px}\n:host(jebao-studio-panel) input[type=range]::-moz-range-track{height:5px;border-radius:8px;background:var(--aq-border)}\ninput[type=checkbox],input[type=radio]{accent-color:var(--aq-accent)}\n.control-label,.range-label,.mode-picker{color:var(--aq-fg)}\n.control-label output,.control-label>span:last-child{color:var(--aq-accent)}\n.pill,.tag,.badge,.status,.mode-note,.studio-item,.metric,.entity-code,details,.group-member{\n  background:var(--aq-card);border-color:var(--aq-border);color:var(--aq-fg);\n}\n.pill.live,.status,.mode-note strong,.entity-code{color:var(--aq-accent)}\n.group-member:has(:checked){background:var(--aq-bg);border-color:var(--aq-accent)}\n.notice,.offline-note,.update-note,.empty{background:var(--aq-bg);border-color:var(--aq-border);color:var(--aq-secondary)}\n.notice:not(:empty){background:var(--aq-bg);border-color:var(--aq-warning);color:var(--aq-warning)}\n.danger,.destructive,.error,.notice.error,.log .error{background:var(--aq-card);color:var(--aq-danger);border-color:var(--aq-danger)}\n.disabled-note,.log .warning{color:var(--aq-warning)!important}\n.dial{background:conic-gradient(from 225deg,var(--aq-accent) calc(var(--level)*2.7deg),var(--aq-border) 0deg,var(--aq-border) 270deg,transparent 270deg)}\n.dial:before{background:var(--aq-card)}.track{background:var(--aq-border)}\n.grid line{stroke:var(--aq-border)}.grid text,.axis text{fill:var(--aq-secondary)}\n.range,.legend,.log time,.firmware-lamp summary small{font-size:13px;color:var(--aq-secondary)}\n.log,.log li,.control-area,.mode-picker,.chart,.edit-grid,.slider,.save-actions,.firmware-lamp .fw-detail{border-color:var(--aq-border)}\n.transfer-overlay{background:color-mix(in srgb,var(--aq-background) 88%,transparent)}\n.transfer-card p{color:var(--aq-secondary)}.transfer-spinner{border-color:var(--aq-border);border-top-color:var(--aq-accent)}\n.empty-chart,.bottom p,.bottom small,.wave-note,footer,.field,.check,.device label,.toolbar label{font-size:13px}\nsummary{min-height:44px;align-content:center;color:var(--aq-fg)}\ndetails.actions{display:block}\n@media(max-width:599px){main{padding-inline:16px}.card,.panel,.box,.metric,.editor,article{padding:16px;border-radius:16px}.form-grid{grid-template-columns:minmax(0,1fr)}}\n@media(prefers-reduced-motion:reduce){*,*:before,*:after{animation:none!important;transition:none!important;scroll-behavior:auto!important}}\n";
function aquariumTheme(host, hass) {
  if (typeof hass?.themes?.darkMode === 'boolean') {
    host.setAttribute?.('data-aquarium-theme', hass.themes.darkMode ? 'dark' : 'light');
  } else {
    host.removeAttribute?.('data-aquarium-theme');
  }
}
// END AQUARIUM DESIGN

const escapeHtml = (value) => String(value ?? "").replace(/[&<>"']/g,
  (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

class AipaiAtoPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._devices = null;
    this._idx = 0;
    this._built = false;
    this._calCountdown = null;
  }

  set narrow(v) { this._narrow = v; if (this._menu) this._menu.narrow = v; }
  set panel(v) { this._panel = v; }

  set hass(hass) {
    this._hass = hass;
    aquariumTheme(this, hass);
    if (this._menu) this._menu.hass = hass;
    if (this._devices === null) {
      this._devices = [];
      hass.connection.sendMessagePromise({ type: "aipai_ato/devices" })
        .then((d) => { this._devices = d; this._build(); this._update(); })
        .catch((e) => { this._error = String(e.message || e); this._build(); });
      return;
    }
    if (this._built) this._update();
  }

  // ---------------------------------------------------------------- helpers
  get dev() { return this._devices && this._devices[this._idx]; }
  eid(key) { return this.dev && this.dev.entities[key]; }
  st(key) { const id = this.eid(key); return id ? this._hass.states[id] : undefined; }
  val(key) { const s = this.st(key); return s ? s.state : undefined; }
  num(key) { const v = parseFloat(this.val(key)); return isNaN(v) ? null : v; }
  $(id) { return this.shadowRoot.getElementById(id); }
  call(domain, service, data) {
    return this._hass.callService(domain, service, data).catch((e) => this.toast(e.message || e));
  }
  toast(message) {
    this.dispatchEvent(new CustomEvent("hass-notification", { detail: { message: String(message) }, bubbles: true, composed: true }));
  }
  press(key) { return this.call("button", "press", { entity_id: this.eid(key) }); }
  setNum(key, value) { return this.call("number", "set_value", { entity_id: this.eid(key), value }); }
  text(id, t) { const el = this.$(id); if (el && el.textContent !== String(t)) el.textContent = t; }
  input(id, v) { const el = this.$(id); if (el && this.shadowRoot.activeElement !== el) el.value = v ?? ""; }

  // ------------------------------------------------------------------ build
  _build() {
    const root = this.shadowRoot;
    root.innerHTML = `<style>${STYLE}${AQUARIUM_DESIGN_CSS}</style>
      <header><ha-menu-button id="menu"></ha-menu-button>
        <div class="title"><small>AIPAI Smart ATO</small><strong>Nachfüllanlage</strong></div><span id="devsel"></span></header>
      <div id="content"></div>`;
    this._menu = this.$("menu");
    this._menu.hass = this._hass;
    this._menu.narrow = this._narrow;
    const content = this.$("content");
    if (this._error || !this._devices.length) {
      content.innerHTML = `<div class="empty">${this._error
        ? "Fehler: " + escapeHtml(this._error)
        : "Kein AIPAI Smart ATO eingerichtet.<br>Einstellungen → Geräte & Dienste → Integration hinzufügen → „AIPAI Smart ATO“."}</div>`;
      return;
    }
    if (this._devices.length > 1) {
      this.$("devsel").innerHTML = `<select id="dev" aria-label="Gerät">${this._devices
        .map((d, i) => `<option value="${i}">${escapeHtml(d.title)}</option>`).join("")}</select>`;
      this.$("dev").onchange = (e) => { this._idx = +e.target.value; this._update(); this._loadLog(); this._loadTemps(); };
    }
    content.innerHTML = `
    <div class="wrap">
      <div class="card">
        <h2><ha-icon icon="mdi:storage-tank"></ha-icon>Vorratsbehälter</h2>
        <div class="tankbox">
          <svg width="120" height="170" viewBox="0 0 120 170" aria-label="Füllstand">
            <defs><clipPath id="tankclip"><rect x="12" y="12" width="96" height="146" rx="12"/></clipPath></defs>
            <rect x="10" y="10" width="100" height="150" rx="14" fill="none" stroke="var(--aq-border)" stroke-width="3"/>
            <g clip-path="url(#tankclip)">
              <g id="water" style="transition:transform .8s ease">
                <path class="wave" d="M-20 0 Q 5 -6 30 0 T 80 0 T 130 0 T 180 0 V 200 H -20 Z" fill="var(--aq-accent)" opacity=".75"/>
              </g>
            </g>
            <text id="tankpct" x="60" y="92" text-anchor="middle" style="font-size:22px;font-weight:650;fill:var(--aq-fg)">–</text>
          </svg>
          <div class="tankinfo">
            <div><span class="big" id="tankl">–</span> <span class="unit" id="tankcap"></span></div>
            <div id="tanklow" class="alert" hidden>Behälter fast leer – bitte auffüllen</div>
            <div class="muted" id="tanknote"></div>
            <div class="btns"><button id="refill" class="primary"><ha-icon icon="mdi:water-plus"></ha-icon> Behälter aufgefüllt</button></div>
          </div>
        </div>
        <div class="row"><label>Behältergröße (L)</label><input type="number" id="cap" min="0" step="0.1"></div>
        <div class="row"><label>Aktueller Inhalt (L)</label><input type="number" id="content_l" min="0" step="0.1"></div>
        <div class="row"><label>Warnschwelle (%)</label><input type="number" id="warn" min="0" max="100" step="1"></div>
      </div>

      <div class="card">
        <h2><ha-icon icon="mdi:information-outline"></ha-icon>Status</h2>
        <div class="row"><span class="chip" id="status">–</span><span class="muted" id="devtime"></span></div>
        <div class="row"><div><span class="big" id="temp">–</span> <span class="unit">°C</span></div>
          <svg width="56" height="56" viewBox="0 0 24 24"><g id="pumpicon"><path fill="var(--aq-secondary)" id="pumppath"
            d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20m0 2c1.1 0 2 .9 2 2v2.3a4 4 0 0 1 2.4 1.4l2-1.2a2 2 0 0 1 2.7.7 2 2 0 0 1-.7 2.7l-2 1.2a4 4 0 0 1 0 1.8l2 1.2a2 2 0 0 1 .7 2.7 2 2 0 0 1-2.7.7l-2-1.2a4 4 0 0 1-2.4 1.4V18a2 2 0 0 1-4 0v-2.3a4 4 0 0 1-2.4-1.4l-2 1.2a2 2 0 0 1-2.7-.7 2 2 0 0 1 .7-2.7l2-1.2a4 4 0 0 1 0-1.8l-2-1.2a2 2 0 0 1-.7-2.7 2 2 0 0 1 2.7-.7l2 1.2A4 4 0 0 1 10 8.3V6c0-1.1.9-2 2-2m0 6a2 2 0 1 0 0 4 2 2 0 0 0 0-4"/></g></svg>
        </div>
        <div id="faultbox" class="alert" hidden>Gerät meldet Wassermangel oder Pumpenfehler. Prüfen und „Fortsetzen“ drücken.</div>
        <div id="guardbox" class="alert" hidden></div>
        <div class="row"><label>Automatisches Nachfüllen</label>
          <label class="switch"><input type="checkbox" id="auto"><span class="slider"></span></label></div>
        <div class="row"><label>Modus</label>
          <select class="in" id="mode"><option value="timer">Timer</option><option value="traditional">Schwimmer</option></select></div>
        <div class="row"><label>Pumpzeit pro Nachfüllung (s)</label><input type="number" id="wtime" min="5" max="60" step="1"></div>
      </div>

      <div class="card">
        <h2><ha-icon icon="mdi:water-pump"></ha-icon>Steuerung</h2>
        <div class="row"><label>Pumpe</label><span class="chip" id="pumpstate">–</span></div>
        <div class="btns">
          <button id="pumpon" class="primary"><ha-icon icon="mdi:play"></ha-icon> Pumpe starten</button>
          <button id="pumpoff" class="danger"><ha-icon icon="mdi:stop"></ha-icon> Stopp</button>
          <button id="resume" class="flat"><ha-icon icon="mdi:restart"></ha-icon> Fortsetzen</button>
          <button id="synctime" class="flat"><ha-icon icon="mdi:clock-check-outline"></ha-icon> Uhrzeit</button>
          <button id="settz" class="flat"><ha-icon icon="mdi:earth"></ha-icon> Zeitzone</button>
        </div>
        <div class="note" id="pumpnote"></div>
      </div>

      <div class="card">
        <h2><ha-icon icon="mdi:beaker-outline"></ha-icon>Kalibrierung Förderleistung</h2>
        <div class="steps"><span id="s1"></span><span id="s2"></span><span id="s3"></span></div>
        <div id="cal_idle">
          <div class="note">1. Schlauchende in einen Messbecher halten.<br>2. „Kalibrierung starten“ – die Pumpe läuft genau <b id="calsec">10</b> Sekunden.<br>
            3. Geförderte Menge in Millilitern eingeben.</div>
          <div class="row"><label>Aktuelle Förderleistung</label><b id="flow">–</b></div>
          <div class="btns"><button id="calstart" class="primary"><ha-icon icon="mdi:play"></ha-icon> Kalibrierung starten</button></div>
        </div>
        <div id="cal_running" hidden>
          <div class="row"><label>Pumpe läuft …</label><span class="big" id="calcount">10</span></div>
          <div class="btns"><button id="calcancel1" class="danger">Abbrechen</button></div>
        </div>
        <div id="cal_waiting" hidden>
          <div class="row"><label>Geförderte Menge (ml)</label><input type="number" id="calml" min="1" step="1"></div>
          <div class="btns"><button id="calsave" class="primary">Speichern</button><button id="calcancel2" class="flat">Abbrechen</button></div>
        </div>
      </div>

      <div class="card wide">
        <h2><ha-icon icon="mdi:chart-bar"></ha-icon>Nachfüllungen</h2>
        <div class="stats">
          <div><b id="st_hour">–</b><span>letzte Stunde</span></div>
          <div><b id="st_today">–</b><span>heute</span></div>
          <div><b id="st_yday">–</b><span>gestern</span></div>
          <div><b id="st_month">–</b><span>Monat</span></div>
        </div>
        <svg id="chart" width="100%" height="180" viewBox="0 0 760 180" preserveAspectRatio="none"></svg>
        <div class="row"><span class="muted" id="guardinfo"></span><button id="guardreset" class="flat">Wächter zurücksetzen</button></div>
      </div>

      <div class="card wide">
        <h2><ha-icon icon="mdi:thermometer-lines"></ha-icon>Temperaturverlauf
          <span style="flex:1"></span>
          <span class="seg" id="trange"><button data-h="24" class="on">24 h</button><button data-h="168">7 Tage</button><button data-h="720">30 Tage</button></span></h2>
        <div class="tstats" id="tstats"></div>
        <svg id="tchart" width="100%" height="220" viewBox="0 0 760 220" preserveAspectRatio="none"></svg>
        <div class="row"><span class="muted">Ein Messwert alle 5 Minuten, 30 Tage gespeichert; ältere Zeiten aus der HA-Historie.</span>
          <button id="tcsv" class="flat"><ha-icon icon="mdi:download"></ha-icon> CSV</button></div>
      </div>

      <div class="card wide">
        <h2><ha-icon icon="mdi:clipboard-text-clock-outline"></ha-icon>Protokoll
          <span style="flex:1"></span>
          <span class="seg" id="lfilter"><button data-l="all" class="on">Alle</button><button data-l="warning">Warnungen</button><button data-l="error">Fehler</button></span></h2>
        <div class="logbox" id="logbox"></div>
        <div class="btns"><button id="logdl" class="flat"><ha-icon icon="mdi:download"></ha-icon> Als Text herunterladen</button>
          <button id="logclear" class="flat">Protokoll leeren</button></div>
        <div class="muted">Für eine Fehlermeldung zusätzlich: Einstellungen → Geräte → AIPAI Smart ATO → ⋮ → Diagnose herunterladen.</div>
      </div>
    </div>`;

    // ---- events
    this.$("refill").onclick = () => this.press("reservoir_refilled");
    this.$("cap").onchange = (e) => this.setNum("reservoir_capacity", +e.target.value);
    this.$("content_l").onchange = (e) => this.setNum("reservoir_content", +e.target.value);
    this.$("warn").onchange = (e) => this.setNum("reservoir_warn", +e.target.value);
    this.$("auto").onchange = (e) =>
      this.call("switch", e.target.checked ? "turn_on" : "turn_off", { entity_id: this.eid("auto_topup") });
    this.$("mode").onchange = (e) =>
      this.call("select", "select_option", { entity_id: this.eid("mode"), option: e.target.value });
    this.$("wtime").onchange = (e) => this.setNum("water_time", +e.target.value);
    this.$("pumpon").onclick = () => this.call("switch", "turn_on", { entity_id: this.eid("pump") });
    this.$("pumpoff").onclick = () => this.call("switch", "turn_off", { entity_id: this.eid("pump") });
    this.$("resume").onclick = () => this.press("resume");
    this.$("synctime").onclick = () => this.press("sync_time");
    this.$("settz").onclick = () => {
      if (confirm("Zeitzone und Uhrzeit von Home Assistant auf das Gerät übertragen?")) this.press("set_timezone");
    };
    this.$("calstart").onclick = () => {
      if (confirm(`Pumpe läuft jetzt ${this.dev.calibration_seconds} Sekunden. Schlauch im Messbecher?`)) {
        this._calStarted = Date.now();
        this.press("calibration_start");
      }
    };
    const cancel = () => this.press("calibration_cancel");
    this.$("calcancel1").onclick = cancel;
    this.$("calcancel2").onclick = cancel;
    this.$("calsave").onclick = () => {
      const ml = parseFloat(this.$("calml").value);
      if (!(ml > 0)) { this.toast("Bitte die Menge in ml eingeben."); this.$("calml").focus(); return; }
      this.call("aipai_ato", "finish_calibration", { serial: this.dev.serial, ml });
      this.$("calml").value = "";
    };
    this.$("guardreset").onclick = () => this.press("reset_guard");
    this._hours = 24;
    this._filter = "all";
    this.shadowRoot.querySelectorAll("#trange button").forEach((b) => b.onclick = () => {
      this._hours = +b.dataset.h;
      this.shadowRoot.querySelectorAll("#trange button").forEach((x) => x.classList.toggle("on", x === b));
      this._loadTemps();
    });
    this.shadowRoot.querySelectorAll("#lfilter button").forEach((b) => b.onclick = () => {
      this._filter = b.dataset.l;
      this.shadowRoot.querySelectorAll("#lfilter button").forEach((x) => x.classList.toggle("on", x === b));
      this._renderLog();
    });
    this.$("tcsv").onclick = () => this._download(
      `temperatur-${this.dev.serial}.csv`,
      "zeit;temperatur_c\n" + (this._temps || []).map(([t, v]) =>
        `${new Date(t * 1000).toISOString()};${String(v).replace(".", ",")}`).join("\n"));
    this.$("logdl").onclick = () => this._download(
      `protokoll-${this.dev.serial}.txt`,
      (this._log || []).map((e) => `${e.ts}\t${e.level}\t${e.code}\t${e.message}` +
        (e.data ? "\t" + JSON.stringify(e.data) : "")).join("\n"));
    this.$("logclear").onclick = () => {
      if (confirm("Protokoll wirklich leeren?")) this.call("aipai_ato", "clear_log", { serial: this.dev.serial });
    };
    this._built = true;
    this._loadLog();
    this._loadTemps();
    clearInterval(this._ttimer);
    this._ttimer = setInterval(() => this._loadTemps(), 5 * 60 * 1000);
    clearInterval(this._timer);
    this._timer = setInterval(() => this._tick(), 500);
  }

  disconnectedCallback() {
    clearInterval(this._timer);
    clearInterval(this._ttimer);
    if (this._unsubLog) { this._unsubLog.then((u) => u()).catch(() => {}); this._unsubLog = null; }
  }

  connectedCallback() {
    // panel re-opened: reload data and re-subscribe
    if (this._built && this.dev) {
      this._loadLog();
      this._loadTemps();
      clearInterval(this._ttimer);
      this._ttimer = setInterval(() => this._loadTemps(), 5 * 60 * 1000);
      clearInterval(this._timer);
      this._timer = setInterval(() => this._tick(), 500);
    }
  }

  _download(name, text) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type: "text/plain;charset=utf-8" }));
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  // -------------------------------------------------------------- event log
  async _loadLog() {
    if (!this.dev) return;
    const serial = this.dev.serial;
    if (this._unsubLog) { (await this._unsubLog)(); this._unsubLog = null; }
    try {
      this._log = await this._hass.connection.sendMessagePromise({ type: "aipai_ato/log", serial });
    } catch (e) { this._log = []; }
    this._renderLog();
    this._unsubLog = this._hass.connection.subscribeMessage((entry) => {
      if (entry.code === "log_cleared") this._log = [];
      this._log.push(entry);
      if (this._log.length > 1000) this._log.shift();
      this._renderLog();
    }, { type: "aipai_ato/log/subscribe", serial });
  }

  _renderLog() {
    const box = this.$("logbox");
    if (!box) return;
    const icon = { info: "mdi:information-outline", warning: "mdi:alert-outline", error: "mdi:alert-circle-outline" };
    const rank = { info: 0, warning: 1, error: 2 };
    const min = this._filter === "all" ? 0 : rank[this._filter];
    const rows = (this._log || []).filter((e) => rank[e.level] >= min).slice(-300).reverse();
    box.innerHTML = rows.length ? rows.map((e) => {
      const d = new Date(e.ts);
      const t = d.toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit" }) + " " +
        d.toLocaleTimeString("de-DE");
      return `<div class="logrow lv-${e.level}"><span class="t">${t}</span><ha-icon icon="${icon[e.level]}"></ha-icon><span>${escapeHtml(e.message)}</span></div>`;
    }).join("") : `<div class="empty" style="padding:24px">Keine Einträge</div>`;
  }

  // ------------------------------------------------------------ temperature
  async _loadTemps() {
    if (!this.dev || !this.$("tchart")) return;
    try {
      const r = await this._hass.connection.sendMessagePromise(
        { type: "aipai_ato/temperature", serial: this.dev.serial, hours: this._hours || 24 });
      this._temps = r.samples;
      this._tstats = r.stats;
      this._tsrc = r.from_recorder || 0;
      this._terror = null;
    } catch (e) {
      this._temps = []; this._tstats = {}; this._tsrc = 0;
      this._terror = String((e && e.message) || e);
    }
    this._renderTemps();
  }

  _renderTemps() {
    const svg = this.$("tchart");
    const st = this._tstats || {};
    const f = (v) => (v == null ? "–" : v.toFixed(1) + " °C");
    this.$("tstats").innerHTML = `<span>Min <b>${f(st.min)}</b></span><span>Max <b>${f(st.max)}</b></span>` +
      `<span>Ø <b>${f(st.avg)}</b></span><span class="muted">${(this._temps || []).length} Messwerte` +
      `${this._tsrc ? ` (davon ${this._tsrc} aus der HA-Historie)` : ""}</span>`;
    const pts = this._temps || [];
    if (this._terror || pts.length < 2) {
      const text = this._terror
        ? `Temperaturverlauf konnte nicht geladen werden: ${escapeHtml(this._terror)}`
        : pts.length
          ? "Erst ein Messwert in diesem Zeitraum – alle 5 Minuten kommt einer dazu."
          : "Keine Temperaturwerte in diesem Zeitraum. Liefert das Gerät eine Temperatur?";
      svg.innerHTML = `<text x="380" y="110" text-anchor="middle" style="font-size:14px">${text}</text>`;
      return;
    }
    const W = 760, H = 220, L = 34, R = 6, T = 10, B = 22;
    const now = Date.now() / 1000, t0 = now - this._hours * 3600;
    let lo = Math.min(...pts.map((p) => p[1])), hi = Math.max(...pts.map((p) => p[1]));
    if (hi - lo < 1) { lo -= 0.5; hi += 0.5; }
    lo = Math.floor(lo * 2) / 2; hi = Math.ceil(hi * 2) / 2;
    const x = (t) => L + ((t - t0) / (now - t0)) * (W - L - R);
    const y = (v) => T + (1 - (v - lo) / (hi - lo)) * (H - T - B);
    let out = "";
    const steps = 4;
    for (let i = 0; i <= steps; i++) {
      const v = lo + ((hi - lo) * i) / steps;
      out += `<line class="grid" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/>` +
        `<text x="${L - 4}" y="${y(v) + 3}" text-anchor="end">${v.toFixed(1)}</text>`;
    }
    const ticks = this._hours <= 24 ? 6 : this._hours <= 168 ? 7 : 6;
    for (let i = 0; i <= ticks; i++) {
      const t = t0 + ((now - t0) * i) / ticks, d = new Date(t * 1000);
      const label = this._hours <= 24 ? d.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" })
        : d.toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit" });
      const anchor = i === 0 ? "start" : i === ticks ? "end" : "middle";
      out += `<text x="${x(t)}" y="${H - 6}" text-anchor="${anchor}">${label}</text>`;
    }
    // break the line at gaps > 20 min (device offline / HA stopped)
    let path = "", area = "", seg = [];
    const flush = () => {
      if (seg.length > 1) {
        const d = seg.map((p, i) => `${i ? "L" : "M"}${x(p[0]).toFixed(1)},${y(p[1]).toFixed(1)}`).join("");
        path += d;
        area += d + `L${x(seg[seg.length - 1][0]).toFixed(1)},${H - B}L${x(seg[0][0]).toFixed(1)},${H - B}Z`;
      }
      seg = [];
    };
    pts.forEach((p, i) => { if (i && p[0] - pts[i - 1][0] > 1200) flush(); seg.push(p); });
    flush();
    out += `<path class="tarea" d="${area}"/><path class="tline" d="${path}"/>`;
    svg.innerHTML = out;
  }

  _tick() {
    if (!this._built || !this.dev) return;
    if (this.val("calibration") === "running") {
      const left = Math.max(0, this.dev.calibration_seconds - (Date.now() - (this._calStarted || Date.now())) / 1000);
      this.text("calcount", Math.ceil(left));
    }
  }

  // ----------------------------------------------------------------- update
  _update() {
    if (!this._built || !this.dev || !this.$("temp")) return;
    // reservoir
    const pct = this.num("reservoir_level");
    const liters = this.num("reservoir_volume");
    const lvl = this.st("reservoir_level");
    const cap = lvl ? lvl.attributes.capacity_l : 0;
    const flow = lvl ? lvl.attributes.flow_ml_s : null;
    const fill = pct == null ? 0 : pct;
    this.$("water").style.transform = `translateY(${pct == null ? 175 : 12 + 146 * (1 - fill / 100)}px)`;
    this.text("tankpct", pct == null ? "–" : `${Math.round(pct)} %`);
    this.text("tankl", liters == null ? "–" : liters.toFixed(1));
    this.text("tankcap", cap ? `/ ${cap} L` : "L");
    this.$("tanklow").hidden = this.val("reservoir_low") !== "on";
    this.text("tanknote", !cap ? "Behältergröße eintragen, um den Füllstand zu berechnen."
      : !flow ? "Noch nicht kalibriert – Füllstand wird erst nach der Kalibrierung berechnet."
      : `Berechnet aus der Pumpenlaufzeit (${flow} ml/s).`);
    this.input("cap", cap || "");
    this.input("content_l", liters ?? "");
    this.input("warn", this.num("reservoir_warn") ?? "");

    // status
    const status = this.val("status") || "unknown";
    const [label, cls] = STATUS[status] || STATUS.unknown;
    const chip = this.$("status");
    chip.textContent = label; chip.className = "chip " + cls;
    const t = this.num("temperature");
    this.text("temp", t == null ? "–" : t.toFixed(1));
    this.text("devtime", this.val("device_time") ? "Gerätezeit " + this.val("device_time") : "");
    this.$("faultbox").hidden = this.val("fault") !== "on";
    const guard = this.st("guard");
    const g = this.$("guardbox");
    g.hidden = !(guard && guard.state === "on");
    if (guard && guard.state === "on") {
      g.textContent = `Nachfüll-Wächter ausgelöst: ${guard.attributes.value} Nachfüllungen ${
        guard.attributes.reason === "per_day" ? "heute" : "in der letzten Stunde"}.` +
        (guard.attributes.auto_off ? " Automatik wurde abgeschaltet." : "");
    }
    const auto = this.$("auto");
    auto.checked = this.val("auto_topup") === "on";
    const mode = this.val("mode");
    if (mode && this.shadowRoot.activeElement !== this.$("mode")) this.$("mode").value = mode;
    this.input("wtime", this.num("water_time"));
    this.$("wtime").disabled = mode !== "timer";

    // pump
    const pumping = this.val("pump") === "on";
    const ps = this.$("pumpstate");
    ps.textContent = pumping ? "läuft" : "aus"; ps.className = "chip " + (pumping ? "info" : "ok");
    this.$("pumpicon").setAttribute("class", pumping ? "pump-anim" : "");
    this.$("pumppath").setAttribute("fill", pumping ? "var(--aq-accent)" : "var(--aq-secondary)");
    this.$("pumpon").disabled = pumping;
    this.text("pumpnote", `Manuell gestartet läuft die Pumpe höchstens ${this.dev.max_pump_time} s (Sicherheitsstopp). ` +
      "Danach wird das automatische Nachfüllen wieder eingeschaltet, falls es vorher an war.");

    // calibration
    const cal = this.val("calibration") || "idle";
    this.$("cal_idle").hidden = cal !== "idle";
    this.$("cal_running").hidden = cal !== "running";
    this.$("cal_waiting").hidden = cal !== "waiting";
    this.$("s1").className = "on";
    this.$("s2").className = cal !== "idle" ? "on" : "";
    this.$("s3").className = cal === "waiting" ? "on" : "";
    this.text("calsec", this.dev.calibration_seconds);
    this.text("flow", flow ? `${flow} ml/s  (${(flow * 60).toFixed(0)} ml/min)` : "nicht kalibriert");
    if (cal === "running" && !this._calStarted) this._calStarted = Date.now();
    if (cal !== "running") this._calStarted = null;

    // stats
    const fmt = (k) => { const v = this.val(k); return v == null || v === "unknown" || v === "unavailable" ? "–" : v; };
    this.text("st_hour", fmt("topups_last_hour"));
    this.text("st_today", fmt("topups_today"));
    this.text("st_yday", fmt("topups_yesterday"));
    this.text("st_month", fmt("topups_month"));
    if (guard) {
      this.text("guardinfo", `Wächter: max. ${guard.attributes.max_per_hour || "∞"}/Stunde, ${guard.attributes.max_per_day || "∞"}/Tag`);
    }
    this._chart();
  }

  _chart() {
    const month = this.st("topups_month");
    const log = month && month.attributes.log;
    const svg = this.$("chart");
    if (!log) { svg.innerHTML = ""; return; }
    const dt = this.val("device_time");
    const today = dt && /^\d{4}-/.test(dt) ? new Date(dt.replace(" ", "T")) : new Date();
    const days = [];
    for (let i = 29; i >= 0; i--) {
      const d = new Date(today); d.setDate(today.getDate() - i);
      const arr = log["m" + (d.getMonth() + 1)];
      days.push({ d, v: arr && arr[d.getDate() - 1] != null ? arr[d.getDate() - 1] : 0 });
    }
    const key = JSON.stringify(days.map((x) => x.v)) + dt;
    if (key === this._chartKey) return;
    this._chartKey = key;
    const max = Math.max(5, ...days.map((x) => x.v));
    const W = 760, H = 180, top = 14, bottom = 22, bw = W / days.length;
    let out = "";
    days.forEach((x, i) => {
      const h = ((H - top - bottom) * x.v) / max;
      const xpos = i * bw + 3, y = H - bottom - h;
      out += `<rect class="bar${i === days.length - 1 ? " today" : ""}" x="${xpos}" y="${y}" width="${bw - 6}" height="${h}" rx="3">
                <title>${x.d.toLocaleDateString("de-DE")}: ${x.v}</title></rect>`;
      if (x.v) out += `<text x="${xpos + (bw - 6) / 2}" y="${y - 3}" text-anchor="middle">${x.v}</text>`;
      if (i % 3 === 0 || i === days.length - 1)
        out += `<text x="${xpos + (bw - 6) / 2}" y="${H - 6}" text-anchor="middle">${x.d.getDate()}.${x.d.getMonth() + 1}.</text>`;
    });
    svg.innerHTML = out;
  }
}

customElements.define("aipai-ato-panel", AipaiAtoPanel);
