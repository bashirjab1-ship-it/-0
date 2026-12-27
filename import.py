# ==================================
# الملف: import.py (بديل عن app_module.py)
# ==================================

# 🛑 استيرادات حاسمة
import os
import logging
import sqlite3
import re
import pandas as pd
import json
import xml.etree.ElementTree as ET
from openpyxl import load_workbook  # لملفات Excel
import csv
import tempfile
from pathlib import Path
import warnings
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.popup import Popup
from kivy.core.text import LabelBase
from bidi.algorithm import get_display
import arabic_reshaper
from kivy.logger import Logger
from os import path
from kivy.core.clipboard import Clipboard
from kivy.properties import StringProperty, BooleanProperty, NumericProperty
from kivy.metrics import dp
from kivy.uix.scrollview import ScrollView
from kivy.uix.gridlayout import GridLayout
from kivy.lang import Builder
from kivy.uix.togglebutton import ToggleButton
from kivy.uix.spinner import Spinner
from kivy.uix.checkbox import CheckBox
from kivy.uix.progressbar import ProgressBar
from kivy.clock import Clock

# تجاهل تحذيرات المستقبل
warnings.filterwarnings("ignore", category=FutureWarning)

# ------------------------------------
# 1. إعدادات الخط والتسجيل
# ------------------------------------

logging.basicConfig(filename='import_errors.log', level=logging.INFO,
                    format='%(asctime)s - %(levelname)s - %(message)s')

import logging
import os
from kivy.core.text import LabelBase
from kivy.resources import resource_find


def register_arabic_font_safe():
    """تسجيل الخط العربي بأمان مع دعم APK ومسارات أندرويد الاحتياطية."""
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
                logging.info(f"تم تسجيل الخط العربي بنجاح: {p}")
                return 'ArabicFont'
            except Exception as e:
                logging.error(f"خطأ في تسجيل الخط {p}: {e}")

    logging.warning("لم يتم العثور على خط عربي؛ سيتم استخدام Roboto كاحتياطي.")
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
    """معالجة النصوص العربية لضبط اتجاهها وشكلها."""
    if not text:
        return ''
    try:
        reshaped_text = arabic_reshaper.reshape(str(text))
        return get_display(reshaped_text)
    except Exception as e:
        logging.error(f"خطأ في معالجة النص العربي: {e}")
        return str(text)


# ------------------------------------
# 2. دوال جديدة لتحويل الصيغ المختلفة إلى CSV
# ------------------------------------

def convert_excel_to_csv(excel_path, csv_path, progress_callback=None):
    """تحويل ملف Excel إلى CSV مع إشعارات التقدم"""
    try:
        if progress_callback:
            progress_callback(arabic_text("جاري قراءة ملف Excel..."), 10)
        
        # قراءة ملف Excel
        if excel_path.endswith('.xlsx'):
            df = pd.read_excel(excel_path, engine='openpyxl')
        else:
            df = pd.read_excel(excel_path)
        
        if progress_callback:
            progress_callback(arabic_text("جاري معالجة البيانات..."), 40)
        
        # حفظ ك CSV
        df.to_csv(csv_path, index=False, encoding='utf-8')
        
        if progress_callback:
            progress_callback(arabic_text("تم الحفظ بنجاح!"), 100)
        
        logging.info(f"تم تحويل Excel إلى CSV: {csv_path}")
        return csv_path
        
    except Exception as e:
        logging.error(f"خطأ في تحويل Excel: {e}")
        raise

def convert_json_to_csv(json_path, csv_path, progress_callback=None):
    """تحويل ملف JSON إلى CSV مع إشعارات التقدم"""
    try:
        if progress_callback:
            progress_callback(arabic_text("جاري قراءة ملف JSON..."), 10)
        
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        if progress_callback:
            progress_callback(arabic_text("جاري تحليل البيانات..."), 40)
        
        # إذا كان JSON عبارة عن قائمة من القواميس
        if isinstance(data, list):
            df = pd.DataFrame(data)
        elif isinstance(data, dict):
            # إذا كان يحتوي على مفتاح رئيسي للبيانات
            for key, value in data.items():
                if isinstance(value, list):
                    df = pd.DataFrame(value)
                    break
            else:
                df = pd.DataFrame([data])
        else:
            raise ValueError("صيغة JSON غير مدعومة")
        
        if progress_callback:
            progress_callback(arabic_text("جاري حفظ الملف..."), 70)
        
        df.to_csv(csv_path, index=False, encoding='utf-8')
        
        if progress_callback:
            progress_callback(arabic_text("تم التحويل بنجاح!"), 100)
        
        logging.info(f"تم تحويل JSON إلى CSV: {csv_path}")
        return csv_path
        
    except Exception as e:
        logging.error(f"خطأ في تحويل JSON: {e}")
        raise

def convert_xml_to_csv(xml_path, csv_path, progress_callback=None):
    """تحويل ملف XML إلى CSV مع إشعارات التقدم"""
    try:
        if progress_callback:
            progress_callback(arabic_text("جاري قراءة ملف XML..."), 10)
        
        tree = ET.parse(xml_path)
        root = tree.getroot()
        
        if progress_callback:
            progress_callback(arabic_text("جاري معالجة البيانات..."), 40)
        
        data = []
        total_items = len(root)
        for i, item in enumerate(root):
            row = {}
            for child in item:
                row[child.tag] = child.text
            data.append(row)
            
            if progress_callback and total_items > 0:
                progress = 40 + (i / total_items * 50)
                progress_callback(arabic_text(f"جاري معالجة العنصر {i+1} من {total_items}"), progress)
        
        df = pd.DataFrame(data)
        
        if progress_callback:
            progress_callback(arabic_text("جاري حفظ الملف..."), 90)
        
        df.to_csv(csv_path, index=False, encoding='utf-8')
        
        if progress_callback:
            progress_callback(arabic_text("تم التحويل بنجاح!"), 100)
        
        logging.info(f"تم تحويل XML إلى CSV: {csv_path}")
        return csv_path
        
    except Exception as e:
        logging.error(f"خطأ في تحويل XML: {e}")
        raise

def convert_to_csv(input_path, output_path=None, progress_callback=None):
    """
    تحويل الملف من أي صيغة إلى CSV
    يدعم: Excel (.xlsx, .xls), JSON, XML, CSV
    """
    try:
        file_ext = os.path.splitext(input_path)[1].lower()
        
        # إذا كان الملف CSV أصلاً، إرجاع نفس المسار
        if file_ext == '.csv':
            if progress_callback:
                progress_callback(arabic_text("الملف بالفعل بصيغة CSV"), 100)
            return input_path
            
        # إذا لم يتم تحديد مسار الإخراج، إنشاء مسار مؤقت
        if output_path is None:
            temp_dir = tempfile.gettempdir()
            output_filename = os.path.basename(input_path).rsplit('.', 1)[0] + '_converted.csv'
            output_path = os.path.join(temp_dir, output_filename)
        
        logging.info(f"جارٍ تحويل {file_ext} إلى CSV: {input_path}")
        
        if progress_callback:
            progress_callback(arabic_text(f"بدء تحويل {file_ext} إلى CSV"), 5)
        
        if file_ext in ['.xlsx', '.xls']:
            # تحويل Excel إلى CSV
            return convert_excel_to_csv(input_path, output_path, progress_callback)
            
        elif file_ext == '.json':
            # تحويل JSON إلى CSV
            return convert_json_to_csv(input_path, output_path, progress_callback)
            
        elif file_ext == '.xml':
            # تحويل XML إلى CSV
            return convert_xml_to_csv(input_path, output_path, progress_callback)
            
        else:
            raise ValueError(f"صيغة الملف غير مدعومة: {file_ext}")
            
    except Exception as e:
        logging.error(f"خطأ في تحويل الملف: {e}")
        raise

# ------------------------------------
# 3. الدوال المساعدة للبيانات
# ------------------------------------

def validate_date_text(date_str):
    """تحقق من صحة تاريخ وتحويله إلى صيغة YYYY-MM-DD"""
    if not date_str or str(date_str).strip() in ['', 'None', 'nan', 'NULL', 'null']:
        return None
    
    date_str = str(date_str).strip()
    
    patterns = [
        r'^\d{4}-\d{1,2}-\d{1,2}$',
        r'^\d{1,2}-\d{1,2}-\d{4}$',
        r'^\d{1,2}/\d{1,2}/\d{4}$',
        r'^\d{4}/\d{1,2}/\d{1,2}$',
        r'^\d{8}$',
        r'^\d{1,2}\s+\d{1,2}\s+\d{4}$'
    ]
    
    for pattern in patterns:
        if re.match(pattern, date_str):
            try:
                if '-' in date_str:
                    parts = date_str.split('-')
                    if len(parts[0]) == 4:
                        return f"{parts[0]}-{parts[1].zfill(2)}-{parts[2].zfill(2)}"
                    else:
                        return f"{parts[2]}-{parts[1].zfill(2)}-{parts[0].zfill(2)}"
                elif '/' in date_str:
                    parts = date_str.split('/')
                    if len(parts[0]) == 4:
                        return f"{parts[0]}-{parts[1].zfill(2)}-{parts[2].zfill(2)}"
                    else:
                        return f"{parts[2]}-{parts[1].zfill(2)}-{parts[0].zfill(2)}"
                elif ' ' in date_str:
                    parts = date_str.split()
                    return f"{parts[2]}-{parts[1].zfill(2)}-{parts[0].zfill(2)}"
                elif len(date_str) == 8:
                    if int(date_str[:4]) > 1900:
                        return f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]}"
                    else:
                        return f"{date_str[4:8]}-{date_str[2:4]}-{date_str[:2]}"
            except Exception as e:
                logging.warning(f"Error processing date {date_str}: {e}")
                continue
    logging.warning(f"تاريخ غير معروف التنسيق: {date_str}")
    return date_str

database_path = '/storage/emulated/0/Bas/costoms.db'
def check_file_format(file_path):
        """التحقق من صيغة الملف ورفض الصيغ غير المدعومة"""
        try:
            if not os.path.exists(file_path):
                return False, "الملف غير موجود"
            
            # الحصول على امتداد الملف
            file_ext = os.path.splitext(file_path)[1].lower()
            
            # الصيغ المدعومة
            supported_formats = ['.csv', '.xlsx', '.xls', '.json', '.xml']
            
            if file_ext in supported_formats:
                return True, file_ext
            else:
                return False, f"صيغة غير مدعومة: {file_ext}"
                
        except Exception as e:
            return False, f"خطأ في التحقق: {str(e)}"
def check_table_exists(conn, table_name):
    cursor = conn.cursor()
    cursor.execute(f"SELECT name FROM sqlite_master WHERE type='table' AND name='{table_name}'")
    return cursor.fetchone() is not None

def create_table_if_not_exists(conn, table_name, columns_with_types):
    """إنشاء الجدول إذا لم يكن موجوداً"""
    if not check_table_exists(conn, table_name):
        cursor = conn.cursor()
        
        # إنشاء استعلام CREATE TABLE مع الأعمدة
        columns_def = [f'id INTEGER PRIMARY KEY AUTOINCREMENT']
        columns_def.extend([f'"{col}" {col_type}' for col, col_type in columns_with_types.items()])
        
        create_query = f"CREATE TABLE {table_name} ({', '.join(columns_def)});"
        cursor.execute(create_query)
        conn.commit()
        logging.info(f"تم إنشاء الجدول '{table_name}' بنجاح")
        return True
    return False

def get_existing_columns(conn, table_name):
    """الحصول على الأعمدة الموجودة في الجدول"""
    cursor = conn.cursor()
    cursor.execute(f"PRAGMA table_info({table_name})")
    columns = [column[1] for column in cursor.fetchall()]
    return columns

def add_columns_to_table(conn, table_name, new_columns):
    """إضافة أعمدة جديدة إلى الجدول"""
    cursor = conn.cursor()
    existing_columns = get_existing_columns(conn, table_name)
    
    for column_name, column_type in new_columns.items():
        if column_name not in existing_columns:
            try:
                alter_query = f"ALTER TABLE {table_name} ADD COLUMN \"{column_name}\" {column_type}"
                cursor.execute(alter_query)
                logging.info(f"تم إضافة العمود: {column_name} بنوع {column_type}")
            except Exception as e:
                logging.error(f"خطأ في إضافة العمود {column_name}: {e}")
                raise

# دوال جديدة لاكتشاف الأعمدة المتشابهة
def clean_column_name(name):
    """تنظيف اسم العمود للمقارنة"""
    cleaned = re.sub(r'[_\s\-\.]', '', str(name).lower())
    replacements = {
        'date': 'تاريخ',
        'name': 'اسم', 
        'id': 'رقم',
        'number': 'رقم',
        'amount': 'مبلغ',
        'price': 'سعر',
        'quantity': 'كمية'
    }
    for eng, arb in replacements.items():
        cleaned = cleaned.replace(eng, arb)
    return cleaned

def levenshtein_distance(s1, s2):
    """مسافة ليفنشتاين لحساب الفروق بين السلاسل"""
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)
    if len(s2) == 0:
        return len(s1)
    previous_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row
    return previous_row[-1]

def calculate_similarity(str1, str2):
    """حساب درجة التشابه بين سلسلتين"""
    if str1 == str2:
        return 1.0
    if str1 in str2 or str2 in str1:
        return 0.9
    distance = levenshtein_distance(str1, str2)
    max_len = max(len(str1), len(str2))
    return 1.0 - (distance / max_len)

def find_similar_columns(existing_columns, new_columns):
    """إيجاد أعمدة متشابهة في الأسماء"""
    similar_mappings = {}
    for new_col in new_columns:
        new_col_clean = clean_column_name(new_col)
        for existing_col in existing_columns:
            existing_col_clean = clean_column_name(existing_col)
            similarity = calculate_similarity(new_col_clean, existing_col_clean)
            if similarity > 0.8:
                similar_mappings[new_col] = existing_col
                break
    return similar_mappings

# ------------------------------------
# 4. Kivy KV / تصميم واجهة مدير الملفات
# ------------------------------------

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

    Label:
        id: status_label
        text: root.status_text
        size_hint_y: None
        height: dp(40)
        font_name: 'ArabicFont' if root.use_custom_font else ''
        font_size: '16sp'
        halign: 'right'
        valign: 'middle'
        text_size: self.width, None
        color: 0.1, 0.1, 0.1, 1
        bold: True

    Button:
        id: browse_btn
        text: root.browse_text
        size_hint_y: None
        height: dp(50)
        font_name: 'ArabicFont' if root.use_custom_font else ''
        font_size: '16sp'
        background_normal: ''
        background_color: (0.2, 0.6, 0.3, 1)
        color: 1, 1, 1, 1
        on_press: root.open_file_manager()

    Button:
        id: copy_btn
        text: root.copy_text
        size_hint_y: None
        height: dp(50)
        font_name: 'ArabicFont' if root.use_custom_font else ''
        font_size: '16sp'
        background_normal: ''
        background_color: (0.2, 0.5, 0.8, 1) if root.file_path else (0.7, 0.7, 0.7, 1)
        color: 1, 1, 1, 1
        on_press: root.copy_to_clipboard()
        disabled: not root.file_path

<CustomFileManagerContent>:
    orientation: 'vertical'
    spacing: dp(5)
    padding: dp(5)
    ScrollView:
        GridLayout:
            id: file_grid
            cols: 1
            size_hint_y: None
            height: self.minimum_height
            spacing: dp(5)

<ConversionProgressPopup>:
    orientation: 'vertical'
    padding: dp(20)
    spacing: dp(15)
    
    Label:
        id: title_label
        text: root.title_text
        size_hint_y: None
        height: dp(40)
        font_name: 'ArabicFont' if root.use_custom_font else ''
        font_size: '18sp'
        bold: True
        halign: 'center'
        color: 0.1, 0.1, 0.4, 1
    
    Label:
        id: status_label
        text: root.status_text
        size_hint_y: None
        height: dp(60)
        font_name: 'ArabicFont' if root.use_custom_font else ''
        font_size: '14sp'
        halign: 'center'
        valign: 'middle'
        text_size: self.width, None
        color: 0.2, 0.2, 0.2, 1
    
    ProgressBar:
        id: progress_bar
        size_hint_y: None
        height: dp(25)
        max: 100
        value: root.progress_value
    
    Label:
        id: percentage_label
        text: str(int(root.progress_value)) + "%"
        size_hint_y: None
        height: dp(30)
        font_name: 'ArabicFont' if root.use_custom_font else ''
        font_size: '16sp'
        bold: True
        halign: 'center'
        color: 0, 0.5, 0, 1
    
    Label:
        id: details_label
        text: root.details_text
        size_hint_y: None
        height: dp(50)
        font_name: 'ArabicFont' if root.use_custom_font else ''
        font_size: '12sp'
        halign: 'center'
        color: 0.4, 0.4, 0.4, 1
''')

# ------------------------------------
# 5. كلاس نافذة تقدم التحويل
# ------------------------------------

class ConversionProgressPopup(BoxLayout):
    """نافذة عرض تقدم عملية التحويل"""
    title_text = StringProperty("")
    status_text = StringProperty("")
    progress_value = NumericProperty(0)
    details_text = StringProperty("")
    use_custom_font = BooleanProperty(USE_CUSTOM_FONT)
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.title_text = arabic_text("تحويل الملف إلى CSV")
        self.status_text = arabic_text("جاري التحضير...")
        self.details_text = arabic_text("يرجى الانتظار...")

# ------------------------------------
# 6. كلاسات واجهة مدير الملفات
# ------------------------------------
import logging
import os
from kivy.app import App
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.properties import BooleanProperty, StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.utils import platform


def get_contrast_color(bg_color):
    """الحصول على لون نص متناقض مع لون الخلفية."""
    brightness = (bg_color[0] * 299 + bg_color[1] * 587 + bg_color[2] * 114) / 1000
    return (0.1, 0.1, 0.1, 1) if brightness > 0.5 else (1, 1, 1, 1)


def _safe_font(use_custom_font):
    if use_custom_font and 'ArabicFont' in getattr(App, '_arabic_font_registered', set()):
        return 'ArabicFont'
    return 'ArabicFont' if use_custom_font else 'Roboto'


def _detect_sd_card_paths():
    """اكتشاف مسارات الذاكرة الخارجية المتاحة دون الاعتماد على UUID ثابت."""
    candidates = ['/storage/3665-6534']
    storage_root = '/storage'
    if os.path.isdir(storage_root):
        try:
            for entry in os.listdir(storage_root):
                if entry in ('emulated', 'self'):
                    continue
                full = os.path.join(storage_root, entry)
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
        self.size_hint_y = None
        self.bind(minimum_height=self.setter('height'))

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
            self._show_available_storages_inline()

            roots = {'/storage/emulated/0', '/storage/emulated/0/', '/', self.sd_card_path}
            if self.path not in roots:
                bg = (0.15, 0.15, 0.15, 1)
                back_btn = Button(
                    text=arabic_text('🔙 رجوع للمجلد السابق'),
                    size_hint_y=None,
                    height=dp(55),
                    font_name=self._font_name(),
                    background_color=bg,
                    color=get_contrast_color(bg),
                    background_normal='',
                    bold=True,
                )
                back_btn.bind(on_press=lambda _x: self.navigate_up())
                self.file_grid.add_widget(back_btn)

            if os.path.exists(self.path):
                try:
                    items = os.listdir(self.path)
                    items.sort(key=lambda x: (not os.path.isdir(os.path.join(self.path, x)), x.lower()))

                    for item in items:
                        full_path = os.path.join(self.path, item)
                        is_dir = os.path.isdir(full_path)

                        if is_dir:
                            bg, icon = (0.1, 0.4, 0.7, 1), '📁'
                        else:
                            bg, icon = (0.95, 0.95, 0.95, 1), '📄'

                        btn = Button(
                            text=arabic_text(f'{icon} {item[:25]}'),
                            size_hint_y=None,
                            height=dp(58),
                            font_name=self._font_name(),
                            background_color=bg,
                            background_normal='',
                            color=get_contrast_color(bg),
                            halign='right',
                            padding=(dp(15), 0),
                        )
                        btn.bind(on_press=lambda _x, p=full_path: self.on_item_selected(p))
                        self.file_grid.add_widget(btn)
                except PermissionError:
                    self.file_grid.add_widget(
                        Label(
                            text=arabic_text("🔒 عذراً، لا نملك صلاحية دخول"),
                            color=(1, 0, 0, 1),
                            font_name=self._font_name(),
                            size_hint_y=None,
                            height=dp(48),
                        )
                    )
        except Exception as e:
            logging.error(f"Error in populate_files: {e}", exc_info=True)

    def _show_available_storages_inline(self):
        storage_grid = GridLayout(cols=2, spacing=dp(10), size_hint_y=None, height=dp(75), padding=dp(5))

        bg_int = (0.2, 0.5, 0.9, 1)
        btn_int = Button(
            text=arabic_text('📱 الذاكرة الداخلية'),
            background_color=bg_int,
            color=get_contrast_color(bg_int),
            background_normal='',
            bold=True,
            font_name=self._font_name(),
        )
        btn_int.bind(on_press=lambda _x: self._navigate_to_storage('/storage/emulated/0'))
        storage_grid.add_widget(btn_int)

        if self.sd_card_paths:
            bg_ext = (0.1, 0.6, 0.3, 1)
            btn_ext = Button(
                text=arabic_text('💾 الذاكرة الخارجية'),
                background_color=bg_ext,
                color=get_contrast_color(bg_ext),
                background_normal='',
                bold=True,
                font_name=self._font_name(),
            )
            btn_ext.bind(on_press=lambda _x: self._navigate_to_storage(self.sd_card_paths[0]))
            storage_grid.add_widget(btn_ext)
        else:
            storage_grid.add_widget(
                Label(
                    text=arabic_text("SD غير مدرجة"),
                    color=(0.5, 0.5, 0.5, 1),
                    font_name=self._font_name(),
                )
            )

        self.file_grid.add_widget(storage_grid)

    def _navigate_to_storage(self, target_path):
        if os.path.exists(target_path):
            self.path = target_path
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
        self.status_text = arabic_text('لم يتم اختيار ملف بعد')
        self.browse_text = arabic_text('فتح مدير الملفات')
        self.copy_text = arabic_text('نسخ المسار')
        self.selected_file_path = ""
        self.file_manager_popup = None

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
        for candidate in ('/storage/emulated/0/Bas', '/storage/emulated/0/'):
            if os.path.isdir(candidate) and os.access(candidate, os.R_OK):
                return candidate
        app = App.get_running_app()
        if app and getattr(app, 'user_data_dir', None):
            return app.user_data_dir
        return os.getcwd()

    def open_file_manager(self):
        """فتح مدير الملفات المعدل ليعمل بشكل صحيح في APK."""
        try:
            self._request_android_storage_permissions()
            font = 'ArabicFont' if USE_CUSTOM_FONT else 'Roboto'

            popup_content = BoxLayout(orientation='vertical', spacing=dp(10), padding=dp(8))
            file_content = CustomFileManagerContent(
                path=self._get_initial_dir(),
                use_custom_font=USE_CUSTOM_FONT,
                on_select=self.on_file_selected,
            )

            scroll_view = ScrollView(size_hint=(1, 0.85))
            scroll_view.add_widget(file_content)

            btn_layout = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(10))
            close_btn = Button(
                text=arabic_text("إغلاق"),
                size_hint_x=0.35,
                font_name=font,
                font_size='16sp',
                background_color=(0.8, 0.3, 0.3, 1),
                color=(1, 1, 1, 1),
            )
            btn_layout.add_widget(close_btn)

            popup_content.add_widget(scroll_view)
            popup_content.add_widget(btn_layout)

            popup = Popup(
                title=arabic_text("مدير الملفات - اختر ملف"),
                content=popup_content,
                size_hint=(0.95, 0.85),
                title_font=font,
                title_size='16sp',
                title_color=(0.1, 0.1, 0.1, 1),
                separator_color=(0.7, 0.7, 0.7, 1),
            )
            self.file_manager_popup = popup

            def close_popup(_instance):
                if self.file_manager_popup:
                    self.file_manager_popup.dismiss()
                    self.file_manager_popup = None

            popup.bind(on_dismiss=lambda _inst: setattr(self, 'file_manager_popup', None))
            close_btn.bind(on_press=close_popup)
            popup.open()

        except Exception as e:
            error_msg = arabic_text(f"خطأ في فتح مدير الملفات: {str(e)}")
            self.show_error(error_msg)
            logging.error(f"خطأ في open_file_manager: {e}", exc_info=True)

    def on_file_selected(self, file_path):
        """معالجة اختيار ملف."""
        try:
            if file_path and os.path.exists(file_path):
                if self.file_manager_popup:
                    self.file_manager_popup.dismiss()
                    self.file_manager_popup = None

                self.file_path = file_path
                self.selected_file_path = file_path
                display_name = self.process_arabic_filename(os.path.basename(file_path))
                self.status_text = arabic_text(f"تم اختيار الملف: {display_name}")

                if hasattr(self, 'on_file_selected_callback') and callable(self.on_file_selected_callback):
                    self.on_file_selected_callback(file_path)
            else:
                self.show_error(arabic_text("الملف المختار غير موجود"))
        except Exception as e:
            error_msg = arabic_text(f"خطأ في معالجة الملف المختار: {str(e)}")
            self.show_error(error_msg)
            logging.error(f"خطأ في on_file_selected: {e}", exc_info=True)

    def process_arabic_filename(self, filename):
        """معالجة اسم الملف العربي للعرض."""
        try:
            if len(filename) > 40:
                name, ext = os.path.splitext(filename)
                if len(name) > 35:
                    name = name[:35] + "..."
                filename = name + ext
            return arabic_text(filename)
        except Exception as e:
            logging.warning(f"خطأ في معالجة اسم الملف: {e}")
            return filename

    def show_success(self, message):
        self.status_text = arabic_text(f"✅ {message}")
        if hasattr(self, 'ids') and 'status_label' in self.ids:
            self.ids.status_label.color = (0, 0.6, 0, 1)

    def show_error(self, message):
        self.status_text = arabic_text(f"❌ {message}")
        if hasattr(self, 'ids') and 'status_label' in self.ids:
            self.ids.status_label.color = (0.8, 0, 0, 1)


# ------------------------------------
# 7. كلاس واجهة الاستيراد الرئيسية
# ------------------------------------

class ImportManagerScreen(BoxLayout):
    last_imported_rows = 0
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.orientation = 'vertical'
        self.file_manager_gui = None
        self.converted_file_path = None  # لحفظ مسار الملف المحول
        self.conversion_popup = None  # نافذة تقدم التحويل
        self.temp_selected_file = None  # 💡 متغير جديد: لحفظ المسار المؤقت
        
        # ... باقي الكود ...
        
        # إضافة خلفية غير شفافة
        with self.canvas.before:
            from kivy.graphics import Color, Rectangle
            Color(1, 1, 1, 1)  # أبيض غير شفاف
            self.bg_rect = Rectangle(pos=self.pos, size=self.size)
        
        self.bind(pos=self._update_bg, size=self._update_bg)
        self.build_layout()
        logging.info("تم تشغيل ImportManagerScreen")
    
    def _update_bg(self, instance, value):
        self.bg_rect.pos = instance.pos
        self.bg_rect.size = instance.size

    def build_layout(self):
        font = 'ArabicFont' if USE_CUSTOM_FONT else ''
        
        self.scroll_view = ScrollView()
        main_layout = BoxLayout(orientation='vertical', size_hint_y=None)
        main_layout.bind(minimum_height=main_layout.setter('height'))
        
        content_layout = BoxLayout(orientation='vertical', padding=dp(10), spacing=dp(10), size_hint_y=None)
        content_layout.bind(minimum_height=content_layout.setter('height'))
        
        # ملصق معلومات الصيغ المدعومة
        formats_info = Label(
            text=arabic_text("الصيغ المدعومة: CSV, Excel (.xlsx, .xls), JSON, XML"),
            size_hint=(1, None),
            height=dp(40),
            font_name=font, 
            font_size='14sp',
            color=(0.2, 0.4, 0.6, 1),
            bold=True
        )
        content_layout.add_widget(formats_info)
        
        path_layout = BoxLayout(orientation='horizontal', size_hint=(1, None), height=dp(50), spacing=dp(10))
        
        self.file_path_input = TextInput(
            hint_text=arabic_text("مسار الملف"),
            size_hint=(0.8, None),
            height=dp(50),
            font_name=font, 
            font_size='16sp',
            multiline=False
        )
        path_layout.add_widget(self.file_path_input)
        
        self.paste_button = Button(
            text=arabic_text("لصق"),
            size_hint=(0.2, None),
            height=dp(50),
            font_name=font, 
            font_size='16sp',
            background_normal='',
            background_color=(0.2, 0.6, 0.8, 1)
        )
        self.paste_button.bind(on_press=self.paste_path)
        path_layout.add_widget(self.paste_button)
        
        content_layout.add_widget(path_layout)
        
        # زر واحد مدمج - يحل محل الزرين السابقين
        self.combined_button = Button(
            text=arabic_text("📂 فتح ملف واستيراد"),
            size_hint=(1, None),
            height=dp(50),
            font_name=font, 
            font_size='16sp',
            background_normal='',
            background_color=(0.3, 0.7, 0.5, 1)
        )
        self.combined_button.bind(on_press=self.combined_open_and_import)
        content_layout.add_widget(self.combined_button)
        
        
        
        self.process_button = Button(
            text=arabic_text("⚡ معالجة الملف"),
            size_hint=(1, None),
            height=dp(50),
            font_name=font, 
            font_size='16sp',
            background_normal='',
            background_color=(0.3, 0.7, 0.3, 1)
        )
        self.process_button.bind(on_press=self.process_file)
        content_layout.add_widget(self.process_button)
        
        self.status_label = Label(
            text="",
            size_hint=(1, None),
            height=dp(40),
            font_name=font, 
            font_size='16sp',
            color=(0, 0, 0, 1))
        content_layout.add_widget(self.status_label)
        
        self.undo_button = Button(
            text=arabic_text("↩️ تراجع عن استيراد"),
            size_hint=(1, None),
            height=dp(50),
            font_name=font, 
            font_size='16sp',
            background_normal='',
            background_color=(0.8, 0.5, 0.2, 1)
        )
        self.undo_button.bind(on_press=self.undo_import)
        content_layout.add_widget(self.undo_button)
        
        input_layout = BoxLayout(orientation='horizontal', size_hint=(1, None), height=dp(50), spacing=dp(10))
        
        self.input_start_id = TextInput(
            hint_text=arabic_text("بداية النطاق"),
            size_hint=(0.5, None),
            height=dp(50),
            font_name=font, 
            font_size='16sp',
            multiline=False)
        input_layout.add_widget(self.input_start_id)
        
        self.input_end_id = TextInput(
            hint_text=arabic_text("نهاية النطاق"),
            size_hint=(0.5, None),
            height=dp(50),
            font_name=font, 
            font_size='16sp',
            multiline=False)
        input_layout.add_widget(self.input_end_id)
        
        content_layout.add_widget(input_layout)
        
        last_id_layout = BoxLayout(orientation='horizontal', size_hint=(1, None), height=dp(50), spacing=dp(10))
        self.last_id_btn = Button(
            text=arabic_text("📋 عرض آخر سجل"),
            size_hint=(0.7, None),
            height=dp(50),
            font_name=font, 
            font_size='16sp',
            background_normal='',
            background_color=(0.2, 0.6, 0.8, 1),
            color=(1, 1, 1, 1)
        )
        self.last_id_label = Label(
            text="",
            size_hint=(0.3, None),
            height=dp(50),
            font_name=font, 
            font_size='16sp',
            color=(0, 0, 0, 1)
        )
        
        last_id_layout.add_widget(self.last_id_btn)
        last_id_layout.add_widget(self.last_id_label)
        content_layout.add_widget(last_id_layout)
        
        self.last_id_btn.bind(on_press=self.show_last_record)
        
        self.delete_button = Button(
            text=arabic_text("🗑️ حذف سجلات"),
            size_hint=(1, None),
            height=dp(50),
            font_name=font, 
            font_size='16sp',
            background_normal='',
            background_color=(0.8, 0.2, 0.2, 1)
        )
        self.delete_button.bind(on_press=self.delete_records)
        content_layout.add_widget(self.delete_button)
        
        main_layout.add_widget(content_layout)
        self.scroll_view.add_widget(main_layout)
        super().add_widget(self.scroll_view)

    def go_back_to_main(self, instance):
        """دالة العودة للشاشة الرئيسية"""
        print("العودة للشاشة الرئيسية")

    def show_last_record(self, instance):
        try:
            with sqlite3.connect(database_path) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT MAX(id) FROM users")
                last_id = cursor.fetchone()[0]
                
                if last_id:
                    self.input_end_id.text = str(last_id)
                    self.last_id_label.text = arabic_text(f"آخر ID: {last_id}")
                    self.status_label.text = arabic_text(f"تم تحميل آخر رقم سجل: {last_id}")
                    self.status_label.color = (0, 0.7, 0, 1)
                else:
                    self.last_id_label.text = arabic_text("لا توجد سجلات")
                    self.status_label.text = arabic_text("لا توجد سجلات في قاعدة البيانات")
                    self.status_label.color = (1, 0.5, 0, 1)
                    
        except Exception as e:
            self.status_label.text = arabic_text(f"خطأ في عرض السجل: {str(e)}")
            self.status_label.color = (1, 0, 0, 1)
            logging.error(f"خطأ في عرض آخر سجل: {e}")
    def combined_open_and_import(self, instance):
        """دالة واحدة تجمع فتح الملف والتحقق والتحويل"""
        # 1. أولاً: فتح مدير الملفات
        if not hasattr(self, 'file_manager_gui') or not self.file_manager_gui:
            self.file_manager_gui = FileManagerGUI() 
            self.file_manager_gui.on_file_selected = self.handle_selected_file
        
        try:
            self.file_manager_gui.open_file_manager()
            self.status_label.text = arabic_text("جارٍ فتح مدير الملفات...")
            self.status_label.color = (0.2, 0.6, 0.8, 1)
        except Exception as e:
            self.status_label.text = arabic_text(f"خطأ في فتح المدير: {str(e)}")
            self.status_label.color = (1, 0, 0, 1)
            logging.error(f"فشل في فتح مدير الملفات: {e}")
    def open_file_chooser(self, instance):
        if not hasattr(self, 'file_manager_gui') or not self.file_manager_gui:
            self.file_manager_gui = FileManagerGUI() 
            self.file_manager_gui.on_file_selected = self.set_selected_file_path
            
        try:
            self.file_manager_gui.open_file_manager()
            self.status_label.text = arabic_text("جارٍ فتح مدير الملفات...")
        except Exception as e:
            self.status_label.text = arabic_text(f"خطأ في فتح المدير: {str(e)}")
            logging.error(f"فشل في فتح مدير الملفات: {e}")

    def set_selected_file_path(self, selected_path):
        if selected_path and os.path.exists(selected_path):
            self.file_path_input.text = selected_path
            self.status_label.text = arabic_text(f'تم اختيار الملف: {os.path.basename(selected_path)}')
            self.status_label.color = (0, 0.7, 0, 1)
            self.converted_file_path = None  # إعادة تعيين المسار المحول
        else:
            self.status_label.text = arabic_text('مسار الملف غير صالح')
            self.status_label.color = (1, 0, 0, 1)

    def paste_path(self, instance):
        try:
            pasted_text = Clipboard.paste()
            self.file_path_input.text = pasted_text
            self.status_label.text = arabic_text("تم لصق المسار من الحافظة")
            self.status_label.color = (0, 0.7, 0, 1)
            self.converted_file_path = None  # إعادة تعيين المسار المحول
            logging.info("تم لصق مسار الملف من الحافظة")
        except Exception as e:
            self.status_label.text = arabic_text(f"خطأ في اللصق: {str(e)}")
            self.status_label.color = (1, 0, 0, 1)
            logging.error(f"خطأ في لصق المسار: {e}")
    def handle_selected_file(self, selected_path):
        """معالجة الملف بعد اختياره من مدير الملفات"""
        try:
            if not selected_path or not os.path.exists(selected_path):
                self.status_label.text = arabic_text("مسار الملف غير صالح")
                self.status_label.color = (1, 0, 0, 1)
                return
            
            # إغلاق نافذة مدير الملفات أولاً
            if hasattr(self, 'file_manager_gui') and self.file_manager_gui:
                if hasattr(self.file_manager_gui, 'file_manager_popup') and self.file_manager_gui.file_manager_popup:
                    self.file_manager_gui.file_manager_popup.dismiss()
                    self.file_manager_gui.file_manager_popup = None
            
            # التحقق من صيغة الملف
            is_valid, format_info = check_file_format(selected_path)
            
            if not is_valid:
                # صيغة غير مدعومة
                self.status_label.text = format_info
                self.status_label.color = (1, 0, 0, 1)
                
                # عرض رسالة خطأ
                self.show_popup(
                    arabic_text("خطأ في الصيغة"),
                    arabic_text(f"صيغة الملف غير مدعومة.\n{format_info}")
                )
                return
            
            file_ext = format_info.lower()
            
            if file_ext == '.csv':
                # إذا كان CSV، نسخ المسار مباشرة
                self.file_path_input.text = selected_path
                self.status_label.text = arabic_text(f"✅ تم اختيار ملف CSV: {os.path.basename(selected_path)}")
                self.status_label.color = (0, 0.7, 0, 1)
                self.converted_file_path = None  # لا يوجد تحويل
                
                # تأكيد النسخ
                self.show_popup(
                    arabic_text("تم الاختيار"),
                    arabic_text(f"تم نسخ مسار الملف CSV:\n{selected_path}\n\nيمكنك الآن المتابعة للمعالجة.")
                )
            else:
                # إذا كان بصيغة أخرى، عرض رسالة تأكيد للتحويل
                self._ask_for_conversion(selected_path, file_ext)
                
        except Exception as e:
            error_msg = arabic_text(f"خطأ في معالجة الملف: {str(e)}")
            self.status_label.text = error_msg
            self.status_label.color = (1, 0, 0, 1)
            logging.error(f"خطأ في handle_selected_file: {e}")
    def _ask_for_conversion(self, selected_path, file_ext):
            """سؤال المستخدم إذا أراد تحويل الملف إلى CSV"""
            font = 'ArabicFont' if USE_CUSTOM_FONT else ''
            
            file_name = os.path.basename(selected_path)
            
            # إنشاء محتوى النافذة المنبثقة
            confirm_layout = BoxLayout(orientation='vertical', padding=dp(15), spacing=dp(15))
            
            # العنوان
            title_label = Label(
                text=arabic_text("تحويل الملف"),
                font_name=font,
                font_size='18sp',
                bold=True,
                size_hint_y=None,
                height=dp(40),
                color=(0.1, 0.1, 0.4, 1)
            )
            
            # الرسالة
            message_text = arabic_text(
                f"الملف المختار ليس بصيغة CSV.\n\n"
                f"اسم الملف: {file_name}\n"
                f"الصيغة الحالية: {file_ext}\n\n"
                f"هل تريد تحويله إلى صيغة CSV؟\n"
                f"سيتم حفظ الملف المحول في نفس المجلد."
            )
            
            message_label = Label(
                text=message_text,
                font_name=font,
                font_size='14sp',
                halign='center',
                size_hint_y=None,
                height=dp(150)
            )
            
            # أزرار الاختيار
            btn_layout = BoxLayout(size_hint_y=None, height=dp(60), spacing=dp(15))
            
            yes_btn = Button(
                text=arabic_text("نعم، تحويل"),
                font_name=font,
                font_size='16sp',
                background_color=(0.2, 0.7, 0.3, 1),
                color=(1, 1, 1, 1)
            )
            
            no_btn = Button(
                text=arabic_text("لا، إلغاء"),
                font_name=font,
                font_size='16sp',
                background_color=(0.8, 0.3, 0.3, 1),
                color=(1, 1, 1, 1)
            )
            
            btn_layout.add_widget(yes_btn)
            btn_layout.add_widget(no_btn)
            
            # إضافة العناصر
            confirm_layout.add_widget(title_label)
            confirm_layout.add_widget(message_label)
            confirm_layout.add_widget(btn_layout)
            
            # إنشاء النافذة المنبثقة
            self.conversion_confirm_popup = Popup(
                title=arabic_text("تأكيد التحويل"),
                content=confirm_layout,
                size_hint=(0.8, 0.5),
                title_font=font,
                title_size='16sp',
                separator_color=(0.7, 0.7, 0.7, 1)
            )
            
            # حفظ مسار الملف مؤقتاً
            self.temp_selected_file = selected_path
            
            # ربط الأحداث
            def convert_and_close(instance):
                self.conversion_confirm_popup.dismiss()
                self._start_conversion_process(selected_path)
            
            def cancel_conversion(instance):
                self.conversion_confirm_popup.dismiss()
                self.status_label.text = arabic_text("تم إلغاء تحويل الملف")
                self.status_label.color = (1, 0.5, 0, 1)
            
            yes_btn.bind(on_press=convert_and_close)
            no_btn.bind(on_press=cancel_conversion)
            
            self.conversion_confirm_popup.open()
    def _start_conversion_process(self, file_path):
        """بدء عملية تحويل الملف إلى CSV"""
        try:
            # إنشاء مسار الملف المحول في نفس المجلد
            original_dir = os.path.dirname(file_path)
            original_filename = os.path.basename(file_path).rsplit('.', 1)[0]
            converted_filename = f"{original_filename}_converted.csv"
            converted_path = os.path.join(original_dir, converted_filename)
            
            # عرض نافذة التقدم
            self._show_conversion_progress(file_path, converted_path)
            
        except Exception as e:
            error_msg = arabic_text(f"خطأ في تحضير التحويل: {str(e)}")
            self.status_label.text = error_msg
            self.status_label.color = (1, 0, 0, 1)
            logging.error(f"خطأ في بدء التحويل: {e}")
    def convert_file_to_csv(self, instance):
        """تحويل الملف إلى CSV أولاً مع عرض نافذة التقدم"""
        file_path = self.file_path_input.text.strip()
        
        if not file_path or not os.path.exists(file_path):
            self.status_label.text = arabic_text("الرجاء إدخال مسار ملف صالح أولاً")
            self.status_label.color = (1, 0, 0, 1)
            return
        
        file_ext = os.path.splitext(file_path)[1].lower()
        
        # إذا كان الملف CSV بالفعل
        if file_ext == '.csv':
            self.status_label.text = arabic_text("الملف بالفعل بصيغة CSV، يمكنك المتابعة مباشرة")
            self.status_label.color = (0.2, 0.6, 0.8, 1)
            self.converted_file_path = file_path
            return
        
        # إذا كان الملف من صيغة غير مدعومة
        if file_ext not in ['.xlsx', '.xls', '.json', '.xml']:
            self.status_label.text = arabic_text(f"صيغة الملف غير مدعومة: {file_ext}")
            self.status_label.color = (1, 0, 0, 1)
            return
        
        # عرض نافذة تأكيد التحويل
        confirm_layout = BoxLayout(orientation='vertical', padding=dp(15))
        confirm_label = Label(
            text=arabic_text(f"هل تريد تحويل الملف:\n{os.path.basename(file_path)}\nإلى صيغة CSV؟"),
            font_name='ArabicFont',
            font_size='16sp',
            halign='center'
        )
        
        btn_layout = BoxLayout(size_hint_y=None, height=dp(60), spacing=dp(15))
        yes_btn = Button(
            text=arabic_text("نعم"), 
            font_name='ArabicFont', 
            font_size='16sp',
            background_color=(0, 1, 0, 1)
        )
        no_btn = Button(
            text=arabic_text("لا"), 
            font_name='ArabicFont', 
            font_size='16sp',
            background_color=(1, 0, 0, 1)
        )
        
        confirm_layout.add_widget(confirm_label)
        btn_layout.add_widget(yes_btn)
        btn_layout.add_widget(no_btn)
        confirm_layout.add_widget(btn_layout)
        
        confirm_popup = Popup(
            title=arabic_text("تأكيد التحويل"),
            content=confirm_layout,
            size_hint=(0.8, 0.4),
            title_font='ArabicFont',
            title_size='16sp'
        )
        
        def do_convert(instance):
            confirm_popup.dismiss()
            self._show_conversion_progress(file_path)
        
        yes_btn.bind(on_press=do_convert)
        no_btn.bind(on_press=confirm_popup.dismiss)
        
        confirm_popup.open()
    
    def _show_conversion_progress(self, file_path, converted_path):
        """عرض نافذة تقدم عملية التحويل"""
        font = 'ArabicFont' if USE_CUSTOM_FONT else ''
        
        # إنشاء نافذة التقدم
        progress_content = ConversionProgressPopup()
        
        # إغلاق أي نافذة سابقة
        if self.conversion_popup:
            self.conversion_popup.dismiss()
        
        self.conversion_popup = Popup(
            title=arabic_text("تحويل الملف"),
            content=progress_content,
            size_hint=(0.8, 0.5),
            title_font=font,
            title_size='16sp',
            auto_dismiss=False
        )
        
        # تحديث تفاصيل الملف
        file_ext = os.path.splitext(file_path)[1].lower()
        file_name = os.path.basename(file_path)
        progress_content.details_text = arabic_text(f"الملف: {file_name}\nسيتم حفظه في نفس المجلد")
        
        # بدء عملية التحويل في خيط منفصل
        Clock.schedule_once(lambda dt: self._start_conversion_thread(file_path, converted_path, progress_content), 0.5)
        
        self.conversion_popup.open()
    
    def _start_conversion_thread(self, file_path, converted_path, progress_content):
        """بدء عملية التحويل مع تحديثات التقدم"""
        def update_progress(status_text, progress_value):
            """دالة لتحديث واجهة التقدم"""
            def update_ui(dt):
                progress_content.status_text = status_text
                progress_content.progress_value = progress_value
            Clock.schedule_once(update_ui, 0)
        
        def conversion_task():
            """المهمة الرئيسية للتحويل"""
            try:
                # استدعاء دالة التحويل مع callback للتقدم
                converted_path_result = convert_to_csv(
                    file_path,
                    output_path=converted_path,  # تحديد مسار الإخراج
                    progress_callback=update_progress
                )
                
                # التحديث النهائي
                Clock.schedule_once(lambda dt: self._conversion_completed(file_path, converted_path_result), 0)
                
            except Exception as e:
                error_msg = arabic_text(f"خطأ في تحويل الملف: {str(e)}")
                Clock.schedule_once(lambda dt: self._conversion_failed(error_msg), 0)
        
        # بدء التحويل في خلفية
        Clock.schedule_once(lambda dt: conversion_task(), 0)
        
        
    
    def _conversion_completed(self, original_path, converted_path):
        """عند اكتمال التحويل بنجاح"""
        if self.conversion_popup:
            self.conversion_popup.dismiss()
            self.conversion_popup = None
        
        # حفظ مسار الملف المحول
        self.converted_file_path = converted_path
        
        # تحديث حقل المسار تلقائياً
        self.file_path_input.text = converted_path
        
        # إظهار رسالة النجاح
        success_msg = arabic_text(
            f"✅ تم تحويل الملف بنجاح!\n\n"
            f"📄 الملف المحول: {os.path.basename(converted_path)}\n"
            f"📁 المسار: {converted_path}\n\n"
            f"🔗 تم نسخ المسار الجديد تلقائياً"
        )
        
        self.status_label.text = success_msg
        self.status_label.color = (0, 0.7, 0, 1)
        
        logging.info(f"تم تحويل {original_path} إلى {converted_path}")
        
        # عرض نافذة نجاح مع خيار المتابعة
        self._show_conversion_success_popup(original_path, converted_path)
    
    def _conversion_failed(self, error_msg):
        """عند فشل التحويل"""
        if self.conversion_popup:
            self.conversion_popup.dismiss()
            self.conversion_popup = None
        
        self.status_label.text = error_msg
        self.status_label.color = (1, 0, 0, 1)
        logging.error(f"خطأ في تحويل الملف: {error_msg}")
        
        # عرض رسالة خطأ
        self.show_popup(
            arabic_text("❌ فشل التحويل"),
            arabic_text(f"{error_msg}\n\nالرجاء المحاولة مرة أخرى.")
        )
    
    def _show_conversion_success_popup(self, original_path, converted_path):
        """عرض نافذة نجاح التحويل مع خيار المتابعة"""
        font = 'ArabicFont' if USE_CUSTOM_FONT else ''
        
        success_layout = BoxLayout(orientation='vertical', padding=dp(15), spacing=dp(15))
        
        # أيقونة نجاح
        icon_label = Label(
            text="✅",
            font_size='50sp',
            size_hint_y=None,
            height=dp(70)
        )
        
        # رسالة النجاح
        success_label = Label(
            text=arabic_text("تم التحويل بنجاح!"),
            font_name=font,
            font_size='22sp',
            bold=True,
            size_hint_y=None,
            height=dp(60),
            color=(0, 0.6, 0, 1)
        )
        
        # تفاصيل الملف
        details_text = arabic_text(
            f"📄 الملف الأصلي:\n{os.path.basename(original_path)}\n\n"
            f"📄 الملف المحول:\n{os.path.basename(converted_path)}\n\n"
            f"📁 المسار المحفوظ:\n{converted_path}\n\n"
            f"🔗 تم نسخ المسار الجديد إلى حقل المسار تلقائياً"
        )
        
        details_label = Label(
            text=details_text,
            font_name=font,
            font_size='14sp',
            size_hint_y=None,
            height=dp(180),
            halign='center',
            text_size=(dp(350), None)
        )
        
        # زر المتابعة
        continue_btn = Button(
            text=arabic_text("🚀 متابعة إلى المعالجة"),
            size_hint_y=None,
            height=dp(50),
            font_name=font,
            font_size='16sp',
            background_color=(0.2, 0.6, 0.8, 1),
            color=(1, 1, 1, 1)
        )
        
        success_layout.add_widget(icon_label)
        success_layout.add_widget(success_label)
        success_layout.add_widget(details_label)
        success_layout.add_widget(continue_btn)
        
        success_popup = Popup(
            title=arabic_text("🎉 نجاح التحويل"),
            content=success_layout,
            size_hint=(0.9, 0.7),
            title_font=font,
            title_size='16sp',
            auto_dismiss=False
        )
        
        def close_popup_and_continue(instance):
            success_popup.dismiss()
            # تأكيد أن المسار تم نسخه
            self.status_label.text = arabic_text(f"✅ جاهز للمعالجة: {os.path.basename(converted_path)}")
            self.status_label.color = (0, 0.7, 0, 1)
        
        continue_btn.bind(on_press=close_popup_and_continue)
        success_popup.open()

    def process_file(self, instance):
        file_path = self.file_path_input.text.strip()
        
        if not file_path or not os.path.exists(file_path):
            self.status_label.text = arabic_text("الرجاء إدخال مسار ملف صالح أولاً")
            self.status_label.color = (1, 0, 0, 1)
            return
        
        # استخدام المسار المحول إذا كان متاحاً، وإلا استخدام المسار الأصلي
        actual_file_path = self.converted_file_path if self.converted_file_path else file_path
        
        confirm_layout = BoxLayout(orientation='vertical', padding=dp(15))
        confirm_label = Label(
            text=arabic_text(f"هل تريد استيراد الملف:\n{os.path.basename(actual_file_path)}؟"),
            font_name='ArabicFont',
            font_size='16sp',
            halign='center'
        )
        
        btn_layout = BoxLayout(size_hint_y=None, height=dp(60), spacing=dp(15))
        yes_btn = Button(
            text=arabic_text("نعم"), 
            font_name='ArabicFont', 
            font_size='16sp',
            background_color=(0, 1, 0, 1)
        )
        no_btn = Button(
            text=arabic_text("لا"), 
            font_name='ArabicFont', 
            font_size='16sp',
            background_color=(1, 0, 0, 1)
        )
        
        confirm_layout.add_widget(confirm_label)
        btn_layout.add_widget(yes_btn)
        btn_layout.add_widget(no_btn)
        confirm_layout.add_widget(btn_layout)
        
        confirm_popup = Popup(
            title=arabic_text("تأكيد الاستيراد"),
            content=confirm_layout,
            size_hint=(0.8, 0.4),
            title_font='ArabicFont',
            title_size='16sp'
        )
        
        def do_import(instance):
            confirm_popup.dismiss()
            self._check_and_import(actual_file_path)
        
        yes_btn.bind(on_press=do_import)
        no_btn.bind(on_press=confirm_popup.dismiss)
        
        confirm_popup.open()
    
    def _check_and_import(self, file_path):
        """التحقق من الأعمدة الجديدة ثم الاستيراد - بدون إضافة تلقائية"""
        try:
            column_types = {
                "تاريخ البيان": "TEXT",
                "تاريخ الايصال": "TEXT"
            }
    
            encodings = ['utf-8', 'utf-16', 'windows-1256', 'iso-8859-6', 'latin1']
            df = None
    
            for encoding in encodings:
                try:
                    df = pd.read_csv(
                        file_path,
                        dtype=str,
                        encoding=encoding,
                        keep_default_na=False,
                        na_values=['', ' ', 'NULL', 'null', 'None', 'none']
                    )
                    break
                except UnicodeDecodeError:
                    continue
    
            if df is None:
                raise ValueError(arabic_text("تعذر قراءة الملف، الترميز غير مدعوم"))
    
            # استخدام map بدلاً من applymap (تصحيح التحذير)
            df = df.map(lambda val: str(val).strip() if isinstance(val, str) else val)
            df.replace(['', ' ', 'NULL', 'null', 'None', 'none'], None, inplace=True)
    
            date_columns = ["تاريخ البيان", "تاريخ الايصال"]
            for col in date_columns:
                if col in df.columns:
                    df[col] = df[col].apply(lambda val: validate_date_text(val) if pd.notna(val) else None)
    
            # التحقق من الأعمدة الجديدة
            with sqlite3.connect(database_path) as conn:
                if check_table_exists(conn, 'users'):
                    existing_columns = get_existing_columns(conn, 'users')
                    file_columns = df.columns.tolist()
                    
                    # استبعاد عمود id من المقارنة
                    if 'id' in existing_columns:
                        existing_columns.remove('id')
                    
                    new_columns = [col for col in file_columns if col not in existing_columns]
                    
                    if new_columns:
                        # البحث عن أعمدة مشابهة
                        similar_mappings = find_similar_columns(existing_columns, new_columns)
                        # 🛑 عرض واجهة اختيار الأعمدة فقط - بدون استيراد تلقائي
                        self._show_column_mapping_selection(new_columns, file_path, df, column_types, similar_mappings)
                        return  # 🛑 إيقاف التنفيذ هنا وعدم متابعة الاستيراد
                
                # 🛑 إذا لم توجد أعمدة جديدة، تابع الاستيراد مباشرة
                self._actual_import(file_path, df, column_types)
                
        except Exception as e:
            error_msg = arabic_text(f"حدث خطأ أثناء فحص الملف: {str(e)}")
            self.status_label.text = error_msg
            self.status_label.color = (1, 0, 0, 1)
            Logger.error(f"File Check Error: {e}")
            logging.error(f"خطأ في فحص الملف: {e}", exc_info=True)

    def _actual_import(self, file_path, df_processed, column_types):
        """استيراد البيانات العادي (بدون أعمدة جديدة)"""
        try:
            file_name = path.basename(file_path)
            
            with sqlite3.connect(database_path) as conn:
                # تحديد أنواع الأعمدة للجدول
                columns_with_types = {}
                for col in df_processed.columns:
                    if col != 'id':  # استبعاد عمود ID
                        col_type = column_types.get(col, "TEXT")
                        columns_with_types[col] = col_type
                
                # 🛑 إنشاء الجدول إذا لم يكن موجوداً
                create_table_if_not_exists(conn, 'no', columns_with_types)
                
                # الحصول على آخر ID
                try:
                    max_id_result = conn.execute("SELECT MAX(id) FROM users").fetchone()
                    max_id = max_id_result[0] if max_id_result[0] is not None else 0
                except sqlite3.OperationalError:
                    # إذا كان هناك خطأ في الاستعلام، افترض أن الجدول جديد
                    max_id = 0
                
                # تنظيف البيانات
                df_processed = df_processed.where(pd.notnull(df_processed), None)
                
                # إضافة عمود ID إذا لم يكن موجوداً
                if 'id' not in df_processed.columns:
                    df_processed.insert(0, 'id', range(max_id + 1, max_id + 1 + len(df_processed)))
                
                # حساب عدد السجلات قبل الاستيراد
                try:
                    old_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
                except sqlite3.OperationalError:
                    old_count = 0
                
                # استيراد البيانات
                df_processed.to_sql('users', con=conn, if_exists='append', index=False)
                
                # حساب عدد السجلات بعد الاستيراد
                new_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
                imported_rows = new_count - old_count

            self.last_imported_rows = imported_rows
            success_msg = arabic_text(f"تم استيراد {self.last_imported_rows} سجل بنجاح")
            
            # عرض عينة من البيانات المستوردة
            self._show_imported_sample(max_id + 1)
            
            self.status_label.text = success_msg
            self.status_label.color = (0, 1, 0, 1)
            logging.info(success_msg)

        except Exception as e:
            error_msg = arabic_text(f"حدث خطأ أثناء الاستيراد: {str(e)}")
            self.status_label.text = error_msg
            self.status_label.color = (1, 0, 0, 1)
            Logger.error(f"Import Error: {e}")
            logging.error(f"خطأ في استيراد الملف: {e}", exc_info=True)

    def _show_column_mapping_selection(self, new_columns, file_path, df, column_types, similar_mappings):
        """عرض واجهة اختيار الأعمدة مع 3 أيقونات وخيارات معربة"""
        font = 'ArabicFont' if USE_CUSTOM_FONT else ''
        
        # الحصول على الأعمدة الموجودة من قاعدة البيانات
        existing_columns = []
        try:
            with sqlite3.connect(database_path) as conn:
                if check_table_exists(conn, 'users'):
                    existing_columns = get_existing_columns(conn, 'users')
                    if 'id' in existing_columns:
                        existing_columns.remove('id')
        except Exception as e:
            logging.error(f"خطأ في جلب الأعمدة الموجودة: {e}")
    
        # تخزين الأعمدة الأصلية للاستخدام لاحقاً
        self.existing_columns_original = existing_columns.copy()
    
        # تهيئة قاموس الإجراءات
        self.column_actions = {}
        
        # تخزين new_columns كخاصية للاستخدام لاحقاً
        self.new_columns = new_columns
    
        popup_layout = BoxLayout(orientation='vertical', padding=dp(15), spacing=dp(15))
        
        # إعداد خلفية بيضاء
        with popup_layout.canvas.before:
            from kivy.graphics import Color, Rectangle
            Color(1, 1, 1, 1)  # أبيض
            popup_layout.bg_rect = Rectangle(pos=popup_layout.pos, size=popup_layout.size)
        
        popup_layout.bind(pos=lambda obj, pos: setattr(obj.bg_rect, 'pos', pos))
        popup_layout.bind(size=lambda obj, size: setattr(obj.bg_rect, 'size', size))
    
        # العنوان
        title_label = Label(
            text=arabic_text("إدارة الأعمدة الجديدة"),
            font_name=font,
            font_size='20sp',
            bold=True,
            size_hint_y=None,
            height=dp(50),
            color=(0.1, 0.1, 0.1, 1)
        )
        
        # الإرشادات
        instructions_text = arabic_text(
            "• ➕ إضافة كعمود جديد\n"
            "• ❌ عدم إضافة العمود\n" 
            "• 🔄 إضافة إلى عمود موجود\n"
            "• اختر إجراء واحد لكل عمود"
        )
        
        instructions_label = Label(
            text=instructions_text,
            font_name=font,
            font_size='14sp',
            size_hint_y=None,
            height=dp(90),
            color=(0.3, 0.3, 0.3, 1)
        )
        
        # منطقة التمرير لقائمة الأعمدة
        scroll_layout = GridLayout(cols=1, spacing=dp(10), size_hint_y=None, padding=dp(5))
        scroll_layout.bind(minimum_height=scroll_layout.setter('height'))
        
        for column in new_columns:
            # إنشاء صف لكل عمود
            column_row = self._create_column_row(column, font, similar_mappings, existing_columns)
            scroll_layout.add_widget(column_row)
        
        scroll_view = ScrollView(size_hint=(1, 0.65))
        scroll_view.add_widget(scroll_layout)
        
        # أزرار التحكم الرئيسية
        btn_layout = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(10))
        
        confirm_btn = Button(
            text=arabic_text("✅ تأكيد الاستيراد"),
            font_name=font,
            font_size='16sp',
            background_color=(0.2, 0.7, 0.3, 1),
            color=(1, 1, 1, 1)
        )
        
        cancel_btn = Button(
            text=arabic_text("❌ إلغاء"),
            font_name=font,
            font_size='16sp',
            background_color=(0.8, 0.3, 0.3, 1),
            color=(1, 1, 1, 1)
        )
        
        btn_layout.add_widget(confirm_btn)
        btn_layout.add_widget(cancel_btn)
        
        # إضافة كل العناصر إلى التخطيط الرئيسي
        popup_layout.add_widget(title_label)
        popup_layout.add_widget(instructions_label)
        popup_layout.add_widget(scroll_view)
        popup_layout.add_widget(btn_layout)
        
        popup = Popup(
            title=arabic_text("اختر إجراءات الأعمدة الجديدة"),
            content=popup_layout,
            size_hint=(0.95, 0.85),
            title_font=font,
            title_size='16sp',
            title_color=(0.1, 0.1, 0.1, 1),
            separator_color=(0.7, 0.7, 0.7, 1)
        )
        
        def confirm_selection(instance):
            # التحقق من أن جميع الأعمدة قد تم اختيارها
            unselected_columns = []
            for column_name in new_columns:
                action = self.column_actions[column_name]
                if not action['add_btn'].state == 'down' and not action['skip_btn'].state == 'down' and not action['map_btn'].state == 'down':
                    unselected_columns.append(column_name)
            
            if unselected_columns:
                self._show_unselected_columns_error(unselected_columns)
                return  # 🛑 إيقاف التنفيذ هنا وعدم متابعة الاستيراد
                
            popup.dismiss()
            self._process_column_actions(new_columns, file_path, df, column_types, similar_mappings)
        
        def cancel_import(instance):
            popup.dismiss()
            self.status_label.text = arabic_text("تم إلغاء الاستيراد")
            self.status_label.color = (1, 0.5, 0, 1)
    
        # ربط الأزرار بالدوال
        confirm_btn.bind(on_press=confirm_selection)
        cancel_btn.bind(on_press=cancel_import)
        
        popup.open()
            
    
    def _create_column_row(self, column_name, font, similar_mappings, existing_columns):
        """إنشاء صف لكل عمود مع 3 أيقونات اختيار"""
        # الصف الرئيسي
        row_layout = BoxLayout(
            orientation='horizontal', 
            size_hint_y=None, 
            height=dp(80),
            spacing=dp(2),
            padding=dp(8)
        )
        
        # إضافة خلفية فاتحة للصف
        with row_layout.canvas.before:
            from kivy.graphics import Color, Rectangle, Line
            Color(0.95, 0.95, 0.95, 1)
            row_layout.bg_rect = Rectangle(pos=row_layout.pos, size=row_layout.size)
            
            # إضافة حدود للصف
            Color(0.7, 0.7, 0.7, 1)
            row_layout.border_line = Line(
                rectangle=(row_layout.pos[0], row_layout.pos[1], row_layout.size[0], row_layout.size[1]),
                width=1
            )
        
        row_layout.bind(pos=self._update_row_background)
        row_layout.bind(size=self._update_row_background)
        
        # الحاوية الرئيسية للعمود والأيقونات
        main_layout = BoxLayout(orientation='vertical', size_hint_x=1.0, spacing=dp(5))
        
        # إضافة حدود للحاوية الرئيسية
        with main_layout.canvas.before:
            Color(0.8, 0.8, 0.8, 1)
            main_layout.border_rect = Line(
                rectangle=(main_layout.pos[0], main_layout.pos[1], main_layout.size[0], main_layout.size[1]),
                width=1
            )
        
        main_layout.bind(pos=self._update_main_border)
        main_layout.bind(size=self._update_main_border)
        
        # اسم العمود في الأعلى
        name_label = Label(
            text=arabic_text(column_name),
            font_name=font,
            font_size='16sp',
            bold=True,
            halign='right',
            color=(0.1, 0.1, 0.5, 1),
            size_hint_y=0.4,
            text_size=(None, None)
        )
        
        # إضافة خلفية لاسم العمود
        with name_label.canvas.before:
            Color(0.98, 0.98, 1, 1)
            name_label.bg_rect = Rectangle(pos=name_label.pos, size=name_label.size)
        
        name_label.bind(pos=self._update_label_background)
        name_label.bind(size=self._update_label_background)
        
        # الأيقونات الثلاث بشكل أفقي تحت اسم العمود
        icons_layout = BoxLayout(orientation='horizontal', spacing=dp(3), size_hint_y=0.6)
        
        # إضافة حدود لمنطقة الأيقونات
        with icons_layout.canvas.before:
            Color(0.9, 0.9, 0.9, 1)
            icons_layout.border_rect = Line(
                rectangle=(icons_layout.pos[0], icons_layout.pos[1], icons_layout.size[0], icons_layout.size[1]),
                width=1
            )
        
        icons_layout.bind(pos=self._update_icons_border)
        icons_layout.bind(size=self._update_icons_border)
        
        # الزر الأول: إضافة كعمود جديد
        add_btn = ToggleButton(
            text=arabic_text("➕ إضافة جديد"),
            group=f"action_{column_name}",
            size_hint_x=0.33,
            font_name=font,
            font_size='12sp',
            background_color=(0.8, 0.95, 0.8, 0.7),  # لون فاتح للإشارة أنه غير مختار
            background_normal='',
            color=(0, 0.4, 0, 0.7),  # لون شفاف للإشارة أنه غير مختار
            state='normal'  # ❌ مهم: عدم تعيين state='down' افتراضياً
        )
        
        # الزر الثاني: عدم الإضافة
        skip_btn = ToggleButton(
            text=arabic_text("❌ تخطي"),
            group=f"action_{column_name}",
            size_hint_x=0.33,
            font_name=font,
            font_size='12sp',
            background_color=(0.95, 0.8, 0.8, 0.7),  # لون فاتح للإشارة أنه غير مختار
            background_normal='',
            color=(0.6, 0, 0, 0.7),  # لون شفاف للإشارة أنه غير مختار
            state='normal'  # ❌ مهم: عدم تعيين state='down' افتراضياً
        )
        
        # الزر الثالث: إضافة إلى عمود موجود
        map_btn = ToggleButton(
            text=arabic_text("🔄 تعيين"),
            group=f"action_{column_name}",
            size_hint_x=0.34,
            font_name=font,
            font_size='12sp',
            background_color=(0.8, 0.9, 1, 0.7),  # لون فاتح للإشارة أنه غير مختار
            background_normal='',
            color=(0, 0.2, 0.6, 0.7),  # لون شفاف للإشارة أنه غير مختار
            state='normal'  # ❌ مهم: عدم تعيين state='down' افتراضياً
        )
        
        # إضافة حدود للأزرار
        for btn in [add_btn, skip_btn, map_btn]:
            with btn.canvas.before:
                Color(0.6, 0.6, 0.6, 1)
                btn.border_rect = Line(
                    rectangle=(btn.pos[0], btn.pos[1], btn.size[0], btn.size[1]),
                    width=0.8
                )
            btn.bind(pos=self._update_button_border)
            btn.bind(size=self._update_button_border)
        
        icons_layout.add_widget(add_btn)
        icons_layout.add_widget(skip_btn)
        icons_layout.add_widget(map_btn)
        
        # إضافة الاسم والأيقونات إلى الحاوية الرئيسية
        main_layout.add_widget(name_label)
        main_layout.add_widget(icons_layout)
        
        # إضافة كل الأجزاء إلى الصف
        row_layout.add_widget(main_layout)
        
        # تخزين المرجع للأزرار
        self.column_actions[column_name] = {
            'add_btn': add_btn,
            'skip_btn': skip_btn,
            'map_btn': map_btn,
            'selected_column': None
        }
        
        # دالة لفتح نافذة اختيار الأعمدة مباشرة
        def open_column_chooser_directly():
            if existing_columns:
                self._show_column_chooser_popup(column_name, existing_columns, None, map_btn)
            else:
                # إذا لم توجد أعمدة، العودة للإضافة الجديدة
                map_btn.state = 'normal'
                add_btn.state = 'down'
        
        # أحداث عند تغيير اختيار الأزرار
        def on_add_btn(instance, value):
            if value == 'down':
                add_btn.background_color = (0.6, 0.9, 0.6, 1)  # لون مشرق عند الاختيار
                skip_btn.background_color = (0.95, 0.8, 0.8, 0.7)
                map_btn.background_color = (0.8, 0.9, 1, 0.7)
                add_btn.color = (1, 1, 1, 1)  # لون أبيض عند الاختيار
                skip_btn.color = (0.6, 0, 0, 0.7)
                map_btn.color = (0, 0.2, 0.6, 0.7)
                self.column_actions[column_name]['selected_column'] = None
            else:
                add_btn.background_color = (0.8, 0.95, 0.8, 0.7)
                add_btn.color = (0, 0.4, 0, 0.7)
        
        def on_skip_btn(instance, value):
            if value == 'down':
                add_btn.background_color = (0.8, 0.95, 0.8, 0.7)
                skip_btn.background_color = (0.9, 0.6, 0.6, 1)  # لون مشرق عند الاختيار
                map_btn.background_color = (0.8, 0.9, 1, 0.7)
                add_btn.color = (0, 0.4, 0, 0.7)
                skip_btn.color = (1, 1, 1, 1)  # لون أبيض عند الاختيار
                map_btn.color = (0, 0.2, 0.6, 0.7)
                self.column_actions[column_name]['selected_column'] = None
            else:
                skip_btn.background_color = (0.95, 0.8, 0.8, 0.7)
                skip_btn.color = (0.6, 0, 0, 0.7)
        
        def on_map_btn(instance, value):
            if value == 'down':
                add_btn.background_color = (0.8, 0.95, 0.8, 0.7)
                skip_btn.background_color = (0.95, 0.8, 0.8, 0.7)
                map_btn.background_color = (0.6, 0.8, 1, 1)  # لون مشرق عند الاختيار
                add_btn.color = (0, 0.4, 0, 0.7)
                skip_btn.color = (0.6, 0, 0, 0.7)
                map_btn.color = (1, 1, 1, 1)  # لون أبيض عند الاختيار
                open_column_chooser_directly()
            else:
                map_btn.background_color = (0.8, 0.9, 1, 0.7)
                map_btn.color = (0, 0.2, 0.6, 0.7)
        
        add_btn.bind(state=on_add_btn)
        skip_btn.bind(state=on_skip_btn)
        map_btn.bind(state=on_map_btn)
        
        # ❌❌❌ لا يتم تعيين أي زر افتراضي ❌❌❌
        # add_btn.state = 'down'  # تم إزالة هذا السطر
        
        return row_layout
    
    def _update_row_background(self, instance, value):
        """تحديث خلفية الصف"""
        if hasattr(instance, 'bg_rect'):
            instance.bg_rect.pos = instance.pos
            instance.bg_rect.size = instance.size
        if hasattr(instance, 'border_line'):
            instance.border_line.rectangle = (instance.pos[0], instance.pos[1], instance.size[0], instance.size[1])
    
    def _update_main_border(self, instance, value):
        """تحديث حدود الحاوية الرئيسية"""
        if hasattr(instance, 'border_rect'):
            instance.border_rect.rectangle = (instance.pos[0], instance.pos[1], instance.size[0], instance.size[1])
    
    def _update_label_background(self, instance, value):
        """تحديث خلفية التسمية"""
        if hasattr(instance, 'bg_rect'):
            instance.bg_rect.pos = instance.pos
            instance.bg_rect.size = instance.size
    
    def _update_icons_border(self, instance, value):
        """تحديث حدود منطقة الأيقونات"""
        if hasattr(instance, 'border_rect'):
            instance.border_rect.rectangle = (instance.pos[0], instance.pos[1], instance.size[0], instance.size[1])
    
    def _update_button_border(self, instance, value):
        """تحديث حدود الأزرار"""
        if hasattr(instance, 'border_rect'):
            instance.border_rect.rectangle = (instance.pos[0], instance.pos[1], instance.size[0], instance.size[1])
    
    def _show_column_chooser_popup(self, column_name, existing_columns, selected_label, map_btn):
        """عرض نافذة منبثقة لاختيار عمود موجود"""
        font = 'ArabicFont' if USE_CUSTOM_FONT else ''
        
        # إنشاء التخطيط الرئيسي للنافذة
        popup_layout = BoxLayout(orientation='vertical', padding=dp(15), spacing=dp(15))
        
        # العنوان
        title_label = Label(
            text=arabic_text(f"اختر عمودًا موجودًا للعمود: {column_name}"),
            font_name=font,
            font_size='16sp',
            bold=True,
            size_hint_y=None,
            height=dp(50),
            halign='center',
            color=(0.1, 0.1, 0.4, 1)
        )
        
        # منطقة التمرير لقائمة الأعمدة
        scroll_layout = GridLayout(cols=1, spacing=dp(5), size_hint_y=None, padding=dp(5))
        scroll_layout.bind(minimum_height=scroll_layout.setter('height'))
        
        # إضافة الأعمدة الموجودة كأزرار
        for existing_col in existing_columns:
            col_btn = Button(
                text=arabic_text(existing_col),
                size_hint_y=None,
                height=dp(50),
                font_name=font,
                font_size='14sp',
                background_color=(0.9, 0.95, 1, 1),
                background_normal='',
                color=(0.1, 0.1, 0.1, 1),
                halign='right'
            )
            
            def on_column_selected(instance, selected_col=existing_col):
                # تخزين العمود المختار
                self.column_actions[column_name]['selected_column'] = selected_col
                # تحديث لون زر التعيين لتأكيد الاختيار
                map_btn.background_color = (0.6, 0.8, 1, 1)
                # إغلاق النافذة
                popup.dismiss()
            
            col_btn.bind(on_press=on_column_selected)
            scroll_layout.add_widget(col_btn)
        
        scroll_view = ScrollView(size_hint=(1, 0.7))
        scroll_view.add_widget(scroll_layout)
        
        # زر الإلغاء
        cancel_btn = Button(
            text=arabic_text("إلغاء"),
            size_hint_y=None,
            height=dp(50),
            font_name=font,
            font_size='16sp',
            background_color=(0.8, 0.3, 0.3, 1),
            color=(1, 1, 1, 1)
        )
        
        popup_layout.add_widget(title_label)
        popup_layout.add_widget(scroll_view)
        popup_layout.add_widget(cancel_btn)
        
        # إنشاء النافذة المنبثقة
        popup = Popup(
            title=arabic_text("اختيار العمود الموجود"),
            content=popup_layout,
            size_hint=(0.8, 0.7),
            title_font=font,
            title_size='16sp'
        )
        
        def cancel_selection(instance):
            popup.dismiss()
            # إذا لم يكن هناك عمود مختار، العودة للحالة الطبيعية
            if not self.column_actions[column_name]['selected_column']:
                map_btn.state = 'normal'
                # تفعيل الإضافة الجديدة افتراضياً
                self.column_actions[column_name]['add_btn'].state = 'down'
        
        cancel_btn.bind(on_press=cancel_selection)
        popup.open()
    
    def _show_unselected_columns_error(self, unselected_columns):
        """عرض خطأ يوضح الأعمدة غير المحددة"""
        font = 'ArabicFont' if USE_CUSTOM_FONT else ''
        
        error_text = arabic_text("⚠️ الرجاء تحديد إجراء لكل عمود من الأعمدة التالية:\n\n")
        for col in unselected_columns:
            error_text += arabic_text(f"• {col}\n")
        
        error_layout = BoxLayout(orientation='vertical', padding=dp(15))
        error_label = Label(
            text=error_text,
            font_name=font,
            font_size='14sp',
            halign='right'
        )
        ok_btn = Button(
            text=arabic_text("موافق"),
            size_hint_y=None,
            height=dp(50),
            font_name=font,
            font_size='16sp'
        )
        
        error_layout.add_widget(error_label)
        error_layout.add_widget(ok_btn)
        
        error_popup = Popup(
            title=arabic_text("أعمدة غير محددة"),
            content=error_layout,
            size_hint=(0.8, 0.5),
            title_font=font,
            title_size='16sp'
        )
        
        ok_btn.bind(on_press=error_popup.dismiss)
        error_popup.open()
    
    def _process_column_actions(self, new_columns, file_path, df, column_types, similar_mappings):
        """معالجة الإجراءات المختارة لكل عمود مع التحقق من اختيار جميع الأعمدة"""
        try:
            # تجميع الأعمدة المختارة للإضافة والتخطي والتعيين
            columns_to_add = []
            columns_to_skip = []
            columns_to_map = {}
            unselected_columns = []
            
            for column_name in new_columns:
                add_btn = self.column_actions[column_name]['add_btn']
                skip_btn = self.column_actions[column_name]['skip_btn']
                map_btn = self.column_actions[column_name]['map_btn']
                selected_column = self.column_actions[column_name]['selected_column']
                
                # ✅ التحقق الفعلي من حالة الأزرار
                if add_btn.state == 'down':
                    columns_to_add.append(column_name)
                        
                elif skip_btn.state == 'down':
                    columns_to_skip.append(column_name)
                    
                elif map_btn.state == 'down' and selected_column:
                    columns_to_map[column_name] = selected_column
                    
                elif map_btn.state == 'down' and not selected_column:
                    # زر التعيين مضغوط ولكن لم يتم اختيار عمود
                    unselected_columns.append(column_name)
                    
                else:
                    # 🛑 لم يتم الضغط على أي زر على الإطلاق
                    unselected_columns.append(column_name)
            
            # 🛑 إذا كان هناك أعمدة غير مختارة، عرض الخطأ
            if unselected_columns:
                self._show_unselected_columns_error(unselected_columns)
                return False
            
            # ✅ متابعة الاستيراد
            columns_to_keep = [col for col in df.columns if col not in columns_to_skip]
            
            df_processed = df[columns_to_keep].copy()
            for old_name, new_name in columns_to_map.items():
                if old_name in df_processed.columns:
                    df_processed.rename(columns={old_name: new_name}, inplace=True)
            
            if columns_to_add:
                self._add_columns_and_import(columns_to_add, file_path, df_processed, column_types)
            else:
                self._actual_import(file_path, df_processed, column_types)
                    
            self._show_import_summary(columns_to_add, columns_to_skip, columns_to_map)
            return True
                
        except Exception as e:
            error_msg = arabic_text(f"خطأ في معالجة الإجراءات: {str(e)}")
            self.status_label.text = error_msg
            self.status_label.color = (1, 0, 0, 1)
            logging.error(f"خطأ في معالجة الإجراءات: {e}")
            return False
    
    def _add_columns_and_import(self, new_columns, file_path, df_processed, column_types):
        """إضافة الأعمدة الجديدة ثم استيراد البيانات في نفس العملية"""
        try:
            with sqlite3.connect(database_path) as conn:
                # تحديد أنواع الأعمدة الجديدة (فقط التي اختارها المستخدم للإضافة)
                new_columns_dict = {}
                for col in new_columns:
                    col_type = column_types.get(col, "TEXT")
                    new_columns_dict[col] = col_type
                
                # 🛑 إضافة الأعمدة الجديدة التي اختارها المستخدم فقط
                add_columns_to_table(conn, 'users', new_columns_dict)
                conn.commit()
                
                # 🛑 استيراد البيانات بعد إضافة الأعمدة مباشرة
                self._actual_import_with_data(file_path, df_processed, column_types, new_columns)
                
        except Exception as e:
            error_msg = arabic_text(f"حدث خطأ أثناء إضافة الأعمدة الجديدة: {str(e)}")
            self.status_label.text = error_msg
            self.status_label.color = (1, 0, 0, 1)
            Logger.error(f"Add Columns Error: {e}")
            logging.error(f"خطأ في إضافة الأعمدة: {e}", exc_info=True)
    
    def _actual_import_with_data(self, file_path, df_processed, column_types, new_columns=None):
        """استيراد البيانات مع الأعمدة الجديدة"""
        try:
            file_name = path.basename(file_path)
            
            with sqlite3.connect(database_path) as conn:
                # تحديد أنواع الأعمدة للجدول
                columns_with_types = {}
                for col in df_processed.columns:
                    if col != 'id':  # استبعاد عمود ID
                        col_type = column_types.get(col, "TEXT")
                        columns_with_types[col] = col_type
                
                # 🛑 إنشاء الجدول إذا لم يكن موجوداً
                create_table_if_not_exists(conn, 'users', columns_with_types)
                
                # الحصول على آخر ID
                try:
                    max_id_result = conn.execute("SELECT MAX(id) FROM users").fetchone()
                    max_id = max_id_result[0] if max_id_result[0] is not None else 0
                except sqlite3.OperationalError:
                    # إذا كان هناك خطأ في الاستعلام، افترض أن الجدول جديد
                    max_id = 0
                
                # تنظيف البيانات
                df_processed = df_processed.where(pd.notnull(df_processed), None)
                
                # إضافة عمود ID إذا لم يكن موجوداً
                if 'id' not in df_processed.columns:
                    df_processed.insert(0, 'id', range(max_id + 1, max_id + 1 + len(df_processed)))
                
                # حساب عدد السجلات قبل الاستيراد
                try:
                    old_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
                except sqlite3.OperationalError:
                    old_count = 0
                
                # استيراد البيانات مع الأعمدة الجديدة
                df_processed.to_sql('users', con=conn, if_exists='append', index=False)
                
                # حساب عدد السجلات بعد الاستيراد
                new_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
                imported_rows = new_count - old_count
    
            self.last_imported_rows = imported_rows
            success_msg = arabic_text(f"تم استيراد {self.last_imported_rows} سجل بنجاح")
            
            # عرض عينة من البيانات المستوردة
            self._show_imported_sample(max_id + 1, new_columns)
            
            self.status_label.text = success_msg
            self.status_label.color = (0, 1, 0, 1)
            logging.info(success_msg)
    
        except Exception as e:
            error_msg = arabic_text(f"حدث خطأ أثناء الاستيراد: {str(e)}")
            self.status_label.text = error_msg
            self.status_label.color = (1, 0, 0, 1)
            Logger.error(f"Import Error: {e}")
            logging.error(f"خطأ في استيراد الملف: {e}", exc_info=True)
    
    def _show_imported_sample(self, start_id, new_columns=None):
        """عرض عينة من البيانات المستوردة مع التركيز على الأعمدة الجديدة"""
        try:
            with sqlite3.connect(database_path) as conn:
                # الحصول على آخر 3 سجلات مستوردة
                query = f"SELECT * FROM users WHERE id >= {start_id} ORDER BY id DESC LIMIT 3"
                sample_df = pd.read_sql_query(query, conn)
                
                if not sample_df.empty:
                    font = 'ArabicFont' if USE_CUSTOM_FONT else ''
                    
                    # إنشاء نص العينة
                    sample_text = arabic_text("آخر السجلات المستوردة:\n\n")
                    
                    for _, row in sample_df.iterrows():
                        sample_text += arabic_text(f"السجل ID: {row['id']}\n")
                        
                        # عرض الأعمدة الجديدة أولاً إذا وجدت
                        if new_columns:
                            sample_text += arabic_text("الأعمدة الجديدة:\n")
                            for col in new_columns:
                                if col in row and pd.notna(row[col]):
                                    sample_text += arabic_text(f"  - {col}: {row[col]}\n")
                        
                        # عرض بعض الأعمدة الأساسية
                        basic_cols = ['اسم', 'تاريخ البيان', 'تاريخ الايصال', 'مبلغ']
                        for col in basic_cols:
                            if col in row and pd.notna(row[col]):
                                sample_text += arabic_text(f"  - {col}: {row[col]}\n")
                        
                        sample_text += "\n"
                    
                    # عرض النافذة المنبثقة
                    sample_layout = BoxLayout(orientation='vertical', padding=dp(15), spacing=dp(10))
                    sample_label = Label(
                        text=sample_text,
                        font_name=font,
                        font_size='14sp',
                        halign='right',
                        text_size=(dp(350), None)
                    )
                    
                    scroll_view = ScrollView(size_hint=(1, 0.8))
                    scroll_view.add_widget(sample_label)
                    
                    ok_btn = Button(
                        text=arabic_text("موافق"),
                        size_hint_y=None,
                        height=dp(50),
                        font_name=font,
                        font_size='16sp'
                    )
                    
                    sample_layout.add_widget(scroll_view)
                    sample_layout.add_widget(ok_btn)
                    
                    sample_popup = Popup(
                        title=arabic_text("عينة من البيانات المستوردة"),
                        content=sample_layout,
                        size_hint=(0.9, 0.8),
                        title_font=font,
                        title_size='16sp'
                    )
                    
                    ok_btn.bind(on_press=sample_popup.dismiss)
                    sample_popup.open()
                    
        except Exception as e:
            logging.warning(f"لا يمكن عرض عينة البيانات: {e}")
    
    def _show_import_summary(self, added_columns, skipped_columns, mapped_columns):
        """عرض ملخص بالإجراءات التي تمت"""
        font = 'ArabicFont' if USE_CUSTOM_FONT else ''
        
        summary_parts = []
        
        if added_columns:
            summary_parts.append(arabic_text(f"✓ تمت إضافة {len(added_columns)} عمود جديد"))
        
        if mapped_columns:
            summary_parts.append(arabic_text(f"🔄 تم تعيين {len(mapped_columns)} عمود للموجود"))
        
        if skipped_columns:
            summary_parts.append(arabic_text(f"✗ تم تخطي {len(skipped_columns)} عمود"))
        
        summary_text = "\n".join(summary_parts)
        
        # عرض popup صغير بالملخص
        summary_layout = BoxLayout(orientation='vertical', padding=dp(15))
        summary_label = Label(
            text=summary_text,
            font_name=font,
            font_size='16sp',
            halign='center'
        )
        ok_btn = Button(
            text=arabic_text("موافق"),
            size_hint_y=None,
            height=dp(50),
            font_name=font,
            font_size='16sp'
        )
        
        summary_layout.add_widget(summary_label)
        summary_layout.add_widget(ok_btn)
        
        summary_popup = Popup(
            title=arabic_text("ملخص الاستيراد"),
            content=summary_layout,
            size_hint=(0.7, 0.5),
            title_font=font,
            title_size='16sp'
        )
        
        ok_btn.bind(on_press=summary_popup.dismiss)
        summary_popup.open()

    def undo_import(self, instance):
        if self.last_imported_rows > 0:
            try:
                with sqlite3.connect(database_path) as conn:
                    last_id = conn.execute("SELECT MAX(id) FROM users").fetchone()[0]
                    conn.execute(f"DELETE FROM users WHERE id > ?", (last_id - self.last_imported_rows,))
                    conn.commit()

                    deleted_rows = self.last_imported_rows
                    self.last_imported_rows = 0
                    
                    success_msg = arabic_text(f"تم التراجع عن {deleted_rows} سجل بنجاح")
                    self.status_label.text = success_msg
                    self.status_label.color = (0, 1, 0, 1)
            except Exception as e:
                error_msg = arabic_text(f"حدث خطأ أثناء التراجع: {e}")
                self.status_label.text = error_msg
                self.status_label.color = (1, 0, 0, 1)
        else:
            warning_msg = arabic_text("لا يوجد عمليات استيراد سابقة للتراجع عنها")
            self.status_label.text = warning_msg
            self.status_label.color = (1, 0.5, 0, 1)

    def delete_records(self, instance):
        try:
            start_id = int(self.input_start_id.text)
            end_id = int(self.input_end_id.text)

            with sqlite3.connect(database_path) as conn:
                old_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
                
                cursor = conn.cursor()
                cursor.execute("DELETE FROM users WHERE id BETWEEN ? AND ?", (start_id, end_id))
                conn.commit()
                
                new_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
                deleted_count = old_count - new_count
                
                success_msg = arabic_text(f"تم حذف {deleted_count} سجلات من {start_id} إلى {end_id} بنجاح")
                self.status_label.text = success_msg
                self.status_label.color = (0, 1, 0, 1)

        except ValueError:
            error_msg = arabic_text("يرجاء إدخال أرقام صحيحة في حقول الحذف")
            self.status_label.text = error_msg
            self.status_label.color = (1, 0, 0, 1)
        except Exception as e:
            error_msg = arabic_text(f"حدث خطأ أثناء الحذف: {e}")
            self.status_label.text = error_msg
            self.status_label.color = (1, 0, 0, 1)

    def show_popup(self, title, message):
        font = 'ArabicFont' if USE_CUSTOM_FONT else ''

        popup_layout = BoxLayout(orientation='vertical', padding=dp(15))
        popup_label = Label(
            text=message,
            font_name=font, 
            font_size='16sp',
            halign='right')

        popup_button = Button(
            text=arabic_text("موافق"),
            size_hint=(1, 0.4),
            font_name=font,
            font_size='16sp'
        )

        popup_layout.add_widget(popup_label)
        popup_layout.add_widget(popup_button)

        popup = Popup(
            title=title,
            title_align='right',
            content=popup_layout,
            size_hint=(0.8, 0.4),
            title_font=font,
            title_size='16sp'
        )

        popup_button.bind(on_press=popup.dismiss)
        popup.open()

# ------------------------------------
# 8. دالة الإرجاع المطلوبة
# ------------------------------------

def create_search_widget():
    """دالة لإنشاء واجهة الاستيراد - للاستخدام من التطبيق الرئيسي"""
    return ImportManagerScreen()

# للتشغيل المباشر (للاستخدام المنفرد)
if __name__ == '__main__':
    from kivy.app import App
    from kivy.core.window import Window
    
    class TestApp(App):
        def build(self):
            Window.clearcolor = COLORS['background']
            return ImportManagerScreen()
    
    TestApp().run()