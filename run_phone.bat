@echo off
echo Use trusted Wi-Fi only. This connection is not encrypted.
ipconfig | findstr IPv4
echo On your phone open http://YOUR-IPv4-ADDRESS:5000
set HOST=0.0.0.0
call "%~dp0run.bat"
