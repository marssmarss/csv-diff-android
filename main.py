import csv
import io
import sys
from PySide6.QtCore import QFile, QIODevice, Qt, QTimer, QUrl
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

IS_ANDROID = sys.platform == "android"
if IS_ANDROID:
    from PySide6.QtCore import QAndroidApplication, QJniObject

COLORS = {
    "Ajouté": QColor("#236e0e"),
    "Supprimé": QColor("#6e0e17"),
    "Modifié": QColor("#c73808"),
}


def read_android_uri(uri_str: str) -> bytes:
    context = QJniObject(QAndroidApplication.context())
    resolver = context.callObjectMethod(
        "getContentResolver", "()Landroid/content/ContentResolver;"
    )
    uri = QJniObject.callStaticObjectMethod(
        "android/net/Uri",
        "parse",
        "(Ljava/lang/String;)Landroid/net/Uri;",
        QJniObject.fromString(uri_str),
    )
    stream = resolver.callObjectMethod(
        "openInputStream",
        "(Landroid/net/Uri;)Ljava/io/InputStream;",
        uri.object(),
    )
    if not stream.isValid():
        raise OSError("Impossible d'ouvrir le flux Android.")
    baos = QJniObject("java/io/ByteArrayOutputStream")
    buf = QJniObject.callStaticObjectMethod(
        "java/lang/reflect/Array",
        "newInstance",
        "(Ljava/lang/Class;I)Ljava/lang/Object;",
        QJniObject.findClass("java/lang/Byte").object(),
        8192,
    )
    # Lecture directe via QFile en priorité, sinon flux Java
    stream.callMethod("close", "()V")
    qfile = QFile(uri_str)
    if qfile.open(QIODevice.ReadOnly):
        data = bytes(qfile.readAll())
        qfile.close()
        return data
    raise OSError("Lecture du fichier impossible.")


def read_raw_bytes(path: str) -> bytes:
    qfile = QFile(path)
    if qfile.open(QIODevice.ReadOnly):
        data = bytes(qfile.readAll())
        qfile.close()
        return data
    if IS_ANDROID and path.startswith("content://"):
        return read_android_uri(path)
    local_path = QUrl(path).toLocalFile() if path.startswith("file://") else path
    with open(local_path, "rb") as f:
        return f.read()


def write_raw_bytes(path: str, data: bytes) -> None:
    qfile = QFile(path)
    if qfile.open(QIODevice.WriteOnly | QIODevice.Truncate):
        written = qfile.write(data)
        qfile.close()
        if written == -1:
            raise OSError("Écriture impossible dans le fichier sélectionné.")
        return
    local_path = QUrl(path).toLocalFile() if path.startswith("file://") else path
    with open(local_path, "wb") as f:
        f.write(data)


def load_csv(path: str) -> tuple[list[str], list[dict[str, str]]]:
    raw = read_raw_bytes(path)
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
        self.setStyleSheet("""
            QLineEdit {
                background-color: #1e1e1e;
                color: #ffffff;
                border: 1px solid #555555;
                border-radius: 6px;
                padding: 8px;
            }
        """)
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
        self.key_combo.setMinimumHeight(40)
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
        layout.addWidget(self.table, stretch=1)

    def pick_file(self, is_old: bool):
        if IS_ANDROID:
            self._pick_android_intent(is_old=is_old, is_save=False)
        else:
            path, _ = QFileDialog.getOpenFileName(
                self, "Ouvrir un fichier CSV", "", "Fichiers CSV (*.csv);;Tous (*.*)"
            )
            if path:
                self._load_picked_path(path, is_old)

    def _pick_android_intent(self, is_old: bool, is_save: bool):
        action = (
            "android.intent.action.CREATE_DOCUMENT"
            if is_save
            else "android.intent.action.OPEN_DOCUMENT"
        )
        intent = QJniObject(
            "android/content/Intent",
            "(Ljava/lang/String;)V",
            QJniObject.fromString(action),
        )
        intent.callObjectMethod(
            "addCategory",
            "(Ljava/lang/String;)Landroid/content/Intent;",
            QJniObject.fromString("android.intent.category.OPENABLE"),
        )
        intent.callObjectMethod(
            "setType",
            "(Ljava/lang/String;)Landroid/content/Intent;",
            QJniObject.fromString("*/*"),
        )
        if is_save:
            intent.callObjectMethod(
                "putExtra",
                "(Ljava/lang/String;Ljava/lang/String;)Landroid/content/Intent;",
                QJniObject.fromString("android.intent.extra.TITLE"),
                QJniObject.fromString("differences.csv"),
            )

        def on_result(request_code: int, result_code: int, data: QJniObject):
            if result_code != -1 or not data or not data.isValid():
                QTimer.singleShot(0, lambda: self.status_label.setText("Sélection annulée."))
                return
            uri = data.callObjectMethod("getData", "()Landroid/net/Uri;")
            if not uri or not uri.isValid():
                return
            uri_str = uri.toString()
            if is_save:
                QTimer.singleShot(0, lambda: self._save_to_path(uri_str))
            else:
                QTimer.singleShot(0, lambda: self._load_picked_path(uri_str, is_old))

        QAndroidApplication.startActivity(intent, 1001 if not is_save else 1002, on_result)

    def _load_picked_path(self, path: str, is_old: bool):
        try:
            headers, rows = load_csv(path)
        except Exception as exc:
            QMessageBox.critical(self, "Erreur de lecture", str(exc))
            return

        display_name = QUrl.fromPercentEncoding(path.encode("utf-8")).split("/")[-1]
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

        for r, row in enumerate(self.result_rows):
            status = row["Statut"]
            bg = COLORS.get(status)
            for c, col in enumerate(self.result_cols):
                val = str(row.get(col, ""))
                item = QTableWidgetItem(val)
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                if bg and (col == "Statut" or " -> " in val or status != "Modifié"):
                    item.setBackground(bg)
                    item.setForeground(QColor("#ffffff"))
                self.table.setItem(r, c, item)

        self.table.resizeColumnsToContents()

    def export_csv(self):
        if IS_ANDROID:
            self._pick_android_intent(is_old=False, is_save=True)
        else:
            path, _ = QFileDialog.getSaveFileName(
                self, "Enregistrer le rapport", "differences.csv", "Fichiers CSV (*.csv)"
            )
            if path:
                self._save_to_path(path)

    def _save_to_path(self, path: str):
        try:
            buf = io.StringIO(newline="")
            writer = csv.DictWriter(buf, fieldnames=self.result_cols, delimiter=";")
            writer.writeheader()
            writer.writerows(self.result_rows)
            write_raw_bytes(path, buf.getvalue().encode("utf-8-sig"))
            self.status_label.setText("Rapport CSV exporté.")
        except Exception as exc:
            QMessageBox.critical(self, "Erreur d'export", str(exc))


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = CsvDiffWindow()
    window.show()
    sys.exit(app.exec())
