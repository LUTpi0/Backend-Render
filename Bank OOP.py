import os
import json

# ==========================================
# 1. SETUP LOKASI DATABASE & CLEAR TERMINAL
# ==========================================
FOLDER_UTAMA = os.path.dirname(os.path.abspath(__file__))
FILE_DATABASE = os.path.join(FOLDER_UTAMA, "database_bank_nasabah.json")

def clear_terminal():
    """Fungsi untuk membersihkan layar terminal (Multi-platform)."""
    os.system('cls' if os.name == 'nt' else 'clear')

def muat_database():
    """Fungsi untuk membaca data dari file JSON dengan aman."""
    if os.path.exists(FILE_DATABASE):
        with open(FILE_DATABASE, "r") as file:
            try:
                return json.load(file)
            except json.JSONDecodeError:
                return []
    return []

def simpan_database(data_nasabah):
    """Fungsi untuk menyimpan daftar nasabah ke file JSON."""
    with open(FILE_DATABASE, "w") as file:
        json.dump(data_nasabah, file, indent=4)

class AkunBank:
    """Class dasar untuk merepresentasikan rekening nasabah."""
    def __init__(self, nama, rekening, password, nominal, tingkat_vip):
        self.nama = nama
        self.rekening = rekening
        self.__password = password     # Enkapsulasi PIN
        self.__nominal = nominal       # Enkapsulasi Saldo
        self.tingkat_vip = tingkat_vip

    def get_nominal(self, input_pin):
        if input_pin == self.__password:
            return self.__nominal
        else:
            return "Akses Gagal! Password Salah!"
        
    def get_password(self):
        return self.__password
    
    def set_nominal(self, nilai_baru):
        self.__nominal = nilai_baru
        
    def tarik_nominal(self, input_pin, jumlah_tarik):
        if input_pin != self.__password:
            return "Akses Gagal! Password Salah!"
        
        # Perisai 1: Cek angka positif
        if jumlah_tarik <= 0:
            return "[Peringatan] Nominal penarikan harus lebih besar dari Rp 0!"
        
        # Perisai 2: Batas Maksimal Transaksi (1.000 Triliun)
        BATAS_MAKSIMAL = 1_000_000_000_000_000
        if jumlah_tarik > BATAS_MAKSIMAL:
            return "[Peringatan] Melebihi batas maksimal penarikan bank (Maks: Rp 1.000 Triliun)!"
        
        # Perisai 3: Cek kecukupan saldo
        if self.__nominal < jumlah_tarik:
            return "Nominal Uang Tidak Cukup!"
        
        self.__nominal -= jumlah_tarik
        return f"Berhasil Ditarik Rp.{jumlah_tarik:,}. Nominal Yang Tersisa Rp.{self.__nominal:,}!"
    
    def deposit_nominal(self, input_pin, jumlah_deposit):
        if input_pin != self.__password:
            return "Akses Gagal! Password Salah!"
        
        # Perisai 1: Cek angka positif
        if jumlah_deposit <= 0:
            return "[Peringatan] Nominal deposit harus lebih besar dari Rp 0!"
        
        # Perisai 2: Batas Maksimal Transaksi (1.000 Triliun)
        BATAS_MAKSIMAL = 1_000_000_000_000_000
        if jumlah_deposit > BATAS_MAKSIMAL:
            return "[Peringatan] Melebihi batas maksimal deposit bank (Maks: Rp 1.000 Triliun)!"
        
        self.__nominal += jumlah_deposit
        return f"Berhasil Deposit Rp.{jumlah_deposit:,}. Nominal Yang Sekarang Rp.{self.__nominal:,}!"


class AkunVip(AkunBank):
    """Inheritance untuk nasabah VIP dengan bonus cashback deposit."""
    def vip_deposit(self, input_pin, jumlah_deposit):
        if input_pin != self.get_password():
            return "Akses Gagal! Password Salah!"
        
        # Perisai 1: Cek angka positif
        if jumlah_deposit <= 0:
            return "[Peringatan] Nominal deposit harus lebih besar dari Rp 0!"
        
        # Perisai 2: Batas Maksimal Transaksi (1.000 Triliun)
        BATAS_MAKSIMAL = 1_000_000_000_000_000
        if jumlah_deposit > BATAS_MAKSIMAL:
            return "[Peringatan] Melebihi batas maksimal deposit bank (Maks: Rp 1.000 Triliun)!"
        
        persen_cashback = 0.05 * self.tingkat_vip
        bonus = jumlah_deposit * persen_cashback
        total_deposit = bonus + jumlah_deposit
        
        saldo_saat_ini = self.get_nominal(input_pin)
        saldo_baru = total_deposit + saldo_saat_ini
        self.set_nominal(saldo_baru)
        
        return f"Berhasil Deposit Rp.{jumlah_deposit:,}, Serta Bonus Rp.{round(bonus,1):,} Karena Anda VIP-{self.tingkat_vip}.\nTotal Deposit Menjadi Rp.{saldo_baru:,}."


class BankSystem:
    def __init__(self):
        self.daftar_nasabah = muat_database()

    def tentukan_status_vip(self, deposit_awal):
        """Menentukan tier VIP otomatis berdasarkan besaran deposit pertama."""
        if deposit_awal < 5000000:
            return "Reguler", 0
        elif 5000000 <= deposit_awal < 10000000:
            return "VIP 1", 1
        elif 10000000 <= deposit_awal < 15000000:
            return "VIP 2", 2
        else:
            return "VIP 3", 3

    def buat_akun(self):
        """Fitur untuk mendaftarkan akun baru dengan validasi ketat."""
        clear_terminal()
        print("=================================")
        print("      MENU PEMBUATAN AKUN        ")
        print("=================================")
        
        nama = input("Masukkan Nama Lengkap   : ")
        no_rek = input("Buat Nomor Rekening     : ")
        password = input("Buat PIN / Password     : ")
        
        try:
            depo_awal = float(input("Setoran Deposit Pertama : Rp "))
            if depo_awal <= 0:
                print("\n[Error] Setoran awal minimal harus di atas Rp 0!")
                input("Tekan Enter untuk kembali...")
                return
            
            # Batasan maksimal setoran awal juga
            if depo_awal > 1_000_000_000_000_000:
                print("\n[Error] Setoran awal melewati batas maksimal bank (1.000 Triliun)!")
                input("Tekan Enter untuk kembali...")
                return
                
        except ValueError:
            print("\n[Error] Nominal saldo harus berupa angka!")
            input("Tekan Enter untuk kembali...")
            return

        nama_vip, level_vip = self.tentukan_status_vip(depo_awal)

        akun_baru = {
            "nama": nama,
            "rekening": no_rek,
            "password": password,
            "saldo": depo_awal,
            "vip": nama_vip,
            "level_vip": level_vip
        }

        self.daftar_nasabah.append(akun_baru)
        simpan_database(self.daftar_nasabah)

        print(f"\n[Sukses] Akun atas nama {nama} berhasil dibuat!")
        print(f"Tier Akun Anda : {nama_vip}")
        print(f"Saldo Awal     : Rp {depo_awal:,.0f}")
        input("\nTekan Enter untuk kembali ke menu utama...")

    def login_akun(self):
        """Fitur login untuk mengakses akun berdasarkan nomor rekening & PIN."""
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
            if akun_ditemukan["level_vip"] > 0:
                objek_user = AkunVip(
                    akun_ditemukan["nama"],
                    akun_ditemukan["rekening"],
                    akun_ditemukan["password"],
                    akun_ditemukan["saldo"],
                    akun_ditemukan["level_vip"]
                )
            else:
                objek_user = AkunBank(
                    akun_ditemukan["nama"],
                    akun_ditemukan["rekening"],
                    akun_ditemukan["password"],
                    akun_ditemukan["saldo"],
                    0
                )

            self.menu_dalam_akun(objek_user, akun_ditemukan)
        else:
            print("\n[Error] Nomor rekening atau Password salah!")
            input("Tekan Enter untuk kembali ke menu utama...")

    def update_database_objek(self, objek_user):
        """Sinkronisasi saldo terbaru dari objek OOP kembali ke file JSON."""
        for akun in self.daftar_nasabah:
            if akun["rekening"] == objek_user.rekening:
                akun["saldo"] = objek_user.get_nominal(objek_user.get_password())
                break
        simpan_database(self.daftar_nasabah)

    def menu_dalam_akun(self, objek_user, data_mentah):
        """Sub-menu transaksi setelah user berhasil login menggunakan OOP."""
        while True:
            clear_terminal()
            saldo_terkini = objek_user.get_nominal(objek_user.get_password())
            
            print(f"=================================")
            print(f"   DASHBOARD AKUN : {objek_user.nama.upper()}")
            print(f"=================================")
            print(f"Nomor Rekening : {objek_user.rekening}")
            print(f"Status Tier    : {data_mentah['vip']}")
            print(f"Saldo Saat Ini : Rp {saldo_terkini:,.0f}")
            print("---------------------------------")
            print("1. Cek Informasi Akun")
            print("2. Setor Tunai (Deposit)")
            print("3. Tarik Tunai")
            print("4. Logout / Kembali ke Menu Utama")

            pilihan = input("\nPilih menu (1-4): ")

            if pilihan == "1":
                print(f"\nNama Pemilik : {objek_user.nama}")
                print(f"No Rekening  : {objek_user.rekening}")
                print(f"Level VIP    : {data_mentah['vip']}")
                print(f"Total Saldo  : Rp {saldo_terkini:,.0f}")
                input("\nTekan Enter untuk kembali...")
                
            elif pilihan == "2":
                try:
                    jumlah = float(input("\nMasukkan jumlah deposit: Rp "))
                except ValueError:
                    print("\n[Error] Masukkan nominal angka yang valid!")
                    input("\nTekan Enter untuk kembali...")
                    continue
                
                PIN = input("Konfirmasi PIN: ")
                
                if isinstance(objek_user, AkunVip):
                    pesan = objek_user.vip_deposit(PIN, jumlah)
                else:
                    pesan = objek_user.deposit_nominal(PIN, jumlah)
                
                print(f"\n{pesan}")
                self.update_database_objek(objek_user)
                input("\nTekan Enter untuk kembali...")
                
            elif pilihan == "3":
                try:
                    jumlah = float(input("\nMasukkan jumlah penarikan: Rp "))
                except ValueError:
                    print("\n[Error] Masukkan nominal angka yang valid!")
                    input("\nTekan Enter untuk kembali...")
                    continue
                
                PIN = input("Konfirmasi PIN: ")
                
                pesan = objek_user.tarik_nominal(PIN, jumlah)
                print(f"\n{pesan}")
                self.update_database_objek(objek_user)
                input("\nTekan Enter untuk kembali...")
                
            elif pilihan == "4":
                print("\nBerhasil Logout dari akun.")
                input("Tekan Enter untuk kembali ke menu utama...")
                break
            else:
                input("\nPilihan tidak valid! Tekan Enter untuk mengulang...")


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
        
        pilihan = input("\nPilih menu (1-3): ")

        if pilihan == "1":
            bank.buat_akun()
        elif pilihan == "2":
            bank.login_akun()
        elif pilihan == "3":
            clear_terminal()
            print("Terima kasih telah menggunakan aplikasi Bank OOP!")
            break
        else:
            input("\nPilihan tidak valid! Tekan Enter untuk mengulang...")


if __name__ == "__main__":
    main()