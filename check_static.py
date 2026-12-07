import os

from app import create_app

app = create_app()
print("Flask looks for static files in:", app.static_folder)
for rel in ("css/arete.css", "js/arete.js"):
    path = os.path.join(app.static_folder, rel)
    if os.path.exists(path):
        print(rel, "-> found,", os.path.getsize(path), "bytes")
    else:
        print(rel, "-> MISSING")