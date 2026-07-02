from services.supabase_service import supabase

print("Veriler taranıyor...")
res = supabase.table('emlak_apartments').select('id, fiyat, oda_sayisi, metrekare').limit(10000).execute()
to_delete = []

for apt in res.data:
    fiyat = str(apt.get('fiyat') or "")
    oda = str(apt.get('oda_sayisi') or "")
    m2 = str(apt.get('metrekare') or "")
    
    if "Belirtilmemi" in fiyat and "Belirtilmemi" in oda and "Belirtilmemi" in m2:
        to_delete.append(apt['id'])

print(f"{len(to_delete)} adet çöp ilan bulundu. Siliniyor...")

for i in range(0, len(to_delete), 100):
    chunk = to_delete[i:i+100]
    supabase.table('emlak_apartments').delete().in_('id', chunk).execute()

print("Silme tamamlandı!")
