import os
import sys

# Proje dizinini Python yoluna ekle
sys.path.insert(0, os.path.dirname(__file__))

# FastAPI uygulamasını içe aktar
from main import app

# Plesk Phusion Passenger WSGI desteği için ASGI -> WSGI dönüşümü
# a2wsgi kütüphanesi requirements.txt içine eklenmiştir.
from a2wsgi import ASGIMiddleware

application = ASGIMiddleware(app)
