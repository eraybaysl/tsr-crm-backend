import pandas as pd
import os

def create_excel_report(data: list, output_path: str) -> str:
    """
    Analyzed data listesini Pandas DataFrame'e çevirip Excel olarak kaydeder.
    """
    if not data:
        raise ValueError("Tabloya dönüştürülecek veri bulunamadı.")

    df = pd.DataFrame(data)

    sutun_isimleri = {
        'ilan_adi': 'İlan Adı',
        'konum': 'Lokasyon',
        'durum': 'Durum (Satılık/Kiralık)',
        'fiyat': 'Fiyat',
        'oda_sayisi': 'Oda Sayısı',
        'metrekare': 'Metrekare',
        'ekstra_ozellikler': 'Ekstra Özellikler'
    }

    df.rename(columns={k: v for k, v in sutun_isimleri.items() if k in df.columns}, inplace=True)

    df.to_excel(output_path, index=False, engine='openpyxl')
    return output_path
