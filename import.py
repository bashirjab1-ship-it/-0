# ==================================
# الملف: db_import.py (نسخة نظيفة — بدون pandas — تدعم الملفات الكبيرة)
# ==================================

import os
import sys
import logging
import sqlite3
import re
import json
import csv
import tempfile
import warnings
import threading
import traceback
import xml.etree.ElementTree as ET
from openpyxl import load_workbook

from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.popup import Popup
from kivy.core.text import LabelBase
from kivy.core.clipboard import Clipboard
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.scrollview import ScrollView
from kivy.uix.gridlayout import GridLayout
from kivy.uix.togglebutton import ToggleButton
from kivy.uix.progressbar import ProgressBar
from kivy.clock import Clock
from kivy.logger import Logger
from kivy.lang import Builder
from kivy.properties import StringProperty, BooleanProperty, NumericProperty
from kivy.resources import resource_find
from kivy.utils import platform
from bidi.algorithm import get_display
import arabic_reshaper

warnings.filterwarnings("ignore", category=FutureWarning)


# ==================== التقاط الأخطاء ====================
def _install_excepthook():
    def _hook(exc_type, exc_value, exc_tb):
        msg = ''.join(traceback.format_exception(exc_type, exc_value, exc_tb))
        logging.error("UNHANDLED:\n" + msg)
    sys.excepthook = _hook


_install_excepthook()


logging.basicConfig(
    filename='import_errors.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)


# ==================== الخط العربي ====================
def register_arabic_font_safe():
    if 'ArabicFont' in LabelBase._fonts:
        return 'ArabicFont'
    candidates = [
        resource_find('fonts/Amiri-Bold.ttf'),
        resource_find('fonts/Amiri-Regular.ttf'),
        '/storage/emulated/0/Bas/Fonts/Amiri-1.001/Amiri-1.001/Amiri-Bold.ttf',
        '/storage/emulated/0/Bas/fonts/Amiri-Regular.ttf',
        '/system/fonts/NotoNaskhArabic-Regular.ttf',
        '/system/fonts/DroidNaskh-Regular.ttf',
        '/system/fonts/NotoSansArabic-Regular.ttf',
    ]
    for p in candidates:
        if p and os.path.isfile(p):
            try:
                LabelBase.register(name='ArabicFont', fn_regular=p)
                return 'ArabicFont'
            except Exception as e:
                logging.error(f"خطأ في الخط {p}: {e}")
    return 'Roboto'


FONT_NAME = register_arabic_font_safe()
USE_CUSTOM_FONT = FONT_NAME == 'ArabicFont'

COLORS = {
    'background': (0.95, 0.95, 0.95, 1),
    'primary': (0.2, 0.6, 0.8, 1),
    'success': (0.2, 0.8, 0.4, 1),
    'warning': (1, 0.8, 0.2, 1),
    'error': (0.8, 0.2, 0.2, 1),
}


def arabic_text(text):
    if not text:
        return ''
    try:
        return get_display(arabic_reshaper.reshape(str(text)))
    except Exception:
        return str(text)


# ==================== مسار قاعدة البيانات ====================
def _get_database_path():
    """دائماً /storage/emulated/0/Bas/costoms.db — يُنشئ المجلد إن لم يكن موجوداً"""
    base = '/storage/emulated/0/Bas'
    try:
        os.makedirs(base, exist_ok=True)
    except Exception:
        pass
    return os.path.join(base, 'costoms.db')


database_path = _get_database_path()





# ==================== تحويل الصيغ إلى CSV ====================
def _detect_csv_encoding(file_path):
    for enc in ['utf-8-sig', 'utf-8', 'utf-16', 'windows-1256', 'iso-8859-6', 'latin1']:
        try:
            with open(file_path, 'r', encoding=enc) as f:
                f.read(1024)
            return enc
        except (UnicodeDecodeError, UnicodeError):
            continue
    return 'utf-8'


def _write_csv_from_rows(rows, csv_path, headers=None):
    if not rows:
        with open(csv_path, 'w', encoding='utf-8-sig', newline='') as f:
            if headers:
                csv.writer(f).writerow(headers)
        return csv_path
    if isinstance(rows[0], dict):
        if headers is None:
            headers = []
            for r in rows:
                for k in r.keys():
                    if k not in headers:
                        headers.append(k)
        with open(csv_path, 'w', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, fieldnames=headers)
            w.writeheader()
            for r in rows:
                w.writerow({k: ('' if r.get(k) is None else r.get(k)) for k in headers})
    else:
        with open(csv_path, 'w', encoding='utf-8-sig', newline='') as f:
            w = csv.writer(f)
            if headers:
                w.writerow(headers)
            w.writerows(rows)
    return csv_path


def convert_excel_to_csv(excel_path, csv_path, progress_callback=None):
    try:
        if progress_callback:
            progress_callback(arabic_text("قراءة Excel..."), 10)
        wb = load_workbook(filename=excel_path, read_only=True, data_only=True)
        ws = wb.active
        total = ws.max_row or 0
        with open(csv_path, 'w', encoding='utf-8-sig', newline='') as f:
            w = csv.writer(f)
            for i, row in enumerate(ws.iter_rows(values_only=True)):
                w.writerow(['' if v is None else v for v in row])
                if progress_callback and total and i % 100 == 0:
                    progress_callback(arabic_text(f"قراءة {i+1}/{total}"), 10 + (i / total) * 80)
        wb.close()
        if progress_callback:
            progress_callback(arabic_text("تم!"), 100)
        return csv_path
    except Exception as e:
        logging.error(f"Excel: {e}", exc_info=True)
        raise


def convert_json_to_csv(json_path, csv_path, progress_callback=None):
    try:
        if progress_callback:
            progress_callback(arabic_text("قراءة JSON..."), 10)
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if isinstance(data, list):
            rows = data
        elif isinstance(data, dict):
            rows = None
            for v in data.values():
                if isinstance(v, list):
                    rows = v
                    break
            rows = rows or [data]
        else:
            raise ValueError("JSON غير مدعوم")
        _write_csv_from_rows(rows, csv_path)
        if progress_callback:
            progress_callback(arabic_text("تم!"), 100)
        return csv_path
    except Exception as e:
        logging.error(f"JSON: {e}", exc_info=True)
        raise


def convert_xml_to_csv(xml_path, csv_path, progress_callback=None):
    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()
        rows = []
        headers = []
        total = len(root)
        for i, item in enumerate(root):
            r = {}
            for child in item:
                if child.tag not in headers:
                    headers.append(child.tag)
                r[child.tag] = child.text
            rows.append(r)
            if progress_callback and total and i % 100 == 0:
                progress_callback(arabic_text(f"{i+1}/{total}"), 40 + (i / total) * 50)
        _write_csv_from_rows(rows, csv_path, headers=headers)
        if progress_callback:
            progress_callback(arabic_text("تم!"), 100)
        return csv_path
    except Exception as e:
        logging.error(f"XML: {e}", exc_info=True)
        raise


def convert_to_csv(input_path, output_path=None, progress_callback=None):
    try:
        ext = os.path.splitext(input_path)[1].lower()
        if ext == '.csv':
            return input_path
        if output_path is None:
            output_path = os.path.join(
                tempfile.gettempdir(),
                os.path.basename(input_path).rsplit('.', 1)[0] + '_converted.csv'
            )
        if ext in ['.xlsx', '.xls']:
            return convert_excel_to_csv(input_path, output_path, progress_callback)
        if ext == '.json':
            return convert_json_to_csv(input_path, output_path, progress_callback)
        if ext == '.xml':
            return convert_xml_to_csv(input_path, output_path, progress_callback)
        raise ValueError(f"صيغة غير مدعومة: {ext}")
    except Exception as e:
        logging.error(f"Convert: {e}", exc_info=True)
        raise


# ==================== دوال مساعدة ====================
def validate_date_text(date_str):
    if not date_str or str(date_str).strip() in ['', 'None', 'nan', 'NULL', 'null']:
        return None
    s = str(date_str).strip()
    patterns = [
        r'^\d{4}-\d{1,2}-\d{1,2}$', r'^\d{1,2}-\d{1,2}-\d{4}$',
        r'^\d{1,2}/\d{1,2}/\d{4}$', r'^\d{4}/\d{1,2}/\d{1,2}$',
        r'^\d{8}$', r'^\d{1,2}\s+\d{1,2}\s+\d{4}$'
    ]
    for p in patterns:
        if re.match(p, s):
            try:
                if '-' in s:
                    parts = s.split('-')
                    return f"{parts[0]}-{parts[1].zfill(2)}-{parts[2].zfill(2)}" if len(parts[0]) == 4 else f"{parts[2]}-{parts[1].zfill(2)}-{parts[0].zfill(2)}"
                if '/' in s:
                    parts = s.split('/')
                    return f"{parts[0]}-{parts[1].zfill(2)}-{parts[2].zfill(2)}" if len(parts[0]) == 4 else f"{parts[2]}-{parts[1].zfill(2)}-{parts[0].zfill(2)}"
                if ' ' in s:
                    parts = s.split()
                    return f"{parts[2]}-{parts[1].zfill(2)}-{parts[0].zfill(2)}"
                if len(s) == 8:
                    if int(s[:4]) > 1900:
                        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
                    return f"{s[4:8]}-{s[2:4]}-{s[:2]}"
            except Exception:
                continue
    return s


def check_file_format(file_path):
    try:
        if not os.path.exists(file_path):
            return False, "الملف غير موجود"
        ext = os.path.splitext(file_path)[1].lower()
        if ext in ['.csv', '.xlsx', '.xls', '.json', '.xml']:
            return True, ext
        return False, f"صيغة غير مدعومة: {ext}"
    except Exception as e:
        return False, str(e)


def check_table_exists(conn, table_name):
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table_name,))
    return cur.fetchone() is not None


def create_table_if_not_exists(conn, table_name, columns_with_types):
    if not check_table_exists(conn, table_name):
        cur = conn.cursor()
        cols = []
        has_id = any(c.lower() == 'id' for c in columns_with_types.keys())
        if has_id:
            for c, t in columns_with_types.items():
                if c.lower() == 'id':
                    cols.append('id INTEGER PRIMARY KEY')
                else:
                    cols.append(f'"{c}" {t}')
        else:
            cols.append('id INTEGER PRIMARY KEY AUTOINCREMENT')
            for c, t in columns_with_types.items():
                cols.append(f'"{c}" {t}')
        cur.execute(f"CREATE TABLE {table_name} ({', '.join(cols)});")
        conn.commit()
        logging.info(f"تم إنشاء {table_name} (has_id={has_id})")
        return True
    return False


def get_existing_columns(conn, table_name):
    cur = conn.cursor()
    cur.execute(f"PRAGMA table_info({table_name})")
    return [row[1] for row in cur.fetchall()]


def add_columns_to_table(conn, table_name, new_columns):
    cur = conn.cursor()
    existing = get_existing_columns(conn, table_name)
    for col, t in new_columns.items():
        if col not in existing:
            cur.execute(f'ALTER TABLE {table_name} ADD COLUMN "{col}" {t}')
            logging.info(f"تمت إضافة {col}")


def clean_column_name(name):
    cleaned = re.sub(r'[_\s\-\.]', '', str(name).lower())
    for eng, arb in {'date': 'تاريخ', 'name': 'اسم', 'id': 'رقم',
                     'number': 'رقم', 'amount': 'مبلغ', 'price': 'سعر',
                     'quantity': 'كمية'}.items():
        cleaned = cleaned.replace(eng, arb)
    return cleaned


def levenshtein_distance(s1, s2):
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)
    if not s2:
        return len(s1)
    prev = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        cur = [i + 1]
        for j, c2 in enumerate(s2):
            cur.append(min(prev[j + 1] + 1, cur[j] + 1, prev[j] + (c1 != c2)))
        prev = cur
    return prev[-1]


def calculate_similarity(s1, s2):
    if s1 == s2:
        return 1.0
    if s1 in s2 or s2 in s1:
        return 0.9
    d = levenshtein_distance(s1, s2)
    return 1.0 - (d / max(len(s1), len(s2)))


def find_similar_columns(existing, new):
    out = {}
    for nc in new:
        nc_clean = clean_column_name(nc)
        for ec in existing:
            if calculate_similarity(nc_clean, clean_column_name(ec)) > 0.8:
                out[nc] = ec
                break
    return out


def count_csv_rows(file_path):
    """عدّ سريع للأسطر بالبايتات لتقليل زمن القراءة على الملفات الكبيرة"""
    try:
        total_lines = 0
        with open(file_path, 'rb') as f:
            while True:
                chunk = f.read(1024 * 1024)
                if not chunk:
                    break
                total_lines += chunk.count(b'\n')
        return max(0, total_lines - 1)
    except Exception:
        return 0


def iter_csv_rows(file_path):
    """مُولّد أسرع: يقرأ CSV صفاً بصفاً مع فهرسة الأعمدة لتقليل الحمل"""
    enc = _detect_csv_encoding(file_path)
    with open(file_path, 'r', encoding=enc, newline='') as f:
        reader = csv.reader(f)
        try:
            headers = next(reader)
        except StopIteration:
            return
        headers = [h.strip() if isinstance(h, str) else (str(h).strip() if h is not None else '') for h in headers]
        n_cols = len(headers)
        null_tokens = {'', ' ', 'NULL', 'null', 'None', 'none'}
        yield headers, None  # الرأس أولاً

        for row in reader:
            if len(row) < n_cols:
                row = list(row) + [''] * (n_cols - len(row))
            cleaned = {}
            for i, h in enumerate(headers):
                v = row[i]
                if isinstance(v, str):
                    v = v.strip()
                    if v in null_tokens:
                        v = None
                elif v is None:
                    v = None
                else:
                    v = str(v).strip()
                    if v in null_tokens:
                        v = None
                cleaned[h] = v
            yield headers, cleaned






def read_csv_headers_only(file_path):
    """قراءة الرأس فقط — مفيد للتحقق من الأعمدة"""
    enc = _detect_csv_encoding(file_path)
    with open(file_path, 'r', encoding=enc, newline='') as f:
        reader = csv.reader(f)
        try:
            headers = next(reader)
        except StopIteration:
            return []
    return [str(h).strip() if h is not None else '' for h in headers]


# ==================== KV / واجهة ====================
Builder.load_string('''
<FileManagerGUI>:
    orientation: 'vertical'
    padding: dp(5)
    spacing: dp(5)
    canvas.before:
        Color:
            rgba: 0.95, 0.95, 0.95, 1
        Rectangle:
            pos: self.pos
            size: self.size

<CustomFileManagerContent>:
    orientation: 'vertical'
    spacing: dp(5)
    padding: dp(5)
''')


from kivy.utils import platform


def get_contrast_color(bg):
    brightness = (bg[0] * 299 + bg[1] * 587 + bg[2] * 114) / 1000
    return (0.1, 0.1, 0.1, 1) if brightness > 0.5 else (1, 1, 1, 1)


def _detect_sd_card_paths():
    candidates = ['/storage/3665-6534']
    if os.path.isdir('/storage'):
        try:
            for entry in os.listdir('/storage'):
                if entry in ('emulated', 'self'):
                    continue
                full = os.path.join('/storage', entry)
                if os.path.isdir(full) and full not in candidates:
                    candidates.append(full)
        except OSError:
            pass
    return [p for p in candidates if os.path.exists(p) and os.access(p, os.R_OK)]


class CustomFileManagerContent(BoxLayout):
    def __init__(self, path, use_custom_font, on_select=None, **kwargs):
        super().__init__(**kwargs)
        self.path = path
        self.use_custom_font = use_custom_font
        self.on_select = on_select
        self.orientation = 'vertical'
        self.spacing = dp(6)
        self.padding = dp(6)
        # ⬇️⬇️⬇️ هذان السطران كانا مفقودين ⬇️⬇️⬇️
        self.size_hint_y = None
        self.bind(minimum_height=self.setter('height'))
        # ⬆️⬆️⬆️
        self.sd_card_paths = _detect_sd_card_paths()
        self.sd_card_path = self.sd_card_paths[0] if self.sd_card_paths else '/storage/3665-6534'
        self.file_grid = GridLayout(cols=1, spacing=dp(6), size_hint_y=None)
        self.file_grid.bind(minimum_height=self.file_grid.setter('height'))
        self.add_widget(self.file_grid)
        Clock.schedule_once(lambda dt: self.populate_files(), 0.05)

    def _font_name(self):
        return 'ArabicFont' if self.use_custom_font else 'Roboto'

    def populate_files(self):
        try:
            self.file_grid.clear_widgets()
            self._show_storages()
            
            roots = {'/storage/emulated/0', '/storage/emulated/0/', '/', self.sd_card_path}
            if self.path not in roots:
                bg = (0.15, 0.15, 0.15, 1)
                b = Button(
                    text=arabic_text('🔙 رجوع'), size_hint_y=None, height=dp(55),
                    font_name=self._font_name(), background_color=bg,
                    color=get_contrast_color(bg), background_normal='', bold=True
                )
                b.bind(on_press=lambda _x: self.navigate_up())
                self.file_grid.add_widget(b)
    
            # عرض المسار الحالي
            self.file_grid.add_widget(Label(
                text=arabic_text(f"📁 {self.path}"),
                font_name=self._font_name(), size_hint_y=None, height=dp(35),
                color=(0.3, 0.3, 0.3, 1), font_size='13sp'
            ))
    
            if not os.path.exists(self.path):
                self.file_grid.add_widget(Label(
                    text=arabic_text("❌ المجلد غير موجود"),
                    font_name=self._font_name(), size_hint_y=None, height=dp(60),
                    color=(1, 0, 0, 1)
                ))
                return
    
            if not os.access(self.path, os.R_OK):
                self.file_grid.add_widget(Label(
                    text=arabic_text("🔒 لا صلاحية للقراءة — امنح إذن التخزين"),
                    font_name=self._font_name(), size_hint_y=None, height=dp(60),
                    color=(1, 0, 0, 1)
                ))
                return
    
            try:
                items = os.listdir(self.path)
                logging.info(f"[FM] {self.path} → {len(items)} عنصر")
            except PermissionError as pe:
                self.file_grid.add_widget(Label(
                    text=arabic_text(f"🔒 PermissionError: {pe}"),
                    font_name=self._font_name(), size_hint_y=None, height=dp(60),
                    color=(1, 0, 0, 1)
                ))
                return
            except Exception as e:
                self.file_grid.add_widget(Label(
                    text=arabic_text(f"⚠️ خطأ: {e}"),
                    font_name=self._font_name(), size_hint_y=None, height=dp(60),
                    color=(1, 0, 0, 1)
                ))
                return
    
            if not items:
                self.file_grid.add_widget(Label(
                    text=arabic_text("📭 المجلد فارغ"),
                    font_name=self._font_name(), size_hint_y=None, height=dp(60),
                    color=(0.5, 0.5, 0.5, 1)
                ))
                return
    
            items.sort(key=lambda x: (not os.path.isdir(os.path.join(self.path, x)), x.lower()))
            for item in items:
                full = os.path.join(self.path, item)
                is_dir = os.path.isdir(full)
                bg = (0.1, 0.4, 0.7, 1) if is_dir else (0.95, 0.95, 0.95, 1)
                icon = '📁' if is_dir else '📄'
                b = Button(
                    text=arabic_text(f'{icon} {item[:30]}'),
                    size_hint_y=None, height=dp(55),
                    font_name=self._font_name(),
                    background_color=bg, background_normal='',
                    color=get_contrast_color(bg), halign='right',
                    padding=(dp(15), 0)
                )
                b.bind(on_press=lambda _x, p=full: self.on_item_selected(p))
                self.file_grid.add_widget(b)
        except Exception as e:
            logging.error(f"populate_files: {e}", exc_info=True)

    def _show_storages(self):
        grid = GridLayout(cols=2, spacing=dp(10), size_hint_y=None, height=dp(70), padding=dp(5))
        bg = (0.2, 0.5, 0.9, 1)
        b1 = Button(
            text=arabic_text('📱 الذاكرة الداخلية'), background_color=bg,
            color=get_contrast_color(bg), background_normal='', bold=True,
            font_name=self._font_name()
        )
        b1.bind(on_press=lambda _x: self._navigate('/storage/emulated/0'))
        grid.add_widget(b1)
        if self.sd_card_paths:
            bg2 = (0.1, 0.6, 0.3, 1)
            b2 = Button(
                text=arabic_text('💾 الذاكرة الخارجية'), background_color=bg2,
                color=get_contrast_color(bg2), background_normal='', bold=True,
                font_name=self._font_name()
            )
            b2.bind(on_press=lambda _x: self._navigate(self.sd_card_paths[0]))
            grid.add_widget(b2)
        else:
            grid.add_widget(Label(
                text=arabic_text("SD غير متاحة"), color=(0.5, 0.5, 0.5, 1),
                font_name=self._font_name()
            ))
        self.file_grid.add_widget(grid)

    def _navigate(self, target):
        if os.path.exists(target):
            self.path = target
            self.populate_files()

    def navigate_up(self):
        parent = os.path.dirname(self.path.rstrip('/'))
        if parent and os.path.exists(parent):
            self.path = parent
            self.populate_files()

    def on_item_selected(self, item_path):
        if os.path.isdir(item_path):
            self.path = item_path
            self.populate_files()
        elif self.on_select:
            self.on_select(item_path)


class FileManagerGUI(BoxLayout):
    status_text = StringProperty('')
    file_path = StringProperty('')
    use_custom_font = BooleanProperty(USE_CUSTOM_FONT)
    browse_text = StringProperty('')
    copy_text = StringProperty('')

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.status_text = arabic_text('لم يتم اختيار ملف')
        self.browse_text = arabic_text('فتح مدير الملفات')
        self.copy_text = arabic_text('نسخ المسار')
        self.selected_file_path = ""
        self.file_manager_popup = None

    def copy_to_clipboard(self, *args):
        try:
            if self.file_path:
                Clipboard.copy(self.file_path)
                self.status_text = arabic_text("تم النسخ")
        except Exception as e:
            logging.error(f"copy: {e}")

    def _request_android_storage_permissions(self):
        if platform != 'android':
            return
        try:
            from android.permissions import Permission, request_permissions
            request_permissions([
                Permission.READ_EXTERNAL_STORAGE,
                Permission.WRITE_EXTERNAL_STORAGE,
            ])
        except Exception:
            pass

    def _get_initial_dir(self):
        # 1. ابحث عن مسار Pydroid (يحتوي costoms.db أو countries.txt)
        for c in ('/storage/emulated/0/Bas', '/storage/emulated/0/Download', '/storage/emulated/0/'):
            if os.path.isdir(c) and os.access(c, os.R_OK):
                try:
                    # اختبر فعلاً
                    os.listdir(c)
                    return c
                except Exception:
                    continue
        # 2. user_data_dir (دائماً متاح)
        app = App.get_running_app()
        if app and getattr(app, 'user_data_dir', None):
            return app.user_data_dir
        return os.getcwd()

    def open_file_manager(self):
        try:
            self._request_android_storage_permissions()
            # إضافة: اطلب MANAGE_EXTERNAL_STORAGE على Android 11+
            if platform == 'android':
                try:
                    from android import api_version
                    if api_version >= 30:
                        from android.permissions import Permission, request_permissions
                        # Permission.MANAGE_EXTERNAL_STORAGE متاح
                        try:
                            request_permissions([Permission.MANAGE_EXTERNAL_STORAGE])
                        except Exception:
                            pass
                except Exception:
                    pass
            ...
            self._request_android_storage_permissions()
            font = 'ArabicFont' if USE_CUSTOM_FONT else 'Roboto'
            content = BoxLayout(orientation='vertical', spacing=dp(10), padding=dp(8))
            fm = CustomFileManagerContent(
                path=self._get_initial_dir(),
                use_custom_font=USE_CUSTOM_FONT,
                on_select=self.on_file_selected
            )
            sv = ScrollView(size_hint=(1, 0.85))
            sv.add_widget(fm)
            btn_row = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(10))
            close_btn = Button(
                text=arabic_text("إغلاق"), size_hint_x=0.35,
                font_name=font, font_size='16sp',
                background_color=(0.8, 0.3, 0.3, 1), color=(1, 1, 1, 1)
            )
            btn_row.add_widget(close_btn)
            content.add_widget(sv)
            content.add_widget(btn_row)
            popup = Popup(
                title=arabic_text("مدير الملفات"),
                content=content, size_hint=(0.95, 0.85),
                title_font=font, title_size='16sp',
                separator_color=(0.7, 0.7, 0.7, 1)
            )
            self.file_manager_popup = popup
            popup.bind(on_dismiss=lambda _: setattr(self, 'file_manager_popup', None))
            close_btn.bind(on_press=lambda _: self.file_manager_popup.dismiss())
            popup.open()
        except Exception as e:
            logging.error(f"open_file_manager: {e}", exc_info=True)

    def on_file_selected(self, file_path):
        try:
            if file_path and os.path.exists(file_path):
                if self.file_manager_popup:
                    self.file_manager_popup.dismiss()
                    self.file_manager_popup = None
                self.file_path = file_path
                self.selected_file_path = file_path
                name = os.path.basename(file_path)
                if len(name) > 40:
                    stem, ext = os.path.splitext(name)
                    name = (stem[:35] + '...') + ext
                self.status_text = arabic_text(f"تم اختيار: {name}")
                if hasattr(self, 'on_file_selected_callback') and callable(self.on_file_selected_callback):
                    self.on_file_selected_callback(file_path)
            else:
                self.status_text = arabic_text("❌ الملف غير موجود")
        except Exception as e:
            logging.error(f"on_file_selected: {e}", exc_info=True)

    def show_error(self, message):
        self.status_text = arabic_text(f"❌ {message}")
from kivy.graphics import Color, Line, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.progressbar import ProgressBar
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput


class ClassicCard(BoxLayout):
    """بطاقة كلاسيكية بخلفية عاجية وحدود ذهبية رفيعة."""
    def __init__(
        self,
        bg_color=(0.99, 0.98, 0.95, 1),
        border_color=(0.76, 0.65, 0.42, 0.75),
        radius=12,
        **kwargs
    ):
        super().__init__(**kwargs)
        self._bg_color = bg_color
        self._border_color = border_color
        self._radius = dp(radius)

        with self.canvas.before:
            self._color_instr = Color(*self._bg_color)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[self._radius])
            self._border_color_instr = Color(*self._border_color)
            self._border = Line(
                rounded_rectangle=(self.x, self.y, self.width, self.height, self._radius),
                width=1.1
            )

        self.bind(pos=self._update_canvas, size=self._update_canvas)

    def _update_canvas(self, *args):
        self._rect.pos = self.pos
        self._rect.size = self.size
        self._border.rounded_rectangle = (self.x, self.y, self.width, self.height, self._radius)


def _style_button(btn, bg_color, fg_color=(0.99, 0.98, 0.95, 1), border_color=(0.76, 0.65, 0.42, 0.65)):
    btn.background_normal = ''
    btn.background_down = ''
    btn.background_color = (0, 0, 0, 0)
    btn.color = fg_color
    radius = dp(8)

    with btn.canvas.before:
        c_bg = Color(*bg_color)
        rect = RoundedRectangle(pos=btn.pos, size=btn.size, radius=[radius])
        c_bd = Color(*border_color)
        bd = Line(rounded_rectangle=(btn.x, btn.y, btn.width, btn.height, radius), width=1.0)

    def _sync(*args):
        c_bg.rgba = (bg_color[0] * 0.85, bg_color[1] * 0.85, bg_color[2] * 0.85, 1) if btn.state == 'down' else bg_color
        rect.pos = btn.pos
        rect.size = btn.size
        bd.rounded_rectangle = (btn.x, btn.y, btn.width, btn.height, radius)

    btn.bind(pos=_sync, size=_sync, state=_sync)
    _sync()


def _style_input(inp, bg_color=(1, 1, 1, 1), border_color=(0.72, 0.64, 0.49, 0.85)):
    inp.background_normal = ''
    inp.background_active = ''
    inp.background_color = (0, 0, 0, 0)
    inp.foreground_color = (0.14, 0.17, 0.22, 1)
    inp.hint_text_color = (0.52, 0.49, 0.43, 1)
    inp.cursor_color = (0.12, 0.22, 0.36, 1)
    inp.padding = [dp(12), dp(12), dp(12), dp(12)]
    radius = dp(8)

    with inp.canvas.before:
        Color(*bg_color)
        rect = RoundedRectangle(pos=inp.pos, size=inp.size, radius=[radius])
        c_bd = Color(*border_color)
        bd = Line(rounded_rectangle=(inp.x, inp.y, inp.width, inp.height, radius), width=1.0)

    def _sync(*args):
        rect.pos = inp.pos
        rect.size = inp.size
        c_bd.rgba = (0.12, 0.22, 0.36, 1) if inp.focus else border_color
        bd.rounded_rectangle = (inp.x, inp.y, inp.width, inp.height, radius)

    inp.bind(pos=_sync, size=_sync, focus=_sync)
    _sync()


class ImportManagerScreen(BoxLayout):
    last_imported_rows = 0

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.orientation = 'vertical'
        self.file_manager_gui = None
        self.converted_file_path = None
        self.temp_selected_file = None
        self._cancel_flag = False
        self._progress_default_height = dp(18)

        with self.canvas.before:
            Color(0.96, 0.94, 0.89, 1)  # خلفية كريمية كلاسيكية
            self.bg_rect = Rectangle(pos=self.pos, size=self.size)

        self.bind(pos=self._update_bg, size=self._update_bg)
        self.build_layout()
        logging.info("ImportManagerScreen ready")

    def _update_bg(self, instance, value):
        self.bg_rect.pos = instance.pos
        self.bg_rect.size = instance.size

    def set_progress_visible(self, visible: bool):
        if visible:
            self.progress_bar.opacity = 1
            self.progress_bar.height = self._progress_default_height
        else:
            self.progress_bar.value = 0
            self.progress_bar.opacity = 0
            self.progress_bar.height = 0

    def build_layout(self):
        font = 'ArabicFont' if USE_CUSTOM_FONT else ''

        CARD_IVORY = (0.99, 0.98, 0.95, 1)
        GOLD_BORDER = (0.76, 0.65, 0.42, 0.8)
        NAVY = (0.11, 0.20, 0.33, 1)
        MUTED_INK = (0.36, 0.34, 0.30, 1)
        EMERALD = (0.15, 0.42, 0.33, 1)
        SLATE_BLUE = (0.18, 0.34, 0.50, 1)
        AMBER = (0.66, 0.43, 0.16, 1)
        CRIMSON = (0.58, 0.18, 0.20, 1)

        self.scroll_view = ScrollView()

        main = BoxLayout(orientation='vertical', size_hint_y=None)
        main.bind(minimum_height=main.setter('height'))

        content = BoxLayout(
            orientation='vertical',
            padding=[dp(16), dp(18), dp(16), dp(22)],
            spacing=dp(14),
            size_hint_y=None
        )
        content.bind(minimum_height=content.setter('height'))

        # ترويسة كلاسيكية
        header_card = ClassicCard(
            orientation='vertical',
            bg_color=CARD_IVORY,
            border_color=GOLD_BORDER,
            padding=[dp(14), dp(10)],
            spacing=dp(4),
            size_hint=(1, None),
            height=dp(74)
        )
        header_card.add_widget(Label(
            text=arabic_text("إدارة واستيراد السجلات"),
            size_hint=(1, None), height=dp(28),
            font_name=font, font_size='18sp', bold=True, color=NAVY
        ))
        header_card.add_widget(Label(
            text=arabic_text("الصيغ: CSV, Excel, JSON, XML"),
            size_hint=(1, None), height=dp(22),
            font_name=font, font_size='13sp', color=MUTED_INK
        ))
        content.add_widget(header_card)

        # بطاقة اختيار الملف والاستيراد
        import_card = ClassicCard(
            orientation='vertical',
            bg_color=CARD_IVORY,
            border_color=GOLD_BORDER,
            padding=dp(14),
            spacing=dp(10),
            size_hint=(1, None),
            height=dp(208)
        )

        path_row = BoxLayout(orientation='horizontal', size_hint=(1, None), height=dp(48), spacing=dp(8))
        self.file_path_input = TextInput(
            hint_text=arabic_text("مسار الملف"),
            size_hint=(0.78, None), height=dp(48),
            font_name=font, font_size='15sp', multiline=False
        )
        _style_input(self.file_path_input)
        path_row.add_widget(self.file_path_input)

        paste_btn = Button(
            text=arabic_text("لصق"),
            size_hint=(0.22, None), height=dp(48),
            font_name=font, font_size='15sp', bold=True
        )
        _style_button(paste_btn, SLATE_BLUE)
        paste_btn.bind(on_press=self.paste_path)
        path_row.add_widget(paste_btn)
        import_card.add_widget(path_row)

        combined_btn = Button(
            text=arabic_text("📂 فتح ملف واستيراد"),
            size_hint=(1, None), height=dp(48),
            font_name=font, font_size='15sp', bold=True
        )
        _style_button(combined_btn, EMERALD)
        combined_btn.bind(on_press=self.combined_open_and_import)
        import_card.add_widget(combined_btn)

        process_btn = Button(
            text=arabic_text("⚡ معالجة الملف"),
            size_hint=(1, None), height=dp(48),
            font_name=font, font_size='15sp', bold=True
        )
        _style_button(process_btn, NAVY)
        process_btn.bind(on_press=self.process_file)
        import_card.add_widget(process_btn)

        content.add_widget(import_card)

        # بطاقة الحالة وشريط التقدم
        status_card = ClassicCard(
            orientation='vertical',
            bg_color=CARD_IVORY,
            border_color=GOLD_BORDER,
            padding=[dp(14), dp(12)],
            spacing=dp(8),
            size_hint=(1, None),
            height=dp(116)
        )
        self.status_label = Label(
            text="",
            size_hint=(1, None), height=dp(56),
            font_name=font, font_size='15sp', color=NAVY
        )
        status_card.add_widget(self.status_label)

        # شريط تقدم (مخفي افتراضياً)
        self.progress_bar = ProgressBar(
            max=100, value=0,
            size_hint=(1, None), height=0, opacity=0
        )
        status_card.add_widget(self.progress_bar)
        content.add_widget(status_card)

        # بطاقة إدارة السجلات
        records_card = ClassicCard(
            orientation='vertical',
            bg_color=CARD_IVORY,
            border_color=GOLD_BORDER,
            padding=dp(14),
            spacing=dp(10),
            size_hint=(1, None),
            height=dp(266)
        )

        undo_btn = Button(
            text=arabic_text("↩️ تراجع عن استيراد"),
            size_hint=(1, None), height=dp(48),
            font_name=font, font_size='15sp', bold=True
        )
        _style_button(undo_btn, AMBER)
        undo_btn.bind(on_press=self.undo_import)
        records_card.add_widget(undo_btn)

        range_row = BoxLayout(orientation='horizontal', size_hint=(1, None), height=dp(48), spacing=dp(10))
        self.input_start_id = TextInput(
            hint_text=arabic_text("بداية"),
            size_hint=(0.5, None), height=dp(48),
            font_name=font, font_size='15sp', multiline=False
        )
        self.input_end_id = TextInput(
            hint_text=arabic_text("نهاية"),
            size_hint=(0.5, None), height=dp(48),
            font_name=font, font_size='15sp', multiline=False
        )
        _style_input(self.input_start_id)
        _style_input(self.input_end_id)
        range_row.add_widget(self.input_start_id)
        range_row.add_widget(self.input_end_id)
        records_card.add_widget(range_row)

        last_row = BoxLayout(orientation='horizontal', size_hint=(1, None), height=dp(48), spacing=dp(10))
        self.last_id_btn = Button(
            text=arabic_text("📋 آخر سجل"),
            size_hint=(0.7, None), height=dp(48),
            font_name=font, font_size='15sp', bold=True
        )
        _style_button(self.last_id_btn, SLATE_BLUE)
        self.last_id_btn.bind(on_press=self.show_last_record)

        self.last_id_label = Label(
            text="",
            size_hint=(0.3, None), height=dp(48),
            font_name=font, font_size='15sp', bold=True, color=NAVY
        )
        last_row.add_widget(self.last_id_btn)
        last_row.add_widget(self.last_id_label)
        records_card.add_widget(last_row)

        delete_btn = Button(
            text=arabic_text("🗑️ حذف سجلات"),
            size_hint=(1, None), height=dp(48),
            font_name=font, font_size='15sp', bold=True
        )
        _style_button(delete_btn, CRIMSON)
        delete_btn.bind(on_press=self.delete_records)
        records_card.add_widget(delete_btn)

        content.add_widget(records_card)

        main.add_widget(content)
        self.scroll_view.add_widget(main)
        super().add_widget(self.scroll_view)


    # ==================== دوال مساعدة ====================
    def _set_status(self, text, color=(0, 0, 0, 1)):
        try:
            self.status_label.text = text
            self.status_label.color = color
        except Exception:
            pass

    def _set_progress(self, value):
        try:
            self.progress_bar.value = value
        except Exception:
            pass

    def _show_import_error(self, msg):
        self._set_status(arabic_text(f"❌ {msg}"), (1, 0, 0, 1))
        self.show_popup(arabic_text("خطأ"), arabic_text(msg))

    # ==================== اختيار الملف ====================
    def combined_open_and_import(self, instance):
        if not self.file_manager_gui:
            self.file_manager_gui = FileManagerGUI()
            self.file_manager_gui.on_file_selected = self.handle_selected_file
        try:
            self.file_manager_gui.open_file_manager()
            self._set_status(arabic_text("جارٍ فتح المدير..."), (0.2, 0.6, 0.8, 1))
        except Exception as e:
            logging.error(f"open: {e}", exc_info=True)
            self._set_status(arabic_text(f"خطأ: {e}"), (1, 0, 0, 1))

    def set_selected_file_path(self, selected_path):
        if selected_path and os.path.exists(selected_path):
            self.file_path_input.text = selected_path
            self._set_status(arabic_text(f"تم اختيار: {os.path.basename(selected_path)}"), (0, 0.7, 0, 1))
            self.converted_file_path = None
        else:
            self._set_status(arabic_text("مسار غير صالح"), (1, 0, 0, 1))

    def paste_path(self, instance):
        try:
            self.file_path_input.text = Clipboard.paste() or ''
            self._set_status(arabic_text("تم اللصق"), (0, 0.7, 0, 1))
            self.converted_file_path = None
        except Exception as e:
            self._set_status(arabic_text(f"خطأ: {e}"), (1, 0, 0, 1))

    def handle_selected_file(self, selected_path):
        try:
            if not selected_path or not os.path.exists(selected_path):
                self._set_status(arabic_text("مسار غير صالح"), (1, 0, 0, 1))
                return
            if self.file_manager_gui and self.file_manager_gui.file_manager_popup:
                self.file_manager_gui.file_manager_popup.dismiss()
                self.file_manager_gui.file_manager_popup = None
            ok, fmt = check_file_format(selected_path)
            if not ok:
                self._set_status(fmt, (1, 0, 0, 1))
                self.show_popup(arabic_text("خطأ"), arabic_text(fmt))
                return
            ext = fmt.lower()
            if ext == '.csv':
                self.file_path_input.text = selected_path
                self._set_status(arabic_text(f"✅ CSV: {os.path.basename(selected_path)}"), (0, 0.7, 0, 1))
                self.converted_file_path = None
                self.show_popup(arabic_text("تم الاختيار"),
                                arabic_text(f"{selected_path}\n\nاضغط 'معالجة الملف'."))
            else:
                self._ask_for_conversion(selected_path, ext)
        except Exception as e:
            logging.error(f"handle_selected: {e}", exc_info=True)
            self._set_status(arabic_text(f"خطأ: {e}"), (1, 0, 0, 1))

    def _ask_for_conversion(self, selected_path, ext):
        font = 'ArabicFont' if USE_CUSTOM_FONT else ''
        layout = BoxLayout(orientation='vertical', padding=dp(15), spacing=dp(15))
        layout.add_widget(Label(
            text=arabic_text(f"الملف: {os.path.basename(selected_path)}\nالصيغة: {ext}\n\nتحويل إلى CSV؟"),
            font_name=font, font_size='15sp', halign='center'
        ))
        row = BoxLayout(size_hint_y=None, height=dp(60), spacing=dp(15))
        yes = Button(text=arabic_text("نعم"), font_name=font, background_color=(0.2, 0.7, 0.3, 1))
        no = Button(text=arabic_text("لا"), font_name=font, background_color=(0.8, 0.3, 0.3, 1))
        row.add_widget(yes)
        row.add_widget(no)
        layout.add_widget(row)
        popup = Popup(title=arabic_text("تحويل"), content=layout,
                      size_hint=(0.8, 0.4), title_font=font)

        def go(_):
            popup.dismiss()
            self._start_conversion(selected_path)

        yes.bind(on_press=go)
        no.bind(on_press=popup.dismiss)
        popup.open()

    def _start_conversion(self, file_path):
        threading.Thread(target=self._convert_worker, args=(file_path,), daemon=True).start()

    def _convert_worker(self, file_path):
        try:
            original_dir = os.path.dirname(file_path) or tempfile.gettempdir()
            stem = os.path.basename(file_path).rsplit('.', 1)[0]
            converted = os.path.join(original_dir, f"{stem}_converted.csv")

            def progress_cb(text, val):
                Clock.schedule_once(lambda dt: (self._set_status(text, (0.2, 0.6, 0.8, 1)),
                                                self._set_progress(val)), 0)

            Clock.schedule_once(lambda dt: self._set_status(arabic_text("جاري التحويل..."), (0.2, 0.6, 0.8, 1)), 0)
            result = convert_to_csv(file_path, converted, progress_cb)
            Clock.schedule_once(lambda dt: self._conversion_done(result), 0)
        except Exception as e:
            msg = str(e)
            Clock.schedule_once(lambda dt, m=msg: self._conversion_failed(m), 0)

    def _conversion_done(self, converted_path):
        self.converted_file_path = converted_path
        self.file_path_input.text = converted_path
        self._set_status(arabic_text(f"✅ جاهز: {os.path.basename(converted_path)}"), (0, 0.7, 0, 1))
        self._set_progress(100)
        logging.info(f"Converted: {converted_path}")

    def _conversion_failed(self, msg):
        self._set_status(arabic_text(f"❌ {msg}"), (1, 0, 0, 1))
        self.show_popup(arabic_text("فشل التحويل"), arabic_text(msg))

    # ==================== المعالجة ====================
    def process_file(self, instance):
        fp = self.file_path_input.text.strip()
        if not fp or not os.path.exists(fp):
            self._set_status(arabic_text("مسار غير صالح"), (1, 0, 0, 1))
            return
        actual = self.converted_file_path or fp
        font = 'ArabicFont' if USE_CUSTOM_FONT else ''
        layout = BoxLayout(orientation='vertical', padding=dp(15), spacing=dp(10))
        layout.add_widget(Label(
            text=arabic_text(f"استيراد:\n{os.path.basename(actual)}؟"),
            font_name=font, font_size='15sp', halign='center'
        ))
        row = BoxLayout(size_hint_y=None, height=dp(60), spacing=dp(15))
        yes = Button(text=arabic_text("نعم"), font_name=font, background_color=(0, 1, 0, 1))
        no = Button(text=arabic_text("لا"), font_name=font, background_color=(1, 0, 0, 1))
        row.add_widget(yes)
        row.add_widget(no)
        layout.add_widget(row)
        popup = Popup(title=arabic_text("تأكيد"), content=layout,
                      size_hint=(0.8, 0.4), title_font=font)

        def go(_):
            popup.dismiss()
            self._prepare_import(actual)

        yes.bind(on_press=go)
        no.bind(on_press=popup.dismiss)
        popup.open()
    def _prepare_import(self, file_path):
        """يبدأ عملية الاستيراد في خيط خلفي — يتعامل مع الملفات الكبيرة"""
        logging.info(f"[IMPORT] start: {file_path}")
        threading.Thread(target=self._import_worker, args=(file_path,), daemon=True).start()

    def _import_worker(self, file_path):
        try:
            Clock.schedule_once(lambda dt: self._set_status(arabic_text("جاري القراءة..."), (0.2, 0.6, 0.8, 1)), 0)
            headers = read_csv_headers_only(file_path)
            if not headers:
                raise ValueError(arabic_text("الملف فارغ"))

            total = count_csv_rows(file_path)
            logging.info(f"[IMPORT] headers={len(headers)}, rows≈{total}")

            with sqlite3.connect(database_path, timeout=30) as conn:
                table_exists = check_table_exists(conn, 'users')
                new_columns = []
                similar = {}
                if table_exists:
                    existing = get_existing_columns(conn, 'users')
                    if 'id' in existing:
                        existing.remove('id')
                    new_columns = [c for c in headers if c not in existing]
                    if new_columns:
                        similar = find_similar_columns(existing, new_columns)

            if new_columns:
                Clock.schedule_once(lambda dt: self._show_column_mapping(
                    new_columns, file_path, headers, similar
                ), 0)
                return

            Clock.schedule_once(lambda dt: self._do_import(file_path, headers, [], {}, total), 0)
        except Exception as e:
            msg = str(e)
            logging.error(f"[IMPORT] {e}", exc_info=True)
            Clock.schedule_once(lambda dt, m=msg: self._show_import_error(m), 0)

    def _do_import(self, file_path, headers, columns_to_skip, columns_to_map, total_hint=None):
        """الاستيراد الفعلي في خيط خلفي مع دفعات"""
        logging.info(f"[IMPORT] _do_import start: headers={len(headers)}")
        self._set_status(arabic_text("⏳ بدء الاستيراد..."), (0.2, 0.6, 0.8, 1))
        self._set_progress(0)
        threading.Thread(
            target=self._import_run,
            args=(file_path, headers, columns_to_skip, columns_to_map, total_hint),
            daemon=True
        ).start()

    def _import_run(self, file_path, headers, columns_to_skip, columns_to_map, total_hint=None):
        try:
            # 1. معالجة الأعمدة
            cols_to_insert = [h for h in headers if h not in columns_to_skip]
            target_headers = [columns_to_map.get(h, h) for h in cols_to_insert]
    
            seen = set()
            final_headers = []
            final_sources = []
            for h, t in zip(cols_to_insert, target_headers):
                if t not in seen:
                    seen.add(t)
                    final_headers.append(t)
                    final_sources.append(h)
    
            if not final_headers:
                raise ValueError(arabic_text("لا توجد أعمدة"))
    
            # 2. هل يوجد id في CSV؟
            id_col = None
            for h in final_headers:
                if h.lower() == 'id':
                    id_col = h
                    break
            has_id_in_csv = id_col is not None
            logging.info(f"[IMPORT] has_id_in_csv={has_id_in_csv}, cols={len(final_headers)}")
    
            # 3. إنشاء الجدول
            with sqlite3.connect(database_path, timeout=60) as conn:
                types = {c: "TEXT" for c in final_headers}
                create_table_if_not_exists(conn, 'users', types)
    
            # 4. حساب max_id (للإضافة)
            with sqlite3.connect(database_path, timeout=60) as conn:
                try:
                    max_id = conn.execute("SELECT MAX(id) FROM users").fetchone()[0] or 0
                except sqlite3.OperationalError:
                    max_id = 0
    
            # 5. بناء SQL
            if has_id_in_csv:
                insert_headers = final_headers
                insert_sources = final_sources
            else:
                insert_headers = ['id'] + final_headers
                insert_sources = [None] + final_sources
    
            placeholders = ', '.join(['?' for _ in insert_headers])
            cols_quoted = ', '.join([f'"{c}"' for c in insert_headers])
            insert_sql = f'INSERT INTO users ({cols_quoted}) VALUES ({placeholders})'
    
            # 6. الاستيراد — استخدم total_hint إن كان متاحاً
            total = total_hint or count_csv_rows(file_path) or 1
            batch_size = 2000
            inserted = 0
            next_id = max_id + 1
            import time
            last_update = 0
    
            with sqlite3.connect(database_path, timeout=60) as conn:
                conn.execute("PRAGMA journal_mode = WAL")
                conn.execute("PRAGMA synchronous = OFF")
                conn.execute("PRAGMA cache_size = -50000")
                conn.execute("PRAGMA temp_store = MEMORY")
                cur = conn.cursor()
                batch = []
    
                for _headers, row in iter_csv_rows(file_path):
                    if row is None:
                        continue
    
                    for date_col in ("تاريخ البيان", "تاريخ الايصال"):
                        if date_col in row and row[date_col] is not None:
                            row[date_col] = validate_date_text(row[date_col])
    
                    if has_id_in_csv:
                        values = [row.get(src) for src in insert_sources]
                    else:
                        values = [next_id] + [row.get(src) for src in insert_sources[1:]]
                        next_id += 1
    
                    batch.append(values)
                    inserted += 1
    
                    if len(batch) >= batch_size:
                        cur.executemany(insert_sql, batch)
                        conn.commit()
                        batch = []
    
                        now = time.time()
                        if inserted % 5000 < batch_size or now - last_update > 1:
                            progress = int(min(100, inserted / total * 100))
                            Clock.schedule_once(
                                lambda dt, p=progress, n=inserted, t=total:
                                    (self._set_progress(p),
                                     self._set_status(
                                         arabic_text(f"⏳ استيراد {n:,} / {t:,}"),
                                         (0.2, 0.6, 0.8, 1))),
                                0
                            )
                            last_update = now
    
                if batch:
                    cur.executemany(insert_sql, batch)
                    conn.commit()
    
                final_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
                logging.info(f"[IMPORT] inserted={inserted}, total={final_count}")
    
            self.last_imported_rows = inserted
            Clock.schedule_once(lambda dt: self._import_success(inserted), 0)
    
        except Exception as e:
            msg = str(e)
            logging.error(f"[IMPORT] {e}", exc_info=True)
            Clock.schedule_once(lambda dt, m=msg: self._show_import_error(m), 0)
    

    def _import_success(self, rows):
        self._set_progress(100)
        self._set_status(arabic_text(f"✅ تم استيراد {rows} سجل"), (0, 1, 0, 1))
        logging.info(f"Imported {rows} rows")
        try:
            self._show_imported_sample()
        except Exception as e:
            logging.warning(f"sample: {e}")

    # ==================== الأعمدة الجديدة (تبسيط) ====================
    def _show_column_mapping(self, new_columns, file_path, headers, similar):
        """نافذة إدارة الأعمدة الجديدة — 3 خيارات لكل عمود"""
        font = 'ArabicFont' if USE_CUSTOM_FONT else ''
        
        # الحصول على الأعمدة الموجودة
        existing_columns = []
        try:
            with sqlite3.connect(database_path, timeout=30) as conn:
                if check_table_exists(conn, 'users'):
                    existing_columns = get_existing_columns(conn, 'users')
                    if 'id' in existing_columns:
                        existing_columns.remove('id')
        except Exception as e:
            logging.error(f"get existing cols: {e}")
        
        # تهيئة حالة كل عمود: 'add' | 'skip' | 'map'
        column_states = {}
        column_map_to = {}  # العمود الجديد → العمود الموجود
        
        for col in new_columns:
            column_states[col] = None  # لم يُختر بعد
            if col in similar:
                column_map_to[col] = similar[col]
        
        popup_layout = BoxLayout(orientation='vertical', padding=dp(15), spacing=dp(10))
        
        # العنوان
        popup_layout.add_widget(Label(
            text=arabic_text(f"يوجد {len(new_columns)} عمود جديد"),
            font_name=font, font_size='18sp', bold=True,
            size_hint_y=None, height=dp(45),
            color=(0.1, 0.1, 0.5, 1)
        ))
        
        # التعليمات
        popup_layout.add_widget(Label(
            text=arabic_text("لكل عمود: إضافة / تخطي / تعيين"),
            font_name=font, font_size='13sp',
            size_hint_y=None, height=dp(30),
            color=(0.4, 0.4, 0.4, 1)
        ))
        
        # قائمة الأعمدة (Scrollable)
        scroll = ScrollView(size_hint=(1, 0.65))
        cols_grid = GridLayout(cols=1, spacing=dp(5), size_hint_y=None, padding=dp(5))
        cols_grid.bind(minimum_height=cols_grid.setter('height'))
        
        # لكل عمود صف
        for col in new_columns:
            # صف
            row = BoxLayout(orientation='vertical', size_hint_y=None, height=dp(90), spacing=dp(3), padding=dp(5))
            
            # خلفية
            with row.canvas.before:
                from kivy.graphics import Color, Rectangle
                Color(0.95, 0.95, 0.95, 1)
                row.bg = Rectangle(pos=row.pos, size=row.size)
            row.bind(pos=lambda o, p: setattr(o.bg, 'pos', p) if hasattr(o, 'bg') else None)
            row.bind(size=lambda o, s: setattr(o.bg, 'size', s) if hasattr(o, 'bg') else None)
            
            # اسم العمود
            row.add_widget(Label(
                text=arabic_text(col),
                font_name=font, font_size='14sp', bold=True,
                size_hint_y=None, height=dp(30),
                color=(0.1, 0.1, 0.5, 1), halign='right'
            ))
            
            # أزرار الاختيار
            btns = BoxLayout(orientation='horizontal', size_hint_y=None, height=dp(45), spacing=dp(5))
            
            btn_add = ToggleButton(
                text=arabic_text("➕ إضافة"),
                group=f"act_{col}",
                font_name=font, font_size='12sp',
                background_color=(0.8, 0.95, 0.8, 1), background_normal='',
                color=(0.1, 0.5, 0.1, 1)
            )
            btn_skip = ToggleButton(
                text=arabic_text("⏭️ تخطي"),
                group=f"act_{col}",
                font_name=font, font_size='12sp',
                background_color=(0.95, 0.85, 0.85, 1), background_normal='',
                color=(0.6, 0.1, 0.1, 1)
            )
            btn_map = ToggleButton(
                text=arabic_text("🔄 تعيين"),
                group=f"act_{col}",
                font_name=font, font_size='12sp',
                background_color=(0.85, 0.9, 1, 1), background_normal='',
                color=(0.1, 0.2, 0.6, 1)
            )
            
            btns.add_widget(btn_add)
            btns.add_widget(btn_skip)
            btns.add_widget(btn_map)
            row.add_widget(btns)
            cols_grid.add_widget(row)
            
            # الاحتفاظ بالمراجع
            column_states[col] = {
                'add': btn_add,
                'skip': btn_skip,
                'map': btn_map,
                'selected_map': column_map_to.get(col)
            }
        
        scroll.add_widget(cols_grid)
        popup_layout.add_widget(scroll)
        
        # أزرار التحكم
        btns_row = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(10))
        
        btn_confirm = Button(
            text=arabic_text("✅ تأكيد الاستيراد"),
            font_name=font, font_size='16sp',
            background_color=(0.2, 0.7, 0.3, 1), color=(1, 1, 1, 1), background_normal=''
        )
        btn_cancel = Button(
            text=arabic_text("❌ إلغاء"),
            font_name=font, font_size='16sp',
            background_color=(0.8, 0.3, 0.3, 1), color=(1, 1, 1, 1), background_normal=''
        )
        btns_row.add_widget(btn_confirm)
        btns_row.add_widget(btn_cancel)
        popup_layout.add_widget(btns_row)
        
        popup = Popup(
            title=arabic_text("إدارة الأعمدة الجديدة"),
            content=popup_layout,
            size_hint=(0.95, 0.85),
            title_font=font, title_size='16sp'
        )
        
        # عند تغيير الاختيار
        for col, state in column_states.items():
            def make_handler(col_name, btn_add, btn_skip, btn_map):
                def on_add(inst, val):
                    if val == 'down':
                        column_states[col_name]['selected_map'] = None
                def on_skip(inst, val):
                    if val == 'down':
                        column_states[col_name]['selected_map'] = None
                def on_map(inst, val):
                    if val == 'down':
                        # فتح نافذة اختيار عمود موجود
                        if existing_columns:
                            self._choose_existing_column(col_name, existing_columns, btn_map, column_states)
                        else:
                            btn_map.state = 'normal'
                            btn_add.state = 'down'
                return on_add, on_skip, on_map
            
            on_add, on_skip, on_map = make_handler(col, state['add'], state['skip'], state['map'])
            state['add'].bind(state=on_add)
            state['skip'].bind(state=on_skip)
            state['map'].bind(state=on_map)
        
        # عند التأكيد
        def on_confirm(inst):
            unselected = []
            columns_to_skip = set()
            columns_to_map = {}
            
            for col in new_columns:
                state = column_states[col]
                if state['add'].state == 'down':
                    pass  # سيُضاف
                elif state['skip'].state == 'down':
                    columns_to_skip.add(col)
                elif state['map'].state == 'down':
                    selected = state['selected_map']
                    if not selected:
                        unselected.append(col)
                    else:
                        columns_to_map[col] = selected
                else:
                    unselected.append(col)
            
            if unselected:
                self.show_popup(
                    arabic_text("أعمدة غير محددة"),
                    arabic_text("الرجاء تحديد إجراء لكل عمود:\n" + "\n".join(unselected))
                )
                return
            
            popup.dismiss()
            
            # متابعة الاستيراد
            Clock.schedule_once(
                lambda dt: self._do_import(file_path, headers, columns_to_skip, columns_to_map),
                0
            )
        
        btn_confirm.bind(on_press=on_confirm)
        btn_cancel.bind(on_press=lambda _: popup.dismiss())
        popup.open()
    
    
    def _choose_existing_column(self, new_col, existing_columns, map_btn, column_states):
        """نافذة اختيار عمود موجود للتعيين"""
        font = 'ArabicFont' if USE_CUSTOM_FONT else ''
        
        layout = BoxLayout(orientation='vertical', padding=dp(15), spacing=dp(10))
        layout.add_widget(Label(
            text=arabic_text(f"اختر عموداً موجوداً لـ '{new_col}':"),
            font_name=font, font_size='14sp', bold=True,
            size_hint_y=None, height=dp(40)
        ))
        
        scroll = ScrollView(size_hint=(1, 0.75))
        grid = GridLayout(cols=1, spacing=dp(3), size_hint_y=None)
        grid.bind(minimum_height=grid.setter('height'))
        
        popup_holder = {'popup': None}
        
        for existing_col in existing_columns:
            btn = Button(
                text=arabic_text(existing_col),
                font_name=font, font_size='13sp',
                size_hint_y=None, height=dp(45),
                background_normal='', background_color=(0.9, 0.95, 1, 1),
                color=(0.1, 0.1, 0.1, 1), halign='right'
            )
            
            def make_choose(ec):
                def on_choose(inst):
                    column_states[new_col]['selected_map'] = ec
                    map_btn.text = arabic_text(f"🔄 {ec}")
                    if popup_holder['popup']:
                        popup_holder['popup'].dismiss()
                return on_choose
            
            btn.bind(on_press=make_choose(existing_col))
            grid.add_widget(btn)
        
        scroll.add_widget(grid)
        layout.add_widget(scroll)
        
        btn_cancel = Button(
            text=arabic_text("إلغاء"),
            font_name=font, size_hint_y=None, height=dp(45),
            background_normal='', background_color=(0.8, 0.3, 0.3, 1)
        )
        layout.add_widget(btn_cancel)
        
        popup = Popup(
            title=arabic_text("اختيار عمود موجود"),
            content=layout,
            size_hint=(0.85, 0.7),
            title_font=font
        )
        popup_holder['popup'] = popup
        btn_cancel.bind(on_press=lambda _: popup.dismiss())
        popup.open()
    
    
    def _choose_existing_column(self, new_col, existing_columns, map_btn, column_states):
        """نافذة اختيار عمود موجود للتعيين"""
        font = 'ArabicFont' if USE_CUSTOM_FONT else ''
        
        layout = BoxLayout(orientation='vertical', padding=dp(15), spacing=dp(10))
        layout.add_widget(Label(
            text=arabic_text(f"اختر عموداً موجوداً لـ '{new_col}':"),
            font_name=font, font_size='14sp', bold=True,
            size_hint_y=None, height=dp(40)
        ))
        
        scroll = ScrollView(size_hint=(1, 0.75))
        grid = GridLayout(cols=1, spacing=dp(3), size_hint_y=None)
        grid.bind(minimum_height=grid.setter('height'))
        
        popup_holder = {'popup': None}
        
        for existing_col in existing_columns:
            btn = Button(
                text=arabic_text(existing_col),
                font_name=font, font_size='13sp',
                size_hint_y=None, height=dp(45),
                background_normal='', background_color=(0.9, 0.95, 1, 1),
                color=(0.1, 0.1, 0.1, 1), halign='right'
            )
            
            def make_choose(ec):
                def on_choose(inst):
                    column_states[new_col]['selected_map'] = ec
                    map_btn.text = arabic_text(f"🔄 {ec}")
                    if popup_holder['popup']:
                        popup_holder['popup'].dismiss()
                return on_choose
            
            btn.bind(on_press=make_choose(existing_col))
            grid.add_widget(btn)
        
        scroll.add_widget(grid)
        layout.add_widget(scroll)
        
        btn_cancel = Button(
            text=arabic_text("إلغاء"),
            font_name=font, size_hint_y=None, height=dp(45),
            background_normal='', background_color=(0.8, 0.3, 0.3, 1)
        )
        layout.add_widget(btn_cancel)
        
        popup = Popup(
            title=arabic_text("اختيار عمود موجود"),
            content=layout,
            size_hint=(0.85, 0.7),
            title_font=font
        )
        popup_holder['popup'] = popup
        btn_cancel.bind(on_press=lambda _: popup.dismiss())
        popup.open()

    # ==================== عرض العينة (سريع) ====================
    def _show_imported_sample(self):
        try:
            with sqlite3.connect(database_path, timeout=30) as conn:
                conn.row_factory = sqlite3.Row
                cur = conn.cursor()
                cur.execute("SELECT * FROM users ORDER BY id DESC LIMIT 3")
                rows = cur.fetchall()
            if not rows:
                return
            font = 'ArabicFont' if USE_CUSTOM_FONT else ''
            text = arabic_text("آخر السجلات:\n\n")
            for r in rows:
                d = dict(r)
                text += arabic_text(f"ID: {d.get('id')}\n")
                for k in ('اسم', 'تاريخ البيان', 'مبلغ'):
                    if k in d and d[k] is not None:
                        text += arabic_text(f"  {k}: {d[k]}\n")
                text += "\n"
            layout = BoxLayout(orientation='vertical', padding=dp(15), spacing=dp(10))
            lbl = Label(text=text, font_name=font, font_size='13sp', halign='right')
            sv = ScrollView(size_hint=(1, 0.8))
            sv.add_widget(lbl)
            ok = Button(text=arabic_text("موافق"), size_hint_y=None, height=dp(50), font_name=font)
            layout.add_widget(sv)
            layout.add_widget(ok)
            popup = Popup(title=arabic_text("عينة"), content=layout,
                          size_hint=(0.9, 0.7), title_font=font)
            ok.bind(on_press=popup.dismiss)
            popup.open()
        except Exception as e:
            logging.warning(f"sample: {e}")

    # ==================== أدوات: آخر سجل، تراجع، حذف، رسالة ====================
    def show_last_record(self, instance):
        try:
            with sqlite3.connect(database_path, timeout=30) as conn:
                last = conn.execute("SELECT MAX(id) FROM users").fetchone()[0]
            if last:
                self.input_end_id.text = str(last)
                self.last_id_label.text = arabic_text(f"آخر ID: {last}")
                self._set_status(arabic_text(f"آخر سجل: {last}"), (0, 0.7, 0, 1))
            else:
                self.last_id_label.text = arabic_text("لا توجد سجلات")
                self._set_status(arabic_text("القاعدة فارغة"), (1, 0.5, 0, 1))
        except Exception as e:
            self._set_status(arabic_text(f"خطأ: {e}"), (1, 0, 0, 1))

    def undo_import(self, instance):
        if self.last_imported_rows <= 0:
            self._set_status(arabic_text("لا يوجد استيراد سابق"), (1, 0.5, 0, 1))
            return
        try:
            with sqlite3.connect(database_path, timeout=30) as conn:
                last = conn.execute("SELECT MAX(id) FROM users").fetchone()[0]
                conn.execute("DELETE FROM users WHERE id > ?", (last - self.last_imported_rows,))
                conn.commit()
            n = self.last_imported_rows
            self.last_imported_rows = 0
            self._set_status(arabic_text(f"تم التراجع عن {n}"), (0, 1, 0, 1))
        except Exception as e:
            self._set_status(arabic_text(f"خطأ: {e}"), (1, 0, 0, 1))

    def delete_records(self, instance):
        try:
            start = int(self.input_start_id.text)
            end = int(self.input_end_id.text)
            with sqlite3.connect(database_path, timeout=30) as conn:
                before = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
                conn.execute("DELETE FROM users WHERE id BETWEEN ? AND ?", (start, end))
                conn.commit()
                after = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            self._set_status(arabic_text(f"حذف {before - after} سجل"), (0, 1, 0, 1))
        except ValueError:
            self._set_status(arabic_text("أرقام غير صحيحة"), (1, 0, 0, 1))
        except Exception as e:
            self._set_status(arabic_text(f"خطأ: {e}"), (1, 0, 0, 1))

    def show_popup(self, title, message):
        font = 'ArabicFont' if USE_CUSTOM_FONT else ''
        layout = BoxLayout(orientation='vertical', padding=dp(15), spacing=dp(10))
        lbl = Label(text=message, font_name=font, font_size='15sp', halign='right')
        sv = ScrollView(size_hint=(1, 0.75))
        sv.add_widget(lbl)
        ok = Button(text=arabic_text("موافق"), size_hint_y=None, height=dp(50), font_name=font)
        layout.add_widget(sv)
        layout.add_widget(ok)
        popup = Popup(title=title, content=layout, size_hint=(0.85, 0.5),
                      title_font=font, title_size='16sp', title_align='right')
        ok.bind(on_press=popup.dismiss)
        popup.open()


def create_search_widget():
    return ImportManagerScreen()


if __name__ == '__main__':
    from kivy.app import App
    from kivy.core.window import Window

    class TestApp(App):
        def build(self):
            Window.clearcolor = COLORS['background']
            return ImportManagerScreen()

    TestApp().run()        