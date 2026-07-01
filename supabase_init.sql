-- Emlak Asistanı Supabase Tabloları

-- 1. Klasörler (Folders) Tablosu
create table if not exists public.emlak_folders (
    id uuid default gen_random_uuid() primary key,
    folder_id text not null unique,
    folder_name text,
    created_at timestamp with time zone default timezone('utc'::text, now()) not null,
    last_synced_at timestamp with time zone
);

-- 2. İlanlar (Apartments) Tablosu
create table if not exists public.emlak_apartments (
    id uuid default gen_random_uuid() primary key,
    folder_id uuid references public.emlak_folders(id) on delete cascade not null,
    ilan_adi text not null,
    konum text,
    fiyat text,
    oda_sayisi text,
    metrekare text,
    durum text,
    tip text, -- Arsa, Dükkan, Villa, Konut
    ekstra_ozellikler text,
    source_folder_id text not null, -- İlanın kendi klasör ID'si (Google Drive)
    created_at timestamp with time zone default timezone('utc'::text, now()) not null,
    updated_at timestamp with time zone default timezone('utc'::text, now()) not null,
    unique(folder_id, source_folder_id) -- Aynı ana klasör altında aynı ilan iki kez eklenmemeli
);

-- Row Level Security (RLS) politikaları (Yerel/API testleri için açık bırakıyoruz)
alter table public.emlak_folders enable row level security;
alter table public.emlak_apartments enable row level security;

create policy "Enable full access for authenticated and anon users" on public.emlak_folders for all using (true) with check (true);
create policy "Enable full access for authenticated and anon users" on public.emlak_apartments for all using (true) with check (true);

