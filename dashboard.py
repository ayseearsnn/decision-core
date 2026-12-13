DASHBOARD_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#080b13">
  <title>Decision Core | Market Terminal</title>
  <style>
    :root {
      color-scheme: dark;
      font-family: "SFMono-Regular", Consolas, "Liberation Mono", monospace;
      background: #080b13;
      color: #d7deea;
      font-synthesis: none;
    }
    * { box-sizing: border-box; }
    body {
      min-width: 320px;
      margin: 0;
      background:
        linear-gradient(#101522 1px, transparent 1px),
        linear-gradient(90deg, #101522 1px, transparent 1px),
        #080b13;
      background-size: 24px 24px;
    }
    button { font: inherit; cursor: pointer; }
    .shell { width: min(1420px, calc(100% - 24px)); margin: 0 auto; padding: 10px 0 18px; }
    header { display: flex; align-items: center; justify-content: space-between; gap: 16px; padding: 0 8px 10px; border-bottom: 1px solid #3a4656; }
    .brand { display: flex; align-items: center; gap: 9px; }
    .brand-mark { display: grid; width: 32px; height: 32px; place-items: center; border: 1px solid #58677b; background: #15243a; color: #80d5ff; font-weight: 800; }
    .eyebrow { margin: 0 0 3px; color: #93a2b8; font-size: 9px; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; }
    h1 { margin: 0; font-size: 16px; letter-spacing: .04em; text-transform: uppercase; }
    h2 { margin: 0; color: #e5ad5e; font-size: 10px; letter-spacing: .08em; text-transform: uppercase; }
    .connection { display: inline-flex; align-items: center; gap: 8px; padding: 6px 9px; border: 1px solid #354254; background: #0c111b; color: #a4b3c7; font-size: 9px; text-transform: uppercase; }
    .dot { width: 6px; height: 6px; border-radius: 50%; background: #738096; }
    .connection.online .dot { background: #42d392; box-shadow: 0 0 7px #42d392; }
    .connection.offline .dot { background: #ff716d; }
    .ticker-strip { display: flex; align-items: center; gap: 12px; min-height: 28px; padding: 5px 8px; border-bottom: 1px solid #354153; background: #101725; color: #a4b3c7; font-size: 9px; letter-spacing: .04em; }
    .ticker-label { color: #ff746f; font-weight: 700; white-space: nowrap; }
    #feed-text { overflow: hidden; color: #d7b26c; text-overflow: ellipsis; white-space: nowrap; }
    #clock { margin-left: auto; color: #e6edf7; white-space: nowrap; }
    .intro { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 9px 8px; border-bottom: 1px solid #263142; }
    .intro p:last-child { margin: 0; color: #91a1b6; font-size: 9px; text-align: right; }
    .metrics { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 5px; margin: 6px 0; }
    .card { border: 1px solid #364153; background: #0b1019; }
    .metric { min-height: 68px; padding: 9px 11px; }
    .metric-label { color: #8797ad; font-size: 9px; letter-spacing: .08em; text-transform: uppercase; }
    .metric-value { margin-top: 7px; color: #b7e5c4; font-size: clamp(16px, 2vw, 21px); font-weight: 700; font-variant-numeric: tabular-nums; }
    .positive { color: #91e6a9 !important; }
    .negative { color: #ff716d !important; }
    .workspace { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(340px, .85fr); gap: 6px; align-items: start; }
    .panel { min-width: 0; padding: 11px; }
    .panel-heading { display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 10px; }
    .subtle { margin: 4px 0 0; color: #8190a4; font-size: 9px; line-height: 1.6; }
    .updated { color: #7d8ca0; font-size: 9px; text-align: right; }
    .asset-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 5px; }
    .asset-card { min-width: 0; padding: 9px; border: 1px solid #263142; background: #090e17; }
    .asset-top { display: flex; justify-content: space-between; gap: 10px; }
    .asset-name { color: #e6edf7; font-size: 10px; font-weight: 700; }
    .asset-state { color: #93a2b8; font-size: 8px; text-align: right; text-transform: uppercase; }
    .asset-price { margin: 9px 0 5px; color: #b7e5c4; font-size: clamp(17px, 2.4vw, 25px); font-weight: 700; font-variant-numeric: tabular-nums; }
    .asset-change { font-size: 10px; font-variant-numeric: tabular-nums; }
    .asset-range { display: flex; justify-content: space-between; gap: 8px; margin-top: 9px; color: #8190a4; font-size: 8px; }
    .chart-heading { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin: 11px 2px 6px; color: #8594a8; font-size: 8px; letter-spacing: .1em; }
    .tabs { display: flex; gap: 4px; }
    .tab { padding: 5px 7px; border: 1px solid #374457; background: #0b1019; color: #8797ad; font-size: 8px; }
    .tab[aria-pressed="true"] { border-color: #56916d; background: #153322; color: #a9e3b7; }
    #price-chart { display: block; width: 100%; height: 180px; border: 1px solid #263142; background: #090e17; }
    .indicators { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 4px; margin-top: 5px; }
    .indicator { padding: 7px; border: 1px solid #222d3b; background: #0a0f18; }
    .indicator-label { color: #8190a4; font-size: 8px; text-transform: uppercase; }
    .indicator-value { margin-top: 5px; color: #cbd6e5; font-size: 10px; font-variant-numeric: tabular-nums; }
    .signal-list { display: grid; gap: 6px; }
    .signal-card { padding: 9px; border: 1px solid #2a3647; background: #090e17; }
    .signal-top { display: flex; justify-content: space-between; gap: 10px; align-items: start; }
    .signal-title { color: #d7deea; font-size: 10px; font-weight: 700; }
    .badge { padding: 3px 5px; border: 1px solid #465368; color: #aab8ca; font-size: 8px; white-space: nowrap; }
    .badge.up { border-color: #39744c; color: #91e6a9; }
    .badge.down { border-color: #81494a; color: #ff8984; }
    .badge.mixed { border-color: #76613c; color: #e6bd77; }
    .signal-action { margin-top: 6px; color: #d7b26c; font-size: 9px; }
    .signal-reasons { margin: 7px 0 0; padding-left: 15px; color: #9aa9bd; font-size: 8px; line-height: 1.6; }
    .signal-warning { margin-top: 6px; color: #ff9a76; font-size: 8px; line-height: 1.5; }
    .signal-buttons { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 8px; }
    .btn { min-height: 28px; padding: 0 8px; border: 1px solid #4a4650; background: #1a1b23; color: #c1b6a5; font-size: 8px; letter-spacing: .04em; text-transform: uppercase; }
    .btn-approve { border-color: #56916d; background: #153322; color: #a9e3b7; }
    .btn:disabled { cursor: not-allowed; opacity: .5; }
    .review-state { margin-top: 7px; color: #91e6a9; font-size: 8px; }
    .notice { margin-top: 8px; padding: 7px; border-left: 2px solid #c68f52; background: #12151b; color: #aab8ca; font-size: 8px; line-height: 1.6; }
    .empty { padding: 18px 8px; border: 1px dashed #34465d; color: #8da1bb; font-size: 9px; text-align: center; }
    .error-text { color: #ff8984; }
    footer { display: flex; justify-content: space-between; gap: 12px; margin-top: 6px; padding: 7px 4px 0; border-top: 1px solid #263142; color: #6e7c90; font-size: 8px; letter-spacing: .04em; text-transform: uppercase; }
    .auth-overlay[hidden] { display: none; }
    .auth-overlay { position: fixed; z-index: 20; inset: 0; display: grid; place-items: center; padding: 18px; background: #05070def; backdrop-filter: blur(5px); }
    .auth-dialog { width: min(420px, 100%); padding: 20px; border: 1px solid #697589; background: #0b1019; box-shadow: 0 18px 70px #000b; }
    .auth-dialog h2 { margin: 0 0 8px; font-size: 13px; }
    .auth-dialog p { margin: 0 0 16px; color: #95a4b8; font-size: 10px; line-height: 1.6; }
    .field { display: grid; gap: 6px; margin-bottom: 12px; color: #9aa9bd; font-size: 9px; text-transform: uppercase; }
    .field input { padding: 8px; border: 1px solid #374457; background: #080d15; color: #b7e5c4; font: inherit; }
    #auth-error { min-height: 16px; color: #ff716d; font-size: 9px; }
    @media (max-width: 800px) {
      .workspace { grid-template-columns: 1fr; }
      .shell { width: calc(100% - 12px); padding-top: 6px; }
    }
    @media (max-width: 500px) {
      .metrics { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .metric { min-height: 58px; padding: 7px; }
      .asset-grid { grid-template-columns: 1fr; }
      .asset-price { font-size: 20px; }
      .indicators { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .intro { align-items: flex-start; }
      .intro p:last-child { max-width: 58%; }
      #price-chart { height: 140px; }
      footer span:last-child { text-align: right; }
    }
  </style>
</head>
<body>
  <main class="shell">
    <header>
      <div class="brand">
        <div class="brand-mark" aria-hidden="true">DC</div>
        <div>
          <p class="eyebrow">Public spot data · human review</p>
          <h1>Decision Core / Market Terminal</h1>
        </div>
      </div>
      <div id="connection" class="connection" role="status" aria-live="polite">
        <span class="dot" aria-hidden="true"></span>
        <span id="connection-text">Connecting</span>
      </div>
    </header>

    <div class="ticker-strip">
      <span class="ticker-label">● BINANCE SPOT</span>
      <span id="feed-text">WAITING FOR PUBLIC MARKET DATA</span>
      <span id="clock">--:--:-- LOCAL</span>
    </div>

    <section class="intro" aria-label="Dashboard overview">
      <p class="eyebrow">Live market monitor · BTCUSDT / ETHUSDT</p>
      <p>Rule-based analysis only. Review decisions do not place orders.</p>
    </section>

    <section class="metrics" aria-label="Market prices">
      <article class="card metric">
        <div class="metric-label">BTC / USDT</div>
        <div id="btc-price" class="metric-value">—</div>
      </article>
      <article class="card metric">
        <div class="metric-label">BTC · 24h change</div>
        <div id="btc-change" class="metric-value">—</div>
      </article>
      <article class="card metric">
        <div class="metric-label">ETH / USDT</div>
        <div id="eth-price" class="metric-value">—</div>
      </article>
      <article class="card metric">
        <div class="metric-label">ETH · 24h change</div>
        <div id="eth-change" class="metric-value">—</div>
      </article>
    </section>

    <div class="workspace">
      <section class="card panel" aria-labelledby="market-title">
        <div class="panel-heading">
          <div>
            <h2 id="market-title">Market snapshot</h2>
            <p class="subtle">1-minute candles · public REST feed · refreshes every 15 seconds</p>
          </div>
          <span id="updated" class="updated">Waiting for data</span>
        </div>
        <div id="asset-grid" class="asset-grid" aria-live="polite">
          <div class="empty">Connecting to Binance public market data…</div>
        </div>
        <div class="chart-heading">
          <span id="chart-label">BTCUSDT · LAST 60 ONE-MINUTE CANDLES</span>
          <div class="tabs" role="group" aria-label="Select chart market">
            <button class="tab" type="button" data-symbol="BTCUSDT" aria-pressed="true">BTC</button>
            <button class="tab" type="button" data-symbol="ETHUSDT" aria-pressed="false">ETH</button>
          </div>
        </div>
        <canvas id="price-chart" aria-label="Recent market price chart"></canvas>
        <div id="indicators" class="indicators" aria-live="polite"></div>
      </section>

      <section class="card panel" aria-labelledby="signals-title">
        <div class="panel-heading">
          <div>
            <h2 id="signals-title">Decision review</h2>
            <p class="subtle">Trend, RSI, realized volatility, and volume context.</p>
          </div>
          <span class="updated">Human approval required</span>
        </div>
        <div id="signals" class="signal-list" aria-live="polite">
          <div class="empty">Market analysis is loading…</div>
        </div>
        <div class="notice">
          Heuristic commentary is not a calibrated probability or financial advice.
          Approve / dismiss only records your review; this application never sends exchange orders.
        </div>
      </section>
    </div>

    <footer>
      <span>Decision Core · Market data provided by Binance Spot</span>
      <span>Public unauthenticated market feed · no trading credentials used</span>
    </footer>
  </main>

  <section id="auth-overlay" class="auth-overlay" role="dialog" aria-modal="true" aria-labelledby="auth-title" hidden>
    <div class="auth-dialog">
      <p class="eyebrow">Protected public session</p>
      <h2 id="auth-title">Access token required</h2>
      <p>Enter the access token provided by the operator to view market data and record review decisions.</p>
      <form id="auth-form">
        <label class="field">Access token
          <input id="auth-token" type="password" autocomplete="current-password" required>
        </label>
        <button class="btn btn-approve" type="submit">Unlock dashboard</button>
        <div id="auth-error" role="alert"></div>
      </form>
    </div>
  </section>

  <script>
    const connection = document.querySelector("#connection");
    const connectionText = document.querySelector("#connection-text");
    const feedText = document.querySelector("#feed-text");
    const authOverlay = document.querySelector("#auth-overlay");
    const authTokenInput = document.querySelector("#auth-token");
    const authError = document.querySelector("#auth-error");
    const canvas = document.querySelector("#price-chart");
    const authStorageKey = "decisionCoreAccessToken";
    let apiToken = sessionStorage.getItem(authStorageKey);
    let activeSymbol = "BTCUSDT";
    let marketSnapshot = null;
    let reviewInProgress = false;

    async function api(path, options = {}) {
      const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
      if (apiToken) headers.Authorization = `Bearer ${apiToken}`;
      const response = await fetch(path, { ...options, headers });
      let payload;
      try {
        payload = await response.json();
      } catch {
        throw new Error(`Server returned an unreadable response (${response.status}).`);
      }
      if (!response.ok) {
        const error = new Error(payload.error || `Request failed (${response.status}).`);
        error.status = response.status;
        throw error;
      }
      return payload;
    }

    function setConnection(state, text) {
      connection.classList.toggle("online", state === "online");
      connection.classList.toggle("offline", state === "offline");
      connectionText.textContent = text;
    }

    function formatPrice(value) {
      const number = Number(value);
      return Number.isFinite(number)
        ? new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(number)
        : "—";
    }

    function formatPercent(value) {
      const number = Number(value);
      if (!Number.isFinite(number)) return "—";
      return `${number >= 0 ? "+" : ""}${number.toFixed(2)}%`;
    }

    function setSignedClass(element, value) {
      const number = Number(value);
      element.classList.toggle("positive", Number.isFinite(number) && number > 0);
      element.classList.toggle("negative", Number.isFinite(number) && number < 0);
    }

    function element(tag, className, text) {
      const node = document.createElement(tag);
      if (className) node.className = className;
      if (text !== undefined) node.textContent = text;
      return node;
    }

    function renderMetrics(symbols) {
      for (const [symbol, prefix] of [["BTCUSDT", "btc"], ["ETHUSDT", "eth"]]) {
        const asset = symbols[symbol];
        const priceEl = document.querySelector(`#${prefix}-price`);
        const changeEl = document.querySelector(`#${prefix}-change`);
        priceEl.textContent = asset ? formatPrice(asset.price) : "—";
        changeEl.textContent = asset ? formatPercent(asset.change_24h_pct) : "—";
        setSignedClass(changeEl, asset && asset.change_24h_pct);
      }
    }

    function renderAssets(symbols) {
      const grid = document.querySelector("#asset-grid");
      grid.replaceChildren();
      for (const symbol of ["BTCUSDT", "ETHUSDT"]) {
        const asset = symbols[symbol];
        if (!asset || !Number.isFinite(Number(asset.price))) {
          const empty = element("div", "empty", `${symbol}: ${asset?.error || "Waiting for feed"}`);
          grid.append(empty);
          continue;
        }
        const card = element("article", "asset-card");
        const top = element("div", "asset-top");
        top.append(
          element("span", "asset-name", symbol),
          element("span", "asset-state", `${asset.status} · ${asset.data_age_seconds ?? "—"}s old`)
        );
        const price = element("div", "asset-price", `${formatPrice(asset.price)} USDT`);
        const change = element("div", "asset-change", `24H ${formatPercent(asset.change_24h_pct)}`);
        setSignedClass(change, asset.change_24h_pct);
        const range = element("div", "asset-range");
        range.append(
          element("span", "", `LOW ${formatPrice(asset.low_24h)}`),
          element("span", "", `HIGH ${formatPrice(asset.high_24h)}`)
        );
        card.append(top, price, change, range);
        grid.append(card);
      }
    }

    function renderIndicators(asset) {
      const container = document.querySelector("#indicators");
      container.replaceChildren();
      if (!asset) return;
      const metrics = [
        ["RSI · 14", Number(asset.rsi_14).toFixed(1)],
        ["EMA 9 / 21", `${formatPrice(asset.ema_9)} / ${formatPrice(asset.ema_21)}`],
        ["30M VOLATILITY", `${Number(asset.volatility_30m_pct).toFixed(3)}%`],
        ["VOLUME RATIO", asset.volume_ratio == null ? "—" : `${Number(asset.volume_ratio).toFixed(2)}x`]
      ];
      for (const [label, value] of metrics) {
        const card = element("div", "indicator");
        card.append(element("div", "indicator-label", label), element("div", "indicator-value", value));
        container.append(card);
      }
    }

    function renderSignals(snapshot) {
      const list = document.querySelector("#signals");
      list.replaceChildren();
      const reviews = snapshot.reviews || [];
      const assets = Object.values(snapshot.symbols || {});
      if (!assets.length) {
        list.append(element("div", "empty", "No symbols are configured."));
        return;
      }
      for (const asset of assets) {
        if (!asset.signal_id) {
          const empty = element("div", "empty", `${asset.symbol}: ${asset.error || "Waiting for first analysis"}`);
          list.append(empty);
          continue;
        }
        const card = element("article", "signal-card");
        const top = element("div", "signal-top");
        const title = element("span", "signal-title", `${asset.symbol} · ${asset.bias.replaceAll("_", " ")}`);
        const badgeClass = asset.bias === "UPWARD_MOMENTUM" ? "badge up"
          : asset.bias === "DOWNWARD_MOMENTUM" ? "badge down" : "badge mixed";
        top.append(title, element("span", badgeClass, asset.signal_strength));
        const action = element("div", "signal-action", `ASSESSMENT: ${asset.action.replaceAll("_", " ")}`);
        const reasons = element("ul", "signal-reasons");
        for (const reason of asset.reasons || []) reasons.append(element("li", "", reason));
        card.append(top, action, reasons);
        if (asset.risks?.length) {
          card.append(element("div", "signal-warning", `RISK FLAGS: ${asset.risks.join(" · ")}`));
        }
        const priorReview = reviews.findLast
          ? reviews.findLast((review) => review.symbol === asset.symbol && review.signal_id === asset.signal_id)
          : [...reviews].reverse().find((review) => review.symbol === asset.symbol && review.signal_id === asset.signal_id);
        if (priorReview) {
          card.append(element("div", "review-state", `REVIEW RECORDED: ${priorReview.decision.toUpperCase()} · NO ORDER PLACED`));
        } else {
          const buttons = element("div", "signal-buttons");
          const fresh = asset.status === "live" && Number(asset.data_age_seconds) <= 45;
          const approve = element("button", "btn btn-approve", "Approve review");
          approve.type = "button";
          approve.disabled = !fresh || reviewInProgress;
          approve.addEventListener("click", () => recordReview(asset, "approve"));
          const dismiss = element("button", "btn", "Dismiss signal");
          dismiss.type = "button";
          dismiss.disabled = !fresh || reviewInProgress;
          dismiss.addEventListener("click", () => recordReview(asset, "dismiss"));
          buttons.append(approve, dismiss);
          card.append(buttons);
        }
        list.append(card);
      }
    }

    function drawChart(asset) {
      const bounds = canvas.getBoundingClientRect();
      const history = asset?.history || [];
      if (!bounds.width || history.length < 2) return;
      const ratio = window.devicePixelRatio || 1;
      canvas.width = Math.floor(bounds.width * ratio);
      canvas.height = Math.floor(bounds.height * ratio);
      const context = canvas.getContext("2d");
      context.setTransform(ratio, 0, 0, ratio, 0, 0);
      const width = bounds.width;
      const height = bounds.height;
      context.clearRect(0, 0, width, height);
      context.strokeStyle = "#263142";
      context.lineWidth = 1;
      for (const fraction of [0.25, 0.5, 0.75]) {
        const y = Math.round(height * fraction) + 0.5;
        context.beginPath();
        context.moveTo(0, y);
        context.lineTo(width, y);
        context.stroke();
      }
      const values = history.map((point) => Number(point.price)).filter(Number.isFinite);
      if (values.length < 2) return;
      const low = Math.min(...values);
      const high = Math.max(...values);
      const range = Math.max(high - low, Math.abs(high) * 0.0001, 0.000001);
      const points = values.map((value, index) => ({
        x: (index / (values.length - 1)) * width,
        y: height - 8 - ((value - low) / range) * (height - 16)
      }));
      const rising = values[values.length - 1] >= values[0];
      context.beginPath();
      points.forEach((point, index) => {
        if (index === 0) context.moveTo(point.x, point.y);
        else context.lineTo(point.x, point.y);
      });
      context.strokeStyle = rising ? "#79cf97" : "#ff716d";
      context.lineWidth = 1.7;
      context.stroke();
      context.fillStyle = context.strokeStyle;
      const last = points[points.length - 1];
      context.beginPath();
      context.arc(last.x, last.y, 3, 0, Math.PI * 2);
      context.fill();
      context.fillStyle = "#8190a4";
      context.font = "9px monospace";
      context.fillText(formatPrice(high), 7, 12);
      context.fillText(formatPrice(low), 7, height - 4);
    }

    function renderMarket(snapshot) {
      marketSnapshot = snapshot;
      const symbols = snapshot.symbols || {};
      renderMetrics(symbols);
      renderAssets(symbols);
      renderSignals(snapshot);
      document.querySelector("#updated").textContent =
        snapshot.updated_at ? `Updated ${new Date(snapshot.updated_at).toLocaleTimeString()}` : "Waiting for data";
      feedText.textContent =
        `${snapshot.status.toUpperCase()} · ${snapshot.provider} · POLL ${snapshot.poll_interval_seconds}s`;
      const active = symbols[activeSymbol];
      document.querySelector("#chart-label").textContent =
        `${activeSymbol} · LAST 60 ONE-MINUTE CANDLES`;
      renderIndicators(active);
      drawChart(active);
      for (const tab of document.querySelectorAll("[data-symbol]")) {
        tab.setAttribute("aria-pressed", String(tab.dataset.symbol === activeSymbol));
      }
      if (snapshot.status === "live") setConnection("online", "Market live");
      else if (snapshot.status === "degraded" || snapshot.status === "stale") setConnection("offline", snapshot.status);
      else setConnection("offline", "Feed unavailable");
    }

    async function refreshMarket() {
      try {
        const health = await api("/health");
        if (health.status !== "ok") throw new Error("The API health check failed.");
        renderMarket(await api("/market"));
      } catch (error) {
        if (error.status === 401) {
          apiToken = null;
          sessionStorage.removeItem(authStorageKey);
          authOverlay.hidden = false;
          authError.textContent = "Enter a valid access token to continue.";
          setConnection("offline", "Login required");
          return;
        }
        setConnection("offline", "Feed unavailable");
        feedText.textContent = error.message;
      }
    }

    async function recordReview(asset, decision) {
      if (reviewInProgress) return;
      reviewInProgress = true;
      renderSignals(marketSnapshot);
      try {
        await api("/market/reviews", {
          method: "POST",
          body: JSON.stringify({
            symbol: asset.symbol,
            signal_id: asset.signal_id,
            decision
          })
        });
        await refreshMarket();
      } catch (error) {
        feedText.textContent = error.message;
      } finally {
        reviewInProgress = false;
        if (marketSnapshot) renderSignals(marketSnapshot);
      }
    }

    document.querySelector("#auth-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const candidate = authTokenInput.value.trim();
      if (!candidate) return;
      apiToken = candidate;
      try {
        await api("/market");
        sessionStorage.setItem(authStorageKey, candidate);
        authOverlay.hidden = true;
        authTokenInput.value = "";
        authError.textContent = "";
        await refreshMarket();
      } catch (error) {
        apiToken = null;
        sessionStorage.removeItem(authStorageKey);
        authError.textContent = error.status === 401 ? "Token not accepted." : error.message;
      }
    });

    for (const tab of document.querySelectorAll("[data-symbol]")) {
      tab.addEventListener("click", () => {
        activeSymbol = tab.dataset.symbol;
        if (marketSnapshot) {
          const asset = marketSnapshot.symbols?.[activeSymbol];
          document.querySelector("#chart-label").textContent =
            `${activeSymbol} · LAST 60 ONE-MINUTE CANDLES`;
          renderIndicators(asset);
          drawChart(asset);
          for (const item of document.querySelectorAll("[data-symbol]")) {
            item.setAttribute("aria-pressed", String(item.dataset.symbol === activeSymbol));
          }
        }
      });
    }

    const updateClock = () => {
      document.querySelector("#clock").textContent =
        `${new Date().toLocaleTimeString("en-GB", { hour12: false })} LOCAL`;
    };
    updateClock();
    refreshMarket();
    window.setInterval(updateClock, 1000);
    window.setInterval(refreshMarket, 5000);
    window.addEventListener("resize", () => drawChart(marketSnapshot?.symbols?.[activeSymbol]));
  </script>
</body>
</html>
"""
