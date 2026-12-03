"""Double-click entry for the installed Windows pilot. Closing the panel leaves sessions intact."""
from pathlib import Path
import subprocess
import sys
from tkinter import messagebox

root=Path(__file__).resolve().parent
python=Path(sys.executable).with_name('python.exe')
result=subprocess.run([str(python),'-I','-B','-X','utf8',str(root/'forge_installation.py'),'--root',str(root),'ui'],
                      capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
if result.returncode:
    messagebox.showerror('FORGE',result.stdout.decode('utf8','replace') or 'Не удалось открыть панель FORGE.')
