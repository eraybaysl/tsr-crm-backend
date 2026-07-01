import sqlite3
import os
import uuid
import datetime

DB_NAME = "local_database.db"

def get_connection():
    conn = sqlite3.connect(DB_NAME)
    # Satırları dictionary (dict) gibi kullanmak için
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Veritabanı tablolarını oluşturur (Yoksa)."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # 1. Klasörler
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS folders (
        id TEXT PRIMARY KEY,
        folder_id TEXT NOT NULL UNIQUE,
        folder_name TEXT,
        created_at TEXT NOT NULL DEFAULT (datetime('now', 'utc')),
        last_synced_at TEXT
    )
    """)
    
    # 2. İlanlar
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS apartments (
        id TEXT PRIMARY KEY,
        folder_id TEXT NOT NULL,
        ilan_adi TEXT NOT NULL,
        konum TEXT,
        fiyat TEXT,
        oda_sayisi TEXT,
        metrekare TEXT,
        durum TEXT,
        tip TEXT,
        ekstra_ozellikler TEXT,
        source_folder_id TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT (datetime('now', 'utc')),
        updated_at TEXT NOT NULL DEFAULT (datetime('now', 'utc')),
        FOREIGN KEY (folder_id) REFERENCES folders (id) ON DELETE CASCADE,
        UNIQUE (folder_id, source_folder_id)
    )
    """)
    
    conn.commit()
    conn.close()

# Modül yüklendiğinde tabloları hazırla
init_db()


def get_all_folders() -> list:
    """Tüm root klasörleri getirir."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM folders ORDER BY created_at DESC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def add_folder(folder_id: str, folder_name: str = "Yeni Klasör"):
    """Yeni bir Drive klasörü ekler veya günceller (Upsert)."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        query = """
        INSERT INTO folders (id, folder_id, folder_name) 
        VALUES (?, ?, ?)
        ON CONFLICT(folder_id) DO UPDATE SET folder_name = excluded.folder_name
        """
        cursor.execute(query, (str(uuid.uuid4()), folder_id, folder_name))
        conn.commit()
    except Exception as e:
        print(f"add_folder Hatası: {e}")
    conn.close()
    return {"status": "success"}


def delete_folder(db_id: str):
    """Veritabanı ID'sine göre klasörü siler."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM folders WHERE id = ?", (db_id,))
    conn.commit()
    conn.close()
    return {"status": "success"}


def upsert_apartments(db_folder_id: str, apartments_data: list):
    """
    Belirli bir root klasöre ait ilanları ekler veya günceller.
    apartments_data: list of dicts
    """
    if not apartments_data:
        return []

    conn = get_connection()
    cursor = conn.cursor()
    
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    # Gelen paketteki source_folder_id'leri topla (Silinmeyenleri korumak için)
    incoming_source_ids = [apt.get("source_folder_id") for apt in apartments_data if apt.get("source_folder_id")]

    for apt in apartments_data:
        apt_id = str(uuid.uuid4())
        
        query = """
        INSERT INTO apartments (
            id, folder_id, ilan_adi, konum, fiyat, oda_sayisi, metrekare, durum, tip, ekstra_ozellikler, source_folder_id
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(folder_id, source_folder_id) DO UPDATE SET
            ilan_adi = excluded.ilan_adi,
            konum = excluded.konum,
            fiyat = excluded.fiyat,
            oda_sayisi = excluded.oda_sayisi,
            metrekare = excluded.metrekare,
            durum = excluded.durum,
            tip = excluded.tip,
            ekstra_ozellikler = excluded.ekstra_ozellikler,
            updated_at = ?
        """
        values = (
            apt_id,
            db_folder_id,
            apt.get("ilan_adi", ""),
            apt.get("konum", ""),
            apt.get("fiyat", ""),
            apt.get("oda_sayisi", ""),
            apt.get("metrekare", ""),
            apt.get("durum", ""),
            apt.get("tip", "Konut"),
            apt.get("ekstra_ozellikler", ""),
            apt.get("source_folder_id", ""),
            now
        )
        cursor.execute(query, values)

    # --- OTOMATİK SİLME (PURGE) ---
    if incoming_source_ids:
        placeholders = ', '.join(['?'] * len(incoming_source_ids))
        query_delete = f"""
        DELETE FROM apartments 
        WHERE folder_id = ? AND source_folder_id NOT IN ({placeholders})
        """
        cursor.execute(query_delete, [db_folder_id] + incoming_source_ids)

    # Root klasörün last_synced_at değerini güncelle
    cursor.execute("UPDATE folders SET last_synced_at = ? WHERE id = ?", (now, db_folder_id))
    
    conn.commit()
    conn.close()
    return {"status": "success"}


def get_apartments() -> list:
    """Tüm ilanları UI'da göstermek için getirir (Nested folders yapısı ile)."""
    conn = get_connection()
    cursor = conn.cursor()
    query = """
    SELECT a.*, f.folder_name 
    FROM apartments a
    LEFT JOIN folders f ON a.folder_id = f.id
    ORDER BY a.created_at DESC
    """
    cursor.execute(query)
    rows = cursor.fetchall()
    conn.close()

    result = []
    for row in rows:
        d = dict(row)
        # frontend "folders.folder_name" şeklinde beklediği için nested yapı kuruyoruz
        folder_name = d.pop("folder_name")
        d["folders"] = {"folder_name": folder_name} if folder_name else None
        result.append(d)

    return result
