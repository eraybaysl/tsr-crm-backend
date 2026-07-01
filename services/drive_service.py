import os
import re
import io
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload
from google.oauth2 import service_account

SCOPES = ['https://www.googleapis.com/auth/drive.readonly']
CREDENTIALS_FILE = 'credentials.json'

# Sadece bilgi içeren metin/dosya formatları — görseller dahil edilmiyor
TEXT_MIMES = {
    'application/pdf',
    'text/plain',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document',  # .docx
    'application/msword',  # .doc
}

# Google Docs → düz metin olarak export edilebilir
GOOGLE_DOC_MIME = 'application/vnd.google-apps.document'
FOLDER_MIME = 'application/vnd.google-apps.folder'


def get_drive_service():
    creds = service_account.Credentials.from_service_account_file(
        CREDENTIALS_FILE, scopes=SCOPES)
    return build('drive', 'v3', credentials=creds)


def extract_id(link: str) -> str:
    match = re.search(r'/folders/([a-zA-Z0-9-_]+)', link)
    if match:
        return match.group(1)
    match = re.search(r'id=([a-zA-Z0-9-_]+)', link)
    if match:
        return match.group(1)
    if re.match(r'^[a-zA-Z0-9-_]{20,}$', link.strip()):
        return link.strip()
    raise ValueError("Geçerli bir Google Drive linki giriniz.")


def list_apartment_folders(service, folder_id: str, folder_name: str = "Kök", parent_path: str = "", depth: int = 0, max_depth: int = 5) -> list:
    """
    Klasör yapısını tarar ve her bir 'ilan' klasörünü tespit eder.
    """
    if depth > max_depth:
        return []

    # Hiyerarşik isim oluştur
    full_path = f"{parent_path} > {folder_name}" if parent_path else folder_name
    
    apartments = []
    page_token = None
    all_items = []

    # Bu klasörün içeriğini listele (Tüm sayfalar)
    while True:
        query = f"'{folder_id}' in parents and trashed = false"
        params = {
            'q': query,
            'fields': "nextPageToken, files(id, name, mimeType)",
            'pageSize': 1000
        }
        if page_token:
            params['pageToken'] = page_token
            
        try:
            results = service.files().list(**params).execute()
            all_items.extend(results.get('files', []))
            page_token = results.get('nextPageToken')
            if not page_token:
                break
        except Exception as e:
            print(f"Drive API Hatası ({folder_name}): {e}")
            break

    docs_in_this_folder = [f for f in all_items if f['mimeType'] in TEXT_MIMES or f['mimeType'] == GOOGLE_DOC_MIME]
    sub_folders = [f for f in all_items if f['mimeType'] == FOLDER_MIME]

    # --- İLAN TESPİT MANTIĞI ---
    is_this_an_apartment = len(docs_in_this_folder) > 0
    
    if not is_this_an_apartment and sub_folders:
        # Alt klasörlerin tamamı 'junk' ise burası ilandır.
        from services.ai_service import is_junk_folder
        all_subs_junk = all(is_junk_folder(sf['name']) for sf in sub_folders)
        if all_subs_junk:
            is_this_an_apartment = True

    if not is_this_an_apartment and not sub_folders and depth > 0:
        from services.ai_service import is_junk_folder
        if not is_junk_folder(folder_name):
            is_this_an_apartment = True

    if is_this_an_apartment:
        print(f"{'  ' * depth}🏠 İlan Tespit Edildi: {full_path}")
        apartments.append({
            "folder_name": full_path,
            "source_folder_id": folder_id,
            "docs": docs_in_this_folder
        })
    
    for sub in sub_folders:
        child_apartments = list_apartment_folders(
            service, sub['id'], folder_name=sub['name'], parent_path=full_path, depth=depth + 1, max_depth=max_depth
        )
        apartments.extend(child_apartments)

    return apartments


def download_doc(service, file_id: str, mime_type: str, filename: str, download_folder: str) -> str | None:
    """Tek bir belgeyi indirir, yolunu return eder."""
    safe_name = re.sub(r'[<>:"/\\|?*]', '_', filename)
    file_path = os.path.join(download_folder, safe_name)

    try:
        if mime_type == GOOGLE_DOC_MIME:
            # Google Docs → plain text olarak export et
            request = service.files().export_media(fileId=file_id, mimeType='text/plain')
            file_path += '.txt'
        else:
            request = service.files().get_media(fileId=file_id)

        with io.FileIO(file_path, 'wb') as fh:
            downloader = MediaIoBaseDownload(fh, request)
            done = False
            while not done:
                _, done = downloader.next_chunk()

        return file_path
    except Exception as e:
        print(f"İndirme hatası ({filename}): {e}")
        return None


def download_files_from_drive(link: str, download_folder: str = "temp_downloads") -> list:
    """
    Drive klasöründeki ilan yapısını tarar.
    Her ilan için (klasör_adı, [indirilen_dosya_yolları]) tuple listesi döndürür.
    """
    os.makedirs(download_folder, exist_ok=True)
    service = get_drive_service()

    folder_id = extract_id(link)
    print(f"Klasör ID: {folder_id} taranıyor...\n")

    # Kök klasör adını bir kez çek
    root_meta = service.files().get(fileId=folder_id, fields="name").execute()
    root_name = root_meta.get('name', 'Drive Kök')

    apartments = list_apartment_folders(service, folder_id, folder_name=root_name)

    if not apartments:
        raise Exception(
            "Klasörde hiç ilan bulunamadı veya erişim izni yok. "
            "Klasörü 'emlakbotu@trdeks.iam.gserviceaccount.com' ile paylaşmayı unutmayın."
        )

    print(f"\nToplam {len(apartments)} ilan tespit edildi. Belgeler indiriliyor...")

    result = []
    for apt in apartments:
        folder_name = apt["folder_name"]
        source_folder_id = apt.get("source_folder_id", "")
        # HER İLAN İÇİN ÖZEL BİR KLASÖR (Çakışmayı önler)
        apt_download_folder = os.path.join(download_folder, source_folder_id)
        os.makedirs(apt_download_folder, exist_ok=True)
        
        downloaded_paths = []

        for doc in apt["docs"]:
            # Belgeyi kendi özel klasörüne indir
            path = download_doc(service, doc['id'], doc['mimeType'], doc['name'], apt_download_folder)
            if path:
                downloaded_paths.append(path)

        # Her ilan için klasör adı + döküman yolları
        result.append({
            "folder_name": folder_name,
            "source_folder_id": source_folder_id,
            "files": downloaded_paths
        })
        print(f"✅ {folder_name}: {len(downloaded_paths)} belge (ID: {source_folder_id})")

    return result
