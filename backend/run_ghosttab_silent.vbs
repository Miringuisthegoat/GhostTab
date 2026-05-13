Set WshShell = CreateObject("WScript.Shell")
WshShell.Run "cmd /c cd /d C:\Users\user\OneDrive\Documents\Projects\ghosttab\backend && venv\Scripts\activate && python app.py", 0, False