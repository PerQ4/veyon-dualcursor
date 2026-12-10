"""File logging and crash reporting for both editions."""

import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from typing import Optional


def get_log_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    path = os.path.join(base, "VeyonDualCursor", "logs")
    os.makedirs(path, exist_ok=True)
    return path


def setup_logging(role: str) -> logging.Logger:
    """Initializes one rotating log per role: teacher.log / student.log."""
    root = logging.getLogger()
    if root.handlers:
        return logging.getLogger(role)

    root.setLevel(logging.INFO)
    fmt = logging.Formatter(
        "%(asctime)s %(levelname)-8s %(threadName)-22s %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    try:
        file_handler = RotatingFileHandler(
            os.path.join(get_log_dir(), f"{role}.log"),
            maxBytes=2 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setFormatter(fmt)
        root.addHandler(file_handler)
    except OSError:
        pass

    console = logging.StreamHandler(sys.stderr)
    console.setFormatter(fmt)
    root.addHandler(console)
    return logging.getLogger(role)


def install_exception_hooks(role: str) -> None:
    """Logs uncaught exceptions and shows a Qt dialog when possible."""
    logger = logging.getLogger(role)

    def handle_exception(exc_type, exc_value, exc_tb):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return
        logger.critical("Uncaught exception", exc_info=(exc_type, exc_value, exc_tb))
        _show_crash_dialog(exc_value)

    sys.excepthook = handle_exception
    try:
        import threading

        def handle_thread_exception(args):
            logger.critical(
                "Uncaught thread exception in %s",
                getattr(args.thread, "name", "?"),
                exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
            )

        threading.excepthook = handle_thread_exception
    except Exception:
        pass


def _show_crash_dialog(exc_value: Optional[BaseException]) -> None:
    try:
        from PyQt5.QtWidgets import QApplication, QMessageBox

        if QApplication.instance() is None:
            return
        text = str(exc_value) if exc_value else "Неизвестная ошибка"
        QMessageBox.critical(
            None,
            "Veyon DualCursor — ошибка",
            f"Произошла непредвиденная ошибка:\n\n{text}\n\n"
            f"Подробности сохранены в логе:\n{get_log_dir()}",
        )
    except Exception:
        pass
