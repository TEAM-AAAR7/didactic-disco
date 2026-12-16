ARETE Personal Cleanup - Route Fix

Extract this patch into the ARETE project root and overwrite the four existing files.
The previous database migration already created the required tables; do not rerun it.

Files:
- app/blueprints/announcements/routes.py
- app/blueprints/messages/routes.py
- app/services/announcement_service.py
- app/services/messaging_service.py

This patch adds the personal announcement archive/restore routes and direct conversation archive/restore/clear routes, and filters cleared messages from the current user's thread view. It does not delete message or announcement rows.
