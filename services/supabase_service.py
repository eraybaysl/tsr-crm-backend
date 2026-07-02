import os
from supabase import create_client, Client
from dotenv import load_dotenv

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError("SUPABASE_URL veya SUPABASE_KEY .env dosyasında bulunamadı. Lütfen ekleyin.")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)


def get_all_folders() -> list:
    """Veritabanındaki tüm root klasörleri getirir."""
    response = supabase.table("emlak_folders").select("*").order("created_at", desc=True).execute()
    return response.data


def add_folder(folder_id: str, folder_name: str = "Yeni Klasör"):
    """Yeni bir Drive klasörü ekler."""
    # Aynı folder_id varsa eklemez (unique constraint)
    response = supabase.table("emlak_folders").upsert(
        {"folder_id": folder_id, "folder_name": folder_name},
        on_conflict="folder_id"
    ).execute()
    return response.data


def delete_folder(db_id: str):
    """Veritabanı ID'sine göre klasörü (ve cascade ile içindeki ilanları) siler."""
    response = supabase.table("emlak_folders").delete().eq("id", db_id).execute()
    return response.data


def upsert_apartments(db_folder_id: str, apartments_data: list):
    """
    Belirli bir root klasöre ait ilanları ekler veya günceller.
    apartments_data: list of dicts (ilan_adi, konum, fiyat, metrekare, oda_sayisi, durum, ekstra_ozellikler, source_folder_id, tip)
    """
    if not apartments_data:
        return []

    # Sadece geçerli olanları (tamamen Belirtilmemiş olmayanları) filtrele
    valid_apartments = []
    for apt in apartments_data:
        fiyat = str(apt.get('fiyat') or "")
        oda = str(apt.get('oda_sayisi') or "")
        m2 = str(apt.get('metrekare') or "")
        # Eğer üç temel özellik de boş veya Belirtilmemiş ise, bu bir dış resim klasörüdür, yoksay
        if "Belirtilmemi" in fiyat and "Belirtilmemi" in oda and "Belirtilmemi" in m2:
            continue
        valid_apartments.append(apt)

    if not valid_apartments:
        return []

    # Her bir ilana ana klasörün veritabanındaki ID'sini ekle
    payload = []
    for apt in valid_apartments:
        apt_copy = apt.copy()
        apt_copy["folder_id"] = db_folder_id
        payload.append(apt_copy)

    # on_conflict="folder_id, source_folder_id"
    # Anlamı: Aynı ana klasör içinde aynı Drive alt klasörü varsa güncelle, yoksa insert yap.
    response = supabase.table("emlak_apartments").upsert(
        payload, 
        on_conflict="folder_id, source_folder_id"
    ).execute()
    
    # Root klasörün last_synced_at değerini güncelle
    import datetime
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    supabase.table("emlak_folders").update({"last_synced_at": now}).eq("id", db_folder_id).execute()

    return response.data


def get_apartments() -> list:
    """Tüm ilanları UI'da göstermek için getirir."""
    response = supabase.table("emlak_apartments").select("*, emlak_folders(folder_name)").order("created_at", desc=True).execute()
    return response.data
