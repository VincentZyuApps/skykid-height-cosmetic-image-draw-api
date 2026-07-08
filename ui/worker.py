from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot

from extractor import OutfitRow, extract_client_rows, rows_missing_from_existing
from json_store import load_existing_rows, merge_rows


class AnalyzeWorker(QObject):
    finished = pyqtSignal(list, list, list, list)
    failed = pyqtSignal(str)

    def __init__(self, json_path: str, sky_dir: str) -> None:
        super().__init__()
        self.json_path = json_path
        self.sky_dir = sky_dir

    @pyqtSlot()
    def run(self) -> None:
        try:
            existing_rows: list[OutfitRow] = load_existing_rows(Path(self.json_path))
            client_rows: list[OutfitRow] = extract_client_rows(Path(self.sky_dir))
            delta_rows: list[OutfitRow] = rows_missing_from_existing(client_rows, existing_rows)
            preview_rows: list[OutfitRow] = merge_rows(existing_rows, delta_rows)
            self.finished.emit(existing_rows, client_rows, delta_rows, preview_rows)
        except Exception as exc:
            self.failed.emit(str(exc))
