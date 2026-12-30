import os
import sqlite3

from kivy.core.text import LabelBase
from kivy.core.window import Window
from kivy.graphics import Color, Line, Rectangle
from kivy.metrics import dp
from kivy.resources import resource_find
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.utils import platform

import arabic_reshaper
from bidi.algorithm import get_display

# إعدادات النافذة
Window.clearcolor = (0.95, 0.95, 0.95, 1)

FONT_LOADED = False
FONT_NAME = 'Roboto'


def register_arabic_font_safe():
    global FONT_LOADED

    if 'ArabicFont' in LabelBase._fonts:
        FONT_LOADED = True
        return 'ArabicFont'

    candidates = [
        resource_find('fonts/Amiri-Bold.ttf'),
        resource_find('fonts/Amiri-Regular.ttf'),
    ]

    # مسارات نظام Android
    if platform == 'android':
        candidates += [
            '/system/fonts/NotoNaskhArabic-Regular.ttf',
            '/system/fonts/DroidNaskh-Regular.ttf',
            '/system/fonts/NotoSansArabic-Regular.ttf',
        ]
    else:
        candidates += [
            '/usr/share/fonts/truetype/amiri/Amiri-Regular.ttf',
            '/usr/share/fonts/noto/NotoNaskhArabic-Regular.ttf',
        ]

    for p in candidates:
        if p and os.path.isfile(p):
            try:
                LabelBase.register(name='ArabicFont', fn_regular=p)
                FONT_LOADED = True
                return 'ArabicFont'
            except Exception as e:
                print(f"فشل تحميل الخط {p}: {e}")

    print("⚠️ لم يتم العثور على خط عربي - سيتم استخدام Roboto")
    return 'Roboto'


FONT_NAME = register_arabic_font_safe()


def get_font_name():
    """الحصول على اسم الخط"""
    return FONT_NAME if FONT_LOADED else None


COLORS = {
    'primary': (0.2, 0.6, 0.8, 1),
    'secondary': (0.3, 0.7, 0.9, 1),
    'success': (0.2, 0.8, 0.4, 1),
    'danger': (0.9, 0.3, 0.3, 1),
    'light': (0.96, 0.96, 0.96, 1),
    'dark': (0.2, 0.2, 0.2, 1),
    'warning': (1, 0.8, 0.2, 1),
    'info': (0.4, 0.7, 1, 1),
    'background': (0.95, 0.95, 0.95, 1),
    'card_bg': (1, 1, 1, 1),
    'border': (0.8, 0.8, 0.8, 1),
}


def arabic_text(text):
    """تحويل النص العربي للتظهر بشكل صحيح"""
    try:
        s = str(text)
        if s.isdigit():
            return s
        reshaped = arabic_reshaper.reshape(s)
        return get_display(reshaped)
    except Exception:
        return str(text)

class StyledButton(Button):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ''
        self.background_color = COLORS['primary']
        self.color = (1, 1, 1, 1)
        self.font_name = get_font_name()
        self.size_hint = (1, None)
        self.height = dp(50)
        self.bold = True
        self.font_size = dp(18)

class ColumnInfoCard(BoxLayout):
    def __init__(self, index, name, data_type, **kwargs):
        super().__init__(**kwargs)
        self.orientation = 'horizontal'
        self.size_hint_y = None
        self.height = dp(60)
        self.padding = [dp(10), dp(5)]
        self.spacing = dp(10)
        
        # خلفية البطاقة
        with self.canvas.before:
            Color(*COLORS['card_bg'])
            self.rect = Rectangle(pos=self.pos, size=self.size)
            Color(*COLORS['border'])
            self.border = Line(rectangle=(self.pos[0], self.pos[1], self.size[0], self.size[1]), width=1)
        
        self.bind(pos=self.update_graphics, size=self.update_graphics)
        
        # رقم العمود
        index_label = Label(
            text=str(index),
            font_name=get_font_name(),
            color=COLORS['primary'],
            size_hint_x=0.15,
            bold=True,
            font_size=dp(16)
        )
        
        # اسم العمود
        name_label = Label(
            text=arabic_text(name),
            font_name=get_font_name(),
            color=COLORS['dark'],
            size_hint_x=0.55,
            halign='right',
            font_size=dp(16)
        )
        
        # نوع البيانات
        type_label = Label(
            text=arabic_text(data_type),
            font_name=get_font_name(),
            color=COLORS['info'],
            size_hint_x=0.3,
            font_size=dp(14)
        )
        
        self.add_widget(type_label)
        self.add_widget(name_label)
        self.add_widget(index_label)
    
    def update_graphics(self, *args):
        self.rect.pos = self.pos
        self.rect.size = self.size
        self.border.rectangle = (self.pos[0], self.pos[1], self.size[0], self.size[1])

class DatabaseColumnsWidget(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.orientation = 'vertical'
        self.padding = dp(15)
        self.spacing = dp(15)
        self.db_path = '/storage/emulated/0/Bas/costoms.db'
        self.go_back_callback = None
        self.search_term = ""  # إضافة دعم البحث
        
        self.build_ui()
        self.load_columns()
    
    def set_back_callback(self, callback):
        """تعيين دالة العودة للتكامل مع النظام الرئيسي"""
        self.go_back_callback = callback
    
    def set_search_term(self, search_term):
        """تعيين مصطلح البحث من الشاشة الرئيسية"""
        self.search_term = search_term
        # يمكنك استخدام search_term لتصفية البيانات إذا لزم الأمر
        if search_term:
            print(f"بحث عن: {search_term}")
    
    def go_back(self, instance):
        """العودة إلى الشاشة الرئيسية"""
        if self.go_back_callback:
            self.go_back_callback()
        else:
            # إذا لم يتم تعيين callback، نستخدم النظام الافتراضي
            from kivy.app import App
            app = App.get_running_app()
            if hasattr(app, 'root') and hasattr(app.root, 'current'):
                app.root.current = 'main'
    
    def build_ui(self):
        """بناء واجهة المستخدم"""
        # تنظيف الـ widgets الحالية
        self.clear_widgets()
        
        # خلفية التطبيق
        with self.canvas.before:
            Color(*COLORS['background'])
            self.rect = Rectangle(pos=self.pos, size=self.size)
        
        self.bind(pos=self.update_rect, size=self.update_rect)
        
        # شريط العودة والأعلى
        top_bar = BoxLayout(orientation='horizontal', size_hint=(1, None), height=dp(60), spacing=dp(10))
        
        # زر العودة
        back_button = StyledButton(
            text=arabic_text('← العودة للقائمة الرئيسية'),
            size_hint=(0.3, 1)
        )
        back_button.background_color = COLORS['warning']
        back_button.bind(on_press=self.go_back)
        top_bar.add_widget(back_button)
        
        # عنوان التطبيق
        title_label = Label(
            text=arabic_text('أعمدة قاعدة البيانات'),
            font_name=get_font_name(),
            font_size=dp(22),
            color=COLORS['dark'],
            size_hint=(0.7, 1),
            bold=True
        )
        top_bar.add_widget(title_label)
        
        self.add_widget(top_bar)
        
        # معلومات قاعدة البيانات
        info_layout = BoxLayout(orientation='horizontal', size_hint=(1, None), height=dp(40))
        
        db_info = Label(
            text=arabic_text(f'قاعدة البيانات: costoms.db - جدول: users'),
            font_name=get_font_name(),
            font_size=dp(16),
            color=COLORS['info'],
            size_hint=(1, 1)
        )
        info_layout.add_widget(db_info)
        
        self.add_widget(info_layout)
        
        # رأس الأعمدة
        header_layout = BoxLayout(orientation='horizontal', size_hint=(1, None), height=dp(40))
        header_layout.padding = [dp(10), dp(5)]
        
        with header_layout.canvas.before:
            Color(*COLORS['primary'])
            header_layout.rect = Rectangle(pos=header_layout.pos, size=header_layout.size)
        
        header_layout.bind(pos=self.update_header_rect, size=self.update_header_rect)
        
        header_type = Label(
            text=arabic_text('نوع العمود'),
            font_name=get_font_name(),
            color=(1, 1, 1, 1),
            size_hint_x=0.3,
            bold=True,
            font_size=dp(16)
        )
        
        header_name = Label(
            text=arabic_text('اسم العمود'),
            font_name=get_font_name(),
            color=(1, 1, 1, 1),
            size_hint_x=0.55,
            halign='right',
            bold=True,
            font_size=dp(16)
        )
        
        header_index = Label(
            text=arabic_text('الرقم'),
            font_name=get_font_name(),
            color=(1, 1, 1, 1),
            size_hint_x=0.15,
            bold=True,
            font_size=dp(16)
        )
        
        header_layout.add_widget(header_type)
        header_layout.add_widget(header_name)
        header_layout.add_widget(header_index)
        
        self.add_widget(header_layout)
        
        # منطقة عرض الأعمدة
        self.columns_layout = GridLayout(
            cols=1, 
            spacing=dp(5), 
            size_hint_y=None, 
            padding=[dp(5), dp(5), dp(5), dp(5)]
        )
        self.columns_layout.bind(minimum_height=self.columns_layout.setter('height'))

        self.scroll_view = ScrollView(
            size_hint=(1, 1), 
            bar_width=dp(10), 
            bar_color=COLORS['primary'],
            scroll_type=['bars', 'content']
        )
        self.scroll_view.add_widget(self.columns_layout)
        self.add_widget(self.scroll_view)
        
        # زر التحديث
        refresh_button = StyledButton(
            text=arabic_text('🔄 تحديث البيانات'),
            size_hint=(1, None),
            height=dp(50)
        )
        refresh_button.background_color = COLORS['success']
        refresh_button.bind(on_press=self.load_columns)
        self.add_widget(refresh_button)
    
    def update_rect(self, instance, value):
        instance.rect.pos = instance.pos
        instance.rect.size = instance.size
    
    def update_header_rect(self, instance, value):
        instance.rect.pos = instance.pos
        instance.rect.size = instance.size
    
    def go_back(self, instance):
        """العودة إلى الشاشة الرئيسية"""
        if self.go_back_callback:
            self.go_back_callback()
    
    def load_columns(self, instance=None):
        """تحميل وعرض أعمدة قاعدة البيانات"""
        self.columns_layout.clear_widgets()
        
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # الحصول على معلومات الأعمدة
            cursor.execute("PRAGMA table_info(users)")
            columns = cursor.fetchall()
            
            # عرض عدد الأعمدة
            count_label = Label(
                text=arabic_text(f'عدد الأعمدة: {len(columns)}'),
                font_name=get_font_name(),
                color=COLORS['success'],
                size_hint_y=None,
                height=dp(40),
                font_size=dp(18),
                bold=True
            )
            self.columns_layout.add_widget(count_label)
            
            if not columns:
                no_data_label = Label(
                    text=arabic_text('لا توجد أعمدة في الجدول'),
                    font_name=get_font_name(),
                    color=COLORS['danger'],
                    size_hint_y=None,
                    height=dp(40),
                    font_size=dp(16)
                )
                self.columns_layout.add_widget(no_data_label)
            else:
                for index, column_info in enumerate(columns, 1):
                    # column_info يحتوي على: (cid, name, type, notnull, default_value, pk)
                    column_id = column_info[0]        # رقم العمود
                    column_name = column_info[1]      # اسم العمود
                    column_type = column_info[2]      # نوع العمود
                    
                    # إنشاء بطاقة عرض العمود
                    column_card = ColumnInfoCard(
                        index=column_id,
                        name=column_name,
                        data_type=column_type
                    )
                    self.columns_layout.add_widget(column_card)
            
            conn.close()
            
        except sqlite3.Error as e:
            error_label = Label(
                text=arabic_text(f'خطأ في قاعدة البيانات: {str(e)}'),
                font_name=get_font_name(),
                color=COLORS['danger'],
                size_hint_y=None,
                height=dp(60),
                font_size=dp(16)
            )
            self.columns_layout.add_widget(error_label)
        
        except Exception as e:
            error_label = Label(
                text=arabic_text(f'حدث خطأ: {str(e)}'),
                font_name=get_font_name(),
                color=COLORS['danger'],
                size_hint_y=None,
                height=dp(60),
                font_size=dp(16)
            )
            self.columns_layout.add_widget(error_label)

# دالة لإنشاء الـ Widget للاستخدام من التطبيق الرئيسي
def create_columns_widget():
    """إنشاء واجهة عرض الأعمدة للتطبيق الرئيسي"""
    # إنشاء واجهة DatabaseColumnsWidget
    columns_widget = DatabaseColumnsWidget()
    
    # إضافة دالة للعودة للشاشة الرئيسية
    def set_back_callback(callback):
        columns_widget.go_back_callback = callback
    
    # إضافة خاصية set_back_callback للـ widget
    columns_widget.set_back_callback = set_back_callback
    
    return columns_widget

# دالة إضافية للتكامل مع النظام الرئيسي
def create_search_widget():
    """دالة بديلة للتكامل مع النظام - تستخدم نفس الواجهة"""
    return create_columns_widget()

# للتشغيل المستقل
if __name__ == '__main__':
    from kivy.base import runTouchApp
    widget = DatabaseColumnsWidget()
    runTouchApp(widget)