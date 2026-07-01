import os
import re
import pathlib
import json
import google.generativeai as genai

# Env'den API anahtarını al
from dotenv import load_dotenv
load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
    model = genai.GenerativeModel('gemini-2.0-flash')
else:
    model = None

try:
    from docx import Document as DocxDocument
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False

# ─────────────────────────────────────────────
# Anlamsız alt klasörler (ilan değil)
# ─────────────────────────────────────────────
JUNK_KEYWORDS = {
    'drone', 'fotoğraf', 'fotograf', 'video', 'ruhsat',
    'kat planı', 'kat plani', 'katalog', 'renders', 'render',
    'resim', 'güncel', 'guncel', 'interior', 'facilities',
    'general', 'showroom', 'furniture', 'picture', 'hamam',
    'lobi', 'masaj', 'dinlenme', 'fitness', 'havuz', 'oyun',
    'çocuk', 'yemek', 'sosyal', 'bahçe', 'çatı', 'activities',
    'kampanya bilgilendirme', 'plan', 'küçük', 'kucuk',
    'small', '3d', 'animation', 'animasyon'
}

def is_junk_folder(name: str) -> bool:
    """Klasörün bir ilan mı yoksa sadece kategori/kaynak mı olduğunu belirler."""
    n = name.lower().strip()
    # "1002 OBA" gibi kategori klasörlerini de direkt ilan olarak eklemeyelim, 
    # ama bunları context olarak kullanacağız. Bu fonksiyon 'ilan mı?' diye soruyor.
    if re.match(r'^\d{4}\s', n):
        return True
    for kw in JUNK_KEYWORDS:
        if kw in n:
            return True
    return False


# ─────────────────────────────────────────────
# Belge okuma
# ─────────────────────────────────────────────
def read_docx(path: str) -> str:
    """DOCX dosyasının düz metnini döndürür."""
    if not DOCX_AVAILABLE:
        return ""
    try:
        doc = DocxDocument(path)
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    except Exception as e:
        print(f"  DOCX okuma hatası ({path}): {e}")
        return ""


def read_txt(path: str) -> str:
    """TXT dosyasını okur."""
    try:
        with open(path, 'r', encoding='utf-8', errors='ignore') as f:
            return f.read()
    except Exception as e:
        return ""


def read_document(path: str) -> str:
    """Dosya türüne göre metni okur."""
    ext = pathlib.Path(path).suffix.lower()
    if ext in ['.docx', '.doc']:
        return read_docx(path)
    elif ext == '.txt':
        return read_txt(path)
    elif ext == '.pdf':
        return ""  # PDF için ayrıca pdfplumber eklenebilir
    return ""


# ─────────────────────────────────────────────
# Regex çıkarma fonksiyonları
# ─────────────────────────────────────────────
def extract_oda(text: str, folder_name: str) -> str:
    """Klasör adından veya belgeden oda sayısı çıkarır."""
    # Klasör adından
    m = re.search(r'(\d\+\d)', folder_name)
    if m:
        return m.group(1)
    # Belgeden
    m = re.search(r'(\d\+\d)', text)
    if m:
        return m.group(1)
    return "Belirtilmemiş"


def extract_metrekare(text: str, folder_name: str) -> str:
    """m2/metrekare bilgisini çıkarır."""
    # Sadece sayısal m2 değerlerini yakalamaya çalışır (örn: 120m2, 85 m2)
    # Klasör adında "120 m2" direkt geçiyorsa çok güvenilirdir
    m = re.search(r'(\d{1,4})\s*[Mm]2', folder_name)
    if m:
        return m.group(1)
    
    # Belge içinde daha kapsamlı arama
    patterns = [
        r'(?:brüt|brut|net)[:\s]*(\d{2,4})\s*[Mm]2',
        r'(\d{2,4})\s*(?:metrekare|m2)',
        r'(?:alanı|alani)[:\s]*(\d{2,4})\s*[Mm]2'
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            return m.group(1)
    return "Belirtilmemiş"


def extract_fiyat(text: str, folder_name: str) -> str:
    """Fiyat bilgisini çıkarır."""
    folder_patterns = [
        r'(\d[\d.,\s]{3,12})\s*(EUR|€|Euro|USD|\$|Dolar|TL|TRY|Lira|₺)',
        r'(EUR|€|Euro|USD|\$|Dolar|TL|TRY|Lira|₺)\s*(\d[\d.,\s]{3,12})',
        # Sadece kuralsız belli büyüklükte bir fiyat değeri yazılmışsa (ör: 120000, 3.500.000)
        # En az 5 basamaklı (10.000) olarak algılanan sayılar.
        r'(?<!\d)(\d{1,3}(?:[\.,\s]\d{3}){1,3})(?!\d)'
    ]
    for pat in folder_patterns:
        m = re.search(pat, folder_name, re.IGNORECASE)
        if m:
            val = m.group(0).strip()
            # Fiyat çok küçük veya m2 olmasından şüpheleniliyorsa elenmesi lazım. Ama 
            # yukarıdaki regex 5-6 hanelere garanti sağlar.
            return val[:50]

    doc_patterns = [
        r'(?:Fiyat|Satış Fiyatı|Price)[:\s]*(\d[\d.,\s]{3,15})\s*(?:EUR|€|Euro|USD|\$|TL|₺|Lira)?',
        r'(?<!\+)(?<!\d)(\d[\d.,\s]{4,15})\s*(?:EUR|€|Euro|USD|\$|TL|₺)',
        r'(\d[\d.,\s]{3,12})\s*(?:EUR|€|Euro|USD|\$|TL|₺)',
    ]
    for pat in doc_patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            val = m.group(0).strip()
            return val[:50]
            
    return "Belirtilmemiş"


def extract_durum(text: str, folder_name: str) -> str:
    """Satılık / Kiralık bilgisi."""
    combined = (folder_name + " " + text).lower()
    if 'kiralık' in combined or 'kiralik' in combined or 'rent' in combined or 'for rent' in combined:
        return "Kiralık"
    if 'satılık' in combined or 'satilik' in combined or 'sale' in combined or 'for sale' in combined:
        return "Satılık"
    return "Satılık"  # Varsayılan: satılık


def extract_konum(text: str, folder_name: str, parent_name: str = "") -> str:
    """Konum bilgisi çıkarır (Breadcrumb desteği ile)."""
    # parent_name aslında tam yolu (breadcrumb) içeriyor
    combined_context = (parent_name + " " + folder_name).lower()
    
    # Alanya Mahalleleri
    alanya_mahalleleri = [
        "akçatı", "akdam", "alacami", "alanya merkez", "alanya-merkez",
        "aslanbucak", "avsallar", "bademağacı", "başköy", "bayırkozağacı", "beldibi", "bektaş",
        "beyreli", "bıçakçı", "bucak", "burçaklar", "büyükpınar", "cariyeler", "cici", "cikcilli",
        "cumhuriyet", "çakallar", "çamlıca", "çamlıyalak", "çamlıyayla", "çanakçı", "çandır", "çarşı",
        "çayarası", "çıplaklı", "değirmendere", "dere", "deretürbelinas", "dinek", "elikesik",
        "emiroğlu", "eminpaşa", "esentepe", "fakırcalı", "fığla", "göller", "gözübüyük", "güllerpınarı",
        "gümüşgöze", "gümüşkavak", "güney", "güzelbağ", "hacıkerimler", "hacımehmetli", "hisariçi",
        "hocalar", "hocalı", "imamlı", "incekum", "ishaklı", "ispatlı", "kadıpaşa", "karakocalı",
        "karamanlar", "karapınar", "kargıcak", "kayabaşı", "keşefli", "kestel", "kızılcaşehir",
        "kızlar pınarı", "kızlarpınarı", "kocaoğlanlı", "konaklı", "kuzyaka", "küçükhasbahçe",
        "mahmutlar", "mahmutseydi", "oba", "obaalacami", "okurcalar", "orhan", "öteköy", "özvadi",
        "payallar", "paşaköy", "saburlar", "sapadere", "saray", "seki", "soğukpınar", "süleymanlar",
        "şekerhane", "şeyhler", "taşbaşı", "tepe", "tophane", "toslak", "tosmur", "türkler", "uğrak",
        "uğurlu", "uzunöz", "ümitli", "yalçı", "yasirali", "yaylakonak", "yenice", "yeniköy", "yeşilöz", "zabıta",
        "demirtaş", "kargicak", "demirtas"
    ]

    # 1. Önce hiyerarşideki mahalleleri ara (En güvenilir kaynak: 1002 OBA vs.)
    for mahalle in alanya_mahalleleri:
        if re.search(rf'\b{mahalle}\b', combined_context, re.IGNORECASE):
            mah_adi = mahalle.title().replace('Alanya-Merkez', 'Merkez').replace('Alanya Merkez', 'Merkez')
            return f"Alanya, {mah_adi}"
            
    # 2. Belgeden/Metinden ara
    m = re.search(r'\b(Alanya|Antalya|İstanbul|Mahmutlar|Kestel|Oba|Tosmur|Kargıcak|Avsallar|Konaklı|Payallar|Tepe|Demirtaş|Kargicak|Cikcilli|Kargılı|Demirtas)\b', text, re.IGNORECASE)
    if m:
        sehir = m.group(0).title()
        if sehir.lower() in ['alanya', 'antalya', 'i̇stanbul', 'istanbul']:
            return sehir
        return f"Alanya, {sehir}"
    
    return "Alanya"


def extract_ekstra(text: str) -> str:
    """Ekstra özellikleri çıkarır."""
    if not text:
        return "Belirtilmemiş"
    
    ozellikler = []
    checks = {
        'Eşyalı': ['eşyalı', 'eşya', 'furnished', 'mobilya'],
        'Balkon': ['balkon', 'balcony'],
        'Havuz': ['havuz', 'pool'],
        'Otopark': ['otopark', 'garaj', 'parking', 'araç'],
        'Site İçi': ['site', 'sitesi', 'kompleks', 'residence'],
        'Deniz Manzarası': ['deniz manzara', 'sea view', 'deniz görünüm'],
        'Güvenlik': ['güvenlik', 'security', '24 saat'],
        'Asansör': ['asansör', 'lift', 'elevator'],
        'Jakuzi': ['jakuzi', 'jacuzzi'],
    }
    t = text.lower()
    for ozellik, keywords in checks.items():
        if any(kw in t for kw in keywords):
            ozellikler.append(ozellik)
    
    return ", ".join(ozellikler) if ozellikler else "Belirtilmemiş"


def extract_tip(text: str, folder_name: str) -> str:
    """Mülk tipini tespit eder (Regex Fallback)."""
    f_lower = folder_name.lower()
    
    # Klasör adında geçiyorsa çok güçlü kanıttır
    if any(kw in f_lower for kw in ['arsa', 'tarla', 'parsel']): return "Arsa"
    if any(kw in f_lower for kw in ['dükkan', 'dukkan', 'mağaza', 'isyeri', 'işyeri']): return "Dükkan"
    if any(kw in f_lower for kw in ['villa', 'müstakil']): return "Villa"

    # Metin içinde arama (Daha dikkatli)
    combined = (folder_name + " " + text).lower()
    if 'arsa' in combined or 'imarli' in combined: return "Arsa"
    if 'villa' in combined: return "Villa"
    
    # "Dükkan" tespiti metinde yanıltıcı olabilir (firma ofisi vb.)
    # Bu yüzden sadece klasör adında yoksa metinde çok spesifik aramalıyız
    if re.search(r'\b(dükkan|dukkan|magaza|mağaza)\b', combined):
        return "Dükkan"
    
    return "Konut"


def analyze_with_ai(text: str, folder_name: str):
    """Gemini AI kullanarak metni analiz eder ve JSON döndürür."""
    if not model:
        return None
        
    # Sadece folder_name de anlamlı bilgi taşıyor olabilir, dolayısıyla 
    # hiç text olmasa bile bir miktar çıkarım denetebiliriz.
    combined_info = text.strip() + folder_name.strip()
    if len(combined_info) < 5:
        return None
    
    prompt = f"""
    Sen bir emlak veri analizi uzmanısın. Aşağıdaki metni ve Klasör Yolunu inceleyerek emlak ilanına ait bilgileri tam olarak aşağıdaki JSON şablonuna göre JSON formatında çıkar.
    
    KURALLAR:
    1. 'tip': Sadece şunlardan biri olabilir: 'Konut', 'Arsa', 'Dükkan', 'Villa'. ('işyeri', 'ofis' geçiyorsa: 'Dükkan', 'tarla' geçiyorsa: 'Arsa')
    2. 'fiyat': Metindeki EN GÜNCEL satış fiyatını para birimiyle yaz (Örn: '125.000 EUR'). Eğer para birimi geçmiyorsa ama bağlama uygun, büyük bir sayı (örneğin 120.000, 1.500.000) varsa direkt o sayıyı yaz. Bulamazsan 'Belirtilmemiş'.
    3. 'oda_sayisi': '1+1', '2+1', '3+1' gibi formatta yaz. Arsa ise 'Belirtilmemiş'.
    4. 'metrekare': Sayı ve m2 birimi (Örn: '120 m2').
    5. 'konum': Belirtilen ilçe, semt veya mahalleyi en net haliyle yaz (Örn: 'Alanya, Oba', 'Avsallar'). Klasör yolundaki üst klasör isimlerinden de (örn: 1002 OBA) mahalle ismini çekebilirsin.
    6. 'durum': 'Satılık' veya 'Kiralık'.
    7. 'ekstra_ozellikler': Eşyalı, Havuzlu, Otopark gibi özellikleri virgülle ayırarak yaz.
    
    JSON ŞABLONU:
    {{
      "tip": "",
      "fiyat": "",
      "oda_sayisi": "",
      "metrekare": "",
      "konum": "",
      "durum": "",
      "ekstra_ozellikler": ""
    }}
    
    KLASÖR YOLU: {folder_name}
    METİN:
    {text[:5000]}
    
    LÜTFEN sadece yukarıdaki şablona uyan, yorum/açıklama içermeyen GEÇERLİ BİR JSON metni döndür.
    """
    
    try:
        response = model.generate_content(prompt)
        # Markdown bloklarını temizle
        txt = response.text
        if '```json' in txt:
            txt = txt.split('```json')[1].split('```')[0]
        elif '```' in txt:
            txt = txt.split('```')[1].split('```')[0]
        
        data = json.loads(txt.strip())
        return data
    except Exception as e:
        print(f"  AI Analiz Hatası: {e}")
        return None


# ─────────────────────────────────────────────
# Ana fonksiyon
# ─────────────────────────────────────────────
def analyze_documents(apartments: list) -> list:
    """
    Her ilanın klasör adı + belgelerinden veri çıkarır.
    Önce Gemini AI dener, başarısız olursa Regex fall-back kullanır.
    """
    results = []
    
    for apt in apartments:
        full_folder_path = apt.get("folder_name", "").strip()
        source_folder_id = apt.get("source_folder_id", "")
        files = apt.get("files", [])
        
        # Path'i parçalara ayır (breadcrumb)
        parts = [p.strip() for p in full_folder_path.split(">")]
        ilan_adi = parts[-1] # En sondaki klasör adı ilan adıdır
        
        # Eğer en sondaki klasör bir "junk" klasörü ise (örn: FOTOĞRAF), bu ilanı komple atlasın mı?
        # drive_service döküman olan klasörü 'ilan' sayıyor, o yüzden Fotoğraf klasöründe döküman yoksa o buraya gelmez.
        # Ama yine de ilan adını temiz tutalım.
        if is_junk_folder(ilan_adi):
            continue
        
        # Tüm belgeleri birleştir
        full_text = ""
        for fp in files:
            content = read_document(fp)
            if content:
                full_text += content + "\n"
        
        # 1. ÖNCE AI ANALİZİ DENE
        # AI'ya tam yolu (full_folder_path) veriyoruz ki "1002 OBA"yı görsün
        ai_data = analyze_with_ai(full_text, full_folder_path)
        
        if ai_data:
            results.append({
                "ilan_adi": ilan_adi,
                "konum": "Alanya, " + ai_data.get("konum", "Merkez"),
                "fiyat": ai_data.get("fiyat", "Belirtilmemiş"),
                "oda_sayisi": ai_data.get("oda_sayisi", "Belirtilmemiş"),
                "metrekare": ai_data.get("metrekare", "Belirtilmemiş"),
                "durum": ai_data.get("durum", "Satılık"),
                "ekstra_ozellikler": ai_data.get("ekstra_ozellikler", "Belirtilmemiş"),
                "source_folder_id": source_folder_id,
                "tip": ai_data.get("tip", "Konut")
            })
        else:
            # 2. AI BAŞARISIZSA REGEX (FALLBACK)
            oda = extract_oda(full_text, ilan_adi)
            m2 = extract_metrekare(full_text, ilan_adi)
            fiyat = extract_fiyat(full_text, ilan_adi)
            durum = extract_durum(full_text, ilan_adi)
            # Konum tespiti için tam yolu veriyoruz
            konum = extract_konum(full_text, ilan_adi, parent_name=full_folder_path)
            ekstra = extract_ekstra(full_text)
            tip = extract_tip(full_text, ilan_adi)
            
            results.append({
                "ilan_adi": ilan_adi,
                "konum": konum,
                "fiyat": fiyat,
                "oda_sayisi": oda,
                "metrekare": m2,
                "durum": durum,
                "ekstra_ozellikler": ekstra,
                "source_folder_id": source_folder_id,
                "tip": tip
            })
        
        final_tip = results[-1]["tip"]
        print(f"✅ {ilan_adi} | [{final_tip}] | Analiz tamamlandı.")
    
    return results
