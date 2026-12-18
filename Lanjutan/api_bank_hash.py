from datetime import datetime
import os
import random
import sqlite3
import bcrypt
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

FOLDER_UTAMA = os.path.dirname(os.path.abspath(__file__))
FILE_DB = os.path.join(FOLDER_UTAMA, "database_bank_nasabah_hash.db")
FILE_WEB = os.path.join(FOLDER_UTAMA, "index.html")
BATAS_MAKSIMAL = 1_000_000_000_000_000

app = FastAPI(title="Bank OOP REST API", version="2.0.0-sqlite")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=FOLDER_UTAMA), name="static")


def hash_rahasia(teks_polos: str) -> str:
  return bcrypt.hashpw(teks_polos.encode("utf-8"), bcrypt.gensalt()).decode(
      "utf-8"
  )


def cek_rahasia(teks_polos: str, hash_tersimpan: str) -> bool:
  if not hash_tersimpan:
    return False
  try:
    return bcrypt.checkpw(
        teks_polos.encode("utf-8"), hash_tersimpan.encode("utf-8")
    )
  except ValueError:
    return False


def get_koneksi() -> sqlite3.Connection:
  conn = sqlite3.connect(FILE_DB)
  conn.row_factory = sqlite3.Row
  conn.execute("PRAGMA foreign_keys = ON")
  return conn


def init_db() -> None:
  with get_koneksi() as conn:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS nasabah (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            rekening TEXT UNIQUE NOT NULL,
            nama TEXT NOT NULL,
            password TEXT NOT NULL,
            saldo REAL NOT NULL,
            vip TEXT NOT NULL,
            level_vip INTEGER NOT NULL DEFAULT 0,
            pin TEXT NOT NULL
        )
        """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS riwayat_transaksi (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nasabah_id INTEGER NOT NULL,
            catatan TEXT NOT NULL,
            FOREIGN KEY (nasabah_id) REFERENCES nasabah (id) ON DELETE CASCADE
        )
        """)


def _generate_rekening_12_digit(conn: sqlite3.Connection) -> str:
  while True:
    awal = str(random.randint(1, 9))
    sisa = "".join(str(random.randint(0, 9)) for _ in range(11))
    rekening = awal + sisa

    ada = conn.execute(
        "SELECT 1 FROM nasabah WHERE rekening = ?",
        (rekening,),
    ).fetchone()
    if not ada:
      return rekening


init_db()


def tentukan_status_vip(deposit_awal: float) -> tuple[str, int]:
  if deposit_awal < 5_000_000:
    return "Reguler", 0
  elif deposit_awal < 10_000_000:
    return "VIP 1", 1
  elif deposit_awal < 15_000_000:
    return "VIP 2", 2
  return "VIP 3", 3


# ==========================================
# 2. CLASS OOP NASABAH (AKUNBANK & AKUNVIP)
# ==========================================
class AkunBank:

  def __init__(
      self,
      nama: str,
      rekening: str,
      password: str,
      pin: str,
      nominal: float,
      tingkat_vip: int = 0,
      riwayat: list[str] | None = None,
  ):
    self.nama = nama
    self.rekening = rekening
    self.__password = password
    self.__pin = pin
    self.__nominal = float(nominal)
    self.tingkat_vip = int(tingkat_vip)
    self.riwayat = list(riwayat) if riwayat is not None else []
    self._riwayat_baru: list[str] = []

  def verifikasi_pin(self, input_pin: str) -> bool:
    return cek_rahasia(input_pin, self.__pin)

  def verifikasi_password(self, input_password: str) -> bool:
    return cek_rahasia(input_password, self.__password)

  def get_nominal(self, input_pin: str) -> float:
    if not self.verifikasi_pin(input_pin):
      raise PermissionError("Akses Gagal! Pin Salah!")
    return self.__nominal

  def set_nominal(self, nilai_baru: float) -> None:
    self.__nominal = float(nilai_baru)

  def get_saldo_internal(self) -> float:
    return self.__nominal

  def tambah_riwayat(self, jenis: str, jumlah: float) -> None:
    tanggal_hari_ini = datetime.now().strftime("%d-%m-%Y %H:%M:%S")
    catatan = (
        f"[{tanggal_hari_ini}] {jenis} Rp.{jumlah:,} | Sisa Saldo:"
        f" Rp.{self.__nominal:,}"
    )
    self.riwayat.append(catatan)
    self._riwayat_baru.append(catatan)

  def _validasi_nominal(self, jumlah: float, label: str) -> None:
    if jumlah <= 0:
      raise ValueError(f"[Peringatan] Nominal {label} Harus Lebih Besar Dari Rp 0!")
    if jumlah > BATAS_MAKSIMAL:
      raise ValueError(
          f"[Peringatan] Melebihi Batas Maksimal {label} Bank (Maks: Rp 1.000"
          " Triliun)!"
      )

  def tarik_nominal(self, input_pin: str, jumlah_tarik: float) -> str:
    if not self.verifikasi_pin(input_pin):
      raise PermissionError("Akses Gagal! Pin Salah!")
    self._validasi_nominal(jumlah_tarik, "Penarikan")
    if self.__nominal < jumlah_tarik:
      raise ValueError("Nominal Uang Tidak Cukup!")

    self.__nominal -= jumlah_tarik
    self.tambah_riwayat("Tarik Tunai", jumlah_tarik)
    return (
        f"Berhasil Ditarik Rp.{jumlah_tarik:,}. Nominal Yang Tersisa"
        f" Rp.{self.__nominal:,}!"
    )

  def deposit_nominal(self, input_pin: str, jumlah_deposit: float) -> str:
    if not self.verifikasi_pin(input_pin):
      raise PermissionError("Akses Gagal! Pin Salah!")
    self._validasi_nominal(jumlah_deposit, "Deposit")

    self.__nominal += jumlah_deposit
    self.tambah_riwayat("Setor Tunai", jumlah_deposit)
    return (
        f"Berhasil Deposit Rp.{jumlah_deposit:,}. Nominal Yang Sekarang"
        f" Rp.{self.__nominal:,}!"
    )

  def transfer_nominal(
      self, input_pin: str, jumlah: float, rekening_tujuan: "AkunBank"
  ) -> str:
    if not self.verifikasi_pin(input_pin):
      raise PermissionError("Akses Gagal! Pin Salah!")
    self._validasi_nominal(jumlah, "Transfer")
    if self.__nominal < jumlah:
      raise ValueError("Saldo Tidak Cukup Untuk Melakukan Transfer!")
    if self.rekening == rekening_tujuan.rekening:
      raise ValueError("[Peringatan] Tidak Dapat Mentransfer Ke Rekening Sendiri!")

    self.__nominal -= jumlah
    rekening_tujuan.__nominal += jumlah

    self.tambah_riwayat(
        f"Transfer Keluar Ke Rekening ({rekening_tujuan.rekening})", jumlah
    )
    rekening_tujuan.tambah_riwayat(
        f"Transfer Masuk Dari Rekening ({self.rekening})", jumlah
    )
    return (
        f"Berhasil Transfer Rp.{jumlah:,} Ke Rekening"
        f" {rekening_tujuan.rekening}. Nominal Yang Sekarang"
        f" Rp.{self.__nominal:,}!"
    )


class AkunVip(AkunBank):

  def vip_deposit(self, input_pin: str, jumlah_deposit: float) -> str:
    if not self.verifikasi_pin(input_pin):
      raise PermissionError("Akses Gagal! Pin Salah!")
    self._validasi_nominal(jumlah_deposit, "Deposit")

    persen_cashback = 0.05 * self.tingkat_vip
    bonus = jumlah_deposit * persen_cashback
    total_deposit = jumlah_deposit + bonus

    saldo_saat_ini = self.get_nominal(input_pin)
    saldo_baru = saldo_saat_ini + total_deposit
    self.set_nominal(saldo_baru)

    self.tambah_riwayat(
        f"Setor VIP-{self.tingkat_vip} (Bonus Rp.{round(bonus, 1):,})",
        jumlah_deposit,
    )
    return (
        f"Berhasil Deposit Rp.{jumlah_deposit:,}, Serta Bonus"
        f" Rp.{round(bonus, 1):,} Karena Anda VIP-{self.tingkat_vip}. Total"
        f" Saldo Menjadi Rp.{saldo_baru:,}."
    )


def ambil_akun_objek(
    conn: sqlite3.Connection, rekening: str
) -> tuple[int, str, AkunBank]:
  row = conn.execute(
      "SELECT id, rekening, nama, password, pin, saldo, vip, level_vip FROM nasabah WHERE rekening = ?",
      (rekening,),
  ).fetchone()
  if row is None:
    raise HTTPException(
        status_code=404, detail=f"Rekening '{rekening}' tidak ditemukan"
    )

  riwayat_rows = conn.execute(
      "SELECT catatan FROM riwayat_transaksi WHERE nasabah_id = ? ORDER BY id ASC",
      (row["id"],),
  ).fetchall()
  riwayat = [r["catatan"] for r in riwayat_rows]

  level_vip = int(row["level_vip"])
  if level_vip > 0:
    obj: AkunBank = AkunVip(
        nama=row["nama"],
        rekening=row["rekening"],
        password=row["password"],
        pin=row["pin"],
        nominal=row["saldo"],
        tingkat_vip=level_vip,
        riwayat=riwayat,
    )
  else:
    obj = AkunBank(
        nama=row["nama"],
        rekening=row["rekening"],
        password=row["password"],
        pin=row["pin"],
        nominal=row["saldo"],
        tingkat_vip=0,
        riwayat=riwayat,
    )
  return int(row["id"]), str(row["vip"]), obj


def simpan_perubahan_akun(
    conn: sqlite3.Connection, nasabah_id: int, obj: AkunBank
) -> None:
  saldo_terbaru = obj.get_saldo_internal()
  conn.execute(
      "UPDATE nasabah SET saldo = ? WHERE id = ?",
      (saldo_terbaru, nasabah_id),
  )
  for catatan in obj._riwayat_baru:
    conn.execute(
        "INSERT INTO riwayat_transaksi (nasabah_id, catatan) VALUES (?, ?)",
        (nasabah_id, catatan),
    )
  obj._riwayat_baru.clear()


# ==========================================
# 3. SCHEMA PYDANTIC & ENDPOINT REST API
# ==========================================
class BuatAkunRequest(BaseModel):
  nama: str
  pin: str
  password: str
  setoran_awal: float


class LoginRequest(BaseModel):
  rekening: str
  password: str


class PinRequest(BaseModel):
  pin: str


class NominalRequest(BaseModel):
  pin: str
  jumlah: float


class TransferRequest(BaseModel):
  rekening_asal: str
  rekening_tujuan: str
  pin: str
  jumlah: float


@app.get("/")
def beranda():
  return {
      "status": "aktif",
      "pesan": "Bank OOP REST API siap digunakan",
      "web_app": "/app",
      "docs": "/docs",
  }


@app.get("/app")
def buka_web():
  if not os.path.exists(FILE_WEB):
    raise HTTPException(
        status_code=404,
        detail="File index.html belum ditemukan di folder yang sama dengan api_bank.py",
    )
  return FileResponse(FILE_WEB)


@app.post("/akun")
def buat_akun(req: BuatAkunRequest):
  if not (8 <= len(req.password) <= 20):
    raise HTTPException(
        status_code=400, detail="Password harus terdiri dari 8–20 karakter"
    )
  if not (len(req.pin) == 6 and req.pin.isdigit()):
    raise HTTPException(
        status_code=400, detail="PIN harus terdiri dari tepat 6 digit angka"
    )
  if req.setoran_awal <= 50000 or req.setoran_awal > BATAS_MAKSIMAL:
    raise HTTPException(
        status_code=400,
        detail="Nominal setoran awal harus di atas Rp.50.000 dan di bawah Rp.1.000 Triliun",
    )

  nama_vip, level_vip = tentukan_status_vip(req.setoran_awal)
  tgl_awal = datetime.now().strftime("%d-%m-%Y %H:%M:%S")
  catatan_awal = (
      f"[{tgl_awal}] Setor Awal Rp.{req.setoran_awal:,} | Sisa Saldo:"
      f" Rp.{req.setoran_awal:,}"
  )

  password_hash = hash_rahasia(req.password)
  pin_hash = hash_rahasia(req.pin)

  with get_koneksi() as conn:
    rekening_baru = _generate_rekening_12_digit(conn)
    cur = conn.execute(
        """
      INSERT INTO nasabah (rekening, nama, password, pin, saldo, vip, level_vip)
      VALUES (?, ?, ?, ?, ?, ?, ?)
      """,
        (
            rekening_baru,
            req.nama,
            password_hash,
            pin_hash,
            float(req.setoran_awal),
            nama_vip,
            level_vip,
        ),
    )
    conn.execute(
        "INSERT INTO riwayat_transaksi (nasabah_id, catatan) VALUES (?, ?)",
        (cur.lastrowid, catatan_awal),
    )
  return {
      "pesan": f"Akun atas nama {req.nama} berhasil dibuat",
      "rekening": rekening_baru,
      "vip": nama_vip,
      "saldo": float(req.setoran_awal),
  }


@app.post("/login")
def login_akun(req: LoginRequest):
  with get_koneksi() as conn:
    _, vip_label, obj = ambil_akun_objek(conn, req.rekening)

  if not obj.verifikasi_password(req.password):
    raise HTTPException(
        status_code=401, detail="Akses Gagal! Password Salah!"
    )

  return {
      "pesan": "Login berhasil",
      "nama": obj.nama,
      "saldo": obj.get_saldo_internal(),
      "rekening": obj.rekening,
      "vip": vip_label,
  }


@app.post("/akun/{rekening}/info")
def info_akun(rekening: str, req: PinRequest):
  with get_koneksi() as conn:
    _, vip_label, obj = ambil_akun_objek(conn, rekening)
  try:
    saldo = obj.get_nominal(req.pin)
  except PermissionError as e:
    raise HTTPException(status_code=401, detail=str(e))

  return {
      "nama": obj.nama,
      "rekening": obj.rekening,
      "vip": vip_label,
      "saldo": saldo,
  }


@app.post("/akun/{rekening}/deposit")
def deposit_akun(rekening: str, req: NominalRequest):
  with get_koneksi() as conn:
    nasabah_id, _, obj = ambil_akun_objek(conn, rekening)
    try:
      if isinstance(obj, AkunVip):
        pesan = obj.vip_deposit(req.pin, req.jumlah)
      else:
        pesan = obj.deposit_nominal(req.pin, req.jumlah)
      simpan_perubahan_akun(conn, nasabah_id, obj)
    except PermissionError as e:
      raise HTTPException(status_code=401, detail=str(e))
    except ValueError as e:
      raise HTTPException(status_code=400, detail=str(e))

  return {
      "pesan": pesan,
      "rekening": obj.rekening,
      "saldo": obj.get_nominal(req.pin),
  }


@app.post("/akun/{rekening}/tarik")
def tarik_akun(rekening: str, req: NominalRequest):
  with get_koneksi() as conn:
    nasabah_id, _, obj = ambil_akun_objek(conn, rekening)
    try:
      pesan = obj.tarik_nominal(req.pin, req.jumlah)
      simpan_perubahan_akun(conn, nasabah_id, obj)
    except PermissionError as e:
      raise HTTPException(status_code=401, detail=str(e))
    except ValueError as e:
      raise HTTPException(status_code=400, detail=str(e))

  return {
      "pesan": pesan,
      "rekening": obj.rekening,
      "saldo": obj.get_nominal(req.pin),
  }


@app.post("/transfer")
def transfer_dana(req: TransferRequest):
  with get_koneksi() as conn:
    id_asal, _, obj_asal = ambil_akun_objek(conn, req.rekening_asal)
    id_tujuan, _, obj_tujuan = ambil_akun_objek(conn, req.rekening_tujuan)

    try:
      pesan = obj_asal.transfer_nominal(req.pin, req.jumlah, obj_tujuan)
      simpan_perubahan_akun(conn, id_asal, obj_asal)
      simpan_perubahan_akun(conn, id_tujuan, obj_tujuan)
    except PermissionError as e:
      raise HTTPException(status_code=401, detail=str(e))
    except ValueError as e:
      raise HTTPException(status_code=400, detail=str(e))

  return {
      "pesan": pesan,
      "rekening_asal": obj_asal.rekening,
      "saldo_asal": obj_asal.get_nominal(req.pin),
      "rekening_tujuan": obj_tujuan.rekening,
  }


@app.post("/akun/{rekening}/riwayat")
def riwayat_akun(rekening: str, req: PinRequest):
  with get_koneksi() as conn:
    _, _, obj = ambil_akun_objek(conn, rekening)
  try:
    obj.get_nominal(req.pin)
  except PermissionError as e:
    raise HTTPException(status_code=401, detail=str(e))

  return {
      "rekening": obj.rekening,
      "riwayat": obj.riwayat,
  }

### Catatan Singkat Setelah Update