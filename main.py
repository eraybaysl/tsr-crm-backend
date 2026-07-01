import os
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse, FileResponse
from pydantic import BaseModel
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import asyncio
import json
from dotenv import load_dotenv

from services.drive_service import extract_id, download_files_from_drive
from services.ai_service import analyze_documents
from services.supabase_service import (
    get_all_folders,
    add_folder,
    delete_folder,
    upsert_apartments,
    get_apartments
)

# Load env vars
load_dotenv()

app = FastAPI(title="Emlak Asistanı")

# Add CORS middleware to allow the frontend to communicate with the backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)

# Mount assets explicitly
if os.path.exists("frontend/dist/assets"):
    app.mount("/assets", StaticFiles(directory="frontend/dist/assets"), name="assets")

TEMP_DIR = "temp_downloads"
os.makedirs(TEMP_DIR, exist_ok=True)


class FolderCreate(BaseModel):
    link: str
    name: str




# --- API ENDPOINTS ---

@app.get("/api/folders")
async def api_get_folders():
    try:
        folders = get_all_folders()
        return {"status": "success", "data": folders}
    except Exception as e:
        return JSONResponse(status_code=500, content={"status": "error", "message": str(e)})


@app.post("/api/folders")
async def api_add_folder(body: FolderCreate):
    try:
        folder_id = extract_id(body.link)
        # Kullanıcının girdiği ismi kullanıyoruz
        add_folder(folder_id=folder_id, folder_name=body.name)
        return {"status": "success", "message": "Klasör eklendi."}
    except Exception as e:
        return JSONResponse(status_code=400, content={"status": "error", "message": str(e)})


@app.delete("/api/folders/{db_id}")
async def api_delete_folder(db_id: str):
    try:
        delete_folder(db_id)
        return {"status": "success", "message": "Klasör silindi."}
    except Exception as e:
        return JSONResponse(status_code=500, content={"status": "error", "message": str(e)})


@app.get("/api/apartments")
async def api_get_apartments():
    try:
        apts = get_apartments()
        return {"status": "success", "data": apts}
    except Exception as e:
        return JSONResponse(status_code=500, content={"status": "error", "message": str(e)})


@app.get("/api/sync/stream")
async def api_sync_stream():
    """Tüm veritabanındaki klasörleri tarar, analiz eder ve progress stream eder."""
    async def sync_generator():
        try:
            db_folders = get_all_folders()
            if not db_folders:
                yield f"data: {json.dumps({'status': 'error', 'message': 'Sistemde taranacak klasör yok.'})}\n\n"
                return

            total_folders = len(db_folders)

            for i, f_row in enumerate(db_folders):
                db_id = f_row["id"]
                drive_id = f_row["folder_id"]
                folder_name = f_row.get("folder_name", "Bilinmeyen")

                try:
                    # 1. Aşama: Tarama / İndirme
                    progress = int((i / total_folders) * 100)
                    yield f"data: {json.dumps({'status': 'progress', 'progress': progress, 'message': f'[{i+1}/{total_folders}] {folder_name} taranıyor...'})}\n\n"

                    downloaded = await asyncio.to_thread(download_files_from_drive, drive_id, TEMP_DIR)
                    
                    # 2. Aşama: Analiz / Kaydetme
                    progress = int(((i + 0.5) / total_folders) * 100)
                    yield f"data: {json.dumps({'status': 'progress', 'progress': progress, 'message': f'[{i+1}/{total_folders}] {folder_name} analiz ediliyor...'})}\n\n"

                    analyzed_data = await asyncio.to_thread(analyze_documents, downloaded)

                    if analyzed_data:
                        await asyncio.to_thread(upsert_apartments, db_folder_id=db_id, apartments_data=analyzed_data)
                except Exception as inner_e:
                    print(f"Klasör Hatası ({folder_name}): {inner_e}")
                    next_progress = int((i + 1) / total_folders * 100)
                    yield f"data: {json.dumps({'status': 'progress', 'progress': next_progress, 'message': f'⚠️ {folder_name} atlandı (Hata: Erişim/Paylaşım)'})}\n\n"
                    await asyncio.sleep(1.5)

            yield f"data: {json.dumps({'status': 'success', 'progress': 100, 'message': 'Senkronizasyon tamamlandı.'})}\n\n"

        except Exception as e:
            print(f"Sync Stream Hatası: {e}")
            yield f"data: {json.dumps({'status': 'error', 'message': str(e)})}\n\n"

    return StreamingResponse(sync_generator(), media_type="text/event-stream")

# --- SPA CATCH-ALL ROUTE ---
@app.get("/{full_path:path}", response_class=HTMLResponse)
async def serve_spa(request: Request, full_path: str):
    if full_path.startswith("api/"):
        return JSONResponse(status_code=404, content={"message": "API endpoint not found"})
    
    path = os.path.join("frontend", "dist", full_path)
    if os.path.isfile(path):
        return FileResponse(path)
    return FileResponse(os.path.join("frontend", "dist", "index.html"))


if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8080, reload=False)
