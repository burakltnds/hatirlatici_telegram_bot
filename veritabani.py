import sqlite3

def veritabani_kur():
    conn = sqlite3.connect("hatirlaticilar.db")
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS hatirlaticilar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER,
            tur TEXT,
            gun TEXT,
            saat TEXT,
            job_name TEXT,
            tekrarli INTEGER DEFAULT 0
        )
    """)
    conn.commit()
    conn.close()

def hatirlatici_kaydet(chat_id, tur, gun, saat, job_name, tekrarli=0):
    conn = sqlite3.connect("hatirlaticilar.db")
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO hatirlaticilar (chat_id, tur, gun, saat, job_name, tekrarli)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (chat_id, tur, gun, saat, job_name, 1 if tekrarli else 0))
    conn.commit()
    conn.close()

def hatirlatici_sil(job_name):
    conn = sqlite3.connect("hatirlaticilar.db")
    cursor = conn.cursor()
    cursor.execute("DELETE FROM hatirlaticilar WHERE job_name = ?", (job_name,))
    conn.commit()
    conn.close()

def tekrar_guncelle(job_name, tekrarli):
    conn = sqlite3.connect("hatirlaticilar.db")
    cursor = conn.cursor()
    cursor.execute("UPDATE hatirlaticilar SET tekrarli = ? WHERE job_name = ?", (1 if tekrarli else 0, job_name))
    conn.commit()
    conn.close()

def tum_hatirlaticilari_getir():
    conn = sqlite3.connect("hatirlaticilar.db")
    cursor = conn.cursor()
    cursor.execute("SELECT chat_id, tur, gun, saat, job_name, tekrarli FROM hatirlaticilar")
    veriler = cursor.fetchall()
    conn.close()
    return veriler