import json
import os
from datetime import datetime

# ==========================================
# 1. SETUP LOKASI DATABASE & CLEAR TERMINAL
# ==========================================
FOLDER_UTAMA = os.path.dirname(os.path.abspath(__file__))
FILE_DATABASE = os.path.join(FOLDER_UTAMA, "database_bank_nasabah.json")


def clear_terminal():
  """Fungsi Untuk Membersihkan Layar Terminal (Multi-platform)."""
  os.system("cls" if os.name == "nt" else "clear")


def muat_database():
  """Fungsi Untuk Membaca Data Dari File JSON Dengan Aman."""
  if os.path.exists(FILE_DATABASE):
    with open(FILE_DATABASE, "r") as file:
      try:
        return json.load(file)
      except json.JSONDecodeError:
        return []
  return []


def simpan_database(data_nasabah):
  """Fungsi Untuk Menyimpan Daftar Nasabah Ke File JSON."""
  with open(FILE_DATABASE, "w") as file:
    json.dump(data_nasabah, file, indent=4)


# ==========================================
# 2. CLASS OOP NASABAH & BANK (DENGAN RIWAYAT)
# ==========================================
class AkunBank:
  """Class Dasar Untuk Merepresentasikan Rekening Nasabah."""

  def __init__(
      self, nama, rekening, password, nominal, tingkat_vip, riwayat=None
  ):
    self.nama = nama
    self.rekening = rekening
    self.__password = password  # Enkapsulasi PIN
    self.__nominal = nominal  # Enkapsulasi Saldo
    self.tingkat_vip = tingkat_vip
    self.riwayat = riwayat if riwayat is not None else []

  def get_nominal(self, input_pin):
    if input_pin == self.__password:
      return self.__nominal
    else:
      return "Akses Gagal! Password Salah!"

  def get_password(self):
    return self.__password

  def set_nominal(self, nilai_baru):
    self.__nominal = nilai_baru

  def tambah_riwayat(self, jenis, jumlah):
    """Fungsi Pembantu Untuk Mencatat Riwayat + Timestamp."""
    waktu_sekarang = datetime.now()
    tanggal_hari_ini = waktu_sekarang.strftime("%d-%m-%Y %H:%M:%S")
    catatan = (
        f"[{tanggal_hari_ini}] {jenis} Rp.{jumlah:,} | Sisa Saldo:"
        f" Rp.{self.__nominal:,}"
    )
    self.riwayat.append(catatan)

  def tarik_nominal(self, input_pin, jumlah_tarik):
    if input_pin != self.__password:
      return "Akses Gagal! Password Salah!"

    if jumlah_tarik <= 0:
      return "[Peringatan] Nominal Penarikan Harus Lebih Besar Dari Rp 0!"

    BATAS_MAKSIMAL = 1_000_000_000_000_000
    if jumlah_tarik > BATAS_MAKSIMAL:
      return (
          "[Peringatan] Melebihi Batas Maksimal Penarikan Bank (Maks: Rp"
          " 1.000 Triliun)!"
      )

    if self.__nominal < jumlah_tarik:
      return "Nominal Uang Tidak Cukup!"

    self.__nominal -= jumlah_tarik
    self.tambah_riwayat("Tarik Tunai", jumlah_tarik)
    return (
        f"Berhasil Ditarik Rp.{jumlah_tarik:,}. Nominal Yang Tersisa"
        f" Rp.{self.__nominal:,}!"
    )

  def deposit_nominal(self, input_pin, jumlah_deposit):
    if input_pin != self.__password:
      return "Akses Gagal! Password Salah!"

    if jumlah_deposit <= 0:
      return "[Peringatan] Nominal Deposit Harus Lebih Besar Dari Rp 0!"

    BATAS_MAKSIMAL = 1_000_000_000_000_000
    if jumlah_deposit > BATAS_MAKSIMAL:
      return (
          "[Peringatan] Melebihi Batas Maksimal Deposit Bank (Maks: Rp 1.000"
          " Triliun)!"
      )

    self.__nominal += jumlah_deposit
    self.tambah_riwayat("Setor Tunai", jumlah_deposit)
    return (
        f"Berhasil Deposit Rp.{jumlah_deposit:,}. Nominal Yang Sekarang"
        f" Rp.{self.__nominal:,}!"
    )

  def transfer_nominal(self, input_pin, jumlah, rekening_tujuan):
    if input_pin != self.__password:
      return "Akses Gagal! Password Salah!"

    if jumlah <= 0:
      return "[Peringatan] Nominal Transfer Harus Lebih Besar Dari Rp 0!"

    BATAS_MAKSIMAL = 1_000_000_000_000_000
    if jumlah > BATAS_MAKSIMAL:
      return (
          "[Peringatan] Melebihi Batas Maksimal Transfer Bank (Maks: Rp 1.000"
          " Triliun)!"
      )

    if self.__nominal < jumlah:
      return "Saldo Tidak Cukup Untuk Melakukan Transfer!"

    if self.rekening == rekening_tujuan.rekening:
      return "[Peringatan] Tidak Dapat Mentransfer Ke Rekening Sendiri!"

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
        f" {rekening_tujuan.rekening}.\nNominal Yang Sekarang"
        f" Rp.{self.__nominal:,}!"
    )


class AkunVip(AkunBank):
  """Inheritance Untuk Nasabah VIP Dengan Bonus Cashback Deposit."""

  def vip_deposit(self, input_pin, jumlah_deposit):
    if input_pin != self.get_password():
      return "Akses Gagal! Password Salah!"

    if jumlah_deposit <= 0:
      return "[Peringatan] Nominal Deposit Harus Lebih Besar Dari Rp 0!"

    BATAS_MAKSIMAL = 1_000_000_000_000_000
    if jumlah_deposit > BATAS_MAKSIMAL:
      return (
          "[Peringatan] Melebihi Batas Maksimal Deposit Bank (Maks: Rp 1.000"
          " Triliun)!"
      )

    persen_cashback = 0.05 * self.tingkat_vip
    bonus = jumlah_deposit * persen_cashback
    total_deposit = bonus + jumlah_deposit

    saldo_saat_ini = self.get_nominal(input_pin)
    saldo_baru = total_deposit + saldo_saat_ini
    self.set_nominal(saldo_baru)

    self.tambah_riwayat(
        f"Setor VIP-{self.tingkat_vip} (Bonus Rp.{round(bonus,1):,})",
        jumlah_deposit,
    )

    return (
        f"Berhasil Deposit Rp.{jumlah_deposit:,}, Serta Bonus"
        f" Rp.{round(bonus,1):,} Karena Anda VIP-{self.tingkat_vip}.\nTotal"
        f" Deposit Menjadi Rp.{saldo_baru:,}."
    )


class BankSystem:

  def __init__(self):
    self.daftar_nasabah = muat_database()

  def tentukan_status_vip(self, deposit_awal):
    if deposit_awal < 5000000:
      return "Reguler", 0
    elif 5000000 <= deposit_awal < 10000000:
      return "VIP 1", 1
    elif 10000000 <= deposit_awal < 15000000:
      return "VIP 2", 2
    else:
      return "VIP 3", 3

  def buat_akun(self):
    clear_terminal()
    print("=================================")
    print("      MENU PEMBUATAN AKUN        ")
    print("=================================")

    nama = input("Masukkan Nama Lengkap   : ")
    no_rek = input("Buat Nomor Rekening     : ")
    password = input("Buat PIN / Password     : ")

    try:
      depo_awal = float(input("Setoran Deposit Pertama : Rp "))
      if depo_awal <= 0 or depo_awal > 1_000_000_000_000_000:
        print("\n[Error] Nominal Setoran Tidak Valid!")
        input("Tekan Enter Untuk Kembali.....")
        return
    except ValueError:
      print("\n[Error] Nominal Saldo Harus Berupa Angka!")
      input("Tekan Enter Untuk Kembali.....")
      return

    nama_vip, level_vip = self.tentukan_status_vip(depo_awal)

    waktu_sekarang = datetime.now()
    tgl_awal = waktu_sekarang.strftime("%d-%m-%Y %H:%M:%S")
    riwayat_awal = [
        f"[{tgl_awal}] Setor Awal Rp.{depo_awal:,} | Sisa Saldo: Rp.{depo_awal:,}"
    ]

    akun_baru = {
        "nama": nama,
        "rekening": no_rek,
        "password": password,
        "saldo": depo_awal,
        "vip": nama_vip,
        "level_vip": level_vip,
        "riwayat": riwayat_awal,
    }

    self.daftar_nasabah.append(akun_baru)
    simpan_database(self.daftar_nasabah)

    print(f"\n[Sukses] Akun Atas Nama {nama} Berhasil Dibuat!")
    print(f"Tier Akun Anda : {nama_vip}")
    print(f"Saldo Awal     : Rp {depo_awal:,.0f}")
    input("\nTekan Enter Untuk Kembali Ke Menu Utama.....")

  def login_akun(self):
    clear_terminal()
    print("=================================")
    print("          MENU LOGIN AKUN        ")
    print("=================================")

    no_rek_input = input("Masukkan Nomor Rekening Anda : ")
    pin_input = input("Masukkan PIN / Password      : ")

    akun_ditemukan = None
    for akun in self.daftar_nasabah:
      if akun["rekening"] == no_rek_input and akun["password"] == pin_input:
        akun_ditemukan = akun
        break

    if akun_ditemukan:
      if "riwayat" not in akun_ditemukan:
        akun_ditemukan["riwayat"] = []

      if akun_ditemukan["level_vip"] > 0:
        objek_user = AkunVip(
            akun_ditemukan["nama"],
            akun_ditemukan["rekening"],
            akun_ditemukan["password"],
            akun_ditemukan["saldo"],
            akun_ditemukan["level_vip"],
            akun_ditemukan["riwayat"],
        )
      else:
        objek_user = AkunBank(
            akun_ditemukan["nama"],
            akun_ditemukan["rekening"],
            akun_ditemukan["password"],
            akun_ditemukan["saldo"],
            0,
            akun_ditemukan["riwayat"],
        )

      self.menu_dalam_akun(objek_user, akun_ditemukan)
    else:
      print("\n[Error] Nomor Rekening Atau Password Salah!")
      input("Tekan Enter Untuk Kembali Ke Menu Utama.....")

  def update_database_objek(self, objek_user):
    """Sinkronisasi Saldo Dan Riwayat Terbaru Ke Database JSON."""
    for akun in self.daftar_nasabah:
      if akun["rekening"] == objek_user.rekening:
        akun["saldo"] = objek_user.get_nominal(objek_user.get_password())
        akun["riwayat"] = objek_user.riwayat
        break
    simpan_database(self.daftar_nasabah)

  def menu_dalam_akun(self, objek_user, data_mentah):
    while True:
      clear_terminal()
      saldo_terkini = objek_user.get_nominal(objek_user.get_password())

      print("=================================")
      print(f"   DASHBOARD AKUN : {objek_user.nama.upper()}")
      print("=================================")
      print(f"Nomor Rekening : {objek_user.rekening}")
      print(f"Status Tier    : {data_mentah['vip']}")
      print(f"Saldo Saat Ini : Rp {saldo_terkini:,.0f}")
      print("---------------------------------")
      print("1. Cek Informasi Akun")
      print("2. Setor Tunai (Deposit)")
      print("3. Tarik Tunai")
      print("4. Transfer Tunai")
      print("5. Riwayat Transaksi")
      print("6. Logout / Kembali Ke Menu Utama")

      pilihan = input("\nPilih Menu (1-6): ")

      if pilihan == "1":
        print(f"\nNama Pemilik : {objek_user.nama}")
        print(f"No Rekening  : {objek_user.rekening}")
        print(f"Level VIP    : {data_mentah['vip']}")
        print(f"Total Saldo  : Rp {saldo_terkini:,.0f}")
        input("\nTekan Enter Untuk Kembali.....")

      elif pilihan == "2":
        try:
          jumlah = float(input("\nMasukkan Jumlah Deposit: Rp "))
        except ValueError:
          print("\n[Error] Masukkan Nominal Angka Yang Valid!")
          input("\nTekan Enter Untuk Kembali.....")
          continue

        PIN = input("Konfirmasi PIN: ")

        if isinstance(objek_user, AkunVip):
          pesan = objek_user.vip_deposit(PIN, jumlah)
        else:
          pesan = objek_user.deposit_nominal(PIN, jumlah)

        print(f"\n{pesan}")
        self.update_database_objek(objek_user)
        input("\nTekan Enter Untuk Kembali.....")

      elif pilihan == "3":
        try:
          jumlah = float(input("\nMasukkan Jumlah Penarikan: Rp "))
        except ValueError:
          print("\n[Error] Masukkan Nominal Angka Yang Valid!")
          input("\nTekan Enter Untuk Kembali.....")
          continue

        PIN = input("Konfirmasi PIN: ")

        pesan = objek_user.tarik_nominal(PIN, jumlah)
        print(f"\n{pesan}")
        self.update_database_objek(objek_user)
        input("\nTekan Enter Untuk Kembali.....")

      elif pilihan == "4":
        rekening_tujuan_input = input("Masukkan Rekening Tujuan: ")

        if rekening_tujuan_input == objek_user.rekening:
          print("\n[Error] Tidak Dapat Mentransfer Ke Rekening Sendiri!")
          input("\nTekan Enter Untuk Kembali.....")
          continue

        data_tujuan = None
        for akun in self.daftar_nasabah:
          if akun["rekening"] == rekening_tujuan_input:
            data_tujuan = akun
            break

        if not data_tujuan:
          print(
              f"\n[Error] Rekening Tujuan Dengan Nomor '{rekening_tujuan_input}'"
              " Tidak Ditemukan!"
          )
          input("\nTekan Enter Untuk Kembali.....")
          continue

        try:
          jumlah = float(input("Masukkan Jumlah Yang Ingin Ditransfer: Rp "))
        except ValueError:
          print("\n[Error] Masukkan Nominal Angka Yang Valid!")
          input("\nTekan Enter Untuk Kembali.....")
          continue

        PIN = input("Konfirmasi PIN: ")

        if data_tujuan["level_vip"] > 0:
          objek_tujuan = AkunVip(
              data_tujuan["nama"],
              data_tujuan["rekening"],
              data_tujuan["password"],
              data_tujuan["saldo"],
              data_tujuan["level_vip"],
              data_tujuan.get("riwayat", []),
          )
        else:
          objek_tujuan = AkunBank(
              data_tujuan["nama"],
              data_tujuan["rekening"],
              data_tujuan["password"],
              data_tujuan["saldo"],
              0,
              data_tujuan.get("riwayat", []),
          )

        pesan = objek_user.transfer_nominal(PIN, jumlah, objek_tujuan)
        print(f"\n{pesan}")

        self.update_database_objek(objek_user)
        self.update_database_objek(objek_tujuan)

        input("\nTekan Enter Untuk Kembali.....")

      elif pilihan == "5":
        clear_terminal()
        print("=================================")
        print(f"{'DAFTAR RIWAYAT':^33}")
        print("=================================")
        if not objek_user.riwayat:
          print("Belum Ada Riwayat Sama Sekali!")
        else:
          for i, catat in enumerate(objek_user.riwayat, 1):
            print(f"{i}. {catat}")
        print("---------------------------------")
        input("\nTekan Enter Untuk Kembali.....")

      elif pilihan == "6":
        print("\nBerhasil Logout Dari Akun.")
        input("Tekan Enter Untuk Kembali Ke Menu Utama.....")
        break
      else:
        input("\nPilihan Tidak Valid! Tekan Enter Untuk Mengulang.....")


# ==========================================
# 3. KODE UTAMA PROGRAM (MAIN LOOP)
# ==========================================
def main():
  bank = BankSystem()

  while True:
    clear_terminal()
    print("=================================")
    print("      SELAMAT DATANG DI BANK     ")
    print("=================================")
    print("1. Buat Akun Baru")
    print("2. Login Akun")
    print("3. Keluar Program")

    pilihan = input("\nPilih Menu (1-3): ")

    if pilihan == "1":
      bank.buat_akun()
    elif pilihan == "2":
      bank.login_akun()
    elif pilihan == "3":
      clear_terminal()
      print("Terima Kasih Telah Menggunakan Aplikasi Bank OOP!")
      break
    else:
      input("\nPilihan Tidak Valid! Tekan Enter Untuk Mengulang.....")


if __name__ == "__main__":
  main()