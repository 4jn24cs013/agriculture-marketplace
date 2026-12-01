const $ = (id) => document.getElementById(id);
const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

let state = {
  users: [],
  crops: [],
  bids: [],
  transactions: [],
  wallet_history: [],
  points_history: [],
  messages: [],
  equipment_orders: [],
};

let currentUser = { id: 1, name: "Ravi Kumar", role: "Farmer", phone: "9876543210", reward_points: 120, wallet_balance: 5000 };
let mandiChart = null;
let forecastChart = null;
let adminCropChart = null;
let lastMarketIntel = null;
let uploadedImageData = "";
let activeRecognition = null;

const CROP_IMAGES = {
  Tomato: "https://images.unsplash.com/photo-1592924357228-91a4daadcfea?auto=format&fit=crop&w=600&q=80",
  Onion: "https://images.unsplash.com/photo-1618512496248-a07fe83aa8cb?auto=format&fit=crop&w=600&q=80",
  Rice: "https://images.unsplash.com/photo-1586201375761-83865001e31c?auto=format&fit=crop&w=600&q=80",
  Wheat: "https://images.unsplash.com/photo-1574323347407-f5e1ad6d020b?auto=format&fit=crop&w=600&q=80",
  Cotton: "https://images.unsplash.com/photo-1595341888016-a392ef81b7de?auto=format&fit=crop&w=600&q=80",
  Sugarcane: "https://images.unsplash.com/photo-1599940824399-b87987ceb72a?auto=format&fit=crop&w=600&q=80",
  Maize: "https://images.unsplash.com/photo-1551754655-cd27e38d2076?auto=format&fit=crop&w=600&q=80",
  Potato: "https://images.unsplash.com/photo-1518977676601-b53f82aba655?auto=format&fit=crop&w=600&q=80",
};

function msg(t) {
  const e = $("toast");
  e.textContent = t;
  e.style.display = "block";
  setTimeout(() => (e.style.display = "none"), 2800);
}

function toggleTheme() {
  document.body.classList.toggle("dark");
  const isDark = document.body.classList.contains("dark");
  $("themeBtn").textContent = isDark ? "☀️ Light" : "🌙 Dark";
  localStorage.setItem("agri_theme", isDark ? "dark" : "light");
}

if (localStorage.getItem("agri_theme") === "dark") {
  document.body.classList.add("dark");
  if ($("themeBtn")) $("themeBtn").textContent = "☀️ Light";
}

function showNotifications() {
  msg("2 Alerts: 1) Clear harvest weather (48h). 2) New competitive bid on Tomato!");
}

function go(id) {
  document.querySelectorAll(".page").forEach((x) => x.classList.remove("show"));
  $(id).classList.add("show");
  document.querySelectorAll("aside button").forEach((b) => {
    const oc = b.getAttribute("onclick") || "";
    b.classList.toggle("active", oc.includes("'" + id + "'"));
  });
  if (id === "intel") loadMarketIntel();
  draw();
  window.scrollTo(0, 0);
}

function roleChange() {
  const r = $("role").value;
  currentUser.role = r;
  go(r === "Buyer" ? "market" : r === "Admin" ? "admin" : "home");
}

async function fetchState() {
  try {
    const res = await fetch("/api/state");
    if (!res.ok) throw new Error("API error");
    state = await res.json();
    const matched = state.users.find((u) => u.id === currentUser.id) || state.users[0];
    if (matched) currentUser = matched;
    draw();
  } catch (e) {
    console.warn("Offline/fallback mode", e);
  }
}

function connectWS() {
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  const ws = new WebSocket(`${proto}//${location.host}/ws/bids`);
  ws.onopen = () => {
    $("wsBadge").textContent = "Live WS";
    $("wsBadge").className = "tag live";
  };
  ws.onmessage = () => fetchState();
  ws.onclose = () => {
    $("wsBadge").textContent = "Reconnecting…";
    $("wsBadge").className = "tag demo";
    setTimeout(connectWS, 3000);
  };
}

function cropCard(c) {
  const imgUrl = c.image_data || CROP_IMAGES[c.crop] || CROP_IMAGES.Tomato;
  return `
    <div class="crop">
      <img class="crop-img" src="${esc(imgUrl)}" alt="${esc(c.crop)}" onerror="this.style.display='none';this.nextElementSibling.style.display='block';" />
      <div class="emoji" style="display:none">${c.emoji || "🌱"}</div>
      <b>${esc(c.crop)}</b> <span class="tag">${esc(c.quality)}</span>
      <span class="tag live">AI ${c.ai_quality_score || 92}%</span>
      <p class="muted">${esc(c.location)} • ${c.qty} kg • By ${esc(c.farmer_name)}</p>
      <b style="color:var(--g)">₹${Number(c.price).toLocaleString()} / qtl</b>
      <p class="muted" style="font-size:12px">Status: <b>${esc(c.status)}</b></p>
      <div class="row">
        <button class="alt" onclick="go('bids')">View Bids</button>
        <button class="alt" onclick="openQRModal(${c.id})">📱 QR</button>
        <button class="alt" onclick="go('market');$('directMsgInput').focus()">Chat</button>
      </div>
    </div>`;
}

function drawCrops() {
  const q = ($("search")?.value || "").toLowerCase();
  const qual = $("filterQuality")?.value || "";
  const arr = state.crops.filter(
    (c) => (c.crop + " " + c.location + " " + c.farmer_name).toLowerCase().includes(q) && (!qual || c.quality === qual)
  );
  $("allCrops").innerHTML = arr.map(cropCard).join("") || "<p class='muted'>No matching crops.</p>";
  $("featured").innerHTML = state.crops.slice(0, 3).map(cropCard).join("");
}

function draw() {
  const farmer = state.users.find((u) => u.role === "Farmer") || currentUser;
  const buyer = state.users.find((u) => u.role === "Buyer") || currentUser;

  $("hello").textContent = currentUser.name || "Farmer";
  $("pts").textContent = farmer.reward_points ?? 0;
  $("rewardBalance").textContent = (farmer.reward_points ?? 0) + " pts";
  $("walletBal").textContent = "₹" + Number(buyer.wallet_balance ?? 0).toLocaleString();

  const openCrops = state.crops.filter((c) => c.status === "Open");
  const pendingBids = state.bids.filter((b) => b.status === "Pending");
  $("nListings").textContent = openCrops.length;
  $("nBids").textContent = pendingBids.length;

  const best = Math.max(0, ...pendingBids.map((b) => b.amount));
  $("best").textContent = best ? "₹" + best.toLocaleString() : "—";

  drawCrops();

  $("bidRows").innerHTML = state.bids
    .map(
      (b) => `
    <tr>
      <td>${esc(b.crop_name)}</td>
      <td>${esc(b.buyer_name)}</td>
      <td>${b.qty} kg</td>
      <td><b>₹${Number(b.amount).toLocaleString()}</b></td>
      <td>${esc(b.delivery)}</td>
      <td>${
        b.status === "Pending"
          ? `<button onclick="acceptBid(${b.id})">Accept</button> <button class="alt" onclick="rejectBid(${b.id})">Reject</button>`
          : `<span class="tag">${esc(b.status)}</span>`
      }</td>
    </tr>`
    )
    .join("");

  $("bidCrop").innerHTML = openCrops
    .map((c) => `<option value="${c.id}">${esc(c.crop)} (${c.qty} kg) - ${esc(c.location)}</option>`)
    .join("");

  $("pointsHistory").innerHTML =
    state.points_history
      .map((p) => `<p>${esc(p.reason)} <b style="float:right;color:var(--g)">${p.points > 0 ? "+" : ""}${p.points} pts</b></p>`)
      .join("") || "<p class='muted'>No points history yet.</p>";

  $("redeems").innerHTML = [
    ["Seed Starter Kit", 60, "Seeds"],
    ["Hand Tools Discount", 90, "Tools"],
    ["Organic Fertilizer Offer", 120, "Fertilizer"],
    ["Solar Sprayer Discount", 180, "Equipment"],
  ]
    .map(
      ([n, p, cat]) =>
        `<p>${n} — <b>${p} pts</b> <button class="alt" style="float:right" onclick="redeem(${p},'${n}','${cat}')">Redeem</button></p>`
    )
    .join("");

  $("tools").innerHTML = [
    ["🌱", "Hybrid Seeds", "20% company-sponsored discount", 60],
    ["🪴", "Bio-Fertilizers", "Exclusive farmer subsidy", 120],
    ["🛠️", "Farm Hand Tools", "Redeem with loyalty points", 90],
    ["🚜", "Mini Tiller", "Compare dealers & EMI-free offers", 250],
    ["🚿", "Battery Sprayer", "Special seasonal offer", 180],
    ["💧", "Drip Irrigation Kit", "Water-saving kit", 200],
  ]
    .map(
      ([e, title, desc, pts]) => `
    <div class="crop">
      <div class="emoji">${e}</div>
      <h3>${title}</h3>
      <small>${desc}</small>
      <p><button class="alt" onclick="redeem(${pts},'${title}','Equipment')">Redeem (${pts} pts)</button></p>
    </div>`
    )
    .join("");

  $("equipmentOrders").innerHTML =
    state.equipment_orders
      .map((o) => `<p>📦 <b>${esc(o.item_name)}</b> (${esc(o.category)}) • ${o.points_used} pts • <span class="tag">${esc(o.status)}</span></p>`)
      .join("") || "No equipment orders yet.";

  $("walletHistory").innerHTML =
    state.wallet_history
      .map((h) => `<p>${esc(h.created_at.slice(0, 10))} • ${esc(h.type)} • <b>₹${Number(h.amount).toLocaleString()}</b> • <span class="tag demo">${esc(h.note)}</span></p>`)
      .join("") || "No wallet transactions yet.";

  $("directChat").innerHTML =
    state.messages
      .map((m) => `<div class="bubble ${m.sender_name === currentUser.name ? "me" : ""}"><b>${esc(m.sender_name)} (${esc(m.sender_role)}):</b> ${esc(m.text)}</div>`)
      .join("") || "<p class='muted'>Start a direct conversation with a farmer or buyer.</p>";

  const vol = state.transactions.reduce((acc, t) => acc + Number(t.total_amount || 0), 0);
  $("txCount").textContent = state.transactions.length;
  $("txVolume").textContent = "₹" + vol.toLocaleString();
  $("txSavings").textContent = "₹" + Math.round(vol * 0.12).toLocaleString();
  $("txPoints").textContent = state.transactions.length * 50 + " pts";

  $("transactionsList").innerHTML =
    state.transactions
      .map(
        (t) => `
    <tr>
      <td><b>${esc(t.ref)}</b></td>
      <td>${esc(t.crop_name)}</td>
      <td>${esc(t.farmer_name)}</td>
      <td>${esc(t.buyer_name)}</td>
      <td>${t.qty} kg</td>
      <td>₹${Number(t.price).toLocaleString()}</td>
      <td><b>₹${Number(t.total_amount).toLocaleString()}</b></td>
      <td><span class="tag live">${esc(t.status)}</span></td>
    </tr>`
      )
      .join("") || "<tr><td colspan='8'>No transactions yet. Accept a buyer bid to record a transaction.</td></tr>";

  $("adminUsers").textContent = state.users.length;
  $("adminCrops").textContent = state.crops.length;
  $("adminBids").textContent = state.bids.length;
  $("adminTx").textContent = state.transactions.length;

  const invs = state.invoices || [];
  const paidInvs = invs.filter((i) => i.payment_status === "Paid");
  const pendInvs = invs.filter((i) => i.payment_status !== "Paid");
  const totalSales = invs.reduce((s, i) => s + Number(i.total_payable || 0), 0);
  if ($("adminInv")) $("adminInv").textContent = invs.length;
  if ($("adminPaid")) $("adminPaid").textContent = paidInvs.length;
  if ($("adminPending")) $("adminPending").textContent = pendInvs.length;
  if ($("adminSales")) $("adminSales").textContent = "₹" + totalSales.toLocaleString();

  if ($("adminCropChart")) {
    const cropMap = {};
    invs.forEach((i) => {
      cropMap[i.crop_name] = (cropMap[i.crop_name] || 0) + Number(i.total_payable || 0);
    });
    if (adminCropChart) adminCropChart.destroy();
    adminCropChart = new Chart($("adminCropChart"), {
      type: "doughnut",
      data: {
        labels: Object.keys(cropMap).length ? Object.keys(cropMap) : ["No Sales Yet"],
        datasets: [{ data: Object.values(cropMap).length ? Object.values(cropMap) : [1], backgroundColor: ["#157a4c", "#22a066", "#80bd62", "#d97706"] }],
      },
      options: { responsive: true, maintainAspectRatio: false, animation: { duration: 250 } },
    });
  }

  drawInvoices();
  $("adminRows").innerHTML = state.crops
    .map(
      (c) => `
    <p>${esc(c.crop)} • ${c.qty} kg • ₹${c.price}/qtl • <span class="tag">${esc(c.status)}</span>
    <button class="danger" style="float:right;padding:4px 10px" onclick="deleteCrop(${c.id})">Remove</button></p>`
    )
    .join("");
}

$("cropForm").onsubmit = async (e) => {
  e.preventDefault();
  const f = new FormData(e.target);
  const body = {
    farmer_id: currentUser.id || 1,
    farmer_name: currentUser.name || "Farmer",
    crop: f.get("crop"),
    qty: Number(f.get("qty")),
    quality: f.get("quality"),
    price: Number(f.get("price")),
    harvest_date: f.get("harvest_date") || "",
    location: f.get("location"),
    details: f.get("details") || "",
    image_data: uploadedImageData || "",
    variety: f.get("variety") || "Local Hybrid",
    farming_method: f.get("farming_method") || "Traditional",
  };
  const res = await fetch("/api/crops", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (res.ok) {
    e.target.reset();
    uploadedImageData = "";
    $("aiQualityResult").style.display = "none";
    await fetchState();
    msg("Listing published! +10 loyalty points awarded.");
    go("market");
  }
};

$("bidForm").onsubmit = async (e) => {
  e.preventDefault();
  const f = new FormData(e.target);
  const body = {
    crop_id: Number(f.get("crop_id")),
    buyer_name: f.get("buyer_name"),
    amount: Number(f.get("amount")),
    delivery: f.get("delivery") || "Farm pickup",
  };
  const res = await fetch("/api/bids", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (res.ok) {
    e.target.reset();
    await fetchState();
    msg("Live bid submitted!");
  } else {
    msg("Could not submit bid.");
  }
};

async function acceptBid(id) {
  const res = await fetch(`/api/bids/${id}/accept`, { method: "POST" });
  if (res.ok) {
    await fetchState();
    msg("Bid accepted! Listing closed, transaction recorded, +50 points awarded.");
  }
}

async function rejectBid(id) {
  await fetch(`/api/bids/${id}/reject`, { method: "POST" });
  await fetchState();
  msg("Bid rejected.");
}

async function deleteCrop(id) {
  await fetch(`/api/crops/${id}`, { method: "DELETE" });
  await fetchState();
  msg("Listing removed by Admin.");
}

$("fundForm").onsubmit = async (e) => {
  e.preventDefault();
  const amount = Number(new FormData(e.target).get("amount"));
  const res = await fetch("/api/wallet/fund", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ user_id: 3, amount }),
  });
  if (res.ok) {
    e.target.reset();
    await fetchState();
    msg("Demo wallet funded (Simulated).");
  }
};

async function redeem(points, item_name, category) {
  const res = await fetch("/api/rewards/redeem", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ user_id: 1, item_name, category, points }),
  });
  if (res.ok) {
    await fetchState();
    msg(`Redeemed ${item_name}!`);
  } else {
    msg("Not enough loyalty points yet.");
  }
}

async function requestOTP() {
  const phone = $("otpPhone").value.trim();
  const role = $("otpRole").value;
  const res = await fetch("/api/auth/request-otp", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ phone, role }),
  });
  const data = await res.json();
  msg(`Demo OTP sent: ${data.demo_otp}`);
}

async function verifyOTP() {
  const phone = $("otpPhone").value.trim();
  const otp = $("otpCode").value.trim();
  const role = $("otpRole").value;
  const res = await fetch("/api/auth/verify-otp", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ phone, otp, role }),
  });
  if (res.ok) {
    const data = await res.json();
    currentUser = data.user;
    $("name").value = currentUser.name || "";
    $("phone").value = currentUser.phone || "";
    $("location").value = currentUser.location || "";
    $("cropsInfo").value = currentUser.crops_info || "";
    await fetchState();
    msg("OTP verified! Welcome " + currentUser.name);
  } else {
    msg("Invalid OTP. Use demo OTP 123456.");
  }
}

$("profileForm").onsubmit = async (e) => {
  e.preventDefault();
  const f = new FormData(e.target);
  const res = await fetch("/api/profile", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      user_id: currentUser.id,
      name: f.get("name"),
      phone: f.get("phone"),
      role: currentUser.role || "Farmer",
      location: f.get("location"),
      language: f.get("language"),
      crops_info: f.get("crops_info"),
    }),
  });
  if (res.ok) {
    const data = await res.json();
    currentUser = data.user;
    await fetchState();
    msg("Profile saved!");
  }
};

async function sendDirectMsg() {
  const input = $("directMsgInput");
  const text = input.value.trim();
  if (!text) return;
  input.value = "";
  await fetch("/api/messages", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      sender_name: currentUser.name || "Farmer",
      sender_role: currentUser.role || "Farmer",
      receiver_name: "Marketplace",
      text,
    }),
  });
  await fetchState();
}

async function runQualityCheck() {
  const file = $("cropImageInput").files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    uploadedImageData = reader.result;
  };
  reader.readAsDataURL(file);
  const crop = $("cropSelect").value;
  const res = await fetch("/api/ai/quality", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ crop, filename: file.name, image_size: file.size }),
  });
  const data = await res.json();
  $("qualitySelect").value = data.predicted_grade;
  const box = $("aiQualityResult");
  box.style.display = "block";
  box.innerHTML = `🤖 <strong>AI Quality Detection:</strong> ${data.predicted_grade} (Score: ${data.quality_score}/100) • ${data.freshness} • ${data.confidence}`;
}

async function loadMarketIntel() {
  const crop = $("intelCrop")?.value || "Tomato";
  const qty = Number($("intelQty")?.value || 800);
  const res = await fetch(`/api/market-intel?crop=${encodeURIComponent(crop)}&qty_kg=${qty}`);
  const data = await res.json();
  lastMarketIntel = data;

  const badge = $("intelSourceBadge");
  badge.textContent = data.is_live ? "Live Agmarknet (data.gov.in)" : "DEMO DATA";
  badge.className = data.is_live ? "tag live" : "tag demo";

  $("intelMeta").textContent = `Source: ${data.data_source} • Reporting Date: ${data.reporting_date} • Last Updated: ${data.last_updated}`;
  if ($("forecastConfBadge")) $("forecastConfBadge").textContent = `Confidence: ${data.forecast_confidence || "84%"}`;

  const warnBox = $("intelWarning");
  if (data.warning) {
    warnBox.style.display = "block";
    warnBox.textContent = "⚠️ " + data.warning;
  } else {
    warnBox.style.display = "none";
  }

  $("advice").innerHTML = `<strong>AI Recommendation:</strong> ${esc(data.advice)}`;
  $("mandiTable").innerHTML = data.mandis
    .map((m) => {
      const isBest = m.mandi === data.recommended_mandi;
      return `
    <tr style="${isBest ? "background:var(--surface-alt);font-weight:600;" : ""}">
      <td><b>${esc(m.mandi)}</b> ${isBest ? '<span class="tag live">🏆 Best</span>' : ""}</td>
      <td>₹${Number(m.min_price).toLocaleString()}</td>
      <td>₹${Number(m.max_price).toLocaleString()}</td>
      <td><b>₹${Number(m.modal_price).toLocaleString()}</b> <small class="muted">(₹${m.modal_per_kg}/kg)</small></td>
      <td>${m.distance_km} km</td>
      <td>₹${m.transport_cost.toLocaleString()}</td>
      <td><b style="color:var(--g)">₹${m.net_profit.toLocaleString()}</b></td>
    </tr>`;
    })
    .join("");

  if (mandiChart) mandiChart.destroy();
  mandiChart = new Chart($("mandiChart"), {
    type: "bar",
    data: {
      labels: data.mandis.map((m) => m.mandi.split(" ")[0]),
      datasets: [
        { label: "Min (₹/qtl)", data: data.mandis.map((m) => m.min_price), backgroundColor: "#94d3ac", borderRadius: 6 },
        { label: "Modal (₹/qtl)", data: data.mandis.map((m) => m.modal_price), backgroundColor: "#157a4c", borderRadius: 6 },
        { label: "Max (₹/qtl)", data: data.mandis.map((m) => m.max_price), backgroundColor: "#22a066", borderRadius: 6 },
      ],
    },
    options: { responsive: true, maintainAspectRatio: false, animation: { duration: 250 } },
  });

  if (forecastChart) forecastChart.destroy();
  forecastChart = new Chart($("forecastChart"), {
    type: "line",
    data: {
      labels: ["D-6", "D-5", "D-4", "D-3", "D-2", "D-1", "Today", "+1d", "+2d", "+3d", "+4d", "+5d", "+6d", "+7d"],
      datasets: [
        {
          label: "7-Day Price History (₹/qtl)",
          data: [...(data.history_7d || []), ...Array(7).fill(null)],
          borderColor: "#22a066",
          tension: 0.3,
          fill: false,
        },
        {
          label: "AI 7-Day Forecast (Illustrative)",
          data: [...Array(6).fill(null), (data.history_7d || [])[6] ?? null, ...(data.forecast_7d || [])],
          borderColor: "#d97706",
          borderDash: [6, 4],
          tension: 0.3,
          fill: false,
        },
      ],
    },
    options: { responsive: true, maintainAspectRatio: false, animation: { duration: 250 } },
  });
}

function exportMandiCSV() {
  if (!lastMarketIntel || !lastMarketIntel.mandis?.length) {
    msg("Load market intelligence first.");
    return;
  }
  const headers = ["Mandi", "District", "Min_Price_Qtl", "Max_Price_Qtl", "Modal_Price_Qtl", "Modal_Price_Kg", "Distance_Km", "Transport_Cost", "Net_Profit", "Data_Source"];
  const rows = lastMarketIntel.mandis.map((m) => [
    `"${m.mandi}"`,
    `"${m.district}"`,
    m.min_price,
    m.max_price,
    m.modal_price,
    m.modal_per_kg,
    m.distance_km,
    m.transport_cost,
    m.net_profit,
    `"${lastMarketIntel.data_source}"`,
  ]);
  const csv = [headers.join(","), ...rows.map((r) => r.join(","))].join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `${lastMarketIntel.crop.toLowerCase()}_mandi_comparison.csv`;
  a.click();
  msg("Exported CSV!");
}

async function ask() {
  const q = $("question").value.trim();
  if (!q) return;
  addChatBubble(q, "me");
  $("question").value = "";
  const lang = $("lang").value;
  const res = await fetch("/api/ai/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question: q, language: lang }),
  });
  const data = await res.json();
  addChatBubble(data.reply, "bot");
  if ("speechSynthesis" in window) {
    const utter = new SpeechSynthesisUtterance(data.reply);
    utter.lang = lang;
    window.speechSynthesis.speak(utter);
  }
}

function addChatBubble(text, cls) {
  const d = document.createElement("div");
  d.className = "bubble " + cls;
  d.textContent = text;
  $("chat").appendChild(d);
  $("chat").scrollTop = $("chat").scrollHeight;
}

function speak() {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) {
    $("voiceStatus").textContent = "Speech recognition is not supported in this browser. Please use Google Chrome or Microsoft Edge.";
    msg("Mic requires Chrome or Edge");
    return;
  }
  if (activeRecognition) {
    activeRecognition.stop();
    activeRecognition = null;
    $("voiceStatus").textContent = "Microphone stopped.";
    return;
  }
  try {
    const r = new SR();
    activeRecognition = r;
    r.lang = $("lang").value;
    r.interimResults = false;
    r.continuous = false;
    r.maxAlternatives = 1;
    r.onstart = () => {
      $("voiceStatus").textContent = "🎙️ Listening… speak clearly into your microphone.";
    };
    r.onerror = (e) => {
      activeRecognition = null;
      const errMap = {
        "not-allowed": "Microphone permission denied. Allow mic access in browser settings.",
        "no-speech": "No speech detected. Please try again.",
        "audio-capture": "No microphone found. Check your audio device.",
        network: "Network error during speech recognition.",
      };
      $("voiceStatus").textContent = errMap[e.error] || ("Microphone error: " + e.error);
    };
    r.onend = () => {
      activeRecognition = null;
    };
    r.onresult = (e) => {
      const transcript = e.results[0][0].transcript;
      $("question").value = transcript;
      $("voiceStatus").textContent = "Heard: \"" + transcript + "\"";
      ask();
    };
    r.start();
  } catch (err) {
    activeRecognition = null;
    $("voiceStatus").textContent = "Could not start microphone: " + err.message;
  }
}

async function runMandatoryDemo() {
  msg("Running 800kg Tomato Demo: Listing crop -> Buyer bids -> Ready to accept!");
  const cropRes = await fetch("/api/crops", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      farmer_id: 1,
      farmer_name: "Ravi Kumar",
      crop: "Tomato",
      qty: 800,
      quality: "Premium",
      ai_quality_score: 96,
      price: 2500,
      harvest_date: "2026-12-01",
      location: "Shivamogga",
      details: "Mandatory Demo: 800 kg fresh hybrid tomatoes.",
    }),
  });
  const { crop } = await cropRes.json();
  await fetch("/api/bids", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ crop_id: crop.id, buyer_name: "FreshMart Wholesale", amount: 2620, delivery: "Farm pickup" }),
  });
  await fetch("/api/bids", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ crop_id: crop.id, buyer_name: "GreenBasket Retail", amount: 2740, delivery: "Shivamogga Mandi" }),
  });
  await fetchState();
  go("bids");
  msg("Demo ready! Click 'Accept' on GreenBasket Retail's ₹2,740/qtl bid to complete.");
}

fetchState();
connectWS();

function switchTxTab(tab) {
  document.querySelectorAll(".tx-tab").forEach((el) => (el.style.display = "none"));
  const target = $("txTab_" + tab);
  if (target) target.style.display = "block";
  if (tab === "reports") loadFinancialReport();
}

function drawInvoices() {
  if (!$("invoiceRows")) return;
  const q = ($("invSearch")?.value || "").toLowerCase();
  const role = $("role")?.value || "Farmer";
  const userName = (currentUser?.name || "").toLowerCase();
  let list = state.invoices || [];

  if (role === "Farmer" && userName) {
    list = list.filter((i) => i.farmer_name.toLowerCase() === userName);
  } else if (role === "Buyer" && userName) {
    list = list.filter((i) => i.buyer_name.toLowerCase() === userName);
  }

  if (q) {
    list = list.filter(
      (i) =>
        i.invoice_number.toLowerCase().includes(q) ||
        i.transaction_ref.toLowerCase().includes(q) ||
        i.crop_name.toLowerCase().includes(q) ||
        i.farmer_name.toLowerCase().includes(q) ||
        i.buyer_name.toLowerCase().includes(q)
    );
  }

  $("invoiceRows").innerHTML =
    list
      .map(
        (i) => `
    <tr>
      <td><b>${esc(i.invoice_number)}</b></td>
      <td>${esc(i.transaction_ref)}</td>
      <td>${esc(i.crop_name)}</td>
      <td>${i.qty_kg} kg</td>
      <td><b>₹${Number(i.total_payable).toLocaleString()}</b></td>
      <td><span class="tag ${i.payment_status === "Paid" ? "live" : "demo"}">${esc(i.payment_status)}</span></td>
      <td>
        <button class="alt" onclick="previewInvoice(${i.id})">Preview / PDF</button>
        ${
          i.payment_status === "Pending"
            ? `<button onclick="confirmPayment(${i.id}, 'Paid')">Confirm Paid</button>`
            : ""
        }
      </td>
    </tr>`
      )
      .join("") || "<tr><td colspan='7'>No invoices found for this role. Accept a buyer bid to auto-generate an invoice.</td></tr>";
}

function previewInvoice(id) {
  const inv = (state.invoices || []).find((i) => i.id === id);
  if (!inv) return;
  $("invoicePrintArea").innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:flex-start;border-bottom:2px solid var(--g);padding-bottom:12px;margin-bottom:14px">
      <div>
        <h2 style="margin:0;color:var(--g)">🌱 AgriConnect AI — Tax &amp; Trade Invoice</h2>
        <small class="muted">Official Direct Farmer-to-Market Platform</small>
      </div>
      <div style="text-align:right">
        <b>${esc(inv.invoice_number)}</b><br/>
        <small>Tx Ref: ${esc(inv.transaction_ref)}</small><br/>
        <small>Date: ${esc(inv.created_at.slice(0, 10))}</small>
      </div>
    </div>
    <div class="grid two" style="margin-bottom:12px">
      <div><strong>Farmer (Seller):</strong><br/>${esc(inv.farmer_name)}<br/><small>${esc(inv.farmer_location)} • ${esc(inv.farmer_phone)}</small></div>
      <div><strong>Buyer (Purchaser):</strong><br/>${esc(inv.buyer_name)}<br/><small>${esc(inv.buyer_location)} • ${esc(inv.buyer_phone)}</small></div>
    </div>
    <table>
      <thead><tr><th>Crop</th><th>Quantity</th><th>Unit Price</th><th>Gross Amount</th></tr></thead>
      <tbody>
        <tr><td>${esc(inv.crop_name)}</td><td>${inv.qty_kg} kg (${(inv.qty_kg / 100).toFixed(2)} qtl)</td><td>₹${Number(inv.unit_price_qtl).toLocaleString()} / qtl</td><td>₹${Number(inv.gross_amount).toLocaleString()}</td></tr>
      </tbody>
    </table>
    <div style="margin-top:14px;text-align:right">
      <p>Gross Amount: <b>₹${Number(inv.gross_amount).toLocaleString()}</b></p>
      <p>Transportation Charges: <b>₹${Number(inv.transport_charges).toLocaleString()}</b></p>
      <p>Applicable Taxes (${inv.tax_rate}%): <b>₹${Number(inv.tax_amount).toLocaleString()}</b></p>
      <h3 style="color:var(--g)">Total Payable: ₹${Number(inv.total_payable).toLocaleString()}</h3>
      <p>Payment Status: <span class="tag ${inv.payment_status === "Paid" ? "live" : "demo"}">${esc(inv.payment_status)}</span></p>
    </div>
  `;
  $("invoicePreviewCard").style.display = "block";
}

function printInvoice() {
  const content = $("invoicePrintArea").innerHTML;
  const win = window.open("", "_blank", "width=850,height=700");
  win.document.write(`<html><head><title>AgriConnect AI Invoice</title><style>body{font-family:system-ui;padding:24px}table{width:100%;border-collapse:collapse}th,td{border-bottom:1px solid #ddd;padding:10px;text-align:left}.tag{padding:3px 8px;border-radius:12px;background:#eaf3e8}</style></head><body>${content}</body></html>`);
  win.document.close();
  win.print();
}

async function confirmPayment(id, status) {
  const res = await fetch(`/api/invoices/${id}/confirm-payment`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status, actor_name: currentUser.name || "Admin", actor_role: $("role").value || "Admin", payment_ref: "VERIFIED-" + Date.now() }),
  });
  if (res.ok) {
    await fetchState();
    msg(`Invoice payment confirmed as ${status}!`);
  }
}

async function loadFinancialReport() {
  const period = $("reportPeriod")?.value || "monthly";
  const start = $("repStart")?.value || "";
  const end = $("repEnd")?.value || "";
  const res = await fetch(`/api/reports/summary?period=${period}&start_date=${start}&end_date=${end}`);
  const data = await res.json();
  $("reportStats").innerHTML = `
    <div class="card stat">Transactions<strong>${data.total_transactions}</strong></div>
    <div class="card stat">Total Qty<strong>${data.total_qty_kg} kg</strong></div>
    <div class="card stat">Paid Amount<strong>₹${Number(data.paid_amount).toLocaleString()}</strong></div>
    <div class="card stat">Pending Amount<strong>₹${Number(data.pending_amount).toLocaleString()}</strong></div>
  `;
  $("reportRows").innerHTML =
    data.records
      .map(
        (r) => `
    <tr>
      <td><b>${esc(r.invoice_number)}</b></td>
      <td>${esc(r.created_at.slice(0, 10))}</td>
      <td>${esc(r.crop_name)}</td>
      <td>${r.qty_kg} kg</td>
      <td>₹${Number(r.gross_amount).toLocaleString()}</td>
      <td>₹${Number(r.transport_charges).toLocaleString()}</td>
      <td><b>₹${Number(r.total_payable).toLocaleString()}</b></td>
      <td><span class="tag ${r.payment_status === "Paid" ? "live" : "demo"}">${esc(r.payment_status)}</span></td>
    </tr>`
      )
      .join("") || "<tr><td colspan='8'>No records for selected period.</td></tr>";
}

function exportReportCSV() {
  const period = $("reportPeriod")?.value || "monthly";
  const start = $("repStart")?.value || "";
  const end = $("repEnd")?.value || "";
  window.location.href = `/api/reports/export/csv?period=${period}&start_date=${start}&end_date=${end}`;
}

function openQRModal(cropId) {
  const c = (state.crops || []).find((x) => x.id === cropId);
  if (!c || !c.qr_token) return msg("QR token not available");
  const baseUrl = (state.public_base_url || "").replace(/\/$/, "") || location.origin;
  const url = `${baseUrl}/crop/${c.qr_token}`;
  $("qrModalTitle").textContent = `${c.crop} (${c.batch_id || "BATCH"})`;
  $("qrModalMeta").textContent = `${c.qty} kg • ₹${Number(c.price).toLocaleString()}/qtl • ${c.location}`;
  $("qrPublicLink").href = url;
  $("qrCodeBox").innerHTML = "";
  new QRCode($("qrCodeBox"), { text: url, width: 200, height: 200 });
  $("qrModal").style.display = "flex";
}

function downloadQRPng() {
  const img = $("qrCodeBox").querySelector("img") || $("qrCodeBox").querySelector("canvas");
  if (!img) return;
  const a = document.createElement("a");
  a.href = img.tagName === "CANVAS" ? img.toDataURL("image/png") : img.src;
  a.download = "agriconnect_crop_qr.png";
  a.click();
}

function printQR() {
  const title = $("qrModalTitle").textContent;
  const meta = $("qrModalMeta").textContent;
  const box = $("qrCodeBox").innerHTML;
  const win = window.open("", "_blank", "width=500,height=600");
  win.document.write(`<html><head><title>${title}</title><style>body{font-family:system-ui;text-align:center;padding:30px}</style></head><body><h2>🌱 AgriConnect AI</h2><h3>${title}</h3><p>${meta}</p><div style="display:inline-block;padding:16px;border:1px solid #ddd">${box}</div><p>Scan with mobile camera to verify crop details</p></body></html>`);
  win.document.close();
  win.print();
}

function toggleQRScanner() {
  const box = $("qrScannerBox");
  box.style.display = box.style.display === "none" ? "block" : "none";
}

async function scanQRToken() {
  let raw = ($("qrScanInput").value || "").trim();
  if (!raw) return msg("Enter a QR token or URL");
  const token = raw.includes("/crop/") ? raw.split("/crop/").pop().split("?")[0] : raw;
  const res = await fetch(`/api/public/crop/${encodeURIComponent(token)}`);
  if (!res.ok) {
    $("qrScanResult").innerHTML = `<div class="notice">Invalid or unknown QR token.</div>`;
    return;
  }
  const d = await res.json();
  $("qrScanResult").innerHTML = `
    <div class="notice">
      <b>${esc(d.crop)} (${esc(d.variety)})</b> • Batch: <b>${esc(d.batch_id)}</b><br/>
      Farmer: ${esc(d.farmer_name)} (${esc(d.location)}) • Qty: ${d.qty_kg} kg • Price: ₹${d.price_qtl}/qtl (₹${d.price_kg}/kg)<br/>
      Quality: ${esc(d.quality)} • Method: ${esc(d.farming_method)} • Status: <b>${esc(d.status)}</b><br/>
      <a href="/crop/${esc(d.qr_token)}" target="_blank">Open Full Public Page →</a>
    </div>`;
}
