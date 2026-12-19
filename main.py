import csv
import io
import os
import subprocess
import sys
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScroller,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

IS_ANDROID = os.path.exists("/storage/emulated/0")
DEFAULT_DIR = "/storage/emulated/0/Download" if IS_ANDROID else os.path.expanduser("~")

COLORS = {
    "Ajouté": QColor("#236e0e"),
    "Supprimé": QColor("#6e0e17"),
    "Modifié": QColor("#c73808"),
}

APP_STYLESHEET = """
    QLineEdit {
        background-color: #1e1e1e;
        color: #ffffff;
        border: 1px solid #555555;
        border-radius: 6px;
        padding: 8px;
    }
    QListWidget {
        background-color: #1e1e1e;
        color: #ffffff;
        font-size: 15px;
    }
    QListWidget::item {
        padding: 12px;
    }
    QTableWidget {
        background-color: #1e1e1e;
        color: #ffffff;
        gridline-color: #3d3d3d;
        font-size: 14px;
    }
    QHeaderView::section {
        background-color: #2d2d2d;
        color: #ffffff;
        padding: 8px;
        border: 1px solid #444444;
        font-weight: bold;
    }
    QScrollBar:vertical {
        background: #252525;
        width: 28px;
        margin: 0px;
    }
    QScrollBar::handle:vertical {
        background: #777777;
        min-height: 48px;
        border-radius: 8px;
        margin: 3px;
    }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
        height: 0px;
    }
    QScrollBar:horizontal {
        background: #252525;
        height: 28px;
        margin: 0px;
    }
    QScrollBar::handle:horizontal {
        background: #777777;
        min-width: 48px;
        border-radius: 8px;
        margin: 3px;
    }
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
        width: 0px;
    }
"""

def open_android_all_files_settings():
    if not IS_ANDROID:
        return
    for pkg in ("org.qtproject.example.CsvDiff", "org.kivy.csvdiff", "org.test.csvdiff"):
        res = subprocess.run(
            [
                "am",
                "start",
                "-a",
                "android.settings.MANAGE_APP_ALL_FILES_ACCESS_PERMISSION",
                "-d",
                f"package:{pkg}",
            ],
            capture_output=True,
            check=False,
        )
        if res.returncode == 0:
            return
    subprocess.run(
        ["am", "start", "-a", "android.settings.MANAGE_ALL_FILES_ACCESS_PERMISSION"],
        check=False,
    )

def load_csv(path: str) -> tuple[list[str], list[dict[str, str]]]:
    with open(path, "rb") as f:
        raw = f.read()
    text = None
    last_error = None
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError as exc:
            last_error = exc
    if text is None:
        raise last_error

    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=";,\t|")
        delimiter = dialect.delimiter
    except csv.Error:
        delimiter = ";" if sample.count(";") >= sample.count(",") else ","

    reader = csv.DictReader(io.StringIO(text, newline=""), delimiter=delimiter)
    if not reader.fieldnames:
        return [], []

    headers = [h.strip() for h in reader.fieldnames]
    rows = []
    for raw_row in reader:
        cleaned = {}
        for orig, clean in zip(reader.fieldnames, headers):
            val = raw_row.get(orig)
            cleaned[clean] = "" if val is None else str(val)
        rows.append(cleaned)
    return headers, rows

def index_by_key(rows: list[dict[str, str]], key: str) -> dict[str, dict[str, str]]:
    indexed = {}
    for row in rows:
        indexed[row.get(key, "")] = row
    return indexed

def compare_tables(
    cols_old: list[str],
    rows_old: list[dict[str, str]],
    cols_new: list[str],
    rows_new: list[dict[str, str]],
    key: str,
) -> tuple[list[str], list[dict[str, str]]]:
    old = index_by_key(rows_old, key)
    new = index_by_key(rows_new, key)

    common_cols = [c for c in cols_old if c in cols_new and c != key]
    out_cols = ["Statut", key] + common_cols
    all_keys = list(dict.fromkeys(list(old.keys()) + list(new.keys())))
    results = []

    for k in all_keys:
        in_old = k in old
        in_new = k in new

        if not in_old and in_new:
            row = {"Statut": "Ajouté", key: k}
            for col in common_cols:
                row[col] = new[k].get(col, "")
            results.append(row)
        elif in_old and not in_new:
            row = {"Statut": "Supprimé", key: k}
            for col in common_cols:
                row[col] = old[k].get(col, "")
            results.append(row)
        else:
            diffs = {}
            for col in common_cols:
                v_old = old[k].get(col, "")
                v_new = new[k].get(col, "")
                if v_old != v_new:
                    diffs[col] = f"{v_old} -> {v_new}"
            if diffs:
                row = {"Statut": "Modifié", key: k}
                for col in common_cols:
                    row[col] = diffs.get(col, new[k].get(col, ""))
                results.append(row)

    return out_cols, results

class AndroidFilePicker(QDialog):
    def __init__(self, start_dir: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Choisir un fichier CSV")
        self.resize(360, 540)
        self.setStyleSheet(APP_STYLESHEET)
        self.selected_path = ""
        self.current_dir = start_dir if os.path.isdir(start_dir) else "/storage/emulated/0"

        layout = QVBoxLayout(self)

        nav = QHBoxLayout()
        btn_up = QPushButton("⬆ Parent")
        btn_up.setMinimumHeight(44)
        btn_up.clicked.connect(self.go_up)
        nav.addWidget(btn_up)

        btn_dl = QPushButton("Download")
        btn_dl.setMinimumHeight(44)
        btn_dl.clicked.connect(lambda: self.load_dir("/storage/emulated/0/Download"))
        nav.addWidget(btn_dl)

        btn_perm = QPushButton("Autoriser fichiers")
        btn_perm.setMinimumHeight(44)
        btn_perm.clicked.connect(open_android_all_files_settings)
        nav.addWidget(btn_perm)
        layout.addLayout(nav)

        self.dir_label = QLabel()
        self.dir_label.setWordWrap(True)
        layout.addWidget(self.dir_label)

        self.list_widget = QListWidget()
        self.list_widget.itemClicked.connect(self.on_item_clicked)
        QScroller.grabGesture(self.list_widget.viewport(), QScroller.LeftMouseButtonGesture)
        layout.addWidget(self.list_widget, stretch=1)

        btn_cancel = QPushButton("Annuler")
        btn_cancel.setMinimumHeight(44)
        btn_cancel.clicked.connect(self.reject)
        layout.addWidget(btn_cancel)

        self.load_dir(self.current_dir)

    def load_dir(self, folder: str):
        if not os.path.isdir(folder):
            return
        self.current_dir = folder
        self.dir_label.setText(folder)
        self.list_widget.clear()
        try:
            entries = sorted(os.listdir(folder), key=lambda s: s.lower())
        except PermissionError:
            QMessageBox.warning(
                self,
                "Permission requise",
                "Appuyez sur « Autoriser fichiers » puis activez CsvDiff.",
            )
            return

        file_count = 0
        for name in entries:
            full = os.path.join(folder, name)
            if os.path.isdir(full):
                self.list_widget.addItem(f"📁 {name}")
            elif name.lower().endswith((".csv", ".txt", ".tsv")):
                self.list_widget.addItem(f"📄 {name}")
                file_count += 1

        if file_count == 0 and folder == "/storage/emulated/0/Download":
            self.dir_label.setText(
                f"{folder}\n(Aucun CSV visible : appuyez sur « Autoriser fichiers »)"
            )

    def go_up(self):
        parent = os.path.dirname(self.current_dir)
        if parent and parent != self.current_dir:
            self.load_dir(parent)

    def on_item_clicked(self, item):
        text = item.text()
        name = text[2:]
        full = os.path.join(self.current_dir, name)
        if os.path.isdir(full):
            self.load_dir(full)
        else:
            self.selected_path = full
            self.accept()

class CsvDiffWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Comparateur CSV")

        self.old_data = None
        self.new_data = None
        self.result_cols: list[str] = []
        self.result_rows: list[dict[str, str]] = []

        central = QWidget()
        self.setCentralWidget(central)
        self.setStyleSheet(APP_STYLESHEET)
        layout = QVBoxLayout(central)

        self.path_old = QLineEdit()
        self.path_old.setPlaceholderText("Ancien fichier CSV (référence)")
        self.path_old.setReadOnly(True)
        btn_old = QPushButton("Choisir CSV 1")
        btn_old.setMinimumHeight(44)
        btn_old.clicked.connect(lambda: self.pick_file(is_old=True))

        row1 = QHBoxLayout()
        row1.addWidget(self.path_old)
        row1.addWidget(btn_old)
        layout.addLayout(row1)

        self.path_new = QLineEdit()
        self.path_new.setPlaceholderText("Nouveau fichier CSV (à comparer)")
        self.path_new.setReadOnly(True)
        btn_new = QPushButton("Choisir CSV 2")
        btn_new.setMinimumHeight(44)
        btn_new.clicked.connect(lambda: self.pick_file(is_old=False))

        row2 = QHBoxLayout()
        row2.addWidget(self.path_new)
        row2.addWidget(btn_new)
        layout.addLayout(row2)

        key_row = QHBoxLayout()
        key_row.addWidget(QLabel("Colonne clé :"))
        self.key_combo = QComboBox()
        self.key_combo.setMinimumHeight(42)
        key_row.addWidget(self.key_combo, stretch=1)
        layout.addLayout(key_row)

        actions = QHBoxLayout()
        btn_compare = QPushButton("Comparer")
        btn_compare.setMinimumHeight(44)
        btn_compare.clicked.connect(self.run_comparison)
        actions.addWidget(btn_compare)

        self.btn_export = QPushButton("Exporter CSV")
        self.btn_export.setMinimumHeight(44)
        self.btn_export.setEnabled(False)
        self.btn_export.clicked.connect(self.export_csv)
        actions.addWidget(self.btn_export)
        layout.addLayout(actions)

        self.status_label = QLabel("Sélectionnez deux fichiers CSV.")
        layout.addWidget(self.status_label)

        self.table = QTableWidget()
        self.table.setAlternatingRowColors(False)
        QScroller.grabGesture(self.table.viewport(), QScroller.LeftMouseButtonGesture)
        layout.addWidget(self.table, stretch=1)

    def pick_file(self, is_old: bool):
        if IS_ANDROID:
            picker = AndroidFilePicker(DEFAULT_DIR, self)
            if picker.exec() != QDialog.Accepted or not picker.selected_path:
                return
            path = picker.selected_path
        else:
            path, _ = QFileDialog.getOpenFileName(
                self, "Ouvrir un fichier CSV", "", "Fichiers CSV (*.csv);;Tous (*.*)"
            )
            if not path:
                return

        try:
            headers, rows = load_csv(path)
        except Exception as exc:
            QMessageBox.critical(self, "Erreur de lecture", str(exc))
            return

        display_name = os.path.basename(path)
        if is_old:
            self.old_data = (headers, rows)
            self.path_old.setText(display_name)
            self.path_old.setToolTip(path)
        else:
            self.new_data = (headers, rows)
            self.path_new.setText(display_name)
            self.path_new.setToolTip(path)

        self.status_label.setText(f"Chargé : {display_name} ({len(rows)} lignes)")
        self.refresh_keys()

    def refresh_keys(self):
        self.key_combo.clear()
        if self.old_data and self.new_data:
            common = [c for c in self.old_data[0] if c in self.new_data[0]]
            self.key_combo.addItems(common)

    def run_comparison(self):
        if not self.old_data or not self.new_data:
            QMessageBox.warning(self, "Fichiers manquants", "Chargez les deux CSV.")
            return
        key = self.key_combo.currentText()
        if not key:
            QMessageBox.warning(self, "Clé manquante", "Aucune colonne commune trouvée.")
            return

        self.result_cols, self.result_rows = compare_tables(
            self.old_data[0],
            self.old_data[1],
            self.new_data[0],
            self.new_data[1],
            key,
        )
        self.populate_table()
        self.btn_export.setEnabled(bool(self.result_rows))
        self.status_label.setText(f"{len(self.result_rows)} différence(s) trouvée(s).")

    def populate_table(self):
        self.table.clear()
        self.table.setRowCount(len(self.result_rows))
        self.table.setColumnCount(len(self.result_cols))
        self.table.setHorizontalHeaderLabels(self.result_cols)

        default_bg = QColor("#1e1e1e")
        white_text = QColor("#ffffff")

        for r, row in enumerate(self.result_rows):
            status = row["Statut"]
            bg = COLORS.get(status)
            for c, col in enumerate(self.result_cols):
                val = str(row.get(col, ""))
                item = QTableWidgetItem(val)
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                if bg and (col == "Statut" or " -> " in val or status != "Modifié"):
                    item.setBackground(bg)
                else:
                    item.setBackground(default_bg)
                item.setForeground(white_text)
                self.table.setItem(r, c, item)

        self.table.resizeColumnsToContents()

    def export_csv(self):
        if IS_ANDROID:
            os.makedirs(DEFAULT_DIR, exist_ok=True)
            path = os.path.join(DEFAULT_DIR, "differences.csv")
        else:
            path, _ = QFileDialog.getSaveFileName(
                self, "Enregistrer le rapport", "differences.csv", "Fichiers CSV (*.csv)"
            )
            if not path:
                return

        try:
            buf = io.StringIO(newline="")
            writer = csv.DictWriter(buf, fieldnames=self.result_cols, delimiter=";")
            writer.writeheader()
            writer.writerows(self.result_rows)
            with open(path, "wb") as f:
                f.write(buf.getvalue().encode("utf-8-sig"))
            self.status_label.setText(f"Exporté : {path}")
            QMessageBox.information(self, "Export réussi", f"Fichier enregistré dans :\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Erreur d'export", str(exc))

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = CsvDiffWindow()
    window.show()
    sys.exit(app.exec())
