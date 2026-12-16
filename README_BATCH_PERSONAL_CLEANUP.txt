ARETE — PERSONAL CLEANUP PATCH

WHAT THIS ADDS
- Hide an announcement for the signed-in user only; restore it later.
- Archive a direct conversation for the signed-in user only; restore it later.
- Clear previous direct-message history from the signed-in user's view only.
- Messages sent after Clear Chat remain visible. The other participant's history is unchanged.
- No Message or Announcement rows are deleted.

APPLY
1. Back up the listed existing files and all database files.
2. Extract this ZIP into the ARETE project root, preserving folders.
3. Run: python -m compileall -q app
4. Run: python scripts/upgrade_personal_cleanup.py
5. Restart Flask.

The schema script upgrades every ACTIVE database listed in instance/platform_registry.db and instance/app.db if present. It creates only two new tables and does not drop or rewrite existing tables.

LOGIN IN SEPARATE TABS
Normal browser tabs share the same session cookie, so they cannot safely hold different Flask-Login users at the same site origin. For immediate parallel testing, use separate browser profiles (e.g. Chrome Profile 1 = HOD, Profile 2 = Student) or one normal profile plus Incognito. Do not put login tokens in URLs or disable Flask-Login session protection. True independent same-profile tab sessions require a deliberate authentication architecture redesign and security review; this patch does not pretend to solve that.

LIMITS
- Personal cleanup in this patch covers direct conversations and announcements. Group-chat personal archive/clear is not included.
- Existing global announcement archive route remains available to authorized staff, but the normal announcement feed now uses the personal Hide for me action.
