import zipfile
import os

target_zip = "plesk_frontend.zip"
folder_to_zip = "frontend/dist"

with zipfile.ZipFile(target_zip, 'w', zipfile.ZIP_DEFLATED) as zf:
    if os.path.exists(folder_to_zip):
        for root, dirs, files in os.walk(folder_to_zip):
            for file in files:
                file_path = os.path.join(root, file)
                # Remove frontend/dist/ from the beginning so it extracts directly
                arcname = os.path.relpath(file_path, folder_to_zip).replace('\\', '/')
                zf.write(file_path, arcname)

print("Frontend ZIP file created successfully with forward slashes.")
