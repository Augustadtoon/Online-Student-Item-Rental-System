"""Weekly SQLite database backups."""

import os
import sqlite3
from datetime import date
from pathlib import Path
from uuid import uuid4

import backend.database as database


def create_weekly_backup(current_date: date | None = None) -> Path | None:
    """Create one consistent SQLite backup per ISO week when the database exists."""
    if database.using_mysql():
        # MySQL backups should be handled by mysqldump or the hosting provider.
        return None
    if not database.database_exists():
        return None

    backup_directory = Path(
        os.environ.get(
            "SCHOOL_BORROWING_BACKUP_DIR",
            str(Path.home() / ".school_borrowing_system" / "backups"),
        )
    )
    backup_directory.mkdir(parents=True, exist_ok=True)

    iso_date = (current_date or date.today()).isocalendar()
    backup_path = backup_directory / (
        f"school_items_{iso_date.year}-W{iso_date.week:02d}.sqlite3"
    )
    if backup_path.exists():
        return None

    temporary_path = backup_directory / f".{backup_path.name}.{uuid4().hex}.tmp"
    source = database.get_connection()
    try:
        destination = sqlite3.connect(temporary_path)
        try:
            source.backup(destination)
        finally:
            destination.close()
        os.replace(temporary_path, backup_path)
    except (OSError, sqlite3.Error):
        if temporary_path.exists():
            temporary_path.unlink()
        raise
    finally:
        source.close()

    return backup_path
