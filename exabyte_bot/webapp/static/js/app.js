// @ts-nocheck
/* Exabyte Digital Store — Mini App & Web Admin Panel Logic
 * Uses CSS variables from theme.css; no raw hex literals appear in this file.
 */

(function () {
  "use strict";

  function getTg() {
    const tObj = window["Telegram"];
    return tObj && tObj.WebApp ? tObj.WebApp : null;
  }

  function getInitData() {
    const tg = getTg();
    if (tg && tg.initData) return tg.initData;
    try {
      if (window.location.hash && window.location.hash.length > 1) {
        const hp = new URLSearchParams(window.location.hash.slice(1));
        const raw = hp.get("tgWebAppData");
        if (raw) return raw;
      }
    } catch (_) {
      /* ignore */
    }
    return "";
  }

  const tg = getTg();
  let state = {
    boot: null,
    activeTab: "home",
    devAdmin: window.location.pathname === "/admin" || window.location.search.includes("admin=1"),
    countdownTimer: null,
    selectedTargetSubId: 0,
    selectedPanelId: 0,
  };

  function haptic(kind) {
    try {
      if (tg && tg.HapticFeedback) {
        if (kind === "success" || kind === "error" || kind === "warning") {
          tg.HapticFeedback.notificationOccurred(kind);
        } else {
          tg.HapticFeedback.impactOccurred(kind || "light");
        }
      }
    } catch (_) {
      /* ignore outside Telegram */
    }
  }

  function showToast(msg) {
    const el = document.getElementById("toast");
    if (!el) return;
    el.textContent = msg;
    el.classList.remove("hidden");
    clearTimeout(el._t);
    el._t = setTimeout(() => el.classList.add("hidden"), 2900);
  }

  function applyTheme(theme) {
    const root = document.documentElement;
    root.setAttribute("data-theme", theme);
    const btn = document.getElementById("theme-toggle");
    if (btn) btn.textContent = theme === "light" ? "☀️" : "🌙";
    try {
      localStorage.setItem("exabyte_theme", theme);
    } catch (_) {
      /* ignore private browsing */
    }
    try {
      if (tg) {
        const bg = getComputedStyle(root).getPropertyValue("--bg").trim();
        const surf = getComputedStyle(root).getPropertyValue("--surface").trim();
        if (tg.setHeaderColor && surf) tg.setHeaderColor(surf);
        if (tg.setBackgroundColor && bg) tg.setBackgroundColor(bg);
        if (tg.setBottomBarColor && surf) tg.setBottomBarColor(surf);
      }
    } catch (_) {
      /* ignore older WebApp versions */
    }
  }

  function initTheme() {
    let preferred = "dark";
    try {
      const params = new URLSearchParams(window.location.search);
      const qTheme = params.get("theme");
      const saved = localStorage.getItem("exabyte_theme");
      if (qTheme === "light" || qTheme === "dark") {
        preferred = qTheme;
      } else if (saved === "light" || saved === "dark") {
        preferred = saved;
      } else if (tg && tg.initData && tg.colorScheme) {
        preferred = tg.colorScheme === "light" ? "light" : "dark";
      }
    } catch (_) {
      preferred = "dark";
    }
    applyTheme(preferred);
  }

  async function api(path, opts) {
    const options = opts || {};
    const headers = Object.assign(
      { "Content-Type": "application/json" },
      options.headers || {}
    );
    const initData = getInitData();
    if (initData) {
      headers["X-Telegram-Init-Data"] = initData;
    }
    if (state.devAdmin) {
      headers["X-Dev-Admin"] = "1";
    }
    const resp = await fetch(path, {
      method: options.method || "GET",
      signal: options.signal,
      headers: headers,
      body: options.body ? JSON.stringify(options.body) : undefined,
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      const detail = data.detail;
      const error = new Error((detail && detail.message) || detail || "တစ်ခုခု မှားယွင်းသွားပါသည်။");
      error.joinUrl = detail && detail.join_url;
      throw error;
    }
    return data;
  }

  function fmtBytes(bytes) {
    const gb = 1024 * 1024 * 1024;
    if (bytes >= gb) return (bytes / gb).toFixed(1) + " GB";
    return Math.round(bytes / (1024 * 1024)) + " MB";
  }

  function fmtDateShort(isoStr) {
    if (!isoStr) return "—";
    const d = new Date(isoStr);
    if (isNaN(d.getTime())) return isoStr;
    try {
      // Myanmar Standard Time (UTC+6:30, Asia/Yangon)
      const parts = new Intl.DateTimeFormat("en-GB", {
        timeZone: "Asia/Yangon",
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
        hour12: false,
      }).formatToParts(d);
      const m = {};
      parts.forEach((p) => {
        m[p.type] = p.value;
      });
      return `${m.year}-${m.month}-${m.day} ${m.hour}:${m.minute} MMT`;
    } catch (_) {
      const mmtMs = d.getTime() + (6 * 60 + 30) * 60000;
      const mmtDate = new Date(mmtMs);
      return mmtDate.toISOString().slice(0, 16).replace("T", " ") + " MMT";
    }
  }

  function fmtCountdown(sec) {
    const s = Math.max(0, Math.floor(sec));
    const d = Math.floor(s / 86400);
    const h = Math.floor((s % 86400) / 3600);
    const m = Math.floor((s % 3600) / 60);
    const parts = [];
    if (d > 0) parts.push(d + " ရက်");
    if (h > 0) parts.push(h + " နာရီ");
    parts.push(Math.max(m, d === 0 && h === 0 ? 1 : m) + " မိနစ်");
    return parts.join(" ");
  }

  async function copyText(text, label) {
    haptic("light");
    try {
      await navigator.clipboard.writeText(text);
      showToast("✅ ကူးယူပြီးပါပြီ — " + (label || ""));
    } catch (_) {
      showToast("📋 " + text);
    }
  }

  function switchTab(tab) {
    haptic("selection");
    state.activeTab = tab;
    if (tab !== "admin") state.devAdmin = false;
    document.querySelectorAll(".tab-view").forEach((el) => {
      el.classList.toggle("hidden", el.id !== "view-" + tab);
    });
    document.querySelectorAll(".dock-tab").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-tab") === tab);
      if (btn.getAttribute("data-tab") === tab) btn.setAttribute("aria-current", "page");
      else btn.removeAttribute("aria-current");
    });
    if (tab === "admin" && state.boot && state.boot.user && state.boot.user.is_admin) {
      loadAdminOverview();
    }
  }

  function renderHome(boot) {
    const st = boot.status;
    // Trial section + live countdown
    const trialBtn = document.getElementById("btn-claim-trial");
    const trialDesc = document.getElementById("trial-desc");
    clearInterval(state.countdownTimer);
    const tr = st.trial || {};
    if (tr.reason === "paid_active") {
      trialBtn.disabled = true;
      trialBtn.textContent = "🛡️ ငွေပေး Plan အသုံးပြုနေဆဲ";
      trialDesc.textContent =
        "သင့်တွင် ငွေပေး Plan အသုံးပြုနေဆဲ ဖြစ်သောကြောင့် အခမဲ့ စမ်းသပ် မလိုတော့ပါ။";
    } else if (!tr.available && tr.seconds_until_next_trial > 0) {
      trialBtn.disabled = true;
      let rem = tr.seconds_until_next_trial;
      const tick = () => {
        trialBtn.textContent = "⏳ နောက်တစ်ကြိမ်: " + fmtCountdown(rem);
        trialDesc.textContent =
          "အခမဲ့ စမ်းသပ်ကို 7 ရက်ပြည့်တိုင်း Key အသစ်ဖြင့် ပြန်လည် ရယူနိုင်ပါသည်။";
        rem = Math.max(0, rem - 1);
      };
      tick();
      state.countdownTimer = setInterval(tick, 1000);
    } else {
      trialBtn.disabled = false;
      trialBtn.textContent = "အခမဲ့ 5 GB ရယူမည်";
      trialDesc.textContent =
        "မြန်နှုန်းမြင့် Shadowsocks VPN ကို 5 GB (7 ရက်) အခမဲ့ စမ်းသပ်အသုံးပြုနိုင်ပါသည်။";
    }
  }

  function renderKey(boot) {
    const st = boot.status;
    const srvContainer = document.getElementById("key-servers-list");
    srvContainer.innerHTML = "";
    const keysList = st.keys && st.keys.length ? st.keys : (st.has_key ? [st] : []);
    const availServers = boot.available_servers || [];

    keysList.forEach((k, idx) => {
      const kCard = document.createElement("div");
      kCard.className = "card key-card";
      const servers = k.servers?.length ? k.servers : [{ name: "Server 1", link: k.link }];
      const available = k.status === "active";
      kCard.dataset.state = available ? "available" : "inactive";
      const meta = document.createElement("div");
      meta.className = "key-meta";
      const identity = document.createElement("span");
      identity.textContent = "KEY " + String(idx + 1).padStart(2, "0") + "  /  " +
        (k.kind === "trial" ? "TRIAL" : "PLAN");
      const validity = document.createElement("span");
      validity.className = "validity";
      validity.textContent = !available ? (k.status === "expired" ? "သက်တမ်းကုန်" : "ပိတ်ထားသည်") :
        (k.pending_activation ? "စသုံးချိန်မှ " : "") + k.days_left + " ရက်";
      meta.append(identity, validity);
      kCard.append(meta);
      servers.forEach((srv) => {
        const heading = document.createElement("h2");
        heading.textContent = srv.host === "tpone.lhpvpn.online" ? "Thailand · Bangkok" :
          srv.host === "sgsep.lhpvpn.online" ? "Singapore" : srv.name;
        const detail = document.createElement("p");
        detail.className = "key-data";
        detail.textContent = k.unlimited ? "Unlimited data" :
          fmtBytes(k.used_bytes) + " / " + fmtBytes(k.quota_bytes);
        kCard.append(heading, detail);
        if (!k.unlimited && k.quota_bytes > 0) {
          const meter = document.createElement("progress");
          meter.max = k.quota_bytes;
          meter.value = k.used_bytes;
          meter.setAttribute("aria-label", "Data usage");
          kCard.append(meter);
        }
        if (!available) return;
        const wrap = document.createElement("div");
        const open = document.createElement("a");
        open.className = "btn btn-primary";
        open.textContent = "Add Key to Outline";
        open.href = "/static/outline.html#" + encodeURIComponent(srv.link);
        open.addEventListener("click", (event) => {
          const tg = getTg();
          if (tg && tg.openLink) {
            event.preventDefault();
            tg.openLink(open.href);
          }
        });
        wrap.className = "server-actions";
        wrap.append(open);
        const copy = document.createElement("button");
        copy.type = "button"; copy.className = "btn btn-secondary btn-sm";
        copy.textContent = "Key ကူးယူမည်";
        copy.onclick = () => copyText(srv.link, srv.name);
        wrap.appendChild(copy);
        kCard.appendChild(wrap);
      });

      if (k.multi_server && availServers.length > 1 && k.id) {
        const swRow = document.createElement("div");
        swRow.className = "btn-row";
        swRow.style.marginTop = "6px";
        availServers.forEach((asrv) => {
          const btn = document.createElement("button");
          btn.type = "button";
          const isCur = Number(asrv.id) === Number(k.panel_id || 0);
          btn.className = "btn btn-sm " + (isCur ? "btn-primary" : "btn-secondary");
          btn.textContent = (isCur ? "✅ " : "🔄 ") + asrv.name;
          btn.addEventListener("click", async () => {
            try {
              const res = await api("/api/keys/" + k.id + "/server", {
                method: "POST",
                body: { panel_id: asrv.id },
              });
              showToast(res.message);
              await refreshBootstrap();
            } catch (err) {
              showToast(err.message);
            }
          });
          swRow.appendChild(btn);
        });
        kCard.appendChild(swRow);
      }

      srvContainer.appendChild(kCard);
    });

  }

  function renderPlans(boot) {
    const coCard = document.getElementById("checkout-card");
    const ord = boot.open_order;
    const store = boot.store || {};
    const st = boot.status || {};
    const payBalBtn = document.getElementById("btn-pay-balance");
    if (ord) {
      coCard.classList.remove("hidden");
      document.getElementById("co-plan").textContent = ord.plan_name + " (" + ord.days + " ရက်)";
      document.getElementById("co-amount").textContent = ord.amount_text;
      document.getElementById("co-code").textContent = ord.code;
      const payNum = store.kbz_number || "09755100121";
      const payName = store.kbz_name || "Khin Myo Lwin";
      const waveEl = document.getElementById("co-wave-num");
      if (waveEl) {
        waveEl.textContent = "╰─ wave " + payNum + "  🔸  " + payName;
        waveEl.onclick = () => copyText(payNum, "Wave နံပါတ်");
      }
      const numEl = document.getElementById("co-kbz-num");
      numEl.textContent = "╰─ k pay " + payNum + "  🔸  " + payName;
      numEl.onclick = () => copyText(payNum, "K Pay နံပါတ်");
      document.getElementById("co-kbz-name").textContent = payName;

      if (payBalBtn) {
        if ((st.is_reseller || Number(st.balance_mmk || 0) >= Number(ord.amount || 0)) && Number(ord.amount || 0) > 0) {
          payBalBtn.classList.remove("hidden");
          payBalBtn.textContent =
            "⚡ Balance ဖြင့် ချက်ချင်းထုတ်မည် (-" + ord.amount_text + ")";
        } else {
          payBalBtn.classList.add("hidden");
        }
      }
    } else {
      coCard.classList.add("hidden");
      if (payBalBtn) payBalBtn.classList.add("hidden");
    }

    const container = document.getElementById("plans-container");
    container.innerHTML = "";

    if (st.is_reseller || Number(st.balance_mmk || 0) > 0) {
      const resBanner = document.createElement("div");
      resBanner.className = "card";
      resBanner.textContent = "Wallet · " + st.balance_text;
      container.appendChild(resBanner);
    }

    const existingKeys = st.keys || [];
    const availServers = boot.available_servers || [];

    if (existingKeys.length > 0 || availServers.length > 1) {
      const modeCard = document.createElement("div");
      modeCard.className = "card";
      modeCard.innerHTML =
        '<div style="font-weight:700;font-size:0.95rem;margin-bottom:8px;">🔑 ဝယ်ယူမည့် ပုံစံ ရွေးချယ်ပါ:</div>';
      const sel = document.createElement("select");
      sel.className = "input";
      const optNew = document.createElement("option");
      optNew.value = "0";
      optNew.textContent = "Key အသစ်ဝယ်မည်";
      sel.appendChild(optNew);
      existingKeys.forEach((k, idx) => {
        const opt = document.createElement("option");
        opt.value = String(k.id);
        opt.textContent =
          "🔄 လက်ရှိ Key #" + (idx + 1) + " သက်တမ်းတိုးမည် (" + k.email + ")";
        sel.appendChild(opt);
      });
      sel.value = String(state.selectedTargetSubId || 0);
      sel.addEventListener("change", () => {
        state.selectedTargetSubId = Number(sel.value);
      });
      modeCard.appendChild(sel);

      if (availServers.length > 1) {
        const srvLbl = document.createElement("div");
        srvLbl.style.fontWeight = "700";
        srvLbl.style.fontSize = "0.92rem";
        srvLbl.style.margin = "10px 0 6px";
        srvLbl.textContent = "🖧 Unlimited Plan အတွက် ဆာဗာ ရွေးပါ:";
        const srvSel = document.createElement("select");
        srvSel.className = "input";
        availServers.forEach((s) => {
          const o = document.createElement("option");
          o.value = String(s.id);
          o.textContent = s.name;
          srvSel.appendChild(o);
        });
        srvSel.value = String(state.selectedPanelId || 0);
        srvSel.addEventListener("change", () => {
          state.selectedPanelId = Number(srvSel.value);
        });
        modeCard.appendChild(srvLbl);
        modeCard.appendChild(srvSel);
      }
      container.appendChild(modeCard);
    }

    const grid = document.createElement("div");
    grid.className = "package-grid";
    const plans = [...boot.plans].sort((a,b) => a.months - b.months || Number(b.unlimited) - Number(a.unlimited));
    for (const plan of plans) {
      const card = document.createElement("button");
      card.type = "button";
      card.className = "package";
      const label = document.createElement("strong");
      label.textContent = plan.name;
      const price = document.createElement("span");
      price.textContent = plan.price_text;
      card.append(label, price);
      card.onclick = () => startOrder(plan.id);
      grid.append(card);
    }
    container.append(grid);
  }

  async function startOrder(planId) {
    haptic("medium");
    try {
      const existingKeys = (state.boot && state.boot.status && state.boot.status.keys) || [];
      const targetSubId = existingKeys.length > 0 ? Number(state.selectedTargetSubId || 0) : null;
      const ord = await api("/api/orders", {
        method: "POST",
        body: {
          plan_id: planId,
          target_sub_id: targetSubId,
          panel_id: Number(state.selectedPanelId || 0),
        },
      });
      state.boot.open_order = ord;
      renderPlans(state.boot);
      window.scrollTo({ top: 0, behavior: "smooth" });
      showToast("💳 အော်ဒါ " + ord.code + " ဖန်တီးပြီးပါပြီ။");
    } catch (e) {
      haptic("error");
      showToast(e.message);
    }
  }

  async function refreshBootstrap() {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 15000);
    try {
      const boot = await api("/api/bootstrap", { signal: controller.signal });
      state.boot = boot;
      document.title = boot.store.name;
      document.documentElement.dataset.store = boot.store.name === "Outline Plus MM" ? "outline" : "exabyte";
      document.getElementById("loading-view").classList.add("hidden");
      const supLink = document.getElementById("btn-support-link");
      if (supLink && boot.store && boot.store.support_url) {
        supLink.href = boot.store.support_url;
      }

      const admTab = document.getElementById("dock-admin-tab");
      if (boot.user && boot.user.is_admin) {
        admTab.classList.remove("hidden");
      } else {
        admTab.classList.add("hidden");
      }

      // Show dev role toggle on localhost for quick Customer <-> Admin preview
      if (window.location.hostname === "127.0.0.1" || window.location.hostname === "localhost") {
        document.getElementById("dev-role-btn").classList.remove("hidden");
      }

      renderHome(boot);
      renderKey(boot);
      renderPlans(boot);
      switchTab(state.devAdmin && boot.user && boot.user.is_admin ? "admin" : state.activeTab);
    } catch (e) {
      const view = document.getElementById("loading-view");
      view.classList.remove("hidden");
      document.querySelectorAll(".tab-view").forEach(el => el.classList.add("hidden"));
      const card = document.createElement("div"); card.className = "card";
      const text = document.createElement("p"); text.textContent = controller.signal.aborted ? "ချိတ်ဆက်ချိန် ကြာနေပါတယ်။ ပြန်စမ်းကြည့်ပါ။" : e.message; card.appendChild(text);
      if (e.joinUrl) {
        const join = document.createElement("a"); join.className = "btn btn-primary";
        join.textContent = "ချန်နယ်သို့ ဝင်မည်"; join.href = e.joinUrl;
        join.target = "_blank"; join.rel = "noopener"; card.appendChild(join);
      }
      const retry = document.createElement("button"); retry.className = "btn btn-secondary";
      retry.textContent = e.joinUrl ? "ဝင်ပြီးပါပြီ · ပြန်စစ်မည်" : "ပြန်ကြိုးစားမည်";
      retry.onclick = refreshBootstrap; card.appendChild(retry); view.replaceChildren(card);
    } finally {
      clearTimeout(timeout);
    }
  }

  // ---------------- Web Admin Panel Rendering ----------------
  const adminPages = { orders: 1, users: 1, resellers: 1, panels: 1 };
  const adminPageSize = 8;
  let adminRequest = 0;

  function renderAdminPager(section, info) {
    const list = document.getElementById("adm-" + section + "-list");
    if (info.pages <= 1) return;
    const nav = document.createElement("nav");
    nav.className = "admin-pager";
    nav.setAttribute("aria-label", section + " pages");
    function step(label, delta) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "btn btn-secondary";
      button.textContent = label;
      const target = info.page + delta;
      button.disabled = target < 1 || target > info.pages;
      button.onclick = async () => {
        adminPages[section] = target;
        if (await loadAdminOverview(true)) list.scrollIntoView({ block: "start" });
      };
      return button;
    }
    const count = document.createElement("span");
    count.textContent = info.page + " / " + info.pages;
    nav.append(step("‹ Prev", -1), count, step("Next ›", 1));
    list.append(nav);
  }

  async function loadAdminOverview(paging = false) {
    try {
      const request = ++adminRequest;
      const query = new URLSearchParams({
        page_size: adminPageSize, orders_page: adminPages.orders, users_page: adminPages.users,
      });
      const data = await api("/api/admin/overview?" + query);
      if (request !== adminRequest) return false;
      for (const section of ["panels", "resellers"]) {
        const rows = data[section] || [];
        const pages = Math.max(1, Math.ceil(rows.length / adminPageSize));
        const page = Math.min(adminPages[section], pages);
        data.pagination[section] = { page, pages };
        data[section] = rows.slice((page - 1) * adminPageSize, page * adminPageSize);
      }
      for (const [section, info] of Object.entries(data.pagination)) adminPages[section] = info.page;
      const st = data.stats;
      const grid = document.getElementById("adm-stats-grid");
      grid.innerHTML =
        '<div class="stat-tile"><div class="stat-tile-num">' +
        st.total_users +
        '</div><div class="stat-tile-lbl">စုစုပေါင်း သုံးစွဲသူ</div></div>' +
        '<div class="stat-tile"><div class="stat-tile-num">' +
        st.active_paid +
        '</div><div class="stat-tile-lbl">Paid Active</div></div>' +
        '<div class="stat-tile"><div class="stat-tile-num">' +
        st.active_trials +
        '</div><div class="stat-tile-lbl">Trial Active</div></div>' +
        '<div class="stat-tile"><div class="stat-tile-num">' +
        st.pending_orders +
        '</div><div class="stat-tile-lbl">စစ်ဆေးရန် အော်ဒါ</div></div>' +
        '<div class="stat-tile"><div class="stat-tile-num">' +
        st.today_revenue_text +
        '</div><div class="stat-tile-lbl">ယနေ့ ဝင်ငွေ</div></div>' +
        '<div class="stat-tile"><div class="stat-tile-num">' +
        st.month_revenue_text +
        '</div><div class="stat-tile-lbl">ယခုလ ဝင်ငွေ</div></div>';

      // Orders list
      const ordList = document.getElementById("adm-orders-list");
      ordList.innerHTML = "";
      if (!data.orders.length) {
        ordList.innerHTML = '<p style="color:var(--text-muted);">အော်ဒါ မရှိသေးပါ။</p>';
      }
      data.orders.forEach((o) => {
        const box = document.createElement("div");
        box.style.borderTop = "1px solid var(--border)";
        box.style.paddingTop = "10px";
        box.style.marginTop = "10px";

        const tokenQuery = state.adminToken ? "?token=" + encodeURIComponent(state.adminToken) : "";
        const shotUrl = o.screenshot
          ? (o.screenshot.startsWith("http") || o.screenshot.startsWith("/")
              ? o.screenshot + tokenQuery
              : o.screenshot)
          : "";
        const shotHtml =
          shotUrl && (shotUrl.startsWith("data:image") || shotUrl.startsWith("/"))
            ? '<div style="margin:8px 0;"><a href="' +
              shotUrl +
              '" target="_blank" rel="noopener"><img class="shot-preview" src="' +
              shotUrl +
              '" alt="Payment Screenshot" style="max-height:160px;border:1px solid var(--border);"></a><div style="font-size:0.75rem;color:var(--text-muted);margin-top:2px;">(Click to view full screenshot)</div></div>'
            : o.screenshot
            ? '<div class="mono-box">Telegram Photo ID: ' + o.screenshot + "</div>"
            : "";

        box.innerHTML =
          "<div><b>" +
          o.code +
          "</b> • User <code>" +
          o.user_id +
          "</code> (" +
          o.username +
          ")</div>" +
          '<div style="font-size:0.9rem;color:var(--text-muted);">Package: <b>' +
          o.plan_id +
          "</b> (" +
          o.amount_text +
          ") • State: <b>" +
          o.state +
          "</b> • Key: <code>" +
          o.key_email +
          "</code> (" +
          o.key_status +
          ")</div>" +
          shotHtml;

        const row = document.createElement("div");
        row.className = "btn-row";
        if (o.state === "awaiting_review") {
          const btnPaid = document.createElement("button");
          btnPaid.className = "btn btn-jade btn-sm";
          btnPaid.textContent = "✅ Paid";
          btnPaid.onclick = () => adminOrderAct(o.code, "approve");

          const btnUnpaid = document.createElement("button");
          btnUnpaid.className = "btn btn-danger btn-sm";
          btnUnpaid.textContent = "❌ Unpaid (Key ပိတ်မည်)";
          btnUnpaid.onclick = () => adminOrderAct(o.code, "reject");
          row.appendChild(btnPaid);
          row.appendChild(btnUnpaid);
        }

        const btnSusp = document.createElement("button");
        btnSusp.className = "btn btn-secondary btn-sm";
        btnSusp.textContent = o.key_enabled ? "⏸️ Key ယာယီပိတ်" : "▶️ Key ပြန်ဖွင့်";
        btnSusp.onclick = () =>
          adminUserAct(o.user_id, o.key_enabled ? "suspend" : "resume");
        row.appendChild(btnSusp);

        box.appendChild(row);
        ordList.appendChild(box);
      });

      // Users list
      const uList = document.getElementById("adm-users-list");
      uList.innerHTML = "";
      data.users.forEach((u) => {
        const div = document.createElement("div");
        div.style.borderTop = "1px solid var(--border)";
        div.style.paddingTop = "10px";
        div.style.marginTop = "10px";
        const k = u.key;
        const kTxt = k
          ? k.kind + " (" + k.status + ") • exp " + k.expiry_date
          : "Key မရှိပါ";
        div.innerHTML =
          "<div><b>ID: <code>" +
          u.user_id +
          "</code></b> (@" +
          u.username +
          ") " +
          (u.banned ? "🚫 Banned" : "") +
          '</div><div style="font-size:0.88rem;color:var(--text-muted);">' +
          kTxt +
          "</div>";

        const r = document.createElement("div");
        r.className = "btn-row";
        [
          ["+7d", "add7d"],
          ["-7d", "sub7d"],
          ["+30d", "add30d"],
          ["+5GB", "add5g"],
          [k && k.enabled ? "⏸️ ပိတ်" : "▶️ ဖွင့်", k && k.enabled ? "suspend" : "resume"],
          ["🗑️ ဖျက်", "revoke"],
        ].forEach(([lbl, act]) => {
          const b = document.createElement("button");
          b.className = "btn btn-secondary btn-sm";
          b.textContent = lbl;
          b.disabled = !k;
          if (act === "revoke") b.className = "btn btn-danger btn-sm";
          b.onclick = () => adminUserAct(u.user_id, act);
          r.appendChild(b);
        });
        div.appendChild(r);
        uList.appendChild(div);
      });

      // Resellers list
      const resList = document.getElementById("adm-resellers-list");
      if (resList) {
        resList.innerHTML = "";
        const resellers = data.resellers || [];
        if (!resellers.length) {
          resList.innerHTML =
            '<p style="color:var(--text-muted);font-size:0.88rem;">Reseller မရှိသေးပါ။</p>';
        }
        resellers.forEach((r) => {
          const item = document.createElement("div");
          item.style.borderTop = "1px solid var(--border)";
          item.style.paddingTop = "10px";
          item.style.marginTop = "10px";
          item.innerHTML =
            "<div><b>" +
            (r.is_reseller ? "💼 Reseller" : "👤 User") +
            " <code>" +
            r.telegram_id +
            "</code></b> (@" +
            r.username +
            ")</div>" +
            '<div style="font-size:0.88rem;color:var(--text-muted);">💰 လက်ကျန်ငွေ: <b>' +
            r.balance_text +
            "</b> • နှုန်းထား: 2,400 ကျပ်/လ</div>";
          const bRow = document.createElement("div");
          bRow.className = "btn-row";
          [
            ["+2,400 ကျပ်", 2400],
            ["+12,000 ကျပ်", 12000],
            ["+24,000 ကျပ်", 24000],
          ].forEach(([lbl, amt]) => {
            const b = document.createElement("button");
            b.type = "button";
            b.className = "btn btn-secondary btn-sm";
            b.textContent = lbl;
            b.onclick = async () => {
              try {
                const resp = await api("/api/admin/resellers", {
                  method: "POST",
                  body: {
                    telegram_id: r.telegram_id,
                    username: r.username,
                    add_balance_mmk: amt,
                    is_reseller: true,
                  },
                });
                showToast(resp.message);
                loadAdminOverview();
              } catch (err) {
                showToast(err.message);
              }
            };
            bRow.appendChild(b);
          });
          if (r.is_reseller) {
            const bRem = document.createElement("button");
            bRem.type = "button";
            bRem.className = "btn btn-danger btn-sm";
            bRem.textContent = "❌ Reseller ဖြုတ်မည်";
            bRem.onclick = async () => {
              try {
                const resp = await api("/api/admin/resellers", {
                  method: "POST",
                  body: {
                    telegram_id: r.telegram_id,
                    username: r.username,
                    is_reseller: false,
                  },
                });
                showToast(resp.message);
                loadAdminOverview();
              } catch (err) {
                showToast(err.message);
              }
            };
            bRow.appendChild(bRem);
          }
          item.appendChild(bRow);
          resList.appendChild(item);
        });
      }

      // Panels list
      const pList = document.getElementById("adm-panels-list");
      pList.innerHTML = "";
      data.panels.forEach((p) => {
        const item = document.createElement("div");
        item.style.padding = "8px 0";
        item.style.borderBottom = "1px solid var(--border)";
        item.innerHTML =
          "<b>🖧 " +
          p.name +
          (p.is_primary ? " (Primary)" : "") +
          "</b> — <code>" +
          p.server_host +
          ":" +
          p.port +
          "</code> (" +
          p.method +
          ") [" +
          (p.enabled ? "Active" : "Disabled") +
          "]";
        if (!p.is_primary) {
          const pr = document.createElement("div");
          pr.className = "btn-row";
          const tBtn = document.createElement("button");
          tBtn.className = "btn btn-secondary btn-sm";
          tBtn.textContent = p.enabled ? "⏸️ Disable" : "▶️ Enable";
          tBtn.onclick = async () => {
            await api("/api/admin/panels/" + p.id + "/toggle", {
              method: "POST",
              body: { enabled: !p.enabled },
            });
            loadAdminOverview();
          };
          const dBtn = document.createElement("button");
          dBtn.className = "btn btn-danger btn-sm";
          dBtn.textContent = "🗑️ ဖျက်မည်";
          dBtn.onclick = async () => {
            await api("/api/admin/panels/" + p.id, { method: "DELETE" });
            loadAdminOverview();
          };
          pr.appendChild(tBtn);
          pr.appendChild(dBtn);
          item.appendChild(pr);
        }
        pList.appendChild(item);
      });

      for (const [section, info] of Object.entries(data.pagination)) renderAdminPager(section, info);
      if (paging === true) return true;
      // Populate store customization inputs
      const stCfg = data.store || {};
      document.getElementById("cfg-kbz-num").value = stCfg.kbz_number || "";
      document.getElementById("cfg-kbz-name").value = stCfg.kbz_name || "";
      document.getElementById("cfg-support").value = stCfg.support_url || "";
      document.getElementById("cfg-tagline").value = stCfg.tagline || "";
      document.getElementById("cfg-maint").checked = Boolean(stCfg.maintenance);
    } catch (e) {
      showToast(e.message);
    }
  }

  async function adminOrderAct(code, act) {
    haptic("medium");
    try {
      const res = await api("/api/admin/orders/" + code + "/" + act, {
        method: "POST",
        body: act === "reject" ? { reason: "ငွေလွှဲပြေစာ အတည်မပြုနိုင်ပါ" } : {},
      });
      showToast(res.message);
      await loadAdminOverview();
      await refreshBootstrap();
    } catch (e) {
      showToast(e.message);
    }
  }

  async function adminUserAct(uid, action) {
    haptic("light");
    try {
      const res = await api("/api/admin/users/" + uid + "/action", {
        method: "POST",
        body: { action: action },
      });
      showToast(res.message);
      await loadAdminOverview();
      await refreshBootstrap();
    } catch (e) {
      showToast(e.message);
    }
  }

  function readFileAsDataUrl(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => {
        const result = String(reader.result || "");
        if (file.size > 1.2 * 1024 * 1024 && file.type && file.type.startsWith("image/")) {
          const img = new Image();
          img.onload = () => {
            const maxDim = 1600;
            let w = img.width;
            let h = img.height;
            if (w > maxDim || h > maxDim) {
              if (w > h) {
                h = Math.round((h * maxDim) / w);
                w = maxDim;
              } else {
                w = Math.round((w * maxDim) / h);
                h = maxDim;
              }
            }
            const canvas = document.createElement("canvas");
            canvas.width = w;
            canvas.height = h;
            const ctx = canvas.getContext("2d");
            if (ctx) {
              ctx.drawImage(img, 0, 0, w, h);
              resolve(canvas.toDataURL("image/jpeg", 0.85));
              return;
            }
            resolve(result);
          };
          img.onerror = () => resolve(result);
          img.src = result;
        } else {
          resolve(result);
        }
      };
      reader.onerror = () => reject(new Error("ပုံဖတ်၍ မရပါ။"));
      reader.readAsDataURL(file);
    });
  }

  // ---------------- Wire UI Events ----------------
  document.addEventListener("DOMContentLoaded", () => {
    if (tg) {
      try {
        tg.ready();
        tg.expand();
      } catch (_) {
        /* ignore */
      }
    }
    initTheme();

    document.getElementById("theme-toggle").addEventListener("click", () => {
      haptic("light");
      const cur = document.documentElement.getAttribute("data-theme") || "dark";
      applyTheme(cur === "dark" ? "light" : "dark");
    });

    document.getElementById("dev-role-btn").addEventListener("click", () => {
      state.devAdmin = !state.devAdmin;
      showToast(state.devAdmin ? "👑 Admin View" : "👤 Customer View");
      refreshBootstrap();
    });

    document.querySelectorAll(".dock-tab").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.getAttribute("data-tab")));
    });

    document.querySelectorAll("[data-go-tab]").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.getAttribute("data-go-tab")));
    });

    document.querySelectorAll("[data-acc]").forEach((btn) => {
      btn.addEventListener("click", () => {
        haptic("light");
        const target = document.getElementById(btn.getAttribute("data-acc"));
        if (target) target.classList.toggle("hidden");
      });
    });

    document.getElementById("btn-claim-trial").addEventListener("click", async () => {
      haptic("medium");
      try {
        const res = await api("/api/trial/claim", { method: "POST" });
        haptic("success");
        showToast(res.message);
        await refreshBootstrap();
        switchTab("home");
      } catch (e) {
        haptic("error");
        showToast(e.message);
      }
    });

    const payBalBtn = document.getElementById("btn-pay-balance");
    if (payBalBtn) {
      payBalBtn.addEventListener("click", async () => {
        const ord = state.boot && state.boot.open_order;
        if (!ord) return;
        haptic("medium");
        try {
          const res = await api("/api/orders/" + ord.code + "/pay-balance", {
            method: "POST",
          });
          haptic("success");
          showToast("✨ လက်ကျန်ငွေဖြင့် ဝယ်ယူပြီး Key ထုတ်ပေးပြီးပါပြီ!");
          await refreshBootstrap();
          switchTab("home");
        } catch (e) {
          haptic("error");
          showToast(e.message);
        }
      });
    }

    const addResBtn = document.getElementById("btn-add-reseller");
    if (addResBtn) {
      addResBtn.addEventListener("click", async () => {
        try {
          const tgIdVal = Number(document.getElementById("res-tg-id").value || 0);
          const unameVal = document.getElementById("res-username").value.trim();
          const balVal = Number(document.getElementById("res-balance").value || 0);
          const res = await api("/api/admin/resellers", {
            method: "POST",
            body: {
              telegram_id: tgIdVal > 0 ? tgIdVal : null,
              username: unameVal,
              add_balance_mmk: balVal,
              is_reseller: true,
            },
          });
          showToast(res.message);
          document.getElementById("res-tg-id").value = "";
          document.getElementById("res-username").value = "";
          loadAdminOverview();
        } catch (e) {
          showToast(e.message);
        }
      });
    }

    document.getElementById("btn-cancel-order").addEventListener("click", async () => {
      const ord = state.boot && state.boot.open_order;
      if (!ord) return;
      try {
        const res = await api("/api/orders/" + ord.code + "/cancel", { method: "POST" });
        showToast(res.message);
        await refreshBootstrap();
      } catch (e) {
        showToast(e.message);
      }
    });

    document.getElementById("btn-submit-shot").addEventListener("click", async () => {
      const ord = state.boot && state.boot.open_order;
      const input = document.getElementById("shot-input");
      if (!ord) return;
      if (!input.files || !input.files[0]) {
        showToast("📸 ကျေးဇူးပြု၍ ငွေလွှဲပြေစာ Screenshot ပုံ ရွေးပေးပါ။");
        return;
      }
      haptic("medium");
      try {
        const dataUrl = await readFileAsDataUrl(input.files[0]);
        await api("/api/orders/" + ord.code + "/screenshot", {
          method: "POST",
          body: { image_data_url: dataUrl },
        });
        haptic("success");
        showToast("✨ Key ချက်ချင်း ထုတ်ပေးပြီးပါပြီ!");
        input.value = "";
        await refreshBootstrap();
        switchTab("home");
      } catch (e) {
        haptic("error");
        showToast(e.message);
      }
    });

    document.getElementById("btn-adm-refresh").addEventListener("click", loadAdminOverview);

    document.getElementById("btn-add-panel").addEventListener("click", async () => {
      try {
        const body = {
          name: document.getElementById("p-name").value.trim(),
          base_url: document.getElementById("p-url").value.trim(),
          server_host: document.getElementById("p-host").value.trim(),
          username: document.getElementById("p-user").value.trim(),
          password: document.getElementById("p-pass").value,
          inbound_remark: document.getElementById("p-remark").value.trim() || "exabytetgbot",
        };
        const res = await api("/api/admin/panels", { method: "POST", body: body });
        showToast(res.message);
        loadAdminOverview();
      } catch (e) {
        showToast(e.message);
      }
    });

    document.getElementById("btn-save-cfg").addEventListener("click", async () => {
      try {
        const body = {
          kbz_number: document.getElementById("cfg-kbz-num").value,
          kbz_name: document.getElementById("cfg-kbz-name").value,
          support_url: document.getElementById("cfg-support").value,
          tagline: document.getElementById("cfg-tagline").value,
          maintenance: document.getElementById("cfg-maint").checked,
        };
        const res = await api("/api/admin/settings", { method: "POST", body: body });
        showToast(res.message);
        refreshBootstrap();
      } catch (e) {
        showToast(e.message);
      }
    });

    document.getElementById("btn-send-bcast").addEventListener("click", async () => {
      const txt = document.getElementById("bcast-input").value.trim();
      if (!txt) return;
      try {
        const res = await api("/api/admin/broadcast", { method: "POST", body: { text: txt } });
        document.getElementById("bcast-input").value = "";
        showToast(res.message);
      } catch (e) {
        showToast(e.message);
      }
    });

    refreshBootstrap();
  });
})();
