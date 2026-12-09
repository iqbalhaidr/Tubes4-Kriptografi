const $ = (id) => document.getElementById(id);
const state = { config: null, account: null };

const money = new Intl.NumberFormat("id-ID", { style: "currency", currency: "IDR", minimumFractionDigits: 2, maximumFractionDigits: 2 });
const bytes = (n) => (n >= 1048576 ? `${(n / 1048576).toFixed(2)} MiB` : n >= 1024 ? `${(n / 1024).toFixed(1)} KiB` : `${n} B`);
const shown = (v) => Math.round(v * 100) / 100;
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

async function api(method, path, body) {
  const options = { method, headers: {} };
  if (body instanceof Blob || body instanceof ArrayBuffer) {
    options.body = body;
    options.headers["Content-Type"] = "application/zip";
  } else if (body !== undefined) {
    options.body = JSON.stringify(body);
    options.headers["Content-Type"] = "application/json";
  }
  const response = await fetch(path, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = Array.isArray(data.detail) ? data.detail.map((d) => d.msg).join(", ") : data.error;
    throw new Error(`Error ${response.status}: ${detail || response.statusText}`);
  }
  return data;
}

function toast(message, error = false) {
  const el = $("toast");
  el.textContent = message;
  el.className = error ? "error" : "";
  el.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => (el.hidden = true), error ? 7000 : 3500);
}

async function busy(button, fn) {
  const label = button.textContent;
  button.disabled = true;
  button.textContent = "...";
  try {
    return await fn();
  } catch (err) {
    toast(err.message, true);
  } finally {
    button.disabled = false;
    button.textContent = label;
  }
}

function cipher(preview, length) {
  return `<div class="cipher">${esc(preview)} <span class="size">(${length.toLocaleString("id-ID")} karakter)</span></div>`;
}

function pair(title, enc, { money: isMoney = true, warnNegative = false } = {}) {
  const negative = warnNegative && shown(enc.value) < 0;
  const value = isMoney ? money.format(enc.value) : enc.value;
  return `
    <div class="pair${negative ? " negative" : ""}">
      <div class="plain">
        <div class="label">${esc(title)}</div>
        <div class="value">${esc(value)}</div>
        <div class="raw">${esc(enc.raw ?? enc.value)}</div>
        ${negative ? '<span class="badge">Saldo negatif</span>' : ""}
      </div>
      <div>
        <div class="label">Ciphertext (Base64)</div>
        ${cipher(enc.preview, enc.length)}
      </div>
    </div>`;
}

function showTab(name) {
  document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("active", b.dataset.tab === name));
  document.querySelectorAll(".tab").forEach((t) => (t.hidden = t.id !== `tab-${name}`));
}

function renderAccount() {
  const account = state.account;
  document.querySelectorAll("[data-needs-account]").forEach((b) => (b.disabled = !account));
  $("account-detail").hidden = !account;
  $("who").innerHTML = `Akun: <strong>${esc(account?.user_id ?? "-")}</strong><br>Server: ${esc(state.config.server_url)}`;
  if (!account) return;
  $("account-info").innerHTML = `
    <dt>User ID</dt><dd>${esc(account.user_id)}</dd>
    <dt>Profil</dt><dd>${esc(account.profile)}</dd>
    <dt>Folder</dt><dd>${esc(account.directory)}</dd>`;
  $("key-files").innerHTML = Object.entries(account.files)
    .map(([name, size]) => `<tr><td>${esc(name)}</td><td class="num">${bytes(size)}</td></tr>`)
    .join("");
}

function renderConfig() {
  const { profiles, accounts, products, discounts } = state.config;
  $("new-profile").innerHTML = profiles.map((p) => `<option${p === state.config.default_profile ? " selected" : ""}>${esc(p)}</option>`).join("");
  $("open-user").innerHTML = accounts.length
    ? accounts.map((a) => `<option>${esc(a)}</option>`).join("")
    : "<option value=''>-</option>";
  $("shop-product").innerHTML = Object.entries(products)
    .map(([id, price]) => `<option value="${esc(id)}">${esc(id)} (${money.format(price)})</option>`)
    .join("");
  $("shop-discount").innerHTML = "<option value=''>-</option>" + Object.entries(discounts)
    .map(([code, d]) => `<option value="${esc(code)}">${esc(code)} (${d.percent * 100}%, ${money.format(d.fixed)})</option>`)
    .join("");
  estimate();
}

function estimate() {
  const { products, discounts } = state.config;
  const price = products[$("shop-product").value] ?? 0;
  const quantity = Number($("shop-quantity").value) || 0;
  const d = discounts[$("shop-discount").value] ?? { percent: 0, fixed: 0 };
  const bill = price * quantity * (1 - d.percent) - d.fixed;
  $("shop-estimate").textContent = `Estimasi tagihan: ${money.format(bill)}`;
}

async function loadConfig() {
  state.config = await api("GET", "/api/config");
  renderConfig();
  try {
    state.account = await api("GET", "/api/account");
  } catch {
    state.account = null;
  }
  renderAccount();
}

async function selectAccount(account, message) {
  state.account = account;
  state.config = await api("GET", "/api/config");
  renderConfig();
  renderAccount();
  $("activate-result").innerHTML = "";
  toast(message);
}

$("open-btn").onclick = (e) => busy(e.target, async () => {
  const user_id = $("open-user").value;
  if (!user_id) throw new Error("Tidak ada akun");
  await selectAccount(await api("POST", "/api/account/open", { user_id }), `Akun ${user_id} dibuka`);
});

$("create-btn").onclick = (e) => busy(e.target, async () => {
  const user_id = $("new-user").value.trim();
  const profile = $("new-profile").value;
  if (!/^[A-Za-z0-9_-]{1,64}$/.test(user_id)) throw new Error("User ID hanya boleh huruf, angka, _ dan - (maks. 64 karakter)");
  await selectAccount(await api("POST", "/api/account", { user_id, profile }), `Akun ${user_id} dibuat`);
});

$("import-btn").onclick = (e) => busy(e.target, async () => {
  const file = $("import-file").files[0];
  if (!file) throw new Error("File zip belum dipilih");
  const account = await api("POST", "/api/keys/import", file);
  await selectAccount(account, `Akun ${account.user_id} diimpor`);
});

$("logout-btn").onclick = (e) => busy(e.target, async () => {
  await api("POST", "/api/logout");
  state.account = null;
  renderAccount();
  showTab("account");
});

$("activate-btn").onclick = (e) => busy(e.target, async () => {
  const { balance } = await api("POST", "/api/activate");
  $("activate-result").innerHTML = `<div class="pairs">${pair("Saldo", balance, { warnNegative: true })}</div>`;
  toast("Akun diaktifkan");
});

$("balance-btn").onclick = (e) => busy(e.target, async () => {
  const { balance } = await api("GET", "/api/balance");
  $("balance-result").innerHTML = `<div class="pairs">${pair("Saldo", balance, { warnNegative: true })}</div>`;
});

$("topup-btn").onclick = (e) => busy(e.target, async () => {
  const amount = Number($("topup-amount").value);
  const result = await api("POST", "/api/topup", { amount });
  $("topup-result").innerHTML = `<div class="pairs">
    ${pair("Nominal", result.amount)}
    ${pair("Saldo", result.balance, { warnNegative: true })}
  </div>`;
  toast("Topup berhasil");
});

$("shop-btn").onclick = (e) => busy(e.target, async () => {
  const body = {
    product: $("shop-product").value,
    quantity: Number($("shop-quantity").value),
    discount: $("shop-discount").value || null,
  };
  const { transaction: t, balance } = await api("POST", "/api/transact", body);
  const meta = {
    value: `[${t.product}, ${t.quantity}, ${t.discount ?? "-"}]`,
    raw: `[${t.metadata_raw.join(", ")}]`,
    preview: t.metadata_preview,
    length: t.metadata_length,
  };
  $("shop-result").innerHTML = `<div class="pairs">
    ${pair("Metadata", meta, { money: false })}
    ${pair(`Tagihan #${t.transaction_id}`, t.bill)}
    ${pair("Saldo", balance, { warnNegative: true })}
  </div>`;
  const negative = shown(balance.value) < 0;
  toast(negative ? "Transaksi berhasil, saldo negatif" : "Transaksi berhasil", negative);
});

$("history-btn").onclick = (e) => busy(e.target, async () => {
  const { transactions } = await api("GET", "/api/transactions");
  $("history-rows").innerHTML = transactions.length
    ? transactions.map((t) => `
      <tr>
        <td>${t.transaction_id}</td>
        <td class="nowrap">${esc((t.created_at ?? "").replace("T", " ").replace("Z", " UTC"))}</td>
        <td>${esc(t.product)}</td>
        <td class="num">${t.quantity}</td>
        <td>${esc(t.discount ?? "-")}</td>
        <td class="num">${money.format(t.bill.value)}</td>
        <td>${cipher(t.bill.preview, t.bill.length)}</td>
        <td>${cipher(t.metadata_preview, t.metadata_length)}</td>
        <td class="cipher nowrap">${t.metadata_raw.map((v) => esc(v.toPrecision(12))).join("<br>")}</td>
      </tr>`).join("")
    : "<tr><td colspan='9' class='muted'>-</td></tr>";
});

document.querySelectorAll("nav button").forEach((b) => (b.onclick = () => {
  showTab(b.dataset.tab);
  if (b.dataset.tab === "balance" && state.account) $("balance-btn").click();
  if (b.dataset.tab === "history" && state.account) $("history-btn").click();
}));
["shop-product", "shop-quantity", "shop-discount"].forEach((id) => ($(id).oninput = estimate));

loadConfig().catch((err) => toast(err.message, true));
