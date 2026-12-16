
import shutil
from pathlib import Path
from config import INSTANCE_DIR
from app.platform.registry import save_college, initialize_registry

source = INSTANCE_DIR / "app.db"
destination_dir = INSTANCE_DIR / "colleges"
destination = destination_dir / "legacy_college.db"

if not source.is_file():
    raise SystemExit("Existing database not found.")

destination_dir.mkdir(parents=True, exist_ok=True)
initialize_registry()

if not destination.exists():
    shutil.copy2(source, destination)

save_college(
    "ARETE-LEGACY",
    "Existing College",
    destination
)

print("Existing college registered.")
print("College code: ARETE-LEGACY")
