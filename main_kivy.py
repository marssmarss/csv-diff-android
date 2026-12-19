import csv
import io
import os
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput

IS_ANDROID = os.path.exists("/storage/emulated/0")
DEFAULT_DIR = "/storage/emulated/0/Download" if IS_ANDROID else os.path.expanduser("~")

COLORS = {
    "Ajouté": (0.137, 0.431, 0.055, 1),
    "Supprimé": (0.431, 0.055, 0.090, 1),
    "Modifié": (0.780, 0.220, 0.031, 1),
    "Neutre": (0.12, 0.12, 0.12, 1),
    "Header": (0.20, 0.20, 0.20, 1),
}

def request_android_permissions():
    if not IS_ANDROID:
        return
    try:
        from android.permissions import Permission, request_permissions
        request_permissions([
            Permission.READ_EXTERNAL_STORAGE,
            Permission.WRITE_EXTERNAL_STORAGE,
        ])
    except Exception:
        pass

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

def compare_tables(cols_old, rows_old, cols_new, rows_new, key):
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

class ColoredCell(Label):
    def __init__(self, text: str, bg_color: tuple, bold: bool = False, **kwargs):
        super().__init__(
            text=text,
            bold=bold,
            color=(1, 1, 1, 1),
            size_hint=(None, None),
            height=dp(42),
            halign="left",
            valign="middle",
            padding=(dp(10), dp(4)),
            **kwargs,
        )
        self.width = max(dp(130), dp(len(text) * 9 + 24))
        self.text_size = (self.width - dp(20), self.height)
        with self.canvas.before:
            Color(*bg_color)
            self._rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._update_rect, size=self._update_rect)

    def _update_rect(self, *_):
        self._rect.pos = self.pos
        self._rect.size = self.size

class CsvDiffKivyApp(App):
    def build(self):
        self.title = "Comparateur CSV"
        Window.clearcolor = (0.09, 0.09, 0.09, 1)
        Clock.schedule_once(lambda *_: request_android_permissions(), 0.5)

        self.old_data = None
        self.new_data = None
        self.result_cols = []
        self.result_rows = []

        root = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))

        row1 = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        self.path_old = TextInput(
            hint_text="Ancien fichier CSV (référence)",
            readonly=True,
            background_color=(0.14, 0.14, 0.14, 1),
            foreground_color=(1, 1, 1, 1),
            cursor_color=(1, 1, 1, 1),
        )
        btn_old = Button(text="Choisir CSV 1", size_hint_x=None, width=dp(140))
        btn_old.bind(on_release=lambda *_: self.open_picker(is_old=True))
        row1.add_widget(self.path_old)
        row1.add_widget(btn_old)
        root.add_widget(row1)

        row2 = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        self.path_new = TextInput(
            hint_text="Nouveau fichier CSV (à comparer)",
            readonly=True,
            background_color=(0.14, 0.14, 0.14, 1),
            foreground_color=(1, 1, 1, 1),
            cursor_color=(1, 1, 1, 1),
        )
        btn_new = Button(text="Choisir CSV 2", size_hint_x=None, width=dp(140))
        btn_new.bind(on_release=lambda *_: self.open_picker(is_old=False))
        row2.add_widget(self.path_new)
        row2.add_widget(btn_new)
        root.add_widget(row2)

        key_row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        key_row.add_widget(Label(text="Colonne clé :", size_hint_x=None, width=dp(110), color=(1, 1, 1, 1)))
        self.key_spinner = Spinner(text="Aucune", values=[])
        key_row.add_widget(self.key_spinner)
        root.add_widget(key_row)

        actions = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        btn_compare = Button(text="Comparer")
        btn_compare.bind(on_release=self.run_comparison)
        actions.add_widget(btn_compare)

        self.btn_export = Button(text="Exporter CSV", disabled=True)
        self.btn_export.bind(on_release=self.export_csv)
        actions.add_widget(self.btn_export)
        root.add_widget(actions)

        self.status_label = Label(
            text="Sélectionnez deux fichiers CSV.",
            size_hint_y=None,
            height=dp(30),
            color=(0.85, 0.85, 0.85, 1),
        )
        root.add_widget(self.status_label)

        scroll = ScrollView(
            do_scroll_x=True,
            do_scroll_y=True,
            bar_width=dp(18),
            scroll_type=["bars", "content"],
        )
        self.grid = GridLayout(cols=1, size_hint=(None, None), spacing=dp(2))
        self.grid.bind(minimum_width=self.grid.setter("width"), minimum_height=self.grid.setter("height"))
        scroll.add_widget(self.grid)
        root.add_widget(scroll)

        return root

    def show_message(self, title: str, msg: str):
        content = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        content.add_widget(Label(text=msg, color=(1, 1, 1, 1)))
        btn = Button(text="OK", size_hint_y=None, height=dp(44))
        popup = Popup(title=title, content=content, size_hint=(0.85, 0.4))
        btn.bind(on_release=popup.dismiss)
        content.add_widget(btn)
        popup.open()

    def open_picker(self, is_old: bool):
        request_android_permissions()
        start = DEFAULT_DIR if os.path.isdir(DEFAULT_DIR) else "/"
        box = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        chooser = FileChooserListView(path=start, filters=["*.csv", "*.CSV", "*.txt", "*.tsv"])
        box.add_widget(chooser)

        btns = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        btn_dl = Button(text="Download")
        btn_ok = Button(text="Ouvrir")
        btn_cancel = Button(text="Annuler")
        btns.add_widget(btn_dl)
        btns.add_widget(btn_ok)
        btns.add_widget(btn_cancel)
        box.add_widget(btns)

        popup = Popup(title="Choisir un fichier CSV", content=box, size_hint=(0.95, 0.9))

        btn_dl.bind(on_release=lambda *_: setattr(chooser, "path", DEFAULT_DIR) if os.path.isdir(DEFAULT_DIR) else None)
        btn_cancel.bind(on_release=popup.dismiss)

        def confirm(*_):
            if not chooser.selection:
                return
            path = chooser.selection[0]
            popup.dismiss()
            self.load_selected(path, is_old)

        btn_ok.bind(on_release=confirm)
        popup.open()

    def load_selected(self, path: str, is_old: bool):
        try:
            headers, rows = load_csv(path)
        except Exception as exc:
            self.show_message("Erreur de lecture", str(exc))
            return

        name = os.path.basename(path)
        if is_old:
            self.old_data = (headers, rows)
            self.path_old.text = name
        else:
            self.new_data = (headers, rows)
            self.path_new.text = name

        self.status_label.text = f"Chargé : {name} ({len(rows)} lignes)"
        if self.old_data and self.new_data:
            common = [c for c in self.old_data[0] if c in self.new_data[0]]
            self.key_spinner.values = common
            self.key_spinner.text = common[0] if common else "Aucune"

    def run_comparison(self, *_):
        if not self.old_data or not self.new_data:
            self.show_message("Fichiers manquants", "Chargez les deux CSV.")
            return
        key = self.key_spinner.text
        if not key or key == "Aucune":
            self.show_message("Clé manquante", "Aucune colonne commune trouvée.")
            return

        self.result_cols, self.result_rows = compare_tables(
            self.old_data[0], self.old_data[1],
            self.new_data[0], self.new_data[1],
            key,
        )
        self.populate_table()
        self.btn_export.disabled = not bool(self.result_rows)
        self.status_label.text = f"{len(self.result_rows)} différence(s) trouvée(s)."

    def populate_table(self):
        self.grid.clear_widgets()
        if not self.result_cols:
            return
        self.grid.cols = len(self.result_cols)

        for col in self.result_cols:
            self.grid.add_widget(ColoredCell(col, COLORS["Header"], bold=True))

        for row in self.result_rows:
            status = row["Statut"]
            bg = COLORS.get(status, COLORS["Neutre"])
            for col in self.result_cols:
                val = str(row.get(col, ""))
                cell_bg = bg if (col == "Statut" or " -> " in val or status != "Modifié") else COLORS["Neutre"]
                self.grid.add_widget(ColoredCell(val, cell_bg))

    def export_csv(self, *_):
        os.makedirs(DEFAULT_DIR, exist_ok=True)
        path = os.path.join(DEFAULT_DIR, "differences.csv")
        try:
            buf = io.StringIO(newline="")
            writer = csv.DictWriter(buf, fieldnames=self.result_cols, delimiter=";")
            writer.writeheader()
            writer.writerows(self.result_rows)
            with open(path, "wb") as f:
                f.write(buf.getvalue().encode("utf-8-sig"))
            self.status_label.text = f"Exporté : {path}"
            self.show_message("Export réussi", f"Fichier enregistré dans :\n{path}")
        except Exception as exc:
            self.show_message("Erreur d'export", str(exc))

if __name__ == "__main__":
    CsvDiffKivyApp().run()
