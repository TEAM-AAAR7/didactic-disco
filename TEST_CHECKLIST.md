# ARETE_Stay.Ahead - Click-through Test (10 Dec 2026)

Result column: P = pass, F = fail (write bug note below the table).

## A. HOD (hod001)
| # | Step | Expected | Result |
|---|------|----------|--------|
| A1 | Login, then logout, then login with a wrong password 5 times | Locked for 15 min after 5th failure | |
| A2 | Dashboard | Real counts, announcements and unread badge shown | |
| A3 | Admin > Users: create a lecturer, then reset a student's password | Student is forced to change password at next login | |
| A4 | Academic > Classes and Subjects: add and edit | Saved, listed | |
| A5 | Students > Import CSV (valid file, then a bad file) | Valid rows added, bad rows rejected with message | |
| A6 | Teaching > New assignment | Appears in the list | |
| A7 | Announcements > New (audience ALL), open Viewers | Who-viewed list shows readers | |
| A8 | Schedule > New event, then archive it | Event moves to the archive, not deleted | |
| A9 | Risk page, open a student | Flags and detail shown | |
| A10 | Reports: attendance, results and at-risk (printable + CSV) | Page opens, CSV downloads, opens in Excel | |
| A11 | Messages: DM any user, class group visible | Works | |

## B. Class Teacher (teacher1)
| # | Step | Expected | Result |
|---|------|----------|--------|
| B1 | Dashboard | Own class data only | |
| B2 | Risk and Reports for own class | Works; another class returns 404 | |
| B3 | Mark attendance for an own assignment | Saved (PRESENT/ABSENT/OD) | |
| B4 | Marks: create assessment, enter marks, use AB | Saved, AB excluded correctly | |
| B5 | Announcements > New (audience CLASS) | Only that class sees it | |
| B6 | Messages: DM a student of own class, post in class group | Works | |
| B7 | Type /admin/users in the address bar | 403 page | |

## C. Lecturer (lec1)
| # | Step | Expected | Result |
|---|------|----------|--------|
| C1 | Dashboard | Own subjects only | |
| C2 | Attendance and Marks for own assignment | Works | |
| C3 | Start QR attendance (5 min) | QR rotates every 30 s | |
| C4 | Close QR window early | Non-scanners become ABSENT | |
| C5 | Type /risk/ and /reports/ in the address bar | 403 page | |
| C6 | Create a custom message group | Members can post | |

## D. Student (25500172)
| # | Step | Expected | Result |
|---|------|----------|--------|
| D1 | Dashboard and announcements, unread badge clears after reading | OK | |
| D2 | /me/attendance | Per-subject % and 75% rule shown | |
| D3 | /me/marks and /me/results | Marks, GPA and CGPA shown | |
| D4 | Study goals: add goal, add task, tick task | Saved | |
| D5 | Messages: DM class teacher; read class group; try to post in the class group | DM works; cannot post | |
| D6 | Type /marks/ and /risk/ in the address bar | 403 page | |
| D7 | Login as 25500178 and 25500170 with temp password | Forced password change, then dashboard | |

## E. Phone QR scan (lecturer laptop + student phone)
1. Laptop and phone on the same Wi-Fi or hotspot.
2. `ipconfig` and note the IPv4 address (example 192.168.1.20).
3. `flask run --host 0.0.0.0`
4. On the phone open http://<IPv4>:5000 and login as a student.
5. On the laptop, lecturer starts QR window; phone scans the QR.
Expected: PRESENT recorded. Scan again: rejected. Old/expired token: rejected. Student of another class: rejected.

## F. Mobile layout and dark mode
- Browser DevTools (F12 > device toolbar) at 375 px width, and on the real phone.
- Check: sidebar usable, tables scroll sideways, no text overflow, buttons tappable.
- Toggle dark mode on: Dashboard, Attendance, Marks, Reports, Messages, Error page. Text readable on every page.

## Bugs found
(write here: page, role, what happened)