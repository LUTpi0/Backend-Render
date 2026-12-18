import json
import os
import sqlite3

FOLDER_UTAMA = os.path.dirname(os.path.abspath(__file__))
FILE_JSON = os.path.join(FOLDER_UTAMA, "database_bank_nasabah.json")
FILE_DB = os.path.join(FOLDER_UTAMA, "database_bank_nasabah.db")


def migrasi() -> None:
  if not os.path.exists(FILE_JSON):
    print("File database_bank_nasabah.json tidak ditemukan.")
    return

  with open(FILE_JSON, "r", encoding="utf-8") as f:
    data = json.load(f)

  if not isinstance(data, list):
    print("Format JSON tidak valid (harus berupa list).")
    return

  conn = sqlite3.connect(FILE_DB)
  conn.execute("PRAGMA foreign_keys = ON")

  with conn:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS nasabah (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            rekening TEXT UNIQUE NOT NULL,
            nama TEXT NOT NULL,
            password TEXT NOT NULL,
            saldo REAL NOT NULL,
            vip TEXT NOT NULL,
            level_vip INTEGER NOT NULL DEFAULT 0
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

    jumlah_masuk = 0
    for akun in data:
      rekening = str(akun["rekening"])
      ada = conn.execute(
          "SELECT id FROM nasabah WHERE rekening = ?", (rekening,)
      ).fetchone()
      if ada:
        print(f"Lewati rekening {rekening} ({akun.get('nama')}) karena sudah ada di DB.")
        continue

      cur = conn.execute(
          """
          INSERT INTO nasabah (rekening, nama, password, saldo, vip, level_vip)
          VALUES (?, ?, ?, ?, ?, ?)
          """,
          (
              rekening,
              str(akun["nama"]),
              str(akun["password"]),
              float(akun["saldo"]),
              str(akun.get("vip", "Reguler")),
              int(akun.get("level_vip", 0)),
          ),
      )
      nasabah_id = cur.lastrowid

      for catatan in akun.get("riwayat", []):
        conn.execute(
            "INSERT INTO riwayat_transaksi (nasabah_id, catatan) VALUES (?, ?)",
            (nasabah_id, str(catatan)),
        )
      jumlah_masuk += 1

  conn.close()
  print(f"Migrasi selesai. Akun baru masuk: {jumlah_masuk}")

if __name__ == "__main__":
  migrasi()