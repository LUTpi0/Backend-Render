from datetime import datetime
import json
import os
from typing import Literal
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

FOLDER_UTAMA = os.path.dirname(os.path.abspath(__file__))
FILE_DATABASE = os.path.join(FOLDER_UTAMA, "database_bank_nasabah.json")
FILE_WEB = os.path.join(FOLDER_UTAMA, "index.html")
BATAS_MAKSIMAL = 1_000_000_000_000_000

app = FastAPI(title="Bank OOP REST API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=FOLDER_UTAMA), name="static")

# ==========================================
# 1. HELPER DATABASE JSON & VIP
# ==========================================
def muat_database() -> list[dict]:
  if os.path.exists(FILE_DATABASE):
    with open(FILE_DATABASE, "r", encoding="utf-8") as file:
      try:
        data = json.load(file)
        return data if isinstance(data, list) else []
      except json.JSONDecodeError:
        return []
  return []


def simpan_database(data_nasabah: list[dict]) -> None:
  with open(FILE_DATABASE, "w", encoding="utf-8") as file:
    json.dump(data_nasabah, file, indent=4, ensure_ascii=False)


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
      nominal: float,
      tingkat_vip: int = 0,
      riwayat: list[str] | None = None,
  ):
    self.nama = nama
    self.rekening = rekening
    self.__password = password
    self.__nominal = float(nominal)
    self.tingkat_vip = int(tingkat_vip)
    self.riwayat = list(riwayat) if riwayat is not None else []

  def verifikasi_pin(self, input_pin: str) -> bool:
    return input_pin == self.__password

  def get_nominal(self, input_pin: str) -> float:
    if not self.verifikasi_pin(input_pin):
      raise PermissionError("Akses Gagal! Password Salah!")
    return self.__nominal

  def get_password(self) -> str:
    return self.__password

  def set_nominal(self, nilai_baru: float) -> None:
    self.__nominal = float(nilai_baru)

  def tambah_riwayat(self, jenis: str, jumlah: float) -> None:
    tanggal_hari_ini = datetime.now().strftime("%d-%m-%Y %H:%M:%S")
    catatan = (
        f"[{tanggal_hari_ini}] {jenis} Rp.{jumlah:,} | Sisa Saldo:"
        f" Rp.{self.__nominal:,}"
    )
    self.riwayat.append(catatan)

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
      raise PermissionError("Akses Gagal! Password Salah!")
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
      raise PermissionError("Akses Gagal! Password Salah!")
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
      raise PermissionError("Akses Gagal! Password Salah!")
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
      raise PermissionError("Akses Gagal! Password Salah!")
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


def dict_ke_objek(raw: dict) -> AkunBank:
  level_vip = int(raw.get("level_vip", 0))
  riwayat = list(raw.get("riwayat", []))
  if level_vip > 0:
    return AkunVip(
        nama=raw["nama"],
        rekening=raw["rekening"],
        password=raw["password"],
        nominal=raw["saldo"],
        tingkat_vip=level_vip,
        riwayat=riwayat,
    )
  return AkunBank(
      nama=raw["nama"],
      rekening=raw["rekening"],
      password=raw["password"],
      nominal=raw["saldo"],
      tingkat_vip=0,
      riwayat=riwayat,
  )


def sinkron_objek_ke_dict(raw: dict, objek: AkunBank) -> None:
  raw["saldo"] = objek.get_nominal(objek.get_password())
  raw["riwayat"] = objek.riwayat


def cari_akun(data: list[dict], rekening: str) -> tuple[int, dict]:
  for idx, akun in enumerate(data):
    if akun.get("rekening") == rekening:
      return idx, akun
  raise HTTPException(
      status_code=404, detail=f"Rekening '{rekening}' tidak ditemukan"
  )


# ==========================================
# 3. SCHEMA PYDANTIC & ENDPOINT REST API
# ==========================================
class BuatAkunRequest(BaseModel):
  nama: str
  rekening: str
  password: str
  setoran_awal: float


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
  if req.setoran_awal <= 0 or req.setoran_awal > BATAS_MAKSIMAL:
    raise HTTPException(
        status_code=400, detail="Nominal setoran awal tidak valid"
    )

  data = muat_database()
  if any(a.get("rekening") == req.rekening for a in data):
    raise HTTPException(
        status_code=400, detail="Nomor rekening sudah terdaftar"
    )

  nama_vip, level_vip = tentukan_status_vip(req.setoran_awal)
  tgl_awal = datetime.now().strftime("%d-%m-%Y %H:%M:%S")
  akun_baru = {
      "nama": req.nama,
      "rekening": req.rekening,
      "password": req.password,
      "saldo": float(req.setoran_awal),
      "vip": nama_vip,
      "level_vip": level_vip,
      "riwayat": [
          f"[{tgl_awal}] Setor Awal Rp.{req.setoran_awal:,} | Sisa Saldo:"
          f" Rp.{req.setoran_awal:,}"
      ],
  }
  data.append(akun_baru)
  simpan_database(data)

  return {
      "pesan": f"Akun atas nama {req.nama} berhasil dibuat",
      "rekening": req.rekening,
      "vip": nama_vip,
      "saldo": float(req.setoran_awal),
  }


@app.post("/akun/{rekening}/info")
def info_akun(rekening: str, req: PinRequest):
  data = muat_database()
  _, raw = cari_akun(data, rekening)
  obj = dict_ke_objek(raw)
  try:
    saldo = obj.get_nominal(req.pin)
  except PermissionError as e:
    raise HTTPException(status_code=401, detail=str(e))

  return {
      "nama": obj.nama,
      "rekening": obj.rekening,
      "vip": raw.get("vip", "Reguler"),
      "saldo": saldo,
  }


@app.post("/akun/{rekening}/deposit")
def deposit_akun(rekening: str, req: NominalRequest):
  data = muat_database()
  _, raw = cari_akun(data, rekening)
  obj = dict_ke_objek(raw)

  try:
    if isinstance(obj, AkunVip):
      pesan = obj.vip_deposit(req.pin, req.jumlah)
    else:
      pesan = obj.deposit_nominal(req.pin, req.jumlah)
    sinkron_objek_ke_dict(raw, obj)
  except PermissionError as e:
    raise HTTPException(status_code=401, detail=str(e))
  except ValueError as e:
    raise HTTPException(status_code=400, detail=str(e))

  simpan_database(data)
  return {
      "pesan": pesan,
      "rekening": obj.rekening,
      "saldo": obj.get_nominal(req.pin),
  }


@app.post("/akun/{rekening}/tarik")
def tarik_akun(rekening: str, req: NominalRequest):
  data = muat_database()
  _, raw = cari_akun(data, rekening)
  obj = dict_ke_objek(raw)

  try:
    pesan = obj.tarik_nominal(req.pin, req.jumlah)
    sinkron_objek_ke_dict(raw, obj)
  except PermissionError as e:
    raise HTTPException(status_code=401, detail=str(e))
  except ValueError as e:
    raise HTTPException(status_code=400, detail=str(e))

  simpan_database(data)
  return {
      "pesan": pesan,
      "rekening": obj.rekening,
      "saldo": obj.get_nominal(req.pin),
  }


@app.post("/transfer")
def transfer_dana(req: TransferRequest):
  data = muat_database()
  _, raw_asal = cari_akun(data, req.rekening_asal)
  _, raw_tujuan = cari_akun(data, req.rekening_tujuan)

  obj_asal = dict_ke_objek(raw_asal)
  obj_tujuan = dict_ke_objek(raw_tujuan)

  try:
    pesan = obj_asal.transfer_nominal(req.pin, req.jumlah, obj_tujuan)
    sinkron_objek_ke_dict(raw_asal, obj_asal)
    sinkron_objek_ke_dict(raw_tujuan, obj_tujuan)
  except PermissionError as e:
    raise HTTPException(status_code=401, detail=str(e))
  except ValueError as e:
    raise HTTPException(status_code=400, detail=str(e))

  simpan_database(data)
  return {
      "pesan": pesan,
      "rekening_asal": obj_asal.rekening,
      "saldo_asal": obj_asal.get_nominal(req.pin),
      "rekening_tujuan": obj_tujuan.rekening,
  }


@app.post("/akun/{rekening}/riwayat")
def riwayat_akun(rekening: str, req: PinRequest):
  data = muat_database()
  _, raw = cari_akun(data, rekening)
  obj = dict_ke_objek(raw)
  try:
    obj.get_nominal(req.pin)
  except PermissionError as e:
    raise HTTPException(status_code=401, detail=str(e))

  return {
      "rekening": obj.rekening,
      "riwayat": obj.riwayat,
  }