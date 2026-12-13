
import subprocess
import sys
import time
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

ROOT = Path(__file__).parent

class ChangeHandler(FileSystemEventHandler):
    def __init__(self):
        self.process = None
        self.last_change = 0
        self.start_app()

    def start_app(self):
        print("Starting application...")
        self.process = subprocess.Popen(
            [sys.executable, str(ROOT / "aim.py")],
            cwd=ROOT
        )

    def restart_app(self):
        print("\nCode changed. Restarting application...")

        if self.process:
            self.process.terminate()
            self.process.wait()

        self.start_app()

    def on_modified(self, event):
        path = Path(event.src_path)

        if path.suffix == ".py" and "__pycache__" not in str(path):
            self.last_change = time.time()

    def check_changes(self):
        if self.last_change and time.time() - self.last_change > 0.7:
            self.last_change = 0
            self.restart_app()

handler = ChangeHandler()
observer = Observer()
observer.schedule(handler, str(ROOT), recursive=True)
observer.start()

print("Watching Python files for changes...")

try:
    while True:
        handler.check_changes()
        time.sleep(0.2)

except KeyboardInterrupt:
    observer.stop()
    if handler.process:
        handler.process.terminate()
        handler.process.wait()

observer.join()
