$out = "PROJECT_CONTEXT.txt"
"=== BRANCH ===" | Out-File $out -Encoding utf8
git branch --show-current | Out-File $out -Append -Encoding utf8
"`n=== LAST 15 COMMITS ===" | Out-File $out -Append -Encoding utf8
git log --oneline -15 | Out-File $out -Append -Encoding utf8
"`n=== UNCOMMITTED CHANGES ===" | Out-File $out -Append -Encoding utf8
git status --short | Out-File $out -Append -Encoding utf8
"`n=== MIGRATIONS (oldest to newest by time) ===" | Out-File $out -Append -Encoding utf8
Get-ChildItem migrations\versions\*.py | Sort-Object LastWriteTime | ForEach-Object { $_.Name } | Out-File $out -Append -Encoding utf8
"`n=== FILE TREE ===" | Out-File $out -Append -Encoding utf8
Get-ChildItem app -Recurse -File -Include *.py,*.html,*.css,*.js |
  Where-Object { $_.FullName -notmatch "__pycache__" } |
  ForEach-Object { $_.FullName.Replace((Get-Location).Path + "\", "") } |
  Out-File $out -Append -Encoding utf8
"`n=== ROUTES ===" | Out-File $out -Append -Encoding utf8
flask routes 2>&1 | Out-File $out -Append -Encoding utf8
"Written to $out"