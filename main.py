import sys
import os
import ctypes
import ctypes.wintypes
import logging

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import APP_TITLE, SINGLE_INSTANCE_MUTEX_NAME
from utils.dpi_aware import enable_high_dpi
from database.schema import init_database
from database.init_data import seed_database

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def _try_acquire_single_instance():
    kernel32 = ctypes.windll.kernel32
    mutex = kernel32.CreateMutexW(None, True, SINGLE_INSTANCE_MUTEX_NAME)
    if not mutex:
        return True
    if ctypes.GetLastError() == 183:
        kernel32.CloseHandle(mutex)
        hwnd = kernel32.FindWindowW(None, APP_TITLE)
        if hwnd:
            kernel32.SetForegroundWindow(hwnd)
            kernel32.ShowWindow(hwnd, 9)
        return False
    return True


def main():
    if not _try_acquire_single_instance():
        sys.exit(0)

    enable_high_dpi()

    init_database()
    seed_database()

    import tkinterdnd2 as dnd
    import customtkinter as ctk

    root = dnd.Tk()
    ctk.set_appearance_mode("light")
    root.title(APP_TITLE)

    from ui.app import MainApp
    app = MainApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
