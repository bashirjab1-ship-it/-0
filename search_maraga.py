# search_maraga.py - نسخة معدلة مع دعم النسخ واللصق وتصدير Excel

from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.popup import Popup
from kivy.graphics import Color, Rectangle, Line
from kivy.metrics import dp
from kivy.clock import Clock
from kivy.core.text import LabelBase
from kivy.utils import get_color_from_hex
from kivy.core.window import Window
from kivy.core.clipboard import Clipboard
import sqlite3
import threading
import os
from functools import lru_cache
from bidi.algorithm import get_display
import arabic_reshaper
import re
import time
import gc
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.utils import get_column_letter

# ==================== كلاس دعم النسخ واللصق ====================

class CopyPasteTextInput(TextInput):
    """حقل نصي مطور: عند تحديد الكل، تتحدث القائمة فوراً لإظهار خيارات ما بعد التحديد"""
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._long_press_event = None
        self.context_popup = None
    
    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            self._long_press_event = Clock.schedule_once(lambda dt: self.show_menu(), 0.5)
        return super().on_touch_down(touch)
    
    def on_touch_up(self, touch):
        if self._long_press_event:
            self._long_press_event.cancel()
            self._long_press_event = None
        return super().on_touch_up(touch)

    def custom_copy(self, instance):
        """نسخ النص المحدد أو كامل الحقل"""
        text_to_copy = self.selection_text if self.selection_text else self.text
        if text_to_copy:
            try:
                Clipboard.copy(text_to_copy)
            except Exception:
                try:
                    Clipboard.put_text(text_to_copy, 'text/plain')
                except Exception:
                    pass
        if self.context_popup:
            self.context_popup.dismiss()

    def custom_paste(self, instance):
        """لصق النص من الحافظة"""
        text_to_paste = ""
        try:
            text_to_paste = Clipboard.paste()
        except Exception:
            try:
                text_to_paste = Clipboard.get_text()
            except Exception:
                text_to_paste = ""

        if text_to_paste and isinstance(text_to_paste, str):
            self.insert_text(text_to_paste)
            
        if self.context_popup:
            self.context_popup.dismiss()

    def custom_cut(self, instance):
        """قص النص"""
        if not self.readonly:
            if self.selection_text:
                self.custom_copy(instance)
                self.delete_selection()
            else:
                self.custom_copy(instance)
                self.text = ""
        if self.context_popup:
            self.context_popup.dismiss()

    def custom_delete(self, instance):
        """حذف النص بالكامل أو الجزء المحدد"""
        if not self.readonly:
            if self.selection_text:
                self.delete_selection()
            else:
                self.text = ""
        if self.context_popup:
            self.context_popup.dismiss()

    def custom_select_all(self, instance):
        """التعديل الذكي: تحديد النص بالكامل وإعادة إظهار خيارات التعديل فوراً"""
        self.select_all()
        Clock.schedule_once(lambda dt: self.show_menu(), 0.05)

    def show_menu(self):
        """إنشاء وعرض القائمة بقوة فوق أو تحت الحقل المختار"""
        if self.context_popup and self.context_popup._is_open:
            self.context_popup.dismiss()
        
        content = BoxLayout(orientation='vertical', spacing=dp(2), padding=dp(5))
        
        if self.text:
            text_label = "📋 نسخ المحدد" if self.selection_text else "📋 نسخ الكل"
            btn_copy = Button(
                text=reshape_text_func(text_label),
                font_name='ArabicFont',
                size_hint_y=None,
                height=dp(38),
                background_color=[0.2, 0.5, 0.8, 1],
                background_normal=''
            )
            btn_copy.bind(on_release=self.custom_copy)
            content.add_widget(btn_copy)
        
        if not self.readonly:
            btn_paste = Button(
                text=reshape_text_func("📎 لصق"),
                font_name='ArabicFont',
                size_hint_y=None,
                height=dp(38),
                background_color=[0.2, 0.6, 0.2, 1],
                background_normal=''
            )
            btn_paste.bind(on_release=self.custom_paste)
            content.add_widget(btn_paste)
        
        if self.text and not self.readonly:
            btn_cut = Button(
                text=reshape_text_func("✂️ قص"),
                font_name='ArabicFont',
                size_hint_y=None,
                height=dp(38),
                background_color=[0.8, 0.5, 0.2, 1],
                background_normal=''
            )
            btn_cut.bind(on_release=self.custom_cut)
            content.add_widget(btn_cut)

        if self.text and not self.readonly:
            del_label = "🗑️ حذف المحدد" if self.selection_text else "🗑️ حذف الكل"
            btn_del = Button(
                text=reshape_text_func(del_label),
                font_name='ArabicFont',
                size_hint_y=None,
                height=dp(38),
                background_color=[0.9, 0.3, 0.3, 1],
                background_normal=''
            )
            btn_del.bind(on_release=self.custom_delete)
            content.add_widget(btn_del)
        
        if self.text and not self.selection_text:
            btn_select = Button(
                text=reshape_text_func("✓ تحديد الكل"),
                font_name='ArabicFont',
                size_hint_y=None,
                height=dp(38),
                background_color=[0.5, 0.5, 0.5, 1],
                background_normal=''
            )
            btn_select.bind(on_release=self.custom_select_all)
            content.add_widget(btn_select)
        
        button_count = len(content.children)
        if button_count == 0:
            return
            
        popup_height = dp(38 * button_count + dp(40))
        popup_width = dp(170)
        
        field_window_pos = self.to_window(self.x, self.y)
        hint_x = field_window_pos[0] / Window.width
        
        if field_window_pos[1] + self.height + popup_height > Window.height:
            hint_y = (field_window_pos[1] - popup_height) / Window.height
        else:
            hint_y = (field_window_pos[1] + self.height) / Window.height

        self.context_popup = Popup(
            title=reshape_text_func("خيارات النص"),
            title_font='ArabicFont',
            title_size='11sp',
            content=content,
            size_hint=(None, None),
            size=(popup_width, popup_height),
            pos_hint={'x': max(0.0, min(hint_x, 1.0 - (popup_width/Window.width))), 
                      'y': max(0.0, min(hint_y, 1.0 - (popup_height/Window.height)))},
            auto_dismiss=True,
            background_color=[0.95, 0.95, 0.95, 1]
        )
        
        def force_reposition(instance):
            instance.pos_hint = {
                'x': max(0.0, min(hint_x, 1.0 - (popup_width/Window.width))), 
                'y': max(0.0, min(hint_y, 1.0 - (popup_height/Window.height)))
            }
        
        self.context_popup.bind(on_open=force_reposition)
        self.context_popup.open()


# ==================== الإعدادات والمسارات ====================


import os
import shutil                                    # ← أضف
from kivy.core.text import LabelBase
from kivy.resources import resource_find
from kivy.app import App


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
            except Exception:
                pass
    return 'Roboto'


FONT_NAME = register_arabic_font_safe()


def _pick_font_path(app=None):                    # ← أضف هذه الدالة المفقودة
    """إرجاع مسار أول خط عربي متاح"""
    candidates = [
        resource_find('fonts/Amiri-Bold.ttf'),
        resource_find('fonts/Amiri-Regular.ttf'),
        '/storage/emulated/0/Bas/Fonts/Amiri-1.001/Amiri-1.001/Amiri-Bold.ttf',
        '/storage/emulated/0/Bas/fonts/Amiri-Regular.ttf',
        '/system/fonts/NotoNaskhArabic-Regular.ttf',
        '/system/fonts/DroidNaskh-Regular.ttf',
        '/system/fonts/NotoSansArabic-Regular.ttf',
    ]
    if app and getattr(app, 'user_data_dir', None):
        candidates.insert(0, os.path.join(app.user_data_dir, 'Amiri-Bold.ttf'))

    for p in candidates:
        if p and os.path.isfile(p):
            return p
    return None


def _copy_if_missing(resource_name, target_path):
    try:
        if os.path.exists(target_path):
            return
        src = resource_find(resource_name)
        if src and os.path.exists(src):
            os.makedirs(os.path.dirname(target_path) or '.', exist_ok=True)
            shutil.copy2(src, target_path)
    except Exception:
        pass


def init_app_paths_and_font(app=None):
    current_app = app or App.get_running_app()
    base_dir = current_app.user_data_dir if (current_app and current_app.user_data_dir) else os.getcwd()

    db_path = os.path.join(base_dir, 'costoms.db')
    countries_file_path = os.path.join(base_dir, 'countries.txt')
    save_dir = os.path.join(base_dir, 'reports')

    try:
        os.makedirs(save_dir, exist_ok=True)
    except Exception:
        pass

    _copy_if_missing('countries.txt', countries_file_path)

    font_path = _pick_font_path(current_app)
    if font_path and os.path.exists(font_path):
        LabelBase.register(name='ArabicFont', fn_regular=font_path)

    return font_path, db_path, countries_file_path, save_dir


# ==================== مسارات افتراضية (تُحدَّث في build) ====================
DATABASE_PATH = '/storage/emulated/0/Bas/costoms.db'
COUNTRIES_FILE_PATH = '/storage/emulated/0/Bas/countries.txt'
SAVE_DIR = '/storage/emulated/0/Bas/reports'
ARABIC_FONT_PATH = None


def _apply_android_paths():
    """تحديث المسارات لتكون متوافقة مع APK"""
    global DATABASE_PATH, COUNTRIES_FILE_PATH, SAVE_DIR, ARABIC_FONT_PATH

    font_path, db_path, countries_path, save_dir = init_app_paths_and_font()

    # إذا كان مسار Pydroid قابلاً للكتابة، احتفظ به (للتطوير)
    pydroid_base = '/storage/emulated/0/Bas'
    def _writable(path):
        try:
            os.makedirs(path, exist_ok=True)
            probe = os.path.join(path, '.probe.tmp')
            with open(probe, 'w') as f:
                f.write('ok')
            os.remove(probe)
            return True
        except Exception:
            return False

    if _writable(pydroid_base):
        DATABASE_PATH = os.path.join(pydroid_base, 'costoms.db')
        COUNTRIES_FILE_PATH = os.path.join(pydroid_base, 'countries.txt')
        SAVE_DIR = os.path.join(pydroid_base, 'reports')
    else:
        # على Android APK: نستخدم مساحة التطبيق
        DATABASE_PATH = db_path
        COUNTRIES_FILE_PATH = countries_path
        SAVE_DIR = save_dir

    try:
        os.makedirs(SAVE_DIR, exist_ok=True)
    except Exception:
        pass

    ARABIC_FONT_PATH = font_path


def _copy_if_missing(resource_name, target_path):
    if os.path.exists(target_path):
        return
    src = resource_find(resource_name)
    if src and os.path.exists(src):
        os.makedirs(os.path.dirname(target_path), exist_ok=True)
        shutil.copy2(src, target_path)


def init_app_paths_and_font(app=None):
    current_app = app or App.get_running_app()
    base_dir = current_app.user_data_dir if (current_app and current_app.user_data_dir) else os.getcwd()

    db_path = os.path.join(base_dir, 'costoms.db')
    countries_file_path = os.path.join(base_dir, 'countries.txt')
    save_dir = os.path.join(base_dir, 'reports')

    os.makedirs(save_dir, exist_ok=True)

    # نسخ ملف الدول إذا لم يكن موجوداً (بدون لمس قاعدة البيانات)
    _copy_if_missing('countries.txt', countries_file_path)

    font_path = _pick_font_path(current_app)
    if font_path and os.path.exists(font_path):
        LabelBase.register(name='ArabicFont', fn_regular=font_path)

    return font_path, db_path, countries_file_path, save_dir





PRIMARY_COLOR = get_color_from_hex('#1A73E8')
HEADER_BG = get_color_from_hex('#202124')
DETAIL_BTN_COLOR = get_color_from_hex('#E91E63')
SUCCESS_COLOR = [0.1, 0.6, 0.1, 1]
SELECTED_ROW_COLOR = [0.65, 0.75, 0.9, 1]
NORMAL_ROW_COLOR1 = [1, 1, 1, 1]
NORMAL_ROW_COLOR2 = [0.96, 0.97, 0.98, 1]

# ترتيب الأعمدة للعرض في الجدول الرئيسي
DISPLAY_COLUMNS = [
    "المركز", "رقم البيان", "تاريخ البيان", "وصف البضاعه", 
    "الماركة", "سعر الطن", "سعر الوحدة السعرية", "القيمة بالاجنبي", 
    "العملة", "المنشأ", "عدد الوحدات السعرية", 
    "الباركود", "ر.ص", "البند التعريفي", "الفئة", 
    "الوزن الصافي", "الشركة", "المصفي", "وسيلة النقل", "تفاصيل"
]

search_cache = {}
CACHE_MAX_SIZE = 20
COL_WIDTHS_CACHE = {}
WIDTHS_CALCULATED = False
selected_row_index = -1

# أنماط التطبيع
PATTERN_ALEF = re.compile(r'[إأآ]')
PATTERN_TEH = re.compile(r'ة')
PATTERN_YEH = re.compile(r'ى')
PATTERN_DIACRITICS = re.compile(r'[\u064B-\u065F\u0670]')
PATTERN_SEPARATORS = re.compile(r'[-/\\:;|،؛]')
PAGE_SIZE = 100
current_page = 1
total_pages = 1
total_records = 0

def normalize_arabic_text(text, remove_spaces=False):
    if not text or not isinstance(text, str):
        return ""
    text = str(text)
    text = PATTERN_ALEF.sub('ا', text)
    text = PATTERN_TEH.sub('ه', text)
    text = PATTERN_YEH.sub('ي', text)
    text = PATTERN_DIACRITICS.sub('', text)
    if remove_spaces:
        text = PATTERN_SEPARATORS.sub('', text)
        text = text.replace(' ', '')
    else:
        text = PATTERN_SEPARATORS.sub(' ', text)
        text = ' '.join(text.split())
    return text.lower()

@lru_cache(maxsize=1000)
def reshape_text_func(text):
    if not text or text == "None":
        return ""
    try:
        reshaped = arabic_reshaper.reshape(str(text))
        return get_display(reshaped)
    except:
        return str(text)


class DoubleClickLabel(Label):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.row_index = None
        self.parent_app = None
        
    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            if self.parent_app and self.row_index is not None:
                self.parent_app.on_row_single_click(self.row_index)
            return True
        return super().on_touch_down(touch)


class ResultsScreen(BoxLayout):
    """شاشة عرض النتائج"""
    def __init__(self, app_instance, search_criteria, **kwargs):
        super().__init__(orientation='vertical', **kwargs)
        self.app = app_instance
        self.search_criteria = search_criteria
        self.current_results = []
        self.full_results = []
        self.row_color_instructions = {}
        
        self.build_results_screen()

    def build_results_screen(self):
        """بناء واجهة نتائج البحث بأسلوب كلاسيكي محترف ومستقر هندسياً وبصرياً مع حدود أنيقة للأزرار"""
        self.padding = dp(16)
        self.spacing = dp(12)
        
        # ----------------------------------------------------
        # 1. الشريط العلوي الكلاسيكي (Top Bar)
        # ----------------------------------------------------
        top_bar = BoxLayout(size_hint_y=None, height=dp(55), spacing=dp(15), padding=[dp(10), dp(5), dp(10), dp(5)])
        
        with top_bar.canvas.before:
            Color(1, 1, 1, 1)
            self.top_rect = Rectangle(pos=top_bar.pos, size=top_bar.size)
            Color(0.85, 0.85, 0.85, 1)
            self.top_line = Line(points=[top_bar.x, top_bar.y, top_bar.x + top_bar.width, top_bar.y], width=dp(1))
            
        def update_top_bar(instance, value):
            self.top_rect.pos = instance.pos
            self.top_rect.size = instance.size
            self.top_line.points = [instance.x, instance.y, instance.x + instance.width, instance.y]
        top_bar.bind(pos=update_top_bar, size=update_top_bar)
        
        # زر العودة
        btn_back = Button(
            text="", 
            size_hint_x=0.12, 
            background_normal='',
            background_color=[0, 0, 0, 0] 
        )
        btn_back.bind(on_release=self.go_back_to_search)
        
        def draw_bordered_back_arrow(instance, value):
            instance.canvas.before.clear()
            with instance.canvas.before:
                cx = instance.x + instance.width / 2
                cy = instance.y + instance.height / 2
                Color(0.08, 0.18, 0.27, 1) 
                stroke_width = dp(2.2)
                Line(rounded_rectangle=(instance.x + dp(2), instance.y + dp(4), instance.width - dp(4), instance.height - dp(8), dp(6)), width=dp(1))
                Line(ellipse=(cx - dp(2), cy - dp(6), dp(14), dp(12), 0, 180), width=stroke_width)
                Line(points=[cx - dp(2), cy + dp(6), cx - dp(7), cy + dp(6)], width=stroke_width, cap='round')
                Line(points=[
                    cx - dp(4), cy + dp(10),
                    cx - dp(8), cy + dp(6), 
                    cx - dp(4), cy + dp(2)  
                ], width=stroke_width, joint='round', cap='round')
                
        btn_back.bind(pos=draw_bordered_back_arrow, size=draw_bordered_back_arrow)
        
        # عنوان رئيسي
        title = Label(
            text=reshape_text_func("نتائج البحث"),
            font_name='ArabicFont',
            size_hint_x=0.44,
            color=[0.12, 0.12, 0.12, 1],
            bold=True,
            font_size='12sp'
        )
        
        # زر تصدير Excel
        btn_excel = Button(
            text=reshape_text_func("تصدير Excel"),
            font_name='ArabicFont',
            size_hint_x=0.22, 
            background_normal='',
            background_color=[0, 0, 0, 0], 
            color=[0.08, 0.18, 0.27, 1], 
            bold=True,
            font_size='14sp',
            halign='right', 
            valign='middle'
        )
        btn_excel.bind(size=lambda s, w: s.setter('text_size')(s, w)) 
        btn_excel.bind(on_release=self.export_excel)
        
        def draw_bordered_excel_icon(instance, value):
            instance.canvas.before.clear()
            with instance.canvas.before:
                ix = instance.x + dp(10)
                iy = instance.y + instance.height / 2 - dp(8)
                Color(0.08, 0.18, 0.27, 1) 
                stroke_width = dp(2)
                Line(rounded_rectangle=(instance.x + dp(2), instance.y + dp(4), instance.width - dp(4), instance.height - dp(8), dp(6)), width=dp(1))
                # أيقونة جدول بيانات (شبكة)
                Line(rectangle=(ix, iy, dp(14), dp(16)), width=stroke_width, joint='round')
                Line(points=[ix + dp(4), iy, ix + dp(4), iy + dp(16)], width=stroke_width/2)
                Line(points=[ix + dp(10), iy, ix + dp(10), iy + dp(16)], width=stroke_width/2)
                Line(points=[ix, iy + dp(5), ix + dp(14), iy + dp(5)], width=stroke_width/2)
                Line(points=[ix, iy + dp(11), ix + dp(14), iy + dp(11)], width=stroke_width/2)
                
        btn_excel.bind(pos=draw_bordered_excel_icon, size=draw_bordered_excel_icon)
        
        # زر تصدير PDF
        btn_pdf = Button(
            text=reshape_text_func("تصدير PDF"),
            font_name='ArabicFont',
            size_hint_x=0.22, 
            background_normal='',
            background_color=[0, 0, 0, 0], 
            color=[0.08, 0.18, 0.27, 1], 
            bold=True,
            font_size='14sp',
            halign='right', 
            valign='middle'
        )
        btn_pdf.bind(size=lambda s, w: s.setter('text_size')(s, w)) 
        btn_pdf.bind(on_release=self.export_pdf)
        
        def draw_bordered_pdf_icon(instance, value):
            instance.canvas.before.clear()
            with instance.canvas.before:
                ix = instance.x + dp(10)
                iy = instance.y + instance.height / 2 - dp(8)
                Color(0.08, 0.18, 0.27, 1) 
                stroke_width = dp(2)
                Line(rounded_rectangle=(instance.x + dp(2), instance.y + dp(4), instance.width - dp(4), instance.height - dp(8), dp(6)), width=dp(1))
                Line(rectangle=(ix, iy, dp(12), dp(16)), width=stroke_width, joint='round')
                Line(points=[ix + dp(3), iy + dp(11), ix + dp(9), iy + dp(11)], width=stroke_width / 1.5)
                Line(points=[ix + dp(3), iy + dp(6), ix + dp(7), iy + dp(6)], width=stroke_width / 1.5)
                
        btn_pdf.bind(pos=draw_bordered_pdf_icon, size=draw_bordered_pdf_icon)
        
        # إضافة المكونات بالترتيب
        top_bar.add_widget(btn_back)
        top_bar.add_widget(title)
        top_bar.add_widget(btn_excel)
        top_bar.add_widget(btn_pdf)
        self.add_widget(top_bar)
        
        # ----------------------------------------------------
        # 2. عداد نتائج
        # ----------------------------------------------------
        self.count_bg = None

        self.count_label = Label(
            text=reshape_text_func("جاري البحث..."),
            font_name='ArabicFont',
            color=[0.9, 0.1, 0.1, 1],
            size_hint_y=None,
            height=dp(20),
            font_size='14sp',
            halign='center', 
            valign='middle', 
            bold=True
        )
        self.count_label.bind(size=lambda s, w: s.setter('text_size')(s, w))
        
        with self.count_label.canvas.before:
            Color(0.95, 0.96, 0.97, 1) 
            self.count_bg = Rectangle(pos=self.count_label.pos, size=self.count_label.size)
            
        def update_count_bg(instance, value):
            if self.count_bg:
                self.count_bg.pos = instance.pos
                self.count_bg.size = instance.size
                
        self.count_label.bind(pos=update_count_bg, size=update_count_bg)
        self.add_widget(self.count_label)
        
        # ----------------------------------------------------
        # 3. أزرار التنقل
        # ----------------------------------------------------
        self.pagination_layout = BoxLayout(orientation='horizontal', size_hint_y=None, height=dp(45), spacing=dp(5))
        self.add_widget(self.pagination_layout)
        
        # ----------------------------------------------------
        # 4. حاوية الجدول
        # ----------------------------------------------------
        table_container = BoxLayout(orientation='vertical', spacing=dp(0)) 
        
        self.header_scroll = ScrollView(size_hint=(1, None), height=dp(40), do_scroll_y=False, bar_width=0)
        self.header_grid = GridLayout(rows=1, size_hint=(None, None), height=dp(40), spacing=dp(1))
        self.header_scroll.add_widget(self.header_grid)
        
        self.data_scroll = ScrollView(do_scroll_x=True, do_scroll_y=True, bar_width=dp(4), bar_color=[0.6, 0.6, 0.6, 1])
        self.data_grid = GridLayout(cols=len(DISPLAY_COLUMNS), size_hint=(None, None), spacing=dp(1))
        self.data_grid.bind(minimum_height=self.data_grid.setter('height'))
        self.data_scroll.add_widget(self.data_grid)
        
        def sync_scroll(instance, value):
            self.header_scroll.scroll_x = value
        self.data_scroll.bind(scroll_x=sync_scroll)
        
        table_container.add_widget(self.header_scroll)
        table_container.add_widget(self.data_scroll)
        self.add_widget(table_container)
        
        # ----------------------------------------------------
        # 5. بدء البحث
        # ----------------------------------------------------
        self.start_search()
    
    def go_back_to_search(self, instance):
        """العودة إلى شاشة البحث"""
        if hasattr(self.app, 'show_search_screen'):
            self.app.show_search_screen()
    
    def export_pdf(self, instance):
        """تصدير النتائج إلى PDF"""
        self.app.generate_pdf_report(self.current_results, self.search_criteria)
    
    def export_excel(self, instance):
        """تصدير النتائج إلى ملف Excel مع معالجة الأرقام بشكل صحيح"""
        if not self.current_results:
            self.app.show_message("تنبيه", "لا توجد نتائج لتصديرها")
            return
    
        try:
            import openpyxl
            from openpyxl.styles import Font, Alignment, PatternFill, numbers
            from openpyxl.utils import get_column_letter
        except ImportError:
            self.app.show_message("خطأ", "مكتبة openpyxl غير مثبتة\nيرجى تثبيتها: pip install openpyxl")
            return
    
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "نتائج البحث"
    
        # الأعمدة التي ستظهر في التقرير (نفس أعمدة العرض بدون "تفاصيل")
        cols = DISPLAY_COLUMNS[:]
        if "تفاصيل" in cols:
            cols.remove("تفاصيل")
    
        # تعريف الأعمدة الرقمية (حسب هيكل بياناتك)
        numeric_columns = {
            "سعر الطن", "سعر الوحدة السعرية", "القيمة بالاجنبي",
            "عدد الوحدات السعرية", "الوزن الصافي"
        }
    
        # كتابة رأس الجدول
        for col_idx, col_name in enumerate(cols, start=1):
            cell = ws.cell(row=1, column=col_idx, value=col_name)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="4285F4", end_color="4285F4", fill_type="solid")
            cell.alignment = Alignment(horizontal='center', vertical='center')
    
        # كتابة البيانات
        for row_idx, row_dict in enumerate(self.current_results, start=2):
            processed = self.app.process_row_data(row_dict)
            for col_idx, col_name in enumerate(cols, start=1):
                value = processed.get(col_name, "-")
                if value is None or str(value).strip() == "":
                    value = "-"
    
                cell = ws.cell(row=row_idx, column=col_idx)
    
                # معالجة القيم الرقمية
                if col_name in numeric_columns:
                    try:
                        # إزالة الفواصل والمسافات وتحويل إلى رقم
                        clean_val = str(value).replace(',', '').replace(' ', '').strip()
                        if clean_val and clean_val != "-":
                            num_val = float(clean_val)
                            cell.value = num_val
                            # تنسيق الرقم بفاصل آلاف ورقمين عشريين
                            cell.number_format = numbers.FORMAT_NUMBER_00
                        else:
                            cell.value = 0.0
                    except (ValueError, TypeError):
                        cell.value = 0.0
                else:
                    # النصوص تبقى كنص
                    cell.value = str(value)
    
                # محاذاة وسطية
                cell.alignment = Alignment(horizontal='center', vertical='center')
    
                # تلوين الصفوف بشكل متناوب
                if row_idx % 2 == 0:
                    cell.fill = PatternFill(start_color="F5F5F5", end_color="F5F5F5", fill_type="solid")
    
        # ضبط عرض الأعمدة تلقائياً
        for col_idx, col_name in enumerate(cols, start=1):
            max_length = len(col_name)
            for row_idx in range(2, len(self.current_results) + 2):
                cell_value = ws.cell(row=row_idx, column=col_idx).value
                if cell_value is not None:
                    max_length = max(max_length, len(str(cell_value)))
            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[get_column_letter(col_idx)].width = adjusted_width
    
        # حفظ الملف
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"تقرير_البحث_{timestamp}.xlsx"
        filepath = os.path.join(SAVE_DIR, filename)
    
        os.makedirs(SAVE_DIR, exist_ok=True)
        wb.save(filepath)
    
        self.app.show_message("نجاح", f"تم تصدير التقرير إلى Excel\n{filepath}")
    def start_search(self):
        """بدء البحث"""
        self.search_thread = threading.Thread(target=self.perform_search, daemon=True)
        self.search_thread.start()
    
    def perform_search(self):
        """تنفيذ البحث"""
        global WIDTHS_CALCULATED
        WIDTHS_CALCULATED = False
        
        try:
            start_time = time.time()
            
            conn = sqlite3.connect(DATABASE_PATH, timeout=30)
            conn.row_factory = sqlite3.Row
            
            conn.execute("PRAGMA temp_store = MEMORY")
            conn.execute("PRAGMA cache_size = -20000")
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("PRAGMA synchronous = OFF")
            
            query = """
            SELECT "وسيلة النقل", "المصفي", "الشركة", "الوزن الصافي", "الفئة", 
                   "البند التعريفي", "ر.ص", "الباركود", "الوحدات الاضافية",
                   "عدد الوحدات السعرية", "المنشأ", "العملة", "القيمة بالاجنبي", 
                   "سعر الطن", "الماركة", "وصف البضاعه", 
                   COALESCE(CASE WHEN typeof("تاريخ البيان") = 'integer' 
                           THEN strftime('%Y-%m-%d', "تاريخ البيان", 'unixepoch')
                           ELSE "تاريخ البيان" END, '') AS "تاريخ البيان",
                   "رقم البيان", "المركز", "id"
            FROM users
            WHERE 1=1
            """
            conditions = []
            params = []
            
            for field, value in self.search_criteria.items():
                if value and value.strip():
                    if field == "سنة البيان":
                        year_val = value.strip()
                        if year_val.isdigit() and len(year_val) == 4:
                            conditions.append("""
                                (CASE WHEN typeof("تاريخ البيان") = 'integer' 
                                 THEN strftime('%Y', "تاريخ البيان", 'unixepoch')
                                 ELSE strftime('%Y', "تاريخ البيان")
                                 END) = ?
                            """)
                            params.append(year_val)
                    
                    elif field == "وصف البضاعه":
                        terms = value.split()
                        for term in terms:
                            conditions.append("\"وصف البضاعه\" LIKE ? COLLATE NOCASE")
                            params.append(f"%{term}%")
                    
                    elif field == "الباركود":
                        if value.isdigit() and len(value) == 13:
                            conditions.append("\"الباركود\" = ?")
                            params.append(value)
                        else:
                            conditions.append("\"الباركود\" LIKE ?")
                            params.append(f"%{value}%")
                    
                    elif field == "رقم البيان":
                        digits_only = ''.join(filter(str.isdigit, value))
                        if digits_only:
                            conditions.append("(\"رقم البيان\" = ? OR \"رقم البيان\" = ? OR \"رقم البيان\" = ?)")
                            params.append(digits_only)
                            params.append("C" + digits_only)
                            params.append("c" + digits_only)
                        else:
                            conditions.append("\"رقم البيان\" = ?")
                            params.append(value)
                    elif field == "الاجراء الاصافي":
                        if value.isdigit():
                            conditions.append("\"الاجراء الاصافي\" = ?")
                            params.append(value)
                        else:
                            conditions.append("\"الاجراء الاصافي\" LIKE ?")
                            params.append(f"%{value}%")                    
                    
                    elif field == "المركز":
                        conditions.append("TRIM(\"المركز\") = TRIM(?)")
                        params.append(value)
                    
                    elif field == "المنشأ":
                        conditions.append("UPPER(TRIM(\"المنشأ\")) = UPPER(TRIM(?))")
                        params.append(value)
                    
                    elif field == "المصفي":
                        conditions.append("\"المصفي\" LIKE ?")
                        params.append(f"%{value}%")
                    
                    elif field == "الشركة":
                        conditions.append("\"الشركة\" LIKE ?")
                        params.append(f"%{value}%")
                    
                    else:
                        conditions.append(f"\"{field}\" LIKE ?")
                        params.append(f"%{value}%")
            
            if conditions:
                query += " AND " + " AND ".join(conditions)
            
            query += ' ORDER BY "تاريخ البيان" DESC'
            
            cursor = conn.cursor()
            cursor.execute(query, params)
            all_rows = cursor.fetchall()
            self.full_results = [dict(row) for row in all_rows]
            
            global total_records, total_pages, current_page
            total_records = len(self.full_results)
            total_pages = max(1, (total_records + PAGE_SIZE - 1) // PAGE_SIZE)
            current_page = 1
            
            start_idx = 0
            end_idx = min(PAGE_SIZE, total_records)
            self.current_results = self.full_results[start_idx:end_idx]
            
            elapsed = time.time() - start_time
            print(f"✓ البحث اكتمل - {total_records} نتيجة في {elapsed:.2f} ثانية")
            
            conn.close()
            
            Clock.schedule_once(lambda dt: self.display_results())
            Clock.schedule_once(lambda dt: self.update_pagination_controls())
            
        except Exception as e:
            print(f"❌ خطأ في البحث: {e}")
            Clock.schedule_once(lambda dt: self.show_error(str(e)))
    
    def on_row_single_click(self, row_index):
        """تغيير لون الصف عند النقرة الواحدة"""
        global selected_row_index
        
        if selected_row_index >= 0 and selected_row_index in self.row_color_instructions:
            old_color = NORMAL_ROW_COLOR1 if selected_row_index % 2 == 0 else NORMAL_ROW_COLOR2
            for color_inst in self.row_color_instructions[selected_row_index]:
                if color_inst:
                    color_inst.rgba = old_color
        
        if row_index in self.row_color_instructions:
            for color_inst in self.row_color_instructions[row_index]:
                if color_inst:
                    color_inst.rgba = SELECTED_ROW_COLOR
        
        selected_row_index = row_index

    def display_results(self):
        """عرض النتائج مع حساب ديناميكي لعروض الأعمدة"""
        global WIDTHS_CALCULATED, selected_row_index
        
        try:
            self.clear_table()
            selected_row_index = -1
            self.row_color_instructions.clear()
            
            if not self.current_results:
                self.count_label.text = reshape_text_func("لم يتم العثور على نتائج")
                return
            
            self.count_label.text = reshape_text_func(f"✅ تم العثور على: {total_records} سجل مطابق")
            
            if not WIDTHS_CALCULATED or len(self.current_results) > 0:
                self.calculate_optimal_column_widths()
            
            total_width = sum(COL_WIDTHS_CACHE.values())
            self.header_grid.width = self.data_grid.width = total_width
            RENDER_ORDER = list(reversed(DISPLAY_COLUMNS))
            
            for idx, col in enumerate(RENDER_ORDER):
                lbl = Label(
                    text=reshape_text_func(col),
                    font_name='ArabicFont',
                    bold=True,
                    color=[1, 1, 1, 1],
                    size_hint=(None, None),
                    size=(COL_WIDTHS_CACHE[col], dp(45)),
                    text_size=(COL_WIDTHS_CACHE[col] - dp(10), None),
                    halign='center',
                    valign='middle'
                )
                with lbl.canvas.before:
                    Color(*HEADER_BG[:3], 1)
                    lbl.bg_rect = Rectangle(pos=lbl.pos, size=lbl.size)
                    if idx < len(RENDER_ORDER) - 1:
                        Color(0.9, 0.9, 0.9, 1)
                        lbl.v_line = Line(points=[lbl.pos[0] + lbl.width, lbl.pos[1],
                                                  lbl.pos[0] + lbl.width, lbl.pos[1] + lbl.height], width=1)
                lbl.bind(pos=self.update_cell_graphics, size=self.update_cell_graphics)
                self.header_grid.add_widget(lbl)
            
            for i, raw_row in enumerate(self.current_results):
                p_row = self.app.process_row_data(raw_row)
                row_normal_color = NORMAL_ROW_COLOR1 if i % 2 == 0 else NORMAL_ROW_COLOR2
                row_color_insts = []
                
                for idx, col in enumerate(RENDER_ORDER):
                    if col == "تفاصيل":
                        btn = Button(
                            text=reshape_text_func("تفاصيل"),
                            font_name='ArabicFont',
                            size_hint=(None, None),
                            size=(COL_WIDTHS_CACHE[col], dp(48)),
                            background_normal='',
                            background_color=DETAIL_BTN_COLOR
                        )
                        btn.row_data = raw_row
                        btn.bind(on_release=self.show_details)
                        self.data_grid.add_widget(btn)
                    else:
                        val = p_row.get(col, "-")
                        val_str = str(val) if val else "-"
                        
                        if len(val_str) > 200:
                            val_str = val_str[:197] + "..."
                        
                        cell = DoubleClickLabel(
                            text=reshape_text_func(val_str),
                            font_name='ArabicFont',
                            color=[0, 0, 0, 1],
                            size_hint=(None, None),
                            size=(COL_WIDTHS_CACHE[col], dp(48)),
                            text_size=(COL_WIDTHS_CACHE[col] - dp(10), None),
                            halign='center',
                            valign='middle'
                        )
                        
                        cell.row_index = i
                        cell.parent_app = self
                        
                        with cell.canvas.before:
                            bg_color = Color(*row_normal_color)
                            bg_rect = Rectangle(pos=cell.pos, size=cell.size)
                            Color(0.82, 0.85, 0.88, 1)
                            line_rect = Rectangle(pos=(cell.pos[0], cell.pos[1]), size=(cell.size[0], dp(1.5)))
                            if idx < len(RENDER_ORDER) - 1:
                                Color(0.8, 0.8, 0.8, 1)
                                v_line = Line(points=[cell.pos[0] + cell.width, cell.pos[1],
                                                      cell.pos[0] + cell.width, cell.pos[1] + cell.height], width=1)
                                cell.v_line = v_line
                            
                            cell.bg_color_inst = bg_color
                            cell.bg_rect = bg_rect
                            cell.line_rect = line_rect
                            row_color_insts.append(bg_color)
                        
                        cell.bind(pos=self.update_cell_graphics, size=self.update_cell_graphics)
                        self.data_grid.add_widget(cell)
                
                self.row_color_instructions[i] = row_color_insts
                
                if i % 100 == 0 and i > 0:
                    time.sleep(0.001)
            
            print(f"✓ تم عرض {len(self.current_results)} سجل بنجاح")
            
        except Exception as e:
            print(f"خطأ في عرض النتائج: {e}")
    
    def calculate_optimal_column_widths(self):
        """حساب العرض الأمثل للأعمدة بناءً على أطول نص في كل عمود"""
        global COL_WIDTHS_CACHE, WIDTHS_CALCULATED
        
        if not self.current_results:
            return
        
        COL_WIDTHS_CACHE.clear()
        
        for col in DISPLAY_COLUMNS:
            header_text = col
            header_width = len(header_text) * dp(9) + dp(30)
            COL_WIDTHS_CACHE[col] = max(header_width, dp(70))
        
        sample_size = min(len(self.current_results), 200)
        sample_rows = self.current_results[:sample_size]
        
        for row in sample_rows:
            p_row = self.app.process_row_data(row)
            
            for col in DISPLAY_COLUMNS:
                if col == "تفاصيل":
                    COL_WIDTHS_CACHE[col] = max(COL_WIDTHS_CACHE.get(col, 0), dp(90))
                    continue
                
                val_str = str(p_row.get(col, ""))
                
                if val_str and val_str != "-" and val_str != "None":
                    text_length = len(val_str)
                    estimated_width = text_length * dp(7.5) + dp(25)
                    
                    if col in ["وصف البضاعه", "تفاصيل"]:
                        max_limit = dp(400)
                    elif col in ["الشركة", "المصفي", "الباركود", "رقم البيان"]:
                        max_limit = dp(250)
                    elif col in ["المركز", "المنشأ", "العملة", "الفئة", "ر.ص"]:
                        max_limit = dp(120)
                    else:
                        max_limit = dp(180)
                    
                    current_width = COL_WIDTHS_CACHE.get(col, 0)
                    new_width = min(max(estimated_width, current_width), max_limit)
                    COL_WIDTHS_CACHE[col] = new_width
        
        for col in DISPLAY_COLUMNS:
            COL_WIDTHS_CACHE[col] = max(COL_WIDTHS_CACHE.get(col, 0), dp(70))
        
        if len(self.current_results) > sample_size:
            extra_sample = self.current_results[sample_size::10]
            for row in extra_sample:
                p_row = self.app.process_row_data(row)
                for col in DISPLAY_COLUMNS:
                    if col == "تفاصيل":
                        continue
                    val_str = str(p_row.get(col, ""))
                    if val_str and val_str != "-" and len(val_str) > 30:
                        text_length = len(val_str)
                        estimated_width = text_length * dp(7.5) + dp(25)
                        
                        max_limit = dp(400) if col == "وصف البضاعه" else dp(250)
                        current_width = COL_WIDTHS_CACHE.get(col, 0)
                        new_width = min(max(estimated_width, current_width), max_limit)
                        COL_WIDTHS_CACHE[col] = new_width
        
        WIDTHS_CALCULATED = True
        print(f"✓ تم حساب عروض الأعمدة: { {k: int(v) for k, v in COL_WIDTHS_CACHE.items()} }")
    
    def clear_table(self):
        try:
            if hasattr(self, 'data_grid') and self.data_grid:
                self.data_grid.clear_widgets()
            if hasattr(self, 'header_grid') and self.header_grid:
                self.header_grid.clear_widgets()
            self.row_color_instructions.clear()
            gc.collect()
        except Exception as e:
            print(f"خطأ في مسح الجدول: {e}")
    
    def update_cell_graphics(self, instance, value):
        if hasattr(instance, 'bg_rect'):
            instance.bg_rect.pos = instance.pos
            instance.bg_rect.size = instance.size
        if hasattr(instance, 'line_rect'):
            instance.line_rect.pos = (instance.pos[0], instance.pos[1])
            instance.line_rect.size = (instance.size[0], dp(1.5))
        if hasattr(instance, 'v_line'):
            instance.v_line.points = [instance.pos[0] + instance.width, instance.pos[1],
                                      instance.pos[0] + instance.width, instance.pos[1] + instance.height]
    
    def update_pagination_controls(self):
        """تحديث أزرار التنقل واحتوائها بالكامل داخل مستطيل كلاسيكي موحد ذو حواف دائرية"""
        global current_page, total_pages, total_records
         
        if hasattr(self, 'pagination_layout'):
            self.pagination_layout.clear_widgets()
             
            COLOR_NAVY = [0.08, 0.18, 0.27, 1]
            COLOR_GRAY_DISABLED = [0.75, 0.78, 0.8, 1]
            COLOR_TEXT_DARK = [0.12, 0.12, 0.12, 1]
            COLOR_SEPARATOR = [0.85, 0.87, 0.89, 1]
             
            nav_layout = BoxLayout(
                orientation='horizontal',
                size_hint_y=None, 
                height=dp(46), 
                spacing=dp(2),
                padding=[dp(6), dp(0), dp(6), dp(0)]
            )
            
            with nav_layout.canvas.before:
                Color(1, 1, 1, 1)
                nav_layout.bg_rect = Rectangle(pos=nav_layout.pos, size=nav_layout.size)
                Color(6, 0.4, 0.5, 1)
                nav_layout.border_line = Line(
                    rounded_rectangle=(nav_layout.x + dp(2), nav_layout.y + dp(2), nav_layout.width - dp(4), nav_layout.height - dp(4), dp(8)), 
                    width=dp(1.2)
                )
                
            def update_nav_container(instance, value):
                instance.bg_rect.pos = instance.pos
                instance.bg_rect.size = instance.size
                instance.border_line.rounded_rectangle = (instance.x + dp(2), instance.y + dp(2), instance.width - dp(4), instance.height - dp(4), dp(8))
                
            nav_layout.bind(pos=update_nav_container, size=update_nav_container)
             
            btn_first = Button(
                text="", size_hint_x=0.08,
                disabled=(current_page == 1), background_normal='', background_color=[0, 0, 0, 0]
            )
            btn_first.bind(on_release=lambda x: self.go_to_page(1))
             
            btn_prev = Button(
                text="", size_hint_x=0.08,
                disabled=(current_page == 1), background_normal='', background_color=[0, 0, 0, 0]
            )
            btn_prev.bind(on_release=lambda x: self.go_to_page(current_page - 1))
             
            page_info = Label(
                text=reshape_text_func(f"{current_page} / {total_pages}"),
                font_name='ArabicFont', size_hint_x=0.16,
                color=COLOR_NAVY, bold=True, font_size='13sp'
            )
             
            records_info = Label(
                text=reshape_text_func(f"📋 {total_records}"),
                font_name='ArabicFont', size_hint_x=0.15,
                color=[6, 0.4, 0.5, 1], bold=True, font_size='14sp'
            )
             
            btn_next = Button(
                text="", size_hint_x=0.08,
                disabled=(current_page == total_pages), background_normal='', background_color=[0, 0, 0, 0]
            )
            btn_next.bind(on_release=lambda x: self.go_to_page(current_page + 1))
             
            btn_last = Button(
                text="", size_hint_x=0.08,
                disabled=(current_page == total_pages), background_normal='', background_color=[0, 0, 0, 0]
            )
            btn_last.bind(on_release=lambda x: self.go_to_page(total_pages))
             
            quick_box = BoxLayout(size_hint_x=0.25, spacing=dp(2), padding=[dp(4), dp(4), dp(4), dp(4)])
             
            page_input = TextInput(
                text=str(current_page), font_name='ArabicFont', size_hint_x=0.5,
                multiline=False, halign='center', input_filter='int',
                foreground_color=COLOR_TEXT_DARK, background_color=[0.95, 0.96, 0.97, 1],
                padding=[dp(0), dp(6), dp(0), dp(6)], font_size='13sp'
            )
             
            btn_go = Button(
                text="Go", font_name='ArabicFont', size_hint_x=0.5,
                color=COLOR_NAVY, bold=True, font_size='13sp',
                background_normal='', background_color=[0, 0, 0, 0]
            )
             
            def go_to_page_number(*args):
                try:
                    page_num = int(page_input.text)
                    if 1 <= page_num <= total_pages:
                        self.go_to_page(page_num)
                    else:
                        page_input.text = str(current_page)
                except ValueError:
                    page_input.text = str(current_page)
             
            btn_go.bind(on_release=lambda x: go_to_page_number())
            page_input.bind(on_text_validate=lambda x: go_to_page_number())
             
            quick_box.add_widget(page_input)
            quick_box.add_widget(btn_go)
             
            def render_internal_elements(instance, value, element_type, is_disabled):
                instance.canvas.before.clear()
                with instance.canvas.before:
                    active_color = COLOR_GRAY_DISABLED if is_disabled else COLOR_NAVY
                    Color(*active_color)
                    
                    cx = instance.x + instance.width / 2
                    cy = instance.y + instance.height / 2
                    stroke_w = dp(2)
                    
                    if element_type == "first":
                        Line(points=[cx + dp(1), cy + dp(4), cx - dp(3), cy, cx + dp(1), cy - dp(4)], width=stroke_w, joint='round', cap='round')
                        Line(points=[cx + dp(6), cy + dp(4), cx + dp(2), cy, cx + dp(6), cy - dp(4)], width=stroke_w, joint='round', cap='round')
                    
                    elif element_type == "prev":
                        Line(points=[cx + dp(2), cy + dp(4), cx - dp(2), cy, cx + dp(2), cy - dp(4)], width=stroke_w, joint='round', cap='round')
                        
                    elif element_type == "next":
                        Line(points=[cx - dp(2), cy + dp(4), cx + dp(2), cy, cx - dp(2), cy - dp(4)], width=stroke_w, joint='round', cap='round')
                        
                    elif element_type == "last":
                        Line(points=[cx - dp(1), cy + dp(4), cx + dp(3), cy, cx - dp(1), cy - dp(4)], width=stroke_w, joint='round', cap='round')
                        Line(points=[cx - dp(6), cy + dp(4), cx - dp(2), cy, cx - dp(6), cy - dp(4)], width=stroke_w, joint='round', cap='round')
                    
                    Color(*COLOR_SEPARATOR)
                    Line(points=[instance.x + instance.width, instance.y + dp(6), instance.x + instance.width, instance.y + instance.height - dp(6)], width=dp(1))

            btn_first.bind(pos=lambda inst, val: render_internal_elements(inst, val, "first", btn_first.disabled), size=lambda inst, val: render_internal_elements(inst, val, "first", btn_first.disabled))
            btn_prev.bind(pos=lambda inst, val: render_internal_elements(inst, val, "prev", btn_prev.disabled), size=lambda inst, val: render_internal_elements(inst, val, "prev", btn_prev.disabled))
            btn_next.bind(pos=lambda inst, val: render_internal_elements(inst, val, "next", btn_next.disabled), size=lambda inst, val: render_internal_elements(inst, val, "next", btn_next.disabled))
            btn_last.bind(pos=lambda inst, val: render_internal_elements(inst, val, "last", btn_last.disabled), size=lambda inst, val: render_internal_elements(inst, val, "last", btn_last.disabled))
            
            def draw_label_separator(instance, value):
                instance.canvas.before.clear()
                with instance.canvas.before:
                    Color(*COLOR_SEPARATOR)
                    Line(points=[instance.x + instance.width, instance.y + dp(6), instance.x + instance.width, instance.y + instance.height - dp(6)], width=dp(1))
            
            page_info.bind(pos=draw_label_separator, size=draw_label_separator)
            records_info.bind(pos=draw_label_separator, size=draw_label_separator)
                                
            nav_layout.add_widget(btn_first)
            nav_layout.add_widget(btn_prev)
            nav_layout.add_widget(page_info)
            nav_layout.add_widget(records_info)
            nav_layout.add_widget(btn_next)
            nav_layout.add_widget(btn_last)
            nav_layout.add_widget(quick_box)
             
            self.pagination_layout.add_widget(nav_layout)
             
            self.count_label.text = reshape_text_func(f"✅ تم العثور على: {total_records} سجل")
    
    def go_to_page(self, page_num):
        """الانتقال إلى صفحة محددة"""
        global current_page
        
        if page_num < 1 or page_num > total_pages or page_num == current_page:
            return
        
        current_page = page_num
        
        start_idx = (current_page - 1) * PAGE_SIZE
        end_idx = min(start_idx + PAGE_SIZE, len(self.full_results))
        
        self.current_results = self.full_results[start_idx:end_idx]
        
        self.clear_table()
        self.display_results()
        self.update_pagination_controls()
    
    def show_details(self, button):
        """عرض تفاصيل السجل"""
        if hasattr(button, 'row_data'):
            self.app.show_details(button.row_data)
    
    def show_error(self, error_msg):
        """عرض خطأ"""
        self.count_label.text = reshape_text_func(f"❌ خطأ: {error_msg}")


class SearchApp(App):
    def build(self):
        _apply_android_paths()   # ← أضف هذا السطر فقط

        self.title = reshape_text_func("نظام إدارة البيانات الجمركية")
        Window.clearcolor = get_color_from_hex('#F1F3F4')
        
        self.center_var = ""
        ...
        self.title = reshape_text_func("نظام إدارة البيانات الجمركية")
        Window.clearcolor = get_color_from_hex('#F1F3F4')
        
        self.center_var = ""
        self.origin_var = ""
        self.appraiser_var = ""
        self.original_importer = ""
        self.search_criteria = {}
        
        self.row_color_instructions = {}
        
        self.main_container = BoxLayout(orientation='vertical')
        self.create_search_screen()
        
        return self.main_container
    
    def create_search_screen(self):
        """إنشاء واجهة البحث الأصلية"""
        if hasattr(self, 'search_screen'):
            self.main_container.clear_widgets()
            self.main_container.add_widget(self.search_screen)
            return
        
        search_screen = BoxLayout(orientation='vertical', padding=dp(8), spacing=dp(5))
        
        input_grid = GridLayout(cols=2, spacing=dp(5), size_hint_y=None)
        input_grid.bind(minimum_height=input_grid.setter('height'))
        self.inputs = {}
        
        fields = [('وصف البضاعه', "ابحث بوصف البضاعة..."), 
                  ('الباركود', "رقم الباركود..."),
                  ('رقم البيان', "رقم البيان الجمركي..."), 
                  ('الماركة', "اسم الماركة..."),
                  ('البند التعريفي', "البند الجمركي..."), 
                  ('وسيلة النقل', "نوع وسيلة النقل...")]
        
        for k, h in fields:
            ti = CopyPasteTextInput(
                hint_text=reshape_text_func(h),
                font_name='ArabicFont',
                halign='center',
                multiline=False,
                size_hint_y=None,
                height=dp(42),
                padding=[dp(10), dp(10), dp(10), dp(10)],
                foreground_color=[0, 0, 0, 1],
                background_color=[1, 1, 1, 1],
                cursor_color=PRIMARY_COLOR
            )
            input_grid.add_widget(ti)
            self.inputs[k] = ti
        
        # حقل الاجراء الاصافي
        search_field = CopyPasteTextInput(
            hint_text=reshape_text_func("الاجراء الاصافي"),
            font_name='ArabicFont',
            halign='center',
            multiline=False,
            size_hint_y=None,
            height=dp(42),
            padding=[dp(10), dp(10), dp(10), dp(10)],
            foreground_color=[0, 0, 0, 1],
            background_color=[1, 1, 1, 1],
            cursor_color=PRIMARY_COLOR
        )
        input_grid.add_widget(search_field)
        self.inputs['الاجراء الاصافي'] = search_field
        
        # حقل السنة
        year_input = CopyPasteTextInput(
            hint_text=reshape_text_func("السنة (مثال: 2024)"),
            font_name='ArabicFont',
            halign='center',
            multiline=False,
            size_hint_y=None,
            height=dp(42),
            padding=[dp(10), dp(10), dp(10), dp(10)],
            foreground_color=[0, 0, 0, 1],
            background_color=[1, 1, 1, 1],
            cursor_color=PRIMARY_COLOR,
            input_filter='int'
        )
        input_grid.add_widget(year_input)
        self.inputs['سنة البيان'] = year_input
        
        # الشركة
        importer_row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(5))
        self.importer_btn = Button(
            text=reshape_text_func("اختيار الشركة"),
            font_name='ArabicFont',
            background_color=[0.4, 0.5, 0.5, 1],
            color=[1, 1, 1, 1],
            background_normal=''
        )
        self.importer_btn.bind(on_release=self.open_importer_popup)
        importer_row.add_widget(self.importer_btn)
        input_grid.add_widget(importer_row)
        
        # المثمن
        self.appraiser_btn = Button(
            text=reshape_text_func("اختيار المثمن"),
            font_name='ArabicFont',
            size_hint_y=None,
            height=dp(38),
            background_color=[0.4, 0.5, 0.5, 1],
            color=[1, 1, 1, 1],
            background_normal=''
        )
        self.appraiser_btn.bind(on_release=self.open_appraiser_popup)
        input_grid.add_widget(self.appraiser_btn)
        
        # بلد المنشأ
        origin_row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(5))
        self.origin_btn = Button(
            text=reshape_text_func("اختيار بلد المنشأ"),
            font_name='ArabicFont',
            background_color=[0.4, 0.5, 0.5, 1],
            color=[1, 1, 1, 1],
            background_normal=''
        )
        self.origin_btn.bind(on_release=self.open_origin_popup)
        origin_row.add_widget(self.origin_btn)
        input_grid.add_widget(origin_row)
        
        # المركز الجمركي
        self.center_btn = Button(
            text=reshape_text_func("اختيار المركز الجمركي"),
            font_name='ArabicFont',
            size_hint_y=None,
            height=dp(38),
            background_color=[0.4, 0.5, 0.5, 1],
            color=[1, 1, 1, 1],
            background_normal=''
        )
        self.center_btn.bind(on_release=self.open_center_popup)
        input_grid.add_widget(self.center_btn)
        
        search_screen.add_widget(input_grid)
        
        # أزرار الأكشن
        actions_layout = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(10))
        
        self.btn_search = Button(
            text=reshape_text_func("بـحـث"),
            font_name='ArabicFont',
            bold=True,
            background_color=PRIMARY_COLOR,
            background_normal=''
        )
        self.btn_search.bind(on_release=self.perform_search_and_show_results)
        
        actions_layout.add_widget(self.btn_search)
        search_screen.add_widget(actions_layout)
        
        self.count_label = Label(
            text=reshape_text_func("نظام البحث جاهز..."),
            font_name='ArabicFont',
            color=[0, 0, 0, 1],
            size_hint_y=None,
            height=dp(25)
        )
        search_screen.add_widget(self.count_label)
        
        empty_box = BoxLayout(
            orientation='vertical',
            size_hint_y=None,
            height=dp(410)
        )
        search_screen.add_widget(empty_box)
        
        self.search_screen = search_screen
        self.main_container.add_widget(self.search_screen)
    
    def perform_search_and_show_results(self, instance):
        """جمع معايير البحث والانتقال إلى شاشة النتائج"""
        self.search_criteria = {}
        
        for k, ti in self.inputs.items():
            if ti and ti.text.strip():
                if k == 'سنة البيان':
                    year_value = ti.text.strip()
                    if year_value.isdigit() and len(year_value) == 4:
                        self.search_criteria[k] = year_value
                else:
                    self.search_criteria[k] = ti.text.strip()
        
        if self.center_var:
            self.search_criteria['المركز'] = self.center_var
        if self.origin_var:
            self.search_criteria['المنشأ'] = self.origin_var
        if self.appraiser_var:
            self.search_criteria['المصفي'] = self.appraiser_var
        if self.original_importer:
            self.search_criteria['الشركة'] = self.original_importer
        
        self.btn_search.disabled = True
        self.btn_search.text = reshape_text_func("جاري البحث...")
        
        if hasattr(self, 'show_results_screen'):
            self.show_results_screen()
        else:
            self.main_container.clear_widgets()
            results_screen = ResultsScreen(self, self.search_criteria)
            self.main_container.add_widget(results_screen)
            self.btn_search.disabled = False
            self.btn_search.text = reshape_text_func("بـحـث")
    
    def show_search_screen(self):
        """العودة إلى شاشة البحث"""
        self.main_container.clear_widgets()
        self.main_container.add_widget(self.search_screen)
    
    def open_importer_popup(self, instance):
        """فتح نافذة اختيار الشركة"""
        box = BoxLayout(orientation='vertical', padding=dp(10), spacing=dp(10))
        with box.canvas.before:
            Color(0, 0, 0, 1)
            Rectangle(pos=box.pos, size=box.size)
        
        title_bar = BoxLayout(size_hint_y=None, height=dp(45), spacing=dp(5))
        with title_bar.canvas.before:
            Color(0, 0, 0, 1)
            Rectangle(pos=title_bar.pos, size=title_bar.size)
        title_label = Label(
            text=reshape_text_func("اختيار الشركة"),
            font_name='ArabicFont', bold=True, color=[1,1,1,1], size_hint_x=0.8
        )
        close_btn = Button(text="✖", size_hint_x=0.1, background_color=[0.8,0,0,1], color=[1,1,1,1])
        title_bar.add_widget(Label(size_hint_x=0.1))
        title_bar.add_widget(title_label)
        title_bar.add_widget(close_btn)
        box.add_widget(title_bar)
        
        search_input = TextInput(
            hint_text=reshape_text_func("بحث عن مستورد (اكتب 3 أحرف)..."),
            font_name='ArabicFont',
            size_hint_y=None,
            height=dp(42),
            foreground_color=[0.1, 0.1, 0.1, 1],
            background_color=[0.95, 0.95, 0.95, 1],
            cursor_color=[0, 0, 0, 1],
            padding=[dp(10), dp(10), dp(10), dp(10)]
        )
        box.add_widget(search_input)
        
        scroll = ScrollView()
        grid = GridLayout(cols=1, spacing=dp(2), size_hint_y=None)
        grid.bind(minimum_height=grid.setter('height'))
        
        pop = Popup(title='', content=box, size_hint=(0.9, 0.8), 
                    background_color=[0,0,0,1], background='')
        close_btn.bind(on_release=pop.dismiss)
        
        def perform_search(search_text):
            grid.clear_widgets()
            
            btn_cancel = Button(
                text=reshape_text_func("إلغاء التحديد"),
                size_hint_y=None, height=dp(45),
                background_color=[1, 0.65, 0, 1],
                background_normal='',
                font_name='ArabicFont', color=[1,1,1,1], bold=True
            )
            btn_cancel.bind(on_release=lambda o: self.set_importer("", pop))
            grid.add_widget(btn_cancel)
            
            if len(search_text) < 3:
                lbl = Label(
                    text=reshape_text_func("✏️ اكتب 3 أحرف على الأقل"), 
                    font_name='ArabicFont', size_hint_y=None, height=dp(40), 
                    color=[0.5,0.5,0.5,1]
                )
                grid.add_widget(lbl)
                return
            
            loading = Label(
                text=reshape_text_func(f"🔍 جاري البحث..."), 
                font_name='ArabicFont', size_hint_y=None, height=dp(50), 
                color=[0.3,0.3,0.3,1]
            )
            grid.add_widget(loading)
            
            def search_db():
                try:
                    conn = sqlite3.connect(DATABASE_PATH)
                    cursor = conn.cursor()
                    cursor.execute("SELECT DISTINCT الشركة FROM users WHERE الشركة IS NOT NULL AND الشركة != '' AND الشركة LIKE ? ORDER BY الشركة LIMIT 50", (f"%{search_text}%",))
                    results = [row[0] for row in cursor.fetchall() if row[0] and row[0].strip()]
                    conn.close()
                    Clock.schedule_once(lambda dt: show_results(results))
                except Exception as e:
                    Clock.schedule_once(lambda dt: show_error(str(e)))
            
            def show_results(results):
                grid.clear_widgets()
                
                btn_cancel = Button(
                    text=reshape_text_func("إلغاء التحديد"),
                    size_hint_y=None, height=dp(45),
                    background_color=[1, 0.65, 0, 1],
                    background_normal='',
                    font_name='ArabicFont', color=[1,1,1,1], bold=True
                )
                btn_cancel.bind(on_release=lambda o: self.set_importer("", pop))
                grid.add_widget(btn_cancel)
                
                if not results:
                    lbl = Label(
                        text=reshape_text_func("❌ لا توجد نتائج"), 
                        font_name='ArabicFont', size_hint_y=None, height=dp(40), 
                        color=[0.8,0.3,0.3,1]
                    )
                    grid.add_widget(lbl)
                else:
                    for r in results:
                        btn = Button(
                            text=reshape_text_func(r),
                            size_hint_y=None, height=dp(40),
                            font_name='ArabicFont',
                            color=[0, 0, 0, 1],
                            background_color=[0.85, 0.85, 0.85, 1],
                            background_normal=''
                        )
                        btn.bind(on_release=lambda obj, v=r: self.set_importer(v, pop))
                        grid.add_widget(btn)
            
            def show_error(err):
                grid.clear_widgets()
                btn_cancel = Button(
                    text=reshape_text_func("إلغاء التحديد"),
                    size_hint_y=None, height=dp(45),
                    background_color=[1, 0.65, 0, 1],
                    background_normal='',
                    font_name='ArabicFont', color=[1,1,1,1], bold=True
                )
                btn_cancel.bind(on_release=lambda o: self.set_importer("", pop))
                grid.add_widget(btn_cancel)
                lbl = Label(
                    text=reshape_text_func(f"⚠️ خطأ: {err}"), 
                    font_name='ArabicFont', size_hint_y=None, height=dp(40), 
                    color=[1,0.3,0.3,1]
                )
                grid.add_widget(lbl)
            
            threading.Thread(target=search_db, daemon=True).start()
        
        search_input.bind(text=lambda i, v: perform_search(v.strip()))
        perform_search("")
        
        scroll.add_widget(grid)
        box.add_widget(scroll)
        pop.open()
    
    def open_appraiser_popup(self, instance):
        """فتح نافذة اختيار المثمن"""
        box = BoxLayout(orientation='vertical', padding=dp(10), spacing=dp(10))
        with box.canvas.before:
            Color(0, 0, 0, 1)
            Rectangle(pos=box.pos, size=box.size)
        
        title_bar = BoxLayout(size_hint_y=None, height=dp(45), spacing=dp(5))
        with title_bar.canvas.before:
            Color(0, 0, 0, 1)
            Rectangle(pos=title_bar.pos, size=title_bar.size)
        title_label = Label(text=reshape_text_func("اختيار المثمن"), font_name='ArabicFont', bold=True, color=[1,1,1,1], size_hint_x=0.8)
        close_btn = Button(text="✖", size_hint_x=0.1, background_color=[0.8,0,0,1], color=[1,1,1,1])
        title_bar.add_widget(Label(size_hint_x=0.1))
        title_bar.add_widget(title_label)
        title_bar.add_widget(close_btn)
        box.add_widget(title_bar)
        
        search_input = TextInput(
            hint_text=reshape_text_func("بحث عن المثمن..."),
            font_name='ArabicFont',
            size_hint_y=None, height=dp(42),
            foreground_color=[0.1, 0.1, 0.1, 1],
            background_color=[0.95, 0.95, 0.95, 1],
            cursor_color=[0, 0, 0, 1],
            padding=[dp(10), dp(10), dp(10), dp(10)]
        )
        box.add_widget(search_input)
        
        scroll = ScrollView()
        grid = GridLayout(cols=1, spacing=dp(2), size_hint_y=None)
        grid.bind(minimum_height=grid.setter('height'))
        
        pop = Popup(title='', content=box, size_hint=(0.9, 0.8), 
                    background_color=[0,0,0,1], background='')
        close_btn.bind(on_release=pop.dismiss)
        
        def refresh(search_text):
            grid.clear_widgets()
            
            btn_cancel = Button(
                text=reshape_text_func("إلغاء التحديد"),
                size_hint_y=None, height=dp(45),
                background_color=[1, 0.65, 0, 1],
                background_normal='',
                font_name='ArabicFont', color=[1,1,1,1], bold=True
            )
            btn_cancel.bind(on_release=lambda o: self.set_appraiser("", pop))
            grid.add_widget(btn_cancel)
            
            try:
                conn = sqlite3.connect(DATABASE_PATH)
                cursor = conn.cursor()
                cursor.execute("SELECT DISTINCT المصفي FROM users WHERE المصفي IS NOT NULL AND المصفي != ''")
                all_items = [row[0] for row in cursor.fetchall() if row[0] and row[0].strip()]
                conn.close()
                
                if search_text:
                    filtered = [a for a in all_items if search_text in a.lower()]
                else:
                    filtered = all_items
                
                for item in sorted(filtered):
                    btn = Button(
                        text=reshape_text_func(item),
                        size_hint_y=None, height=dp(40),
                        font_name='ArabicFont',
                        color=[0, 0, 0, 1],
                        background_color=[0.85, 0.85, 0.85, 1],
                        background_normal=''
                    )
                    btn.bind(on_release=lambda obj, v=item: self.set_appraiser(v, pop))
                    grid.add_widget(btn)
                
                if not filtered and search_text:
                    lbl = Label(text=reshape_text_func("لا توجد نتائج"), font_name='ArabicFont', size_hint_y=None, height=dp(40), color=[0.5,0.5,0.5,1])
                    grid.add_widget(lbl)
            except Exception as e:
                lbl = Label(text=reshape_text_func(f"خطأ: {e}"), font_name='ArabicFont', size_hint_y=None, height=dp(40), color=[1,0.3,0.3,1])
                grid.add_widget(lbl)
        
        search_input.bind(text=lambda i, v: refresh(v.lower()))
        refresh("")
        
        scroll.add_widget(grid)
        box.add_widget(scroll)
        pop.open()
    
    def open_origin_popup(self, instance):
        """فتح نافذة اختيار بلد المنشأ"""
        box = BoxLayout(orientation='vertical', padding=dp(10), spacing=dp(10))
        with box.canvas.before:
            Color(0, 0, 0, 1)
            Rectangle(pos=box.pos, size=box.size)
        
        title_bar = BoxLayout(size_hint_y=None, height=dp(45), spacing=dp(5))
        with title_bar.canvas.before:
            Color(0, 0, 0, 1)
            Rectangle(pos=title_bar.pos, size=title_bar.size)
        title_label = Label(text=reshape_text_func("قائمة بلدان المنشأ"), font_name='ArabicFont', bold=True, color=[1,1,1,1], size_hint_x=0.7)
        close_btn = Button(text="✖", size_hint_x=0.1, background_color=[0.8,0,0,1], color=[1,1,1,1])
        title_bar.add_widget(Label(size_hint_x=0.1))
        title_bar.add_widget(title_label)
        title_bar.add_widget(close_btn)
        box.add_widget(title_bar)
        
        btn_add = Button(
            text=reshape_text_func("➕ إضافة دولة جديدة"),
            font_name='ArabicFont', size_hint_y=None, height=dp(48),
            background_color=[3, 0.65, 0, 1], color=[1,1,1,1], bold=True
        )
        btn_add.bind(on_release=self.open_add_origin_window)
        box.add_widget(btn_add)
        
        search_input = TextInput(
            hint_text=reshape_text_func("بحث عن دولة..."),
            font_name='ArabicFont', size_hint_y=None, height=dp(42),
            foreground_color=[0.1, 0.1, 0.1, 1],
            background_color=[0.95, 0.95, 0.95, 1],
            cursor_color=[0, 0, 0, 1],
            padding=[dp(10), dp(10), dp(10), dp(10)]
        )
        box.add_widget(search_input)
        
        scroll = ScrollView()
        grid = GridLayout(cols=1, spacing=dp(2), size_hint_y=None)
        grid.bind(minimum_height=grid.setter('height'))
        
        pop = Popup(title='', content=box, size_hint=(0.9, 0.8), 
                    background_color=[0,0,0,1], background='')
        close_btn.bind(on_release=pop.dismiss)
        
        def refresh(q):
            grid.clear_widgets()
            
            btn_cancel = Button(
                text=reshape_text_func("إلغاء التحديد"),
                size_hint_y=None, height=dp(45),
                background_color=[1, 0.65, 0, 1],
                background_normal='',
                font_name='ArabicFont', color=[1,1,1,1], bold=True
            )
            btn_cancel.bind(on_release=lambda o: self.set_origin("", pop))
            grid.add_widget(btn_cancel)
            
            if os.path.exists(COUNTRIES_FILE_PATH):
                with open(COUNTRIES_FILE_PATH, 'r', encoding='utf-8') as f:
                    for line in f:
                        if ' - ' in line:
                            ar, en = line.strip().split(' - ')
                            if not q or q in ar.lower() or q in en.lower():
                                btn = Button(
                                    text=f"{reshape_text_func(ar)} - {en}",
                                    size_hint_y=None, height=dp(40),
                                    font_name='ArabicFont',
                                    color=[0, 0, 0, 1],
                                    background_color=[0.85, 0.85, 0.85, 1],
                                    background_normal=''
                                )
                                btn.bind(on_release=lambda obj, e=en: self.set_origin(e, pop))
                                grid.add_widget(btn)
        
        search_input.bind(text=lambda i, v: refresh(v.lower()))
        refresh("")
        
        scroll.add_widget(grid)
        box.add_widget(scroll)
        pop.open()
    
    def open_center_popup(self, instance):
        """فتح نافذة اختيار المركز الجمركي"""
        box = BoxLayout(orientation='vertical', padding=dp(10), spacing=dp(10))
        with box.canvas.before:
            Color(0, 0, 0, 1)
            Rectangle(pos=box.pos, size=box.size)
        
        title_bar = BoxLayout(size_hint_y=None, height=dp(45), spacing=dp(5))
        with title_bar.canvas.before:
            Color(0, 0, 0, 1)
            Rectangle(pos=title_bar.pos, size=title_bar.size)
        title_label = Label(text=reshape_text_func("اختيار المركز الجمركي"), font_name='ArabicFont', bold=True, color=[1,1,1,1], size_hint_x=0.8)
        close_btn = Button(text="✖", size_hint_x=0.1, background_color=[0.8,0,0,1], color=[1,1,1,1])
        title_bar.add_widget(Label(size_hint_x=0.1))
        title_bar.add_widget(title_label)
        title_bar.add_widget(close_btn)
        box.add_widget(title_bar)
        
        search_input = TextInput(
            hint_text=reshape_text_func("بحث عن مركز..."),
            font_name='ArabicFont', size_hint_y=None, height=dp(42),
            foreground_color=[0.1, 0.1, 0.1, 1],
            background_color=[0.95, 0.95, 0.95, 1],
            cursor_color=[0, 0, 0, 1],
            padding=[dp(10), dp(10), dp(10), dp(10)]
        )
        box.add_widget(search_input)
        
        scroll = ScrollView()
        grid = GridLayout(cols=1, spacing=dp(2), size_hint_y=None)
        grid.bind(minimum_height=grid.setter('height'))
        
        pop = Popup(title='', content=box, size_hint=(0.9, 0.8), 
                    background_color=[0,0,0,1], background='')
        close_btn.bind(on_release=pop.dismiss)
        
        def refresh(search_text):
            grid.clear_widgets()
            
            btn_cancel = Button(
                text=reshape_text_func("إلغاء التحديد"),
                size_hint_y=None, height=dp(45),
                background_color=[1, 0.65, 0, 1],
                background_normal='',
                font_name='ArabicFont', color=[1,1,1,1], bold=True
            )
            btn_cancel.bind(on_release=lambda o: self.set_center("", pop))
            grid.add_widget(btn_cancel)
            
            try:
                conn = sqlite3.connect(DATABASE_PATH)
                cursor = conn.cursor()
                cursor.execute("SELECT DISTINCT المركز FROM users WHERE المركز IS NOT NULL AND المركز != ''")
                all_items = [row[0] for row in cursor.fetchall() if row[0] and row[0].strip()]
                conn.close()
                
                if search_text:
                    filtered = [c for c in all_items if search_text in c.lower()]
                else:
                    filtered = all_items
                
                for item in sorted(filtered):
                    btn = Button(
                        text=reshape_text_func(item),
                        size_hint_y=None, height=dp(40),
                        font_name='ArabicFont',
                        color=[0, 0, 0, 1],
                        background_color=[0.85, 0.85, 0.85, 1],
                        background_normal=''
                    )
                    btn.bind(on_release=lambda obj, v=item: self.set_center(v, pop))
                    grid.add_widget(btn)
                
                if not filtered and search_text:
                    lbl = Label(text=reshape_text_func("لا توجد مراكز مطابقة"), font_name='ArabicFont', size_hint_y=None, height=dp(40), color=[0.5,0.5,0.5,1])
                    grid.add_widget(lbl)
            except Exception as e:
                lbl = Label(text=reshape_text_func(f"خطأ: {e}"), font_name='ArabicFont', size_hint_y=None, height=dp(40), color=[1,0.3,0.3,1])
                grid.add_widget(lbl)
        
        search_input.bind(text=lambda i, v: refresh(v.lower()))
        refresh("")
        
        scroll.add_widget(grid)
        box.add_widget(scroll)
        pop.open()
    
    def open_add_origin_window(self, instance):
        content = BoxLayout(orientation='vertical', spacing=dp(15), padding=dp(15))
        with content.canvas.before:
            Color(0, 0, 0, 1)
            Rectangle(pos=content.pos, size=content.size)
        
        title_bar = BoxLayout(size_hint_y=None, height=dp(45))
        with title_bar.canvas.before:
            Color(0, 0, 0, 1)
            Rectangle(pos=title_bar.pos, size=title_bar.size)
        title_label = Label(text=reshape_text_func("➕ إضافة دولة منشأ جديدة"), font_name='ArabicFont', bold=True, color=[1,1,1,1], size_hint_x=0.8)
        close_btn = Button(text="✖", size_hint_x=0.1, background_color=[0.8,0,0,1], color=[1,1,1,1])
        title_bar.add_widget(Label(size_hint_x=0.1))
        title_bar.add_widget(title_label)
        title_bar.add_widget(close_btn)
        content.add_widget(title_bar)
        
        ar_i = TextInput(
            hint_text=reshape_text_func("أدخل الاسم العربي"),
            font_name='ArabicFont', multiline=False, size_hint_y=None, height=dp(50),
            foreground_color=[0.1, 0.1, 0.1, 1],
            background_color=[0.95, 0.95, 0.95, 1],
            padding=[dp(10), dp(12), dp(10), dp(12)]
        )
        content.add_widget(ar_i)
        
        en_i = TextInput(
            hint_text=reshape_text_func("أدخل الاسم الإنجليزي"),
            font_name='ArabicFont', multiline=False, size_hint_y=None, height=dp(50),
            foreground_color=[0.1, 0.1, 0.1, 1],
            background_color=[0.95, 0.95, 0.95, 1],
            padding=[dp(10), dp(12), dp(10), dp(12)]
        )
        content.add_widget(en_i)
        
        buttons_box = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(10))
        
        btn_save = Button(
            text=reshape_text_func("💾 حفظ"), 
            background_color=[0.1, 0.6, 0.1, 1], 
            background_normal='', 
            font_name='ArabicFont', bold=True, 
            color=[1,1,1,1]
        )
        
        btn_cancel = Button(
            text=reshape_text_func("❌ إلغاء"), 
            background_color=[0.6, 0.2, 0.2, 1], 
            font_name='ArabicFont', 
            color=[1,1,1,1]
        )
        
        buttons_box.add_widget(btn_save)
        buttons_box.add_widget(btn_cancel)
        content.add_widget(buttons_box)
        
        pop = Popup(title='', content=content, size_hint=(0.85, 0.45), 
                    pos_hint={'top': 0.90}, 
                    background_color=[0,0,0,1], background='')
        
        def save(obj):
            ar_text = ar_i.text.strip()
            en_text = en_i.text.strip().upper()
            if ar_text and en_text:
                try:
                    os.makedirs(os.path.dirname(COUNTRIES_FILE_PATH), exist_ok=True)
                    exists = False
                    if os.path.exists(COUNTRIES_FILE_PATH):
                        with open(COUNTRIES_FILE_PATH, 'r', encoding='utf-8') as f:
                            for line in f:
                                if en_text in line.upper():
                                    exists = True
                                    break
                    if exists:
                        self.show_message("تنبيه", f"الدولة {ar_text} مسجلة مسبقاً")
                        return
                    with open(COUNTRIES_FILE_PATH, 'a', encoding='utf-8') as f:
                        f.write(f"{ar_text} - {en_text}\n")
                    pop.dismiss()
                    self.show_message("✅ تم الحفظ", f"تمت إضافة دولة {ar_text} بنجاح")
                    ar_i.text = ""
                    en_i.text = ""
                except Exception as e:
                    self.show_message("خطأ", f"تعذر حفظ الملف: {str(e)}")
            else:
                self.show_message("تنبيه", "يرجى ملء جميع الحقول المطلوبة")
        
        btn_save.bind(on_press=save)
        btn_cancel.bind(on_release=pop.dismiss)
        close_btn.bind(on_release=pop.dismiss)
        pop.open()
    
    def set_importer(self, value, popup):
        if value:
            self.original_importer = value
            self.importer_btn.text = reshape_text_func(value)
        else:
            self.original_importer = ""
            self.importer_btn.text = reshape_text_func("اختيار الشركة")
        popup.dismiss()
    
    def set_origin(self, v, p):
        self.origin_var = v.upper() if v else ""
        self.origin_btn.text = v if v else reshape_text_func("اختيار بلد المنشأ")
        p.dismiss()
    
    def set_center(self, v, p):
        self.center_var = v
        self.center_btn.text = reshape_text_func(v) if v else reshape_text_func("اختيار المركز الجمركي")
        p.dismiss()
    
    def set_appraiser(self, value, popup):
        self.appraiser_var = value
        self.appraiser_btn.text = reshape_text_func(value) if value else reshape_text_func("اختيار المثمن")
        popup.dismiss()
    
    
    def generate_pdf_report(self, results, criteria):
        """تصدير النتائج إلى PDF"""
        if not results:
            self.show_message("تنبيه", "لا توجد نتائج لتصديرها")
            return False
        try:
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
            from reportlab.lib.pagesizes import landscape, A4
            from reportlab.lib import colors
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import mm
            
            if not os.path.exists(SAVE_DIR):
                os.makedirs(SAVE_DIR)
            
            from datetime import datetime
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            file_path = os.path.join(SAVE_DIR, f"تقرير_البحث_{timestamp}.pdf")
            
            def fully_reshape(text):
                if text is None:
                    return ""
                if not isinstance(text, str):
                    text = str(text)
                try:
                    reshaped = arabic_reshaper.reshape(text)
                    return get_display(reshaped)
                except:
                    return text

            try:
                if os.path.exists(ARABIC_FONT_PATH):
                    pdfmetrics.registerFont(TTFont('ArabicFont', ARABIC_FONT_PATH))
                    arabic_font = 'ArabicFont'
                else:
                    raise FileNotFoundError
            except:
                arabic_font = 'Helvetica'
    
            styles = getSampleStyleSheet()
            arabic_style = ParagraphStyle(
                name='Arabicfont',
                fontName=arabic_font,
                fontSize=8,
                alignment=2,
                leading=10,
                wordWrap='RTL',
                rightIndent=2,
                splitLongWords=True,
                parent=styles['Normal']
            )
            
            title_style = ParagraphStyle(
                name='TitleFont',
                fontName=arabic_font,
                fontSize=16,
                alignment=1,
                leading=20,
                textColor=colors.HexColor('#1A73E8'),
                parent=styles['Normal']
            )
            
            pdf_columns = [
                "المركز", "رقم البيان", "تاريخ البيان", "وصف البضاعه", 
                "الماركة", "سعر الطن", "سعر الوحدة السعرية", "القيمة بالاجنبي", 
                "العملة", "المنشأ", "عدد الوحدات السعرية", 
                "الباركود", "ر.ص", "البند التعريفي", "الفئة", 
                "الوزن الصافي", "الشركة", "المصفي"
            ]
            
            column_widths_ratios = {
                "المركز": 0.8, "رقم البيان": 1.0, "تاريخ البيان": 1.2,
                "وصف البضاعه": 3.0, "الماركة": 1.0, "سعر الطن": 0.9,
                "سعر الوحدة السعرية": 0.8, "القيمة بالاجنبي": 1.0,
                "العملة": 0.6, "المنشأ": 0.6, "عدد الوحدات السعرية": 1.0,
                "الباركود": 1.0, "ر.ص": 0.5,
                "البند التعريفي": 1.1, "الفئة": 0.5, "الوزن الصافي": 1.0,
                "الشركة": 1.2, "المصفي": 1.2,
            }
            
            doc = SimpleDocTemplate(
                file_path,
                pagesize=landscape(A4),
                rightMargin=5*mm,
                leftMargin=5*mm,
                topMargin=5*mm,
                bottomMargin=5*mm,
                title="تقرير البيانات الجمركية",
                author="نظام إدارة البيانات الجمركية"
            )
            
            story = []
            story.append(Paragraph(fully_reshape("تقرير نتائج البحث"), title_style))
            story.append(Spacer(1, 2*mm))
            
            date_text = f"تاريخ الإنشاء: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            story.append(Paragraph(fully_reshape(date_text), arabic_style))
            story.append(Spacer(1, 3*mm))
            
            if criteria:
                story.append(Paragraph(fully_reshape("معايير البحث:"), arabic_style))
                story.append(Spacer(1, 1*mm))
                for field, value in criteria.items():
                    story.append(Paragraph(fully_reshape(f"• {field}: {value}"), arabic_style))
                story.append(Spacer(1, 3*mm))
            
            count_text = f"عدد السجلات: {len(results)} سجل"
            story.append(Paragraph(fully_reshape(count_text), arabic_style))
            story.append(Spacer(1, 4*mm))
            
            page_width = doc.width
            total_ratio = sum([column_widths_ratios.get(col, 1.0) for col in pdf_columns])
            base_unit = page_width / total_ratio
            col_widths = [column_widths_ratios.get(col, 1.0) * base_unit for col in pdf_columns]
            col_widths.reverse()
            
            data = []
            reversed_columns = pdf_columns[::-1]
            header_row = [Paragraph(fully_reshape(h), arabic_style) for h in reversed_columns]
            data.append(header_row)
            
            for row_dict in results:
                row_data = []
                for col in reversed_columns:
                    value = row_dict.get(col, "-")
                    if value is None or str(value).strip() == "":
                        value = "-"
                    
                    if col == "سعر الوحدة السعرية":
                        try:
                            val_str = str(row_dict.get("القيمة بالاجنبي", "0")).replace(',', '').strip()
                            units_str = str(row_dict.get("عدد الوحدات السعرية", "1")).replace(',', '').strip()
                            val = float(val_str) if val_str else 0.0
                            units = float(units_str) if units_str and float(units_str) != 0 else 1.0
                            value = "{:,.2f}".format(val / units)
                        except (ValueError, ZeroDivisionError, TypeError):
                            value = "0.00"
                    
                    row_data.append(Paragraph(fully_reshape(str(value)), arabic_style))
                data.append(row_data)
            
            table = Table(data, colWidths=col_widths, repeatRows=1, hAlign='LEFT')
            
            table_style = TableStyle([
                ('TEXTDIRECTION', (0,0), (-1,-1), 'RTL'),
                ('ALIGN', (0,0), (-1,-1), 'RIGHT'),
                ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
                ('FONTNAME', (0,0), (-1,-1), arabic_font),
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#4285F4')),
                ('TEXTCOLOR', (0,0), (-1,0), colors.white),
                ('FONTSIZE', (0,0), (-1,0), 9),
                ('FONTSIZE', (0,1), (-1,-1), 7),
                ('GRID', (0,0), (-1,-1), 0.5, colors.black),
                ('LEFTPADDING', (0,0), (-1,-1), 2),
                ('RIGHTPADDING', (0,0), (-1,-1), 2),
                ('TOPPADDING', (0,0), (-1,-1), 2),
                ('BOTTOMPADDING', (0,0), (-1,-1), 2),
            ])
            
            for i in range(1, len(data)):
                if i % 2 == 0:
                    table_style.add('BACKGROUND', (0,i), (-1,i), colors.HexColor('#F5F5F5'))
            
            table.setStyle(table_style)
            story.append(table)
            
            doc.build(story)
            self.show_message("نجاح", f"تم إنشاء التقرير بنجاح\n{file_path}")
            return True
    
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.show_message("خطأ", f"فشل في إنشاء التقرير: {str(e)}")
            return False
    
    def show_details(self, row_dict):
        if not isinstance(row_dict, dict) or 'id' not in row_dict:
            self.show_message("خطأ", "لا يمكن عرض التفاصيل الكاملة")
            return
    
        try:
            conn = sqlite3.connect(DATABASE_PATH)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM users WHERE id = ?", (row_dict['id'],))
            full_row = cursor.fetchone()
            conn.close()
            if not full_row:
                self.show_message("خطأ", "لم يتم العثور على البيانات")
                return
            full_data = dict(full_row)
        except Exception as e:
            full_data = dict(row_dict) if not isinstance(row_dict, dict) else row_dict
    
        content = BoxLayout(orientation='vertical', padding=dp(8), spacing=dp(8))
    
        title_bar = BoxLayout(size_hint_y=None, height=dp(45), spacing=dp(5))
        with title_bar.canvas.before:
            Color(*PRIMARY_COLOR)
            Rectangle(pos=title_bar.pos, size=title_bar.size)
        title_label = Label(
            text=reshape_text_func("تفاصيل السجل"),
            font_name='ArabicFont', bold=True, color=[1,1,1,1], size_hint_x=0.8
        )
        close_btn = Button(text="✖", size_hint_x=0.1, background_color=[0.8,0,0,1], color=[1,1,1,1])
        title_bar.add_widget(Label(size_hint_x=0.1))
        title_bar.add_widget(title_label)
        title_bar.add_widget(close_btn)
        content.add_widget(title_bar)
    
        sc = ScrollView()
        table_grid = GridLayout(cols=2, spacing=dp(1), size_hint_y=None, padding=dp(4))
        table_grid.bind(minimum_height=table_grid.setter('height'))
    
        try:
            conn = sqlite3.connect(DATABASE_PATH)
            cursor = conn.cursor()
            cursor.execute("PRAGMA table_info(users)")
            columns_info = cursor.fetchall()
            db_columns_order = [col[1] for col in columns_info]
            conn.close()
        except Exception as e:
            db_columns_order = list(full_data.keys())
    
        for key in db_columns_order:
            if key not in full_data:
                continue
            value = full_data[key]
            if value is None or str(value).strip() == "":
                value = "-"
            if key in ["سعر الوحدة السعرية", "سعر الطن", "القيمة بالاجنبي"]:
                try:
                    num_val = float(value) if value else 0
                    value = "{:,.2f}".format(num_val)
                except:
                    pass
    
            if key == "وصف البضاعه":
                row_height = dp(100)
                multiline = True
            else:
                row_height = dp(48)
                multiline = False
    
            lbl_field = Label(
                text=reshape_text_func(str(key)),
                font_name='ArabicFont', bold=True,
                color=PRIMARY_COLOR,
                size_hint_x=0.35, size_hint_y=None, height=row_height,
                halign='right', valign='middle',
                text_size=(None, None)
            )
            txt_value = TextInput(
                text=reshape_text_func(str(value)),
                font_name='ArabicFont',
                readonly=True,
                halign='right',
                size_hint_x=0.65,
                size_hint_y=None,
                height=row_height,
                background_color=[1, 1, 1, 1],
                foreground_color=[0, 0, 0, 1],
                cursor_color=[0, 0, 0, 1],
                disabled_foreground_color=[0, 0, 0, 1],
                padding=[dp(8), dp(12), dp(8), dp(12)],
                multiline=multiline
            )
            with lbl_field.canvas.after:
                Color(0.85, 0.85, 0.85, 1)
                Line(points=[lbl_field.x, lbl_field.y, lbl_field.x + lbl_field.width, lbl_field.y], width=1)
            with txt_value.canvas.after:
                Color(0.85, 0.85, 0.85, 1)
                Line(points=[txt_value.x, txt_value.y, txt_value.x + txt_value.width, txt_value.y], width=1)
    
            table_grid.add_widget(lbl_field)
            table_grid.add_widget(txt_value)
    
        def update_bg_rects(inst, *args):
            for child in table_grid.children:
                if hasattr(child, 'canvas'):
                    for instr in child.canvas.before.children:
                        if isinstance(instr, Rectangle):
                            instr.pos = child.pos
                            instr.size = child.size
        table_grid.bind(pos=update_bg_rects, size=update_bg_rects)
    
        sc.add_widget(table_grid)
        content.add_widget(sc)
    
        btn_close = Button(
            text=reshape_text_func("رجوع"), font_name='ArabicFont',
            size_hint_y=None, height=dp(50),
            background_color=PRIMARY_COLOR, background_normal=''
        )
        content.add_widget(btn_close)
    
        pop = Popup(title='', content=content, size_hint=(0.95, 0.9),
                    background_color=[1,1,1,1], background='')
        btn_close.bind(on_release=pop.dismiss)
        close_btn.bind(on_release=pop.dismiss)
        pop.open()
    
    def process_row_data(self, row):
        processed = {}
        if isinstance(row, sqlite3.Row):
            row_dict = {key: row[key] for key in row.keys()}
        else:
            row_dict = dict(row)
        for col in DISPLAY_COLUMNS:
            if col == "تفاصيل":
                continue
            elif col == "سعر الوحدة السعرية":
                try:
                    val_str = str(row_dict.get("القيمة بالاجنبي", "0")).replace(',', '').strip()
                    units_str = str(row_dict.get("عدد الوحدات السعرية", "1")).replace(',', '').strip()
                    value = float(val_str) if val_str else 0.0
                    units = float(units_str) if units_str and float(units_str) != 0 else 1.0
                    processed[col] = "{:,.2f}".format(value / units)
                except (ValueError, ZeroDivisionError, TypeError):
                    processed[col] = "0.00"
            else:
                processed[col] = row_dict.get(col, "")
        return processed
    
    def show_message(self, title, msg):
        content = BoxLayout(orientation='vertical', padding=dp(10), spacing=dp(10))
        content.add_widget(Label(text=reshape_text_func(msg), font_name='ArabicFont'))
        btn = Button(text=reshape_text_func("موافق"), font_name='ArabicFont', size_hint_y=None, height=dp(50))
        content.add_widget(btn)
        pop = Popup(title=reshape_text_func(title), title_font='ArabicFont', content=content, size_hint=(0.8, 0.3))
        btn.bind(on_release=pop.dismiss)
        pop.open()


def create_search_widget(back_callback=None):
    search_app = SearchApp()
    widget = search_app.build()
    return widget


if __name__ == '__main__':
    SearchApp().run()