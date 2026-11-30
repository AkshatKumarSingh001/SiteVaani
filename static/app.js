(() => {
  "use strict";

  const SESSION_ID = "sitevaani-" + Math.random().toString(36).slice(2, 10);

  const LOW_STOCK_LIMITS = {
    bori: 20,
    bag: 20,
    trolley: 2,
    trip: 2,
    kg: 200,
    ton: 1,
    quintal: 5,
    pieces: 1000,
    cft: 100,
    brass: 1,
    bundle: 5,
  };

  const STATUS_META = {
    committed: { label: "Likh diya", dot: "haziri" },
    corrected: { label: "Sudhaar ho gaya", dot: "haziri" },
    undone: { label: "Undo ho gaya", dot: "" },
    cancelled: { label: "Cancel", dot: "" },
    needs_clarification: { label: "Ek sawaal", dot: "terra" },
    needs_confirmation: { label: "Confirm karein", dot: "caution" },
    query_result: { label: "Hisaab", dot: "stock" },
    unrecognized: { label: "Samajh nahi aaya", dot: "kharchi" },
  };

  const state = {
    activeSiteId: null,
    sites: [],
    today: null,
    workersSummary: null,
    stock: null,
    engine: null,
    activeTab: "today",
    lastSpokenReply: "",
    muted: false,
    isListening: false,
    recognition: null,
    speechLang: "hi-IN",
    editingItem: null,
    currentSlipText: "",
  };

  // DOM Elements
  const speechLangBtn = document.getElementById("speechLangBtn");
  const muteToggleBtn = document.getElementById("muteToggleBtn");
  const volOnIcon = document.getElementById("volOnIcon");
  const volOffIcon = document.getElementById("volOffIcon");
  const engineBadgeBtn = document.getElementById("engineBadgeBtn");
  const engineBadgeText = document.getElementById("engineBadgeText");

  const siteRadioGroup = document.getElementById("siteRadioGroup");
  const siteThumb = document.getElementById("siteThumb");

  const sumAttendance = document.getElementById("sumAttendance");
  const sumKharchi = document.getElementById("sumKharchi");
  const sumPayable = document.getElementById("sumPayable");

  const tabButtons = document.querySelectorAll(".sv-tab-btn");
  const tabPanels = document.querySelectorAll(".sv-panel");
  const tabIndicator = document.getElementById("tabIndicator");

  const todayDateLabel = document.getElementById("todayDateLabel");
  const todayCountLabel = document.getElementById("todayCountLabel");
  const todayFeed = document.getElementById("todayFeed");

  const workersWeekLabel = document.getElementById("workersWeekLabel");
  const workersCountLabel = document.getElementById("workersCountLabel");
  const workersList = document.getElementById("workersList");
  const bulkAttendanceSection = document.getElementById("bulkAttendanceSection");
  const workersTotalPayable = document.getElementById("workersTotalPayable");
  const openSiteChitthiBtn = document.getElementById("openSiteChitthiBtn");

  const lowStockBadge = document.getElementById("lowStockBadge");
  const stockTotalsList = document.getElementById("stockTotalsList");
  const stockDeliveriesWrap = document.getElementById("stockDeliveriesWrap");
  const stockDeliveriesList = document.getElementById("stockDeliveriesList");

  const voiceDrawerWrap = document.getElementById("voiceDrawerWrap");
  const drawerStatusDot = document.getElementById("drawerStatusDot");
  const drawerStatusLabel = document.getElementById("drawerStatusLabel");
  const drawerWaveform = document.getElementById("drawerWaveform");
  const drawerTranscript = document.getElementById("drawerTranscript");
  const drawerReply = document.getElementById("drawerReply");
  const quickReplyOptions = document.getElementById("quickReplyOptions");
  const hisaabMiniCard = document.getElementById("hisaabMiniCard");
  const replayAudioBtn = document.getElementById("replayAudioBtn");
  const closeDrawerBtn = document.getElementById("closeDrawerBtn");

  const tryToggleBtn = document.getElementById("tryToggleBtn");
  const demoPhrasesEl = document.getElementById("demo-phrases");
  const demoChips = document.querySelectorAll(".sv-chip");

  const manualInputWrap = document.getElementById("manualInputWrap");
  const manualInputForm = document.getElementById("manualInputForm");
  const manualTextInput = document.getElementById("manualTextInput");
  const manualSendBtn = document.getElementById("manualSendBtn");

  const micHintText = document.getElementById("micHintText");
  const micBtn = document.getElementById("micBtn");
  const undoLastBtn = document.getElementById("undoLastBtn");
  const toggleKeyboardBtn = document.getElementById("toggleKeyboardBtn");

  const toastStack = document.getElementById("toastStack");

  const engineModal = document.getElementById("engineModal");
  const closeEngineModal = document.getElementById("closeEngineModal");
  const engineModalTitle = document.getElementById("engineModalTitle");
  const engineMicStatus = document.getElementById("engineMicStatus");

  const slipModal = document.getElementById("slipModal");
  const closeSlipModal = document.getElementById("closeSlipModal");
  const slipChittyMeta = document.getElementById("slipChittyMeta");
  const slipChittyBody = document.getElementById("slipChittyBody");
  const slipChittyTotal = document.getElementById("slipChittyTotal");
  const copySlipBtn = document.getElementById("copySlipBtn");
  const whatsappLinkBtn = document.getElementById("whatsappLinkBtn");

  const editModal = document.getElementById("editModal");
  const closeEditModal = document.getElementById("closeEditModal");
  const cancelEditBtn = document.getElementById("cancelEditBtn");
  const editModalKicker = document.getElementById("editModalKicker");
  const editModalTitle = document.getElementById("editModalTitle");
  const editEntrySubject = document.getElementById("editEntrySubject");
  const editFieldsContainer = document.getElementById("editFieldsContainer");
  const editEntryForm = document.getElementById("editEntryForm");

  function formatINR(value) {
    const num = Math.round(Number(value) || 0);
    return (num < 0 ? "-₹" : "₹") + Math.abs(num).toLocaleString("en-IN");
  }

  function formatQty(value) {
    const num = Number(value) || 0;
    return Number.isInteger(num) ? String(num) : num.toFixed(1);
  }

  function formatTime(isoStr) {
    if (!isoStr) return "";
    const d = new Date(isoStr);
    if (Number.isNaN(d.getTime())) return isoStr.slice(11, 16);
    return d.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", hour12: false });
  }

  function formatShortDate(isoDate) {
    if (!isoDate) return "";
    const d = new Date(isoDate + "T00:00:00");
    if (Number.isNaN(d.getTime())) return isoDate;
    return d.toLocaleDateString("en-IN", { day: "numeric", month: "short" });
  }

  function formatTodayHeading(isoDate) {
    if (!isoDate) return "";
    const d = new Date(isoDate + "T00:00:00");
    if (Number.isNaN(d.getTime())) return isoDate;
    return d.toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" });
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function showToast(message) {
    const toast = document.createElement("div");
    toast.className = "sv-toast sv-drop";
    toast.textContent = message;
    toastStack.appendChild(toast);
    setTimeout(() => toast.remove(), 2500);
  }

  function speakText(text) {
    state.lastSpokenReply = text;
    if (state.muted || !("speechSynthesis" in window)) return;
    try {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(text);
      utter.lang = "hi-IN";
      utter.rate = 1.05;
      const voices = window.speechSynthesis.getVoices();
      const preferred =
        voices.find((v) => v.lang && v.lang.toLowerCase().startsWith("hi")) ||
        voices.find((v) => v.lang && v.lang.toLowerCase().includes("in"));
      if (preferred) utter.voice = preferred;
      window.speechSynthesis.speak(utter);
    } catch (_err) {
      // Ignore audio restriction errors
    }
  }

  function positionTabIndicator() {
    const activeBtn = document.querySelector(`.sv-tab-btn[data-tab="${state.activeTab}"]`);
    if (!activeBtn) return;
    tabIndicator.style.width = `${activeBtn.offsetWidth}px`;
    tabIndicator.style.transform = `translateX(${activeBtn.offsetLeft}px)`;
  }

  async function fetchBootstrap(siteId = null) {
    const url = siteId ? `/api/bootstrap?site_id=${encodeURIComponent(siteId)}` : "/api/bootstrap";
    const res = await fetch(url);
    if (!res.ok) throw new Error("Failed to load SiteVaani state");
    const data = await res.json();

    state.engine = data.engine;
    state.sites = data.sites;
    state.activeSiteId = data.active_site.id;
    state.today = data.today;
    state.workersSummary = data.workers_summary;
    state.stock = data.stock;

    renderEngine();
    renderSites();
    renderSummaryStrip();
    renderToday();
    renderWorkers();
    renderStock();
    positionTabIndicator();
  }

  function renderEngine() {
    if (!state.engine) return;
    const isLocal = state.engine.engine_mode === "local";
    engineBadgeText.textContent = isLocal ? "Local Voice" : "Hybrid Voice";
    engineModalTitle.textContent = state.engine.engine_label;
    const hasSpeech = Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);
    engineMicStatus.textContent = hasSpeech
      ? `● Mic ready · ${state.speechLang}`
      : "● Voice mic needs Chrome/Edge; typing & demo chips ready";
  }

  function renderSites() {
    const existingBtns = siteRadioGroup.querySelectorAll(".sv-site-btn");
    existingBtns.forEach((b) => b.remove());

    const count = state.sites.length || 1;
    const activeIndex = Math.max(0, state.sites.findIndex((s) => s.id === state.activeSiteId));
    siteThumb.style.width = `calc((100% - 6px) / ${count})`;
    siteThumb.style.transform = `translateX(${activeIndex * 100}%)`;

    state.sites.forEach((site) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "sv-site-btn";
      btn.setAttribute("role", "radio");
      btn.setAttribute("aria-checked", String(site.id === state.activeSiteId));
      btn.textContent = site.name;
      btn.addEventListener("click", () => {
        if (site.id !== state.activeSiteId) fetchBootstrap(site.id);
      });
      siteRadioGroup.appendChild(btn);
    });
  }

  function renderSummaryStrip() {
    if (state.today) {
      sumAttendance.textContent = String(state.today.summary.attendance_count || 0);
      sumKharchi.textContent = formatINR(state.today.summary.kharchi_total || 0);
    }
    if (state.workersSummary) {
      sumPayable.textContent = formatINR(state.workersSummary.totals.net_payable || 0);
    }
  }

  function renderToday() {
    const today = state.today;
    if (!today) return;

    todayDateLabel.textContent = formatTodayHeading(today.date);
    const totalCount = today.entries.length;
    todayCountLabel.textContent = `${totalCount} ${totalCount === 1 ? "entry" : "entries"}`;

    todayFeed.innerHTML = "";
    if (!totalCount) {
      todayFeed.innerHTML = `
        <div class="sv-empty sv-rise">
          <span class="sv-empty-icon">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" class="sv-svg-20">
              <path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z"/>
              <path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" x2="12" y1="19" y2="22"/>
            </svg>
          </span>
          <p class="sv-empty-title">Aaj ki koi entry nahi</p>
          <p class="sv-empty-sub">Mic dabaiye ya niche Demo Chip tap karein, jaise: “Ramesh ka aadha din, Sonu ko 500 kharchi”</p>
        </div>
      `;
      return;
    }

    // Group entries logged within 8 seconds into time sections
    const groups = [];
    let lastTs = null;
    for (const item of today.entries) {
      const ts = new Date(item.created_at).getTime() || 0;
      const lastGroup = groups[groups.length - 1];
      if (lastGroup && lastTs !== null && Math.abs(lastTs - ts) <= 8000) {
        lastGroup.items.push(item);
      } else {
        groups.push({ time: formatTime(item.created_at), items: [item] });
      }
      lastTs = ts;
    }

    for (const grp of groups) {
      const sec = document.createElement("section");
      sec.className = "sv-time-group";
      sec.innerHTML = `
        <div class="sv-time-divider">
          <span class="sv-time-label">${escapeHtml(grp.time)}</span>
          <span class="sv-time-line"></span>
          ${grp.items.length > 1 ? `<span class="sv-time-label">${grp.items.length} entries</span>` : ""}
        </div>
      `;

      for (const item of grp.items) {
        const wrap = document.createElement("div");
        wrap.className = "sv-entry-wrap";

        const card = document.createElement("div");
        card.className = "sv-entry-card";

        const stripe = document.createElement("span");
        stripe.className = `sv-stripe sv-stripe-${item.entry_type}`;
        stripe.setAttribute("aria-hidden", "true");

        const mainBtn = document.createElement("button");
        mainBtn.type = "button";
        mainBtn.className = "sv-entry-main-btn";
        mainBtn.innerHTML = `
          <span class="sv-entry-info">
            <span class="sv-entry-title">${escapeHtml(item.title)}</span>
            <span class="sv-entry-meta">
              <span class="sv-tag sv-tag-${item.entry_type}">${escapeHtml(item.badge)}</span>
              <span class="sv-entry-sub">${escapeHtml(item.subtitle)}</span>
            </span>
          </span>
          <span class="sv-entry-right">
            <span class="sv-entry-val">${escapeHtml(item.amount_or_qty)}</span>
            <span class="sv-entry-time">${escapeHtml(formatTime(item.created_at))}</span>
          </span>
        `;
        mainBtn.addEventListener("click", () => openEditModal(item));

        const rule1 = document.createElement("span");
        rule1.className = "sv-vrule";
        rule1.setAttribute("aria-hidden", "true");

        const editBtn = document.createElement("button");
        editBtn.type = "button";
        editBtn.className = "sv-card-action-btn edit";
        editBtn.title = "Edit";
        editBtn.setAttribute("aria-label", `Edit ${item.title}`);
        editBtn.innerHTML = `
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" class="sv-svg-16">
            <path d="M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z"/>
            <path d="m15 5 4 4"/>
          </svg>
        `;
        editBtn.addEventListener("click", () => openEditModal(item));

        const rule2 = document.createElement("span");
        rule2.className = "sv-vrule";
        rule2.setAttribute("aria-hidden", "true");

        const undoBtn = document.createElement("button");
        undoBtn.type = "button";
        undoBtn.className = "sv-card-action-btn undo";
        undoBtn.title = "Undo";
        undoBtn.setAttribute("aria-label", `Undo ${item.title}`);
        undoBtn.innerHTML = `
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" class="sv-svg-18">
            <path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 5.5 5.5a5.5 5.5 0 0 1-5.5 5.5H11"/>
          </svg>
        `;
        undoBtn.addEventListener("click", () => handleUndoEntry(item.entry_type, item.id));

        card.append(stripe, mainBtn, rule1, editBtn, rule2, undoBtn);
        wrap.appendChild(card);
        sec.appendChild(wrap);
      }

      todayFeed.appendChild(sec);
    }
  }

  function renderWorkers() {
    const ws = state.workersSummary;
    if (!ws) return;

    workersWeekLabel.textContent = `${formatShortDate(ws.week_start)} – ${formatShortDate(ws.week_end)}`;
    workersCountLabel.textContent = `${ws.workers.length} workers`;
    workersTotalPayable.textContent = formatINR(ws.totals.net_payable);

    workersList.innerHTML = "";
    for (const w of ws.workers) {
      const li = document.createElement("li");
      li.className = "sv-worker-row";

      const isNeg = w.net_payable < 0;

      const mainBtn = document.createElement("button");
      mainBtn.type = "button";
      mainBtn.className = "sv-worker-main-btn";
      mainBtn.innerHTML = `
        <span class="sv-worker-info">
          <span class="sv-worker-name-row">
            <span class="sv-worker-name">${escapeHtml(w.name)}</span>
            <span class="sv-role-badge">${escapeHtml(w.role)}</span>
            <span class="sv-rate-chip">${formatINR(w.daily_rate)}/d</span>
          </span>
          <span class="sv-worker-sub">
            <span>${w.days_worked} din</span>
            <span>·</span>
            <span>kamai ${formatINR(w.gross_earned)}</span>
            <span>·</span>
            <span class="${w.total_kharchi > 0 ? "sv-text-kharchi" : ""}">kharchi ${w.total_kharchi > 0 ? "−" + formatINR(w.total_kharchi) : "₹0"}</span>
          </span>
        </span>
        <span class="sv-worker-net-col">
          <span class="sv-worker-net ${isNeg ? "negative" : ""}">${formatINR(w.net_payable)}</span>
          <span class="sv-worker-net-label">${isNeg ? "advance zyada" : "dena"}</span>
        </span>
      `;
      mainBtn.addEventListener("click", () => openEditWorkerModal(w));

      const rule1 = document.createElement("span");
      rule1.className = "sv-vrule";
      rule1.setAttribute("aria-hidden", "true");

      const editRateBtn = document.createElement("button");
      editRateBtn.type = "button";
      editRateBtn.className = "sv-card-action-btn edit";
      editRateBtn.title = "Edit daily wage";
      editRateBtn.setAttribute("aria-label", `Edit ${w.name} daily rate`);
      editRateBtn.innerHTML = `
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" class="sv-svg-16">
          <path d="M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z"/>
          <path d="m15 5 4 4"/>
        </svg>
      `;
      editRateBtn.addEventListener("click", () => openEditWorkerModal(w));

      const rule2 = document.createElement("span");
      rule2.className = "sv-vrule";
      rule2.setAttribute("aria-hidden", "true");

      const slipBtn = document.createElement("button");
      slipBtn.type = "button";
      slipBtn.className = "sv-card-action-btn edit";
      slipBtn.title = `Share ${w.name} WhatsApp Slip`;
      slipBtn.setAttribute("aria-label", `Share WhatsApp slip for ${w.name}`);
      slipBtn.innerHTML = `
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" class="sv-svg-18">
          <path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z"/>
        </svg>
      `;
      slipBtn.addEventListener("click", () => openSlipModal(ws, w));

      li.append(mainBtn, rule1, editRateBtn, rule2, slipBtn);
      workersList.appendChild(li);
    }

    // Bulk attendance section if present
    if (ws.bulk_attendance && ws.bulk_attendance.length > 0) {
      bulkAttendanceSection.hidden = false;
      bulkAttendanceSection.innerHTML = `
        <h3 class="sv-sub-heading">Bina naam ki haziri</h3>
        <ul class="sv-ledger-list">
          ${ws.bulk_attendance
            .map(
              (b) => `
              <li class="sv-delivery-row">
                <div>
                  <span class="sv-worker-name">Headcount</span>
                  <span class="sv-role-badge" style="margin-left:6px;">${escapeHtml(b.role)}</span>
                  <p class="sv-worker-sub">${b.total_person_days} person-din</p>
                </div>
                <span class="sv-entry-val">${formatINR(b.est_gross)}</span>
              </li>`
            )
            .join("")}
        </ul>
        <p class="sv-bulk-note">Estimate, total payable mein shaamil nahi.</p>
      `;
    } else {
      bulkAttendanceSection.hidden = true;
      bulkAttendanceSection.innerHTML = "";
    }
  }

  function renderStock() {
    const stock = state.stock;
    if (!stock) return;

    let lowCount = 0;
    stockTotalsList.innerHTML = "";
    if (!stock.totals.length) {
      lowStockBadge.hidden = true;
      stockTotalsList.innerHTML = `
        <div class="sv-empty">
          <p class="sv-empty-title">Abhi koi material nahi</p>
          <p class="sv-empty-sub">Boliye: “100 bori UltraTech cement aaya”</p>
        </div>
      `;
    } else {
      for (const item of stock.totals) {
        const qty = Number(item.total_quantity);
        const limit = LOW_STOCK_LIMITS[item.unit.toLowerCase()];
        const isLow = limit !== undefined && qty <= limit;
        if (isLow) lowCount++;
        const ratio = limit === undefined ? 1 : Math.min(1, qty / (4 * limit));

        const lastDel = stock.deliveries.find(
          (d) =>
            d.material_name.toLowerCase() === item.material_name.toLowerCase() &&
            d.unit.toLowerCase() === item.unit.toLowerCase()
        );

        const li = document.createElement("li");
        li.className = "sv-stock-card";
        li.innerHTML = `
          <span class="sv-stripe sv-stripe-materials" aria-hidden="true"></span>
          <div class="sv-stock-row">
            <div>
              <p class="sv-stock-title-row">
                <span class="sv-stock-name">${escapeHtml(item.material_name)}</span>
                <span class="sv-stock-unit">${escapeHtml(item.unit)}</span>
              </p>
              <p class="sv-stock-last">${lastDel ? `Last: ${formatShortDate(lastDel.entry_date)}` : "Delivery log"}</p>
            </div>
            <p class="sv-stock-qty">${formatQty(qty)}</p>
          </div>
          <div class="sv-stock-bar-bg">
            <div class="sv-stock-bar-fill ${isLow ? "low" : ""}" style="width:${Math.round(ratio * 100)}%"></div>
          </div>
        `;
        stockTotalsList.appendChild(li);
      }
      if (lowCount > 0) {
        lowStockBadge.hidden = false;
        lowStockBadge.textContent = `▲ ${lowCount} kam`;
      } else {
        lowStockBadge.hidden = true;
      }
    }

    if (stock.deliveries && stock.deliveries.length > 0) {
      stockDeliveriesWrap.hidden = false;
      stockDeliveriesList.innerHTML = stock.deliveries
        .map(
          (d) => `
          <li class="sv-delivery-row">
            <div>
              <span class="sv-entry-title">${escapeHtml(d.material_name)}</span>
              <span class="sv-entry-sub">${escapeHtml(formatShortDate(d.entry_date))}</span>
            </div>
            <span class="sv-entry-val">${formatQty(d.quantity)} ${escapeHtml(d.unit)}</span>
          </li>`
        )
        .join("");
    } else {
      stockDeliveriesWrap.hidden = true;
    }
  }

  function openSlipModal(ws, singleWorker = null) {
    const workersToShow = singleWorker ? [singleWorker] : ws.workers;
    const nameCounts = new Map();
    ws.workers.forEach((w) => nameCounts.set(w.name.toLowerCase(), (nameCounts.get(w.name.toLowerCase()) || 0) + 1));

    const labelName = (w) => ((nameCounts.get(w.name.toLowerCase()) || 0) > 1 ? `${w.name} (${w.role[0]})` : w.name);

    slipChittyMeta.innerHTML = `
      <strong>${escapeHtml(ws.site_name)}</strong>
      <span>${escapeHtml(formatShortDate(ws.week_start))} – ${escapeHtml(formatShortDate(ws.week_end))}</span>
    `;

    slipChittyBody.innerHTML = `
      <table class="sv-chitthi-table">
        <thead>
          <tr><th>Naam</th><th>Din</th><th>Kharchi</th><th>Dena</th></tr>
        </thead>
        <tbody>
          ${workersToShow
            .map(
              (w) => `
              <tr>
                <td>${escapeHtml(labelName(w))}</td>
                <td>${w.days_worked}</td>
                <td>${formatINR(w.total_kharchi)}</td>
                <td><strong>${formatINR(w.net_payable)}</strong></td>
              </tr>`
            )
            .join("")}
        </tbody>
      </table>
    `;

    const netTotal = singleWorker ? singleWorker.net_payable : ws.totals.net_payable;
    slipChittyTotal.innerHTML = `
      <span>${singleWorker ? `${escapeHtml(singleWorker.name)} Net Payable` : "Kul Dena"}</span>
      <span>${formatINR(netTotal)}</span>
    `;

    // Build clean WhatsApp text
    const lines = [
      `*SiteVaani · Hafte ka Hisaab*`,
      `${ws.site_name}`,
      `${formatShortDate(ws.week_start)} – ${formatShortDate(ws.week_end)}`,
      ``,
      ...workersToShow.map(
        (w) =>
          `${labelName(w)}: ${w.days_worked}d × ${formatINR(w.daily_rate)} − ${formatINR(w.total_kharchi)} = *${formatINR(w.net_payable)}*`
      ),
      ``,
      `*Kul dena: ${formatINR(netTotal)}*`,
      `SiteVaani se bheja gaya`,
    ];
    state.currentSlipText = lines.join("\n");
    whatsappLinkBtn.href = `https://wa.me/?text=${encodeURIComponent(state.currentSlipText)}`;
    slipModal.hidden = false;
  }

  function openEditModal(item) {
    state.editingItem = item;
    const raw = item.raw || {};
    editModalKicker.textContent = `Edit ${item.badge}`;
    editModalTitle.textContent = item.title;
    editEntrySubject.textContent = item.subtitle;
    editFieldsContainer.innerHTML = "";

    if (item.entry_type === "attendance") {
      const currentDays = Number(raw.days ?? 1.0);
      const grp = document.createElement("div");
      grp.className = "sv-edit-field";
      grp.innerHTML = `<label>Haziri (Days)</label>`;

      const presetRow = document.createElement("div");
      presetRow.className = "sv-preset-row";

      const daysInput = document.createElement("input");
      daysInput.type = "number";
      daysInput.step = "0.5";
      daysInput.min = "0.5";
      daysInput.max = "5";
      daysInput.name = "days";
      daysInput.required = true;
      daysInput.value = String(currentDays);

      [
        { label: "0.5 Aadha", val: 0.5 },
        { label: "1.0 Full", val: 1.0 },
        { label: "1.5 Dedh", val: 1.5 },
      ].forEach((p) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "sv-preset-btn" + (currentDays === p.val ? " active" : "");
        b.textContent = p.label;
        b.addEventListener("click", () => {
          daysInput.value = String(p.val);
          presetRow.querySelectorAll(".sv-preset-btn").forEach((x) => x.classList.remove("active"));
          b.classList.add("active");
        });
        presetRow.appendChild(b);
      });

      grp.append(presetRow, daysInput);
      editFieldsContainer.appendChild(grp);

      const rateGrp = document.createElement("div");
      rateGrp.className = "sv-edit-field";
      rateGrp.innerHTML = `<label for="editRateInput">Daily Rate (₹/day)</label>`;
      const rateInput = document.createElement("input");
      rateInput.id = "editRateInput";
      rateInput.type = "number";
      rateInput.min = "1";
      rateInput.step = "50";
      rateInput.name = "daily_rate";
      rateInput.required = true;
      rateInput.value = String(raw.daily_rate ?? 500);
      rateGrp.appendChild(rateInput);
      editFieldsContainer.appendChild(rateGrp);

      if (raw.is_bulk) {
        const hcGrp = document.createElement("div");
        hcGrp.className = "sv-edit-field";
        hcGrp.innerHTML = `<label for="editHcInput">Count (${escapeHtml(raw.role || "Workers")})</label>`;
        const hcInput = document.createElement("input");
        hcInput.id = "editHcInput";
        hcInput.type = "number";
        hcInput.min = "1";
        hcInput.max = "200";
        hcInput.name = "headcount";
        hcInput.required = true;
        hcInput.value = String(raw.headcount ?? 1);
        hcGrp.appendChild(hcInput);
        editFieldsContainer.appendChild(hcGrp);
      }
    } else if (item.entry_type === "kharchi") {
      const grp = document.createElement("div");
      grp.className = "sv-edit-field";
      grp.innerHTML = `<label for="editAmountInput">Kharchi Amount (₹)</label>`;

      const presetRow = document.createElement("div");
      presetRow.className = "sv-preset-row";
      presetRow.style.gridTemplateColumns = "repeat(4, 1fr)";

      const amtInput = document.createElement("input");
      amtInput.id = "editAmountInput";
      amtInput.type = "number";
      amtInput.min = "0";
      amtInput.step = "1";
      amtInput.name = "amount";
      amtInput.required = true;
      amtInput.value = String(raw.amount ?? 0);

      [200, 300, 500, 1000].forEach((val) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "sv-preset-btn" + (Number(raw.amount) === val ? " active" : "");
        b.textContent = `₹${val}`;
        b.addEventListener("click", () => {
          amtInput.value = String(val);
          presetRow.querySelectorAll(".sv-preset-btn").forEach((x) => x.classList.remove("active"));
          b.classList.add("active");
        });
        presetRow.appendChild(b);
      });

      grp.append(presetRow, amtInput);
      editFieldsContainer.appendChild(grp);
    } else if (item.entry_type === "materials") {
      editFieldsContainer.innerHTML = `
        <div class="sv-edit-field">
          <label for="editMatNameInput">Material</label>
          <input id="editMatNameInput" type="text" name="material_name" required value="${escapeHtml(raw.material_name || item.title)}" />
        </div>
        <div class="sv-edit-field">
          <label for="editQtyInput">Quantity</label>
          <input id="editQtyInput" type="number" min="0.5" step="any" name="quantity" required value="${escapeHtml(String(raw.quantity ?? 1))}" />
        </div>
        <div class="sv-edit-field">
          <label for="editUnitInput">Unit</label>
          <input id="editUnitInput" type="text" name="unit" required value="${escapeHtml(raw.unit || "bori")}" />
        </div>
      `;
    }

    editModal.hidden = false;
  }

  function openEditWorkerModal(worker) {
    state.editingItem = { entry_type: "worker", id: worker.id };
    editModalKicker.textContent = "Edit Daily Wage";
    editModalTitle.textContent = worker.name;
    editEntrySubject.textContent = `${worker.role} · Current ${formatINR(worker.daily_rate)}/day`;
    editFieldsContainer.innerHTML = "";

    const grp = document.createElement("div");
    grp.className = "sv-edit-field";
    grp.innerHTML = `<label for="editWorkerRateInput">Daily Rate (₹/day)</label>`;

    const presetRow = document.createElement("div");
    presetRow.className = "sv-preset-row";
    presetRow.style.gridTemplateColumns = "repeat(4, 1fr)";

    const rateInput = document.createElement("input");
    rateInput.id = "editWorkerRateInput";
    rateInput.type = "number";
    rateInput.min = "1";
    rateInput.step = "50";
    rateInput.name = "daily_rate";
    rateInput.required = true;
    rateInput.value = String(worker.daily_rate);

    [500, 600, 800, 900].forEach((val) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "sv-preset-btn" + (Number(worker.daily_rate) === val ? " active" : "");
      b.textContent = `₹${val}`;
      b.addEventListener("click", () => {
        rateInput.value = String(val);
        presetRow.querySelectorAll(".sv-preset-btn").forEach((x) => x.classList.remove("active"));
        b.classList.add("active");
      });
      presetRow.appendChild(b);
    });

    grp.append(presetRow, rateInput);
    editFieldsContainer.appendChild(grp);
    editModal.hidden = false;
  }

  function showVoiceDrawer({ label, dotClass = "", showWave = false, transcript = "", reply = "", options = [], hisaab = null }) {
    voiceDrawerWrap.hidden = false;
    drawerStatusDot.className = `sv-status-dot ${dotClass}`;
    drawerStatusLabel.textContent = label;
    drawerWaveform.hidden = !showWave;

    if (transcript) {
      drawerTranscript.hidden = false;
      drawerTranscript.textContent = `“${transcript}”`;
    } else {
      drawerTranscript.hidden = true;
    }

    drawerReply.textContent = reply;

    quickReplyOptions.innerHTML = "";
    if (options && options.length > 0) {
      quickReplyOptions.hidden = false;
      options.forEach((opt) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "sv-quick-opt-btn";
        b.textContent = opt;
        b.addEventListener("click", () => sendVoiceTranscript(opt));
        quickReplyOptions.appendChild(b);
      });
    } else {
      quickReplyOptions.hidden = true;
    }

    hisaabMiniCard.innerHTML = "";
    if (hisaab && hisaab.workers && hisaab.workers.length > 0) {
      hisaabMiniCard.hidden = false;
      hisaab.workers.forEach((w) => {
        const row = document.createElement("div");
        row.className = "sv-hisaab-mini-row";
        row.innerHTML = `
          <span>${escapeHtml(w.name)} (${escapeHtml(w.role)}, ${w.days_worked}d)</span>
          <strong>${formatINR(w.net_payable)}</strong>
        `;
        hisaabMiniCard.appendChild(row);
      });
    } else {
      hisaabMiniCard.hidden = true;
    }
  }

  async function handleUndoEntry(entryType, entryId) {
    const res = await fetch(`/api/undo/${encodeURIComponent(entryType)}/${entryId}`, { method: "POST" });
    if (res.ok) {
      await fetchBootstrap(state.activeSiteId);
      showToast("Undo ho gaya");
    }
  }

  async function sendVoiceTranscript(transcript) {
    const clean = (transcript || "").trim();
    if (!clean) return;

    showVoiceDrawer({
      label: "Samajh raha hoon",
      dotClass: "pulse",
      showWave: true,
      transcript: clean,
      reply: "...",
    });

    try {
      const res = await fetch("/api/voice", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          transcript: clean,
          active_site_id: state.activeSiteId,
          session_id: SESSION_ID,
        }),
      });
      if (!res.ok) throw new Error("Voice endpoint error");
      const data = await res.json();

      const meta = STATUS_META[data.status] || { label: "SiteVaani", dot: "" };
      showVoiceDrawer({
        label: meta.label,
        dotClass: meta.dot,
        showWave: false,
        transcript: clean,
        reply: data.spoken_reply,
        options: data.options || [],
        hisaab: data.hisaab || null,
      });

      speakText(data.spoken_reply);
      await fetchBootstrap(data.site_id || state.activeSiteId);
    } catch (_err) {
      showVoiceDrawer({
        label: "Dikkat aa gayi",
        dotClass: "kharchi",
        transcript: clean,
        reply: "Server se connect nahi ho paya. Dobara koshish karein.",
      });
    }
  }

  async function probeMicSignal() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return { ok: false, reason: "unsupported" };
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const track = stream.getAudioTracks()[0];
      const label = track ? track.label : "Unknown Mic";
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) {
        stream.getTracks().forEach((t) => t.stop());
        return { ok: true, label, peak: -1 };
      }
      const ctx = new AudioCtx();
      const src = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 256;
      src.connect(analyser);
      const data = new Uint8Array(analyser.frequencyBinCount);
      let peak = 0;
      for (let i = 0; i < 6; i++) {
        await new Promise((r) => setTimeout(r, 80));
        analyser.getByteTimeDomainData(data);
        for (let j = 0; j < data.length; j++) {
          const v = Math.abs(data[j] - 128);
          if (v > peak) peak = v;
        }
      }
      stream.getTracks().forEach((t) => t.stop());
      await ctx.close();
      return { ok: true, label, peak };
    } catch (err) {
      return { ok: false, reason: err.name || err.message || "error" };
    }
  }

  function setupSpeechRecognition(lang = state.speechLang) {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) return null;

    const rec = new SpeechRec();
    rec.lang = lang;
    rec.interimResults = true;
    rec.continuous = false;
    rec.maxAlternatives = 1;

    let capturedTranscript = "";
    let submitted = false;

    rec.onstart = () => {
      state.isListening = true;
      capturedTranscript = "";
      submitted = false;
      micBtn.classList.add("listening");
      micBtn.setAttribute("aria-pressed", "true");
      micHintText.textContent = "Listening... (Tap to stop)";
      showVoiceDrawer({
        label: `Sun raha hoon (${lang})`,
        dotClass: "terra pulse",
        showWave: true,
        reply: "Boliye...",
      });
    };

    rec.onaudiostart = () => {
      drawerStatusLabel.textContent = `Audio ON (${lang})`;
    };

    rec.onspeechstart = () => {
      drawerStatusLabel.textContent = "Aawaz aa rahi hai...";
    };

    rec.onresult = (event) => {
      let interim = "";
      let finalText = "";
      for (let i = 0; i < event.results.length; i++) {
        const part = event.results[i][0].transcript;
        if (event.results[i].isFinal) finalText += part + " ";
        else interim += part + " ";
      }
      const combined = (finalText || interim).trim();
      if (combined) {
        capturedTranscript = combined;
        drawerTranscript.hidden = false;
        drawerTranscript.textContent = `“${combined}”`;
      }
      if (finalText.trim() && !submitted) {
        submitted = true;
        sendVoiceTranscript(finalText.trim());
      }
    };

    rec.onerror = async (event) => {
      state.isListening = false;
      resetMicUI();

      if (event.error === "language-not-supported" && lang === "hi-IN") {
        state.speechLang = "en-IN";
        speechLangBtn.textContent = "en-IN";
        state.recognition = setupSpeechRecognition("en-IN");
        if (state.recognition) state.recognition.start();
        return;
      }

      if (event.error === "not-allowed" || event.error === "service-not-allowed") {
        showVoiceDrawer({
          label: "Mic blocked",
          dotClass: "kharchi",
          reply: "Browser address bar se Microphone permission allow karein.",
        });
      } else if (event.error === "network") {
        openKeyboardDrawer(true);
        showVoiceDrawer({
          label: "Speech network error",
          dotClass: "kharchi",
          reply: "Browser Speech server connect nahi hua. Niche type karein ya Demo Chips tap karein.",
        });
      } else if (event.error === "no-speech") {
        const probe = await probeMicSignal();
        const msg =
          probe.ok && probe.peak === 0
            ? `Mic "${probe.label}" se 0 sound aa raha hai. Windows Sound Input check karein.`
            : "Koi aawaz detect nahi hui. Mic ke paas bolein ya Demo Chips tap karein.";
        showVoiceDrawer({ label: "No speech", dotClass: "caution", reply: msg });
      } else if (event.error !== "aborted") {
        showVoiceDrawer({
          label: "Voice error",
          dotClass: "kharchi",
          reply: `Error (${event.error}). Keyboard ya Demo Chips use karein.`,
        });
      }
    };

    rec.onend = () => {
      state.isListening = false;
      resetMicUI();
      if (capturedTranscript && !submitted) {
        submitted = true;
        sendVoiceTranscript(capturedTranscript);
      }
    };

    return rec;
  }

  function resetMicUI() {
    micBtn.classList.remove("listening");
    micBtn.setAttribute("aria-pressed", "false");
    micHintText.textContent = "Tap karein ya dabakar boliye";
  }

  function openKeyboardDrawer(open) {
    manualInputWrap.classList.toggle("open", open);
    manualInputWrap.setAttribute("aria-hidden", String(!open));
    toggleKeyboardBtn.setAttribute("aria-pressed", String(open));
    if (open) setTimeout(() => manualTextInput.focus(), 80);
  }

  // Event Listeners
  tabButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      state.activeTab = btn.dataset.tab;
      tabButtons.forEach((b) => {
        const active = b === btn;
        b.classList.toggle("active", active);
        b.setAttribute("aria-selected", String(active));
      });
      tabPanels.forEach((p) => {
        const active = p.id === `tab-${state.activeTab}`;
        p.hidden = !active;
      });
      positionTabIndicator();
    });
  });

  window.addEventListener("resize", positionTabIndicator);

  speechLangBtn.addEventListener("click", () => {
    state.speechLang = state.speechLang === "hi-IN" ? "en-IN" : "hi-IN";
    speechLangBtn.textContent = state.speechLang;
    renderEngine();
    showToast(`Speech: ${state.speechLang}`);
  });

  muteToggleBtn.addEventListener("click", () => {
    state.muted = !state.muted;
    muteToggleBtn.setAttribute("aria-pressed", String(state.muted));
    volOnIcon.hidden = state.muted;
    volOffIcon.hidden = !state.muted;
    if (state.muted && "speechSynthesis" in window) window.speechSynthesis.cancel();
    showToast(state.muted ? "Audio reply muted" : "Audio reply on");
  });

  engineBadgeBtn.addEventListener("click", () => {
    renderEngine();
    engineModal.hidden = false;
  });

  closeEngineModal.addEventListener("click", () => (engineModal.hidden = true));
  engineModal.addEventListener("click", (e) => {
    if (e.target === engineModal) engineModal.hidden = true;
  });

  tryToggleBtn.addEventListener("click", () => {
    const expanded = tryToggleBtn.getAttribute("aria-expanded") === "true";
    tryToggleBtn.setAttribute("aria-expanded", String(!expanded));
    demoPhrasesEl.classList.toggle("collapsed", expanded);
  });

  demoChips.forEach((chip) => {
    chip.addEventListener("click", () => sendVoiceTranscript(chip.dataset.phrase));
  });

  micBtn.addEventListener("click", () => {
    if (state.isListening && state.recognition) {
      state.recognition.stop();
      return;
    }
    state.recognition = setupSpeechRecognition(state.speechLang);
    if (!state.recognition) {
      openKeyboardDrawer(true);
      showVoiceDrawer({
        label: "Mic unavailable",
        dotClass: "caution",
        reply: "Is browser mein Web Speech API nahi hai — niche type karein ya Demo Chips tap karein.",
      });
      return;
    }
    try {
      state.recognition.start();
    } catch (err) {
      showVoiceDrawer({
        label: "Mic error",
        dotClass: "kharchi",
        reply: `Mic start nahi ho paya (${err.message || "error"}).`,
      });
    }
  });

  toggleKeyboardBtn.addEventListener("click", () => {
    const isOpen = manualInputWrap.classList.contains("open");
    openKeyboardDrawer(!isOpen);
  });

  manualTextInput.addEventListener("input", () => {
    manualSendBtn.disabled = !manualTextInput.value.trim();
  });

  manualInputForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const val = manualTextInput.value.trim();
    if (!val) return;
    manualTextInput.value = "";
    manualSendBtn.disabled = true;
    sendVoiceTranscript(val);
  });

  undoLastBtn.addEventListener("click", () => sendVoiceTranscript("Undo"));
  replayAudioBtn.addEventListener("click", () => speakText(state.lastSpokenReply || drawerReply.textContent));
  closeDrawerBtn.addEventListener("click", () => (voiceDrawerWrap.hidden = true));

  openSiteChitthiBtn.addEventListener("click", () => {
    if (state.workersSummary) openSlipModal(state.workersSummary, null);
  });

  closeSlipModal.addEventListener("click", () => (slipModal.hidden = true));
  slipModal.addEventListener("click", (e) => {
    if (e.target === slipModal) slipModal.hidden = true;
  });

  copySlipBtn.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(state.currentSlipText);
      showToast("Slip copy ho gayi");
    } catch (_err) {
      showToast("Copy nahi hua");
    }
  });

  closeEditModal.addEventListener("click", () => (editModal.hidden = true));
  cancelEditBtn.addEventListener("click", () => (editModal.hidden = true));
  editModal.addEventListener("click", (e) => {
    if (e.target === editModal) editModal.hidden = true;
  });

  editEntryForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!state.editingItem) return;

    const fd = new FormData(editEntryForm);
    if (state.editingItem.entry_type === "worker") {
      const res = await fetch(`/api/workers/${state.editingItem.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ daily_rate: Math.round(Number(fd.get("daily_rate"))) }),
      });
      if (res.ok) {
        editModal.hidden = true;
        await fetchBootstrap(state.activeSiteId);
        showToast("Daily rate update ho gaya");
      }
      return;
    }

    const payload = {};
    if (state.editingItem.entry_type === "attendance") {
      payload.days = Number(fd.get("days"));
      payload.daily_rate = Math.round(Number(fd.get("daily_rate")));
      if (fd.has("headcount")) payload.headcount = Number(fd.get("headcount"));
    } else if (state.editingItem.entry_type === "kharchi") {
      payload.amount = Math.round(Number(fd.get("amount")));
    } else if (state.editingItem.entry_type === "materials") {
      payload.material_name = String(fd.get("material_name") || "").trim();
      payload.quantity = Number(fd.get("quantity"));
      payload.unit = String(fd.get("unit") || "").trim();
    }

    const res = await fetch(
      `/api/entries/${encodeURIComponent(state.editingItem.entry_type)}/${state.editingItem.id}`,
      {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }
    );
    if (res.ok) {
      editModal.hidden = true;
      await fetchBootstrap(state.activeSiteId);
      showToast("Entry update ho gayi");
    }
  });

  // Boot app
  fetchBootstrap().catch(() => {
    showVoiceDrawer({
      label: "Dikkat aa gayi",
      dotClass: "kharchi",
      reply: "App load nahi ho paya. Page refresh karein.",
    });
  });
})();
