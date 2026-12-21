const VERCEL_API_URL = "https://backend-render-pi.vercel.app";
const defaultUrl =
  window.location.hostname === "127.0.0.1" ||
  window.location.hostname === "localhost"
    ? "http://127.0.0.1:8000"
    : VERCEL_API_URL;

document.getElementById("baseUrl").value =
  localStorage.getItem("bank_api_url") || defaultUrl;

  const esc = (s) =>
  String(s).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[c]));


let sesiAkun = {
  rekening: "",
  password: "",
  nama: "",
  vip: "Reguler",
  saldo: 0
};

function getBaseUrl() {
  return document.getElementById("baseUrl").value.trim().replace(/\/+$/, "");
}

function simpanUrl() {
  localStorage.setItem("bank_api_url", getBaseUrl());
  tampilStatus("URL API disimpan: " + getBaseUrl());
}

function formatRp(angka) {
  return "Rp " + Number(angka || 0).toLocaleString("id-ID");
}

function formatInputRibuan(el) {
  const digitsOnly = el.value.replace(/\D/g, "");
  if (!digitsOnly) {
    el.value = "";
    return;
  }
  el.value = Number(digitsOnly).toLocaleString("id-ID");
}

function ambilNominalDariInput(idInput) {
  const raw = document.getElementById(idInput).value.replace(/\D/g, "");
  return raw ? Number(raw) : 0;
}

function tampilStatus(pesan, isError = false) {
  const box = document.getElementById("statusBox");
  box.textContent = pesan;
  box.className = isError ? "toast error" : "toast";
}

async function apiCall(path, payload) {
  const res = await fetch(getBaseUrl() + path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    let pesan = data.detail;
    if (Array.isArray(pesan)) {
      pesan = pesan.map((d) => d.msg).join("; ");
    }
    throw new Error(pesan || `HTTP ${res.status}`);
  }
  return data;
}

function getPinTransaksi() {
  const pin = document.getElementById("pinTransaksi").value.trim();
  if (!/^\d{6}$/.test(pin)) {
    throw new Error("Masukkan PIN transaksi 6 digit angka terlebih dahulu.");
  }
  return pin;
}

function bukaView(namaView) {
  const views = {
    menuAwal: "viewMenuAwal",
    buatAkun: "viewBuatAkun",
    login: "viewLogin",
    resetKode: "viewResetKode",
    dashboard: "viewDashboard"
  };
  Object.values(views).forEach((id) => {
    document.getElementById(id).classList.add("hidden");
  });
  document.getElementById(views[namaView]).classList.remove("hidden");
}

function renderProfilDashboard() {
  document.getElementById("dashNama").textContent = sesiAkun.nama;
  document.getElementById("dashVip").textContent = sesiAkun.vip;
  document.getElementById("dashRek").textContent = sesiAkun.rekening;
  document.getElementById("dashSaldo").textContent = formatRp(sesiAkun.saldo);
  document.getElementById("isiInfoLengkap").innerHTML = `
    <div><strong>Nama Nasabah:</strong> ${esc(sesiAkun.nama)}</div>
    <div><strong>Nomor Rekening:</strong> ${esc(sesiAkun.rekening)}</div>
    <div><strong>Tier / Status:</strong> ${esc(sesiAkun.vip)}</div>
    <div><strong>Saldo Tersedia:</strong> ${formatRp(sesiAkun.saldo)}</div>
  `;
}

async function submitBuatAkun() {
  try {
    const nama = document.getElementById("regNama").value.trim();
    const password = document.getElementById("reg-password").value;
    const pin = document.getElementById("reg-pin").value.trim();
    const setoran_awal = ambilNominalDariInput("regSetoran");
    const kode_rahasia = document.getElementById("regKodeRahasia").value.trim();

    const data = await apiCall("/akun", {
      nama,
      password,
      pin,
      kode_rahasia,
      setoran_awal
    });
    document.getElementById("regKodeRahasia").value = "";
    const infoKeamanan = data.peringatan_keamanan ? ` | ${data.peringatan_keamanan}` : "";
    tampilStatus(
      `${data.pesan} | Rekening: ${data.rekening} | Tier: ${data.vip} | Saldo: ${formatRp(data.saldo)}${infoKeamanan}`
    );

    document.getElementById("loginRek").value = data.rekening;
    bukaView("login");
  } catch (err) {
    tampilStatus("Gagal membuat akun: " + err.message, true);
  }
}

async function submitLogin() {
  try {
    const rekening = document.getElementById("loginRek").value.trim();
    const password = document.getElementById("loginPassword").value;

    const loginRes = await apiCall("/login", { rekening, password });

    sesiAkun = {
      rekening: loginRes.rekening,
      password,
      nama: loginRes.nama,
      vip: loginRes.vip,
      saldo: Number(loginRes.saldo ?? 0)
    };

    document.getElementById("loginPassword").value = "";
    document.getElementById("pinTransaksi").value = "";
    renderProfilDashboard();
    pilihFitur("deposit");
    bukaView("dashboard");
    tampilStatus(
      `Berhasil login sebagai ${sesiAkun.nama} (${sesiAkun.vip}).`
    );
  } catch (err) {
    tampilStatus("Gagal login: " + err.message, true);
  }
}

function logout() {
  sesiAkun = { rekening: "", password: "", nama: "", vip: "Reguler", saldo: 0 };
  document.getElementById("loginPassword").value = "";
  document.getElementById("pinTransaksi").value = "";
  bukaView("menuAwal");
  tampilStatus("Anda telah log out dari dashboard.");
}

function pilihFitur(fitur) {
  const daftarFitur = ["deposit", "tarik", "transfer", "info", "riwayat"];
  daftarFitur.forEach((item) => {
    document.getElementById(`fitur-${item}`).classList.toggle("hidden", item !== fitur);
    document.getElementById(`tab-${item}`).classList.toggle("active", item === fitur);
  });

  if (fitur === "info" && /^\d{6}$/.test(document.getElementById("pinTransaksi").value.trim())) {
    refreshInfoAkun(false);
  } else if (fitur === "riwayat" && /^\d{6}$/.test(document.getElementById("pinTransaksi").value.trim())) {
    muatRiwayat();
  }
}

async function refreshInfoAkun(tampilkanNotif = false) {
  try {
    const pin = getPinTransaksi();
    const info = await apiCall(
      `/akun/${encodeURIComponent(sesiAkun.rekening)}/info`,
      { pin }
    );
    sesiAkun.nama = info.nama;
    sesiAkun.vip = info.vip;
    sesiAkun.saldo = info.saldo;
    renderProfilDashboard();
    if (tampilkanNotif) {
      tampilStatus("Informasi akun berhasil diperbarui.");
    }
  } catch (err) {
    tampilStatus("Gagal memuat info akun: " + err.message, true);
  }
}

async function jalankanDeposit() {
  try {
    const pin = getPinTransaksi();
    const jumlah = ambilNominalDariInput("nominalDeposit");
    const data = await apiCall(
      `/akun/${encodeURIComponent(sesiAkun.rekening)}/deposit`,
      { pin, jumlah }
    );
    sesiAkun.saldo = data.saldo;
    renderProfilDashboard();
    document.getElementById("nominalDeposit").value = "";
    tampilStatus(data.pesan);
  } catch (err) {
    tampilStatus("Deposit gagal: " + err.message, true);
  }
}

async function jalankanTarik() {
  try {
    const pin = getPinTransaksi();
    const jumlah = ambilNominalDariInput("nominalTarik");
    const data = await apiCall(
      `/akun/${encodeURIComponent(sesiAkun.rekening)}/tarik`,
      { pin, jumlah }
    );
    sesiAkun.saldo = data.saldo;
    renderProfilDashboard();
    document.getElementById("nominalTarik").value = "";
    tampilStatus(data.pesan);
  } catch (err) {
    tampilStatus("Tarik dana gagal: " + err.message, true);
  }
}

async function jalankanTransfer() {
  try {
    const pin = getPinTransaksi();
    const rekening_tujuan = document.getElementById("trfTujuan").value.trim();
    const jumlah = ambilNominalDariInput("nominalTransfer");
    const data = await apiCall("/transfer", {
      rekening_asal: sesiAkun.rekening,
      rekening_tujuan,
      pin,
      jumlah
    });
    sesiAkun.saldo = data.saldo_asal;
    renderProfilDashboard();
    document.getElementById("trfTujuan").value = "";
    document.getElementById("nominalTransfer").value = "";
    tampilStatus(data.pesan);
  } catch (err) {
    tampilStatus("Transfer gagal: " + err.message, true);
  }
}

function parseRiwayatItem(catatan) {
  const tanggalMatch = catatan.match(/^\[([^\]]+)\]\s*(.+)$/);
  const tanggal = tanggalMatch ? tanggalMatch[1] : "-";
  const sisaTeks = tanggalMatch ? tanggalMatch[2] : catatan;

  const saldoSplit = sisaTeks.split("| Sisa Saldo:");
  const bagianKiri = saldoSplit[0].trim();
  const sisaSaldo = saldoSplit[1] ? saldoSplit[1].trim() : "-";

  const trfKeluarMatch = bagianKiri.match(
    /^Transfer Keluar Ke Rekening \(([^)]+)\)\s+(.+)$/i
  );
  const trfMasukMatch = bagianKiri.match(
    /^Transfer Masuk Dari Rekening \(([^)]+)\)\s+(.+)$/i
  );

  if (trfKeluarMatch) {
    return {
      tipe: "transfer",
      tanggal,
      rekening: sesiAkun.rekening,
      labelPihak: "Rekening Tujuan",
      pihak: trfKeluarMatch[1],
      jumlah: trfKeluarMatch[2].trim(),
      sisaSaldo
    };
  }

  if (trfMasukMatch) {
    return {
      tipe: "transfer",
      tanggal,
      rekening: sesiAkun.rekening,
      labelPihak: "Rekening Pengirim",
      pihak: trfMasukMatch[1],
      jumlah: trfMasukMatch[2].trim(),
      sisaSaldo
    };
  }

  const nominalMatch = bagianKiri.match(/^(.*?)\s+(Rp\.[\d,.\s]+)$/i);
  const jenis = nominalMatch ? nominalMatch[1].trim() : bagianKiri;
  const jumlah = nominalMatch ? nominalMatch[2].trim() : "-";

  const isTarik = /tarik/i.test(jenis);
  return {
    tipe: "non-transfer",
    tanggal,
    rekening: sesiAkun.rekening,
    labelJumlah: isTarik ? "Jumlah Tarik" : "Jumlah Deposit",
    jenis,
    jumlah,
    sisaSaldo
  };
}

function renderRiwayatItem(catatan) {
  const d = parseRiwayatItem(catatan);
  if (d.tipe === "transfer") {
    return `
      <li class="riwayat-item">
        <span class="riwayat-baris"><span class="riwayat-label">Tanggal:</span> ${d.tanggal}</span>
        <span class="riwayat-baris"><span class="riwayat-label">Rekening:</span> ${d.rekening}</span>
        <span class="riwayat-baris"><span class="riwayat-label">${d.labelPihak}:</span> ${d.pihak}</span>
        <span class="riwayat-baris"><span class="riwayat-label">Jumlah Uang:</span> ${d.jumlah}</span>
        <span class="riwayat-baris"><span class="riwayat-label">Sisa Saldo:</span> ${d.sisaSaldo}</span>
      </li>
    `;
  }

  return `
    <li class="riwayat-item">
      <span class="riwayat-baris"><span class="riwayat-label">Tanggal:</span> ${d.tanggal}</span>
      <span class="riwayat-baris"><span class="riwayat-label">Rekening:</span> ${d.rekening}</span>
      <span class="riwayat-baris"><span class="riwayat-label">${d.labelJumlah} (${d.jenis}):</span> ${d.jumlah}</span>
      <span class="riwayat-baris"><span class="riwayat-label">Sisa Saldo:</span> ${d.sisaSaldo}</span>
    </li>
  `;
}

async function muatRiwayat() {
  try {
    const pin = getPinTransaksi();
    const data = await apiCall(
      `/akun/${encodeURIComponent(sesiAkun.rekening)}/riwayat`,
      { pin }
    );
    const ul = document.getElementById("listRiwayat");
    const items = data.riwayat || [];
    if (!items.length) {
      ul.innerHTML = '<li class="riwayat-item">Belum ada riwayat transaksi.</li>';
      return;
    }
    ul.innerHTML = items
      .slice()
      .reverse()
      .map((catatan) => renderRiwayatItem(catatan))
      .join("");
  } catch (err) {
    tampilStatus("Gagal memuat riwayat: " + err.message, true);
  }
}

async function submitResetKode() {
  try {
    const rekening = document.getElementById("resetRek").value.trim();
    const kode_rahasia = document.getElementById("resetKodeRahasia").value.trim();
    const password_baru = document.getElementById("resetPasswordBaru").value;
    const pin_baru = document.getElementById("resetPinBaru").value.trim();

    const data = await apiCall("/auth/reset-kode", {
      rekening,
      kode_rahasia,
      password_baru,
      pin_baru
    });

    document.getElementById("resetKodeRahasia").value = "";
    document.getElementById("resetPasswordBaru").value = "";
    document.getElementById("resetPinBaru").value = "";
    document.getElementById("loginRek").value = rekening;
    bukaView("login");
    tampilStatus(data.pesan || "Password dan PIN berhasil diperbarui.");
  } catch (err) {
    tampilStatus("Gagal reset akses: " + err.message, true);
  }
}