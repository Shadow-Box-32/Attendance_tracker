# Attendance tracker

Built with Flask and SQLite, with AI assistance.

## Run on Windows
1. Install Python from python.org and tick "Add python.exe to PATH".
2. Unzip the folder, then double-click run.bat (internet is needed the first time).
3. The app opens at http://127.0.0.1:5000. Refresh if it loads too early. Close the black window to stop.

## Files
- app.py: pages, form checks and database queries
- calc.py: percentage, safe-to-miss and classes-needed maths
- schema.sql: the two tables (subjects, records)
- templates/: base (layout), macros (shared parts), dashboard, subject
- static/: style.css (design), app.js (delete confirmation)
- test_app.py: automated tests (.venv\Scripts\python -m unittest)
- requirements.txt: Flask
- run.bat: sets up and starts the app

Your data is in attendance.db. Copy that file to back it up.

## Added features
Warnings, what-if calculator, weekly timetable, trend chart, CSV export, installable web app.
- templates show the new sections; static/manifest.json, sw.js, offline.html and icons make it installable
- run_phone.bat: open it on a phone on the same Wi-Fi (not encrypted, so use trusted Wi-Fi only)

## Put it online (needed to install it as a phone app)
Sign up first: the first account takes over any records made before logins.
Passwords are hashed, but whoever runs the server can read attendance data.
1. Create a PythonAnywhere account and upload the zip in Files.
2. In a Bash console: unzip attendance_tracker.zip
3. Web tab: add a new web app, choose Flask.
4. Replace the WSGI file contents with the lines below (use your username), then Reload.

    import sys
    sys.path.insert(0, "/home/YOURNAME/attendance_tracker")
    from app import create_app
    application = create_app()

5. Open your https link on the phone, then browser menu > Add to Home screen / Install.
