class akun:
    def __init__(self, nama, password,nominal):
        self.nama = nama
        self.__password = password
        self.__nominal = nominal
    def get_nominal(self, input_pin):
        if input_pin == self.__password:
            return self.__nominal
        else:
            return ("Akses Gagal! Password Salah!")
    def get_password(self):
        return self.__password
    def set_nominal(self, nilai_baru):
        self.__nominal = nilai_baru
    def tarik_nominal(self, input_pin, jumlah_tarik):
        if input_pin != self.__password:
            return ("Akses Gagal! Password Salah!")
        if self.__nominal < jumlah_tarik:
            return ("Nominal Uang Tidak Cukup!")
        self.__nominal -= jumlah_tarik
        return (f"Berhasil Ditarik Rp.{jumlah_tarik:,}. Nominal Yang Tersisa Rp.{self.__nominal:,}!")
    def deposit_nominal(self, input_pin, jumlah_deposit):
        if input_pin != self.__password:
            return ("Akses Gagal! Password Salah!")
        self.__nominal += jumlah_deposit
        return (f"Berhasil Deposit Rp.{jumlah_deposit:,}. Nominal Yang Sekarang Rp.{self.__nominal:,}!")

class akun_vip(akun):
    def __init__(self, nama, password, nominal, tingkat_vip):
        super().__init__(nama, password, nominal)
        self.__tingkat_vip = tingkat_vip
    def vip_deposit(self, input_pin, jumlah_deposit):
        if input_pin != self.get_password():
            return ("Akses Gagal! Password Salah!")
        persen_cashback = 0.05 * self.__tingkat_vip
        bonus = jumlah_deposit * persen_cashback
        total_deposit = bonus + jumlah_deposit
        saldo_baru = total_deposit + self.get_nominal(input_pin)
        self.set_nominal(saldo_baru)
        return (f"Berhasil Deposit Rp.{jumlah_deposit:,}, Serta Bonus Rp.{round(bonus,1):,} Karena Anda VIP-{self.__tingkat_vip}.\nTotal Deposit Menjadi Rp.{saldo_baru:,}.")
        
id = akun_vip("Adrian", "8989", 20000000, 3)
while True:
    print("=== Bank Sederhana ===")
    print("1. Lihat Nominal Uang")
    print("2. Tarik Uang")
    print("3. Deposit Uang")
    print("4. Keluar")
    print("="*24)
    pilih = input("Masukkan Pilihan : ")
    print("="*24)
    if pilih in ["1", "2", "3"]:
        input_pin = input("Masukkan Password : ")
        if pilih == "1":
            print(id.get_nominal(input_pin))
        elif pilih == "2":
            while True:
                try:
                    jumlah_tarik = float(input("Masukkan Jumlah Tarik : "))
                    print(id.tarik_nominal(input_pin, jumlah_tarik))
                    break
                except ValueError:
                    print("Masukkan Jumlah Tarik Uang Dengan Benar!")
                    continue
        elif pilih == "3":
            while True:
                try:
                    jumlah_deposit = float(input("Masukkan Jumlah Deposit : "))
                    if isinstance(id, akun_vip):
                        print(id.vip_deposit(input_pin, jumlah_deposit))
                    else:
                        print(id.deposit_nominal(input_pin, jumlah_deposit))
                    break
                except ValueError:
                    print("Masukkan Jumlah Deposit Uang Dengan Benar!")
    elif pilih == "4":
        break
    else:
        print("Pilihan Tidak Valid")
    input("Tekan Enter Untuk Lanjut.......")