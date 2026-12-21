from datetime import datetime
import math
import os
import secrets
import bcrypt
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from typing import Any
import psycopg
from psycopg.rows import dict_row
from pydantic import BaseModel

FOLDER_UTAMA = os.path.dirname(os.path.abspath(__file__))
FILE_WEB = os.path.join(FOLDER_UTAMA, "index.html")
BATAS_MAKSIMAL = 1_000_000_000_000_000

# Pembatasan percobaan gagal (PIN / password / kode rahasia)
MAKS_PERCOBAAN_GAGAL = 5
DURASI_KUNCI_MENIT = 15


def get_database_url() -> str:
  url = os.getenv("DATABASE_URL", "").strip()
  if not url:
    raise RuntimeError(
        "Environment variable DATABASE_URL belum diatur. Isi dengan connection"
        " string PostgreSQL dari Neon."
    )
  if url.startswith("postgres://"):
    url = "postgresql://" + url[len("postgres://") :]
  return url


app = FastAPI(title="Bank OOP REST API", version="6.2.0-postgres")

# Isi env ALLOWED_ORIGINS di Vercel dengan domain frontend, pisahkan dengan koma.
# Contoh: https://namaku.pages.dev,https://domainku.com
# Kalau env kosong, tetap "*" supaya tidak merusak yang sudah jalan.
_origins_env = os.getenv("ALLOWED_ORIGINS", "").strip()
ALLOWED_ORIGINS = [o.strip() for o in _origins_env.split(",") if o.strip()] or ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

# CATATAN: mount StaticFiles(directory=FOLDER_UTAMA) sengaja DIHAPUS.
# Mount itu membuat semua file di folder backend (termasuk file .py) bisa
# diunduh lewat /static/<nama_file>.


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


def normalisasi_kode_rahasia(kode: str) -> str:
  bersih = (kode or "").strip().lower()
  if not bersih or any(ch.isspace() for ch in bersih):
    raise HTTPException(
        status_code=400,
        detail=(
            "Kode rahasia harus 1 kata, angka, atau kode singkat tanpa spasi."
        ),
    )
  return bersih


# ==========================================
# KONEKSI & SKEMA DATABASE
# ==========================================
def _buka_koneksi() -> psycopg.Connection:
  return psycopg.connect(
      get_database_url(),
      row_factory=dict_row,  # type: ignore[arg-type]
  )


_skema_siap = False


def get_koneksi() -> psycopg.Connection:
  # Skema dicek lazy saat request pertama (cold start). Di Vercel serverless,
  # event "startup" tidak selalu dijalankan, jadi tidak diandalkan.
  global _skema_siap
  if not _skema_siap:
    init_db()
    _skema_siap = True
  return _buka_koneksi()


def init_db() -> None:
  if not os.getenv("DATABASE_URL"):
    return
  with _buka_koneksi() as conn:
    with conn.cursor() as cur:
      cur.execute("""
          CREATE TABLE IF NOT EXISTS nasabah (
              id SERIAL PRIMARY KEY,
              rekening TEXT UNIQUE NOT NULL,
              nama TEXT NOT NULL,
              password TEXT NOT NULL,
              saldo DOUBLE PRECISION NOT NULL,
              vip TEXT NOT NULL,
              level_vip INTEGER NOT NULL DEFAULT 0,
              pin TEXT NOT NULL,
              recovery_code_hash TEXT
          )
          """)
      cur.execute("""
          CREATE TABLE IF NOT EXISTS riwayat_transaksi (
              id SERIAL PRIMARY KEY,
              nasabah_id INTEGER NOT NULL REFERENCES nasabah(id) ON DELETE CASCADE,
              catatan TEXT NOT NULL
          )
          """)
      # Migrasi otomatis untuk fitur lockout (aman dijalankan berulang)
      cur.execute(
          "ALTER TABLE nasabah ADD COLUMN IF NOT EXISTS"
          " percobaan_gagal INTEGER NOT NULL DEFAULT 0"
      )
      cur.execute(
          "ALTER TABLE nasabah ADD COLUMN IF NOT EXISTS"
          " terkunci_sampai TIMESTAMPTZ"
      )
    conn.commit()


def _generate_rekening_12_digit(conn: psycopg.Connection) -> str:
  with conn.cursor() as cur:
    while True:
      awal = str(secrets.randbelow(9) + 1)
      sisa = "".join(str(secrets.randbelow(10)) for _ in range(11))
      rekening = awal + sisa

      cur.execute(
          "SELECT 1 FROM nasabah WHERE rekening = %s",
          (rekening,),
      )
      if cur.fetchone() is None:
        return rekening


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
      recovery_code_hash: str | None = None,
  ):
    self.nama = nama
    self.rekening = rekening
    self.__password = password
    self.__pin = pin
    self.__nominal = float(nominal)
    self.tingkat_vip = int(tingkat_vip)
    self.riwayat = list(riwayat) if riwayat is not None else []
    self._riwayat_baru: list[str] = []
    self.__recovery_code_hash = recovery_code_hash

  def verifikasi_kode_rahasia(self, input_kode: str) -> bool:
    if not self.__recovery_code_hash:
      return False
    kode_bersih = normalisasi_kode_rahasia(input_kode)
    return cek_rahasia(kode_bersih, self.__recovery_code_hash)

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
    # isfinite menolak NaN dan Infinity yang bisa lolos dari pengecekan <= / >
    if not math.isfinite(jumlah):
      raise ValueError(f"[Peringatan] Nominal {label} tidak valid!")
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

    # PIN sudah diverifikasi di atas; tidak perlu bcrypt kedua kali
    saldo_saat_ini = self.get_saldo_internal()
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


# ==========================================
# AKSES DATA, LOCKING, DAN LOCKOUT
# ==========================================
def kunci_rekening(conn: psycopg.Connection, *daftar_rekening: str) -> None:
  """Kunci baris rekening (SELECT ... FOR UPDATE) sampai commit/rollback.

  Diurutkan berdasarkan id supaya dua transfer berlawanan arah (A->B dan
  B->A) tidak saling deadlock.
  """
  with conn.cursor() as cur:
    cur.execute(
        "SELECT id FROM nasabah WHERE rekening = ANY(%s) ORDER BY id FOR UPDATE",
        (list(daftar_rekening),),
    )
    cur.fetchall()


def cari_akun_objek(
    conn: psycopg.Connection,
    rekening: str,
    kunci: bool = False,
    cek_kunci: bool = True,
) -> tuple[int, str, AkunBank] | None:
  query = """
      SELECT id, rekening, nama, password, pin, saldo, vip, level_vip,
             recovery_code_hash,
             COALESCE(terkunci_sampai > NOW(), FALSE) AS terkunci,
             COALESCE(
               GREATEST(CEIL(EXTRACT(EPOCH FROM (terkunci_sampai - NOW())) / 60), 1),
               1
             ) AS sisa_menit
      FROM nasabah
      WHERE rekening = %s
      """
  if kunci:
    query += " FOR UPDATE"

  with conn.cursor() as cur:
    cur.execute(query, (rekening,))
    raw_row = cur.fetchone()
    if raw_row is None:
      return None
    row: dict[str, Any] = dict(raw_row)  # type: ignore[arg-type]

    if cek_kunci and row["terkunci"]:
      raise HTTPException(
          status_code=429,
          detail=(
              "Terlalu banyak percobaan gagal. Coba lagi dalam"
              f" {int(row['sisa_menit'])} menit."
          ),
      )

    cur.execute(
        "SELECT catatan FROM riwayat_transaksi WHERE nasabah_id = %s ORDER BY id ASC",
        (row["id"],),
    )
    riwayat = [dict(r)["catatan"] for r in cur.fetchall()]  # type: ignore[arg-type]

  level_vip = int(row["level_vip"])
  kelas = AkunVip if level_vip > 0 else AkunBank
  obj: AkunBank = kelas(
      nama=row["nama"],
      rekening=row["rekening"],
      password=row["password"],
      pin=row["pin"],
      nominal=row["saldo"],
      tingkat_vip=level_vip,
      riwayat=riwayat,
      recovery_code_hash=row.get("recovery_code_hash"),
  )
  return int(row["id"]), str(row["vip"]), obj


def ambil_akun_objek(
    conn: psycopg.Connection, rekening: str, kunci: bool = False
) -> tuple[int, str, AkunBank]:
  hasil = cari_akun_objek(conn, rekening, kunci=kunci)
  if hasil is None:
    # Pesan sengaja umum supaya orang tidak bisa menebak nomor rekening valid
    raise HTTPException(
        status_code=401, detail="Rekening atau kredensial salah"
    )
  return hasil


def catat_gagal(conn: psycopg.Connection, nasabah_id: int) -> None:
  """Tambah hitungan gagal; kunci akun kalau sudah mencapai batas. Langsung commit."""
  with conn.cursor() as cur:
    cur.execute(
        """
        UPDATE nasabah SET
          percobaan_gagal = CASE
            WHEN percobaan_gagal + 1 >= %s::int THEN 0
            ELSE percobaan_gagal + 1 END,
          terkunci_sampai = CASE
            WHEN percobaan_gagal + 1 >= %s::int
              THEN NOW() + make_interval(mins => %s::int)
            ELSE terkunci_sampai END
        WHERE id = %s
        """,
        (MAKS_PERCOBAAN_GAGAL, MAKS_PERCOBAAN_GAGAL, DURASI_KUNCI_MENIT, nasabah_id),
    )
  conn.commit()


def reset_gagal(conn: psycopg.Connection, nasabah_id: int) -> None:
  with conn.cursor() as cur:
    cur.execute(
        """
        UPDATE nasabah SET percobaan_gagal = 0, terkunci_sampai = NULL
        WHERE id = %s AND (percobaan_gagal > 0 OR terkunci_sampai IS NOT NULL)
        """,
        (nasabah_id,),
    )
  conn.commit()


def verifikasi_pin_atau_gagal(
    conn: psycopg.Connection, nasabah_id: int, obj: AkunBank, pin: str
) -> float:
  try:
    saldo = obj.get_nominal(pin)
  except PermissionError as e:
    catat_gagal(conn, nasabah_id)
    raise HTTPException(status_code=401, detail=str(e))
  reset_gagal(conn, nasabah_id)
  return saldo


def simpan_perubahan_akun(
    conn: psycopg.Connection,
    nasabah_id: int,
    obj: AkunBank,
    reset_percobaan: bool = False,
) -> None:
  # reset_percobaan hanya True untuk pemilik yang barusan lolos verifikasi PIN.
  # Penerima transfer TIDAK boleh ikut di-reset, kalau tidak orang bisa
  # menghapus lockout korban dengan cara mentransfer uang kecil ke dia.
  saldo_terbaru = obj.get_saldo_internal()
  with conn.cursor() as cur:
    if reset_percobaan:
      cur.execute(
          "UPDATE nasabah SET saldo = %s, percobaan_gagal = 0,"
          " terkunci_sampai = NULL WHERE id = %s",
          (saldo_terbaru, nasabah_id),
      )
    else:
      cur.execute(
          "UPDATE nasabah SET saldo = %s WHERE id = %s",
          (saldo_terbaru, nasabah_id),
      )
    for catatan in obj._riwayat_baru:
      cur.execute(
          "INSERT INTO riwayat_transaksi (nasabah_id, catatan) VALUES (%s, %s)",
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
  kode_rahasia: str
  setoran_awal: float


class ResetAksesRequest(BaseModel):
  rekening: str
  kode_rahasia: str
  password_baru: str
  pin_baru: str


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
        detail="File index.html belum ditemukan",
    )
  return FileResponse(FILE_WEB)


@app.post("/akun")
def buat_akun(req: BuatAkunRequest):
  nama = req.nama.strip()
  if not (1 <= len(nama) <= 50):
    raise HTTPException(
        status_code=400, detail="Nama harus terdiri dari 1–50 karakter"
    )
  if not (8 <= len(req.password) <= 20):
    raise HTTPException(
        status_code=400, detail="Password harus terdiri dari 8–20 karakter"
    )
  if not (len(req.pin) == 6 and req.pin.isdigit()):
    raise HTTPException(
        status_code=400, detail="PIN harus terdiri dari tepat 6 digit angka"
    )
  if (
      not math.isfinite(req.setoran_awal)
      or req.setoran_awal < 50000
      or req.setoran_awal > BATAS_MAKSIMAL
  ):
    raise HTTPException(
        status_code=400,
        detail="Nominal setoran awal harus minimal Rp.50.000 dan maksimal Rp.1.000 Triliun",
    )

  kode_bersih = normalisasi_kode_rahasia(req.kode_rahasia)
  if len(kode_bersih) < 6:
    raise HTTPException(
        status_code=400, detail="Kode rahasia minimal 6 karakter"
    )

  nama_vip, level_vip = tentukan_status_vip(req.setoran_awal)
  tgl_awal = datetime.now().strftime("%d-%m-%Y %H:%M:%S")
  catatan_awal = (
      f"[{tgl_awal}] Setor Awal Rp.{req.setoran_awal:,} | Sisa Saldo:"
      f" Rp.{req.setoran_awal:,}"
  )

  password_hash = hash_rahasia(req.password)
  pin_hash = hash_rahasia(req.pin)
  recovery_code_hash = hash_rahasia(kode_bersih)

  with get_koneksi() as conn:
    with conn.cursor() as cur:
      rekening_baru = _generate_rekening_12_digit(conn)
      cur.execute(
          """
          INSERT INTO nasabah (rekening, nama, password, pin, saldo, vip, level_vip, recovery_code_hash)
          VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
          RETURNING id
          """,
          (
              rekening_baru,
              nama,
              password_hash,
              pin_hash,
              float(req.setoran_awal),
              nama_vip,
              level_vip,
              recovery_code_hash,
          ),
      )
      inserted_row = cur.fetchone()
      if inserted_row is None:
        raise HTTPException(status_code=500, detail="Gagal mengambil ID nasabah baru")
      nasabah_id = dict(inserted_row)["id"]  # type: ignore[arg-type]
      cur.execute(
          "INSERT INTO riwayat_transaksi (nasabah_id, catatan) VALUES (%s, %s)",
          (nasabah_id, catatan_awal),
      )
    conn.commit()

  return {
      "pesan": f"Akun atas nama {nama} berhasil dibuat",
      "rekening": rekening_baru,
      "vip": nama_vip,
      "saldo": float(req.setoran_awal),
      "peringatan_keamanan": (
          "Simpan kode rahasia Anda secara pribadi, jangan bagikan ke siapa pun,"
          " dan jangan samakan dengan password atau PIN."
      ),
  }


@app.post("/login")
def login_akun(req: LoginRequest):
  with get_koneksi() as conn:
    nasabah_id, vip_label, obj = ambil_akun_objek(conn, req.rekening)

    if not obj.verifikasi_password(req.password):
      catat_gagal(conn, nasabah_id)
      raise HTTPException(
          status_code=401, detail="Rekening atau password salah"
      )
    reset_gagal(conn, nasabah_id)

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
    nasabah_id, vip_label, obj = ambil_akun_objek(conn, rekening)
    saldo = verifikasi_pin_atau_gagal(conn, nasabah_id, obj, req.pin)

  return {
      "nama": obj.nama,
      "rekening": obj.rekening,
      "vip": vip_label,
      "saldo": saldo,
  }


@app.post("/akun/{rekening}/deposit")
def deposit_akun(rekening: str, req: NominalRequest):
  with get_koneksi() as conn:
    # kunci=True: baris dikunci sampai commit, mencegah dua request
    # bersamaan saling menimpa saldo
    nasabah_id, _, obj = ambil_akun_objek(conn, rekening, kunci=True)
    try:
      if isinstance(obj, AkunVip):
        pesan = obj.vip_deposit(req.pin, req.jumlah)
      else:
        pesan = obj.deposit_nominal(req.pin, req.jumlah)
      simpan_perubahan_akun(conn, nasabah_id, obj, reset_percobaan=True)
      conn.commit()
    except PermissionError as e:
      conn.rollback()
      catat_gagal(conn, nasabah_id)
      raise HTTPException(status_code=401, detail=str(e))
    except ValueError as e:
      conn.rollback()
      raise HTTPException(status_code=400, detail=str(e))

  return {
      "pesan": pesan,
      "rekening": obj.rekening,
      "saldo": obj.get_saldo_internal(),
  }


@app.post("/akun/{rekening}/tarik")
def tarik_akun(rekening: str, req: NominalRequest):
  with get_koneksi() as conn:
    nasabah_id, _, obj = ambil_akun_objek(conn, rekening, kunci=True)
    try:
      pesan = obj.tarik_nominal(req.pin, req.jumlah)
      simpan_perubahan_akun(conn, nasabah_id, obj, reset_percobaan=True)
      conn.commit()
    except PermissionError as e:
      conn.rollback()
      catat_gagal(conn, nasabah_id)
      raise HTTPException(status_code=401, detail=str(e))
    except ValueError as e:
      conn.rollback()
      raise HTTPException(status_code=400, detail=str(e))

  return {
      "pesan": pesan,
      "rekening": obj.rekening,
      "saldo": obj.get_saldo_internal(),
  }


@app.post("/transfer")
def transfer_dana(req: TransferRequest):
  with get_koneksi() as conn:
    # Kunci kedua rekening sekaligus (urut berdasarkan id) sebelum membaca saldo
    kunci_rekening(conn, req.rekening_asal, req.rekening_tujuan)

    id_asal, _, obj_asal = ambil_akun_objek(conn, req.rekening_asal)
    hasil_tujuan = cari_akun_objek(conn, req.rekening_tujuan, cek_kunci=False)

    try:
      if hasil_tujuan is None:
        # Verifikasi PIN dulu, baru boleh bilang rekening tujuan tidak ada
        obj_asal.get_nominal(req.pin)
        raise HTTPException(
            status_code=404, detail="Rekening tujuan tidak ditemukan"
        )
      id_tujuan, _, obj_tujuan = hasil_tujuan

      pesan = obj_asal.transfer_nominal(req.pin, req.jumlah, obj_tujuan)
      simpan_perubahan_akun(conn, id_asal, obj_asal, reset_percobaan=True)
      simpan_perubahan_akun(conn, id_tujuan, obj_tujuan)
      conn.commit()
    except PermissionError as e:
      conn.rollback()
      catat_gagal(conn, id_asal)
      raise HTTPException(status_code=401, detail=str(e))
    except ValueError as e:
      conn.rollback()
      raise HTTPException(status_code=400, detail=str(e))

  return {
      "pesan": pesan,
      "rekening_asal": obj_asal.rekening,
      "saldo_asal": obj_asal.get_saldo_internal(),
      "rekening_tujuan": obj_tujuan.rekening,
  }


@app.post("/akun/{rekening}/riwayat")
def riwayat_akun(rekening: str, req: PinRequest):
  with get_koneksi() as conn:
    nasabah_id, _, obj = ambil_akun_objek(conn, rekening)
    verifikasi_pin_atau_gagal(conn, nasabah_id, obj, req.pin)

  return {
      "rekening": obj.rekening,
      "riwayat": obj.riwayat,
  }


@app.post("/auth/reset-kode")
def reset_akses_dengan_kode(req: ResetAksesRequest):
  if not (8 <= len(req.password_baru) <= 20):
    raise HTTPException(
        status_code=400, detail="Password baru harus 8–20 karakter"
    )
  if not (len(req.pin_baru) == 6 and req.pin_baru.isdigit()):
    raise HTTPException(
        status_code=400, detail="PIN baru harus tepat 6 digit angka"
    )

  with get_koneksi() as conn:
    nasabah_id, _, obj = ambil_akun_objek(conn, req.rekening.strip())
    if not obj.verifikasi_kode_rahasia(req.kode_rahasia):
      catat_gagal(conn, nasabah_id)
      raise HTTPException(
          status_code=401, detail="Rekening atau kode rahasia tidak cocok"
      )

    password_baru_hash = hash_rahasia(req.password_baru)
    pin_baru_hash = hash_rahasia(req.pin_baru)

    with conn.cursor() as cur:
      cur.execute(
          """
          UPDATE nasabah
          SET password = %s, pin = %s, percobaan_gagal = 0, terkunci_sampai = NULL
          WHERE id = %s
          """,
          (password_baru_hash, pin_baru_hash, nasabah_id),
      )
    conn.commit()

  return {
      "pesan": "Password dan PIN berhasil diperbarui. Jaga kerahasiaan kode pemulihan Anda."
  }
