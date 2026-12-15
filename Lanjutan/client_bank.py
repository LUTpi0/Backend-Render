import os
import requests


def clear_terminal() -> None:
  os.system("cls" if os.name == "nt" else "clear")


def kirim_request(method: str, url: str, payload: dict | None = None) -> None:
  try:
    res = requests.request(method, url, json=payload, timeout=10)
    try:
      data = res.json()
    except ValueError:
      data = res.text

    print(f"\n[HTTP {res.status_code}]")
    if isinstance(data, dict):
      for k, v in data.items():
        if isinstance(v, list):
          print(f"{k}:")
          for i, item in enumerate(v, 1):
            print(f"  {i}. {item}")
        else:
          print(f"{k}: {v}")
    else:
      print(data)
  except requests.RequestException as e:
    print(f"\n[Error Koneksi] Gagal terhubung ke server API: {e}")


def menu_akun(base_url: str, rekening: str, pin: str) -> None:
  while True:
    clear_terminal()
    print("=================================")
    print(f"   CLIENT BANK | REK: {rekening}")
    print("=================================")
    print("1. Cek Info & Saldo")
    print("2. Deposit")
    print("3. Tarik Tunai")
    print("4. Transfer")
    print("5. Riwayat Transaksi")
    print("6. Ganti Akun / Kembali")

    pilih = input("\nPilih menu (1-6): ").strip()

    if pilih == "1":
      kirim_request(
          "POST", f"{base_url}/akun/{rekening}/info", {"pin": pin}
      )
      input("\nTekan Enter...")

    elif pilih == "2":
      try:
        jumlah = float(input("Jumlah deposit: Rp "))
      except ValueError:
        print("\n[Error] Nominal harus angka!")
        input("\nTekan Enter...")
        continue
      kirim_request(
          "POST",
          f"{base_url}/akun/{rekening}/deposit",
          {"pin": pin, "jumlah": jumlah},
      )
      input("\nTekan Enter...")

    elif pilih == "3":
      try:
        jumlah = float(input("Jumlah tarik: Rp "))
      except ValueError:
        print("\n[Error] Nominal harus angka!")
        input("\nTekan Enter...")
        continue
      kirim_request(
          "POST",
          f"{base_url}/akun/{rekening}/tarik",
          {"pin": pin, "jumlah": jumlah},
      )
      input("\nTekan Enter...")

    elif pilih == "4":
      tujuan = input("Rekening tujuan: ").strip()
      try:
        jumlah = float(input("Jumlah transfer: Rp "))
      except ValueError:
        print("\n[Error] Nominal harus angka!")
        input("\nTekan Enter...")
        continue
      kirim_request(
          "POST",
          f"{base_url}/transfer",
          {
              "rekening_asal": rekening,
              "rekening_tujuan": tujuan,
              "pin": pin,
              "jumlah": jumlah,
          },
      )
      input("\nTekan Enter...")

    elif pilih == "5":
      kirim_request(
          "POST", f"{base_url}/akun/{rekening}/riwayat", {"pin": pin}
      )
      input("\nTekan Enter...")

    elif pilih == "6":
      break
    else:
      input("\nPilihan tidak valid! Tekan Enter...")


def main() -> None:
  clear_terminal()
  print("=================================")
  print("     KONFIGURASI KONEKSI API     ")
  print("=================================")
  print("Contoh lokal PC : http://127.0.0.1:8000")
  print("Contoh via Wi-Fi: http://192.168.1.10:8000")
  base_url = input("Masukkan URL API [default: http://127.0.0.1:8000]: ").strip()
  if not base_url:
    base_url = "http://127.0.0.1:8000"
  base_url = base_url.rstrip("/")

  while True:
    clear_terminal()
    print("=================================")
    print("       CLIENT BANK OOP API       ")
    print(f"Server: {base_url}")
    print("=================================")
    print("1. Cek Status Server")
    print("2. Buat Akun Baru")
    print("3. Masuk ke Akun")
    print("4. Keluar")

    pilih = input("\nPilih menu (1-4): ").strip()

    if pilih == "1":
      kirim_request("GET", f"{base_url}/")
      input("\nTekan Enter...")

    elif pilih == "2":
      nama = input("Nama lengkap  : ").strip()
      rek = input("Nomor rekening: ").strip()
      pw = input("PIN / Password: ").strip()
      try:
        depo = float(input("Setoran awal  : Rp "))
      except ValueError:
        print("\n[Error] Setoran awal harus angka!")
        input("\nTekan Enter...")
        continue
      kirim_request(
          "POST",
          f"{base_url}/akun",
          {
              "nama": nama,
              "rekening": rek,
              "password": pw,
              "setoran_awal": depo,
          },
      )
      input("\nTekan Enter...")

    elif pilih == "3":
      rek = input("Nomor rekening: ").strip()
      pw = input("PIN / Password: ").strip()
      menu_akun(base_url, rek, pw)

    elif pilih == "4":
      break
    else:
      input("\nPilihan tidak valid! Tekan Enter...")


if __name__ == "__main__":
  main()