import zipfile
import os

target_zip = "plesk_deployment.zip"

files_to_zip = [
    ".env",
    "main.py",
    "passenger_wsgi.py",
    "requirements.txt",
    "credentials.json"
]

folders_to_zip = [
    "services",
    "frontend/dist"
]

with zipfile.ZipFile(target_zip, 'w', zipfile.ZIP_DEFLATED) as zf:
    # Add explicit files
    for f in files_to_zip:
        if os.path.exists(f):
            # Write with forward slash
            zf.write(f, f.replace('\\', '/'))
    
    # Add folders
    for folder in folders_to_zip:
        if os.path.exists(folder):
            for root, dirs, files in os.walk(folder):
                # Skip pycache
                if '__pycache__' in root:
                    continue
                for file in files:
                    file_path = os.path.join(root, file)
                    # Convert OS paths to forward slashes for ZIP archive
                    arcname = file_path.replace('\\', '/')
                    zf.write(file_path, arcname)

print("ZIP file created successfully with forward slashes.")
