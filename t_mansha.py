import arabic_reshaper
from bidi.algorithm import get_display
import os
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.scrollview import ScrollView
from kivy.uix.gridlayout import GridLayout
from kivy.uix.popup import Popup
from kivy.core.text import LabelBase
from kivy.graphics import Color, Rectangle, Line
from kivy.metrics import dp
from kivy.core.window import Window

# إعدادات النافذة
Window.clearcolor = (0.95, 0.95, 0.95, 1)

# مسار الخط العربي
ARABIC_FONT_PATH = "/storage/emulated/0/Bas/Fonts/arial/arfonts-arial.ttf"

# محاولة تسجيل الخط العربي
try:
    LabelBase.register(name='ArabicFont', fn_regular=ARABIC_FONT_PATH)
    print(f"✅ تم تسجيل الخط العربي: {ARABIC_FONT_PATH}")
except Exception as e:
    print(f"⚠️ تعذر تحميل الخط العربي: {e}")
    # استخدام خط افتراضي إذا فشل تحميل الخط العربي
    ARABIC_FONT_PATH = None

# ألوان التطبيق
COLORS = {
    'primary': (0.2, 0.6, 0.8, 1),
    'secondary': (0.3, 0.7, 0.9, 1),
    'success': (0.2, 0.8, 0.4, 1),
    'danger': (0.9, 0.3, 0.3, 1),
    'light': (0.96, 0.96, 0.96, 1),
    'dark': (0.2, 0.2, 0.2, 1),
    'warning': (1, 0.8, 0.2, 1),
    'info': (0.4, 0.7, 1, 1),
    'background': (0.95, 0.95, 0.95, 1)
}

class StyledTextInput(TextInput):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ''
        self.background_active = ''
        self.background_color = (1, 1, 1, 1)
        self.font_name = 'ArabicFont'
        self.multiline = False
        self.padding = [dp(10), dp(10)]
        self.size_hint = (1, None)
        self.height = dp(45)
        
        with self.canvas.before:
            Color(*COLORS['primary'])
            self.rect = Rectangle(pos=self.pos, size=self.size)
        
        self.bind(pos=self.update_rect, size=self.update_rect)
    
    def update_rect(self, *args):
        self.rect.pos = (self.pos[0], self.pos[1] - dp(1))
        self.rect.size = (self.size[0], dp(2))

class StyledButton(Button):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ''
        self.background_color = COLORS['primary']
        self.color = (1, 1, 1, 1)
        self.font_name = 'ArabicFont'
        self.size_hint = (1, None)
        self.height = dp(45)
        self.bold = True

class CountryItem(BoxLayout):
    def __init__(self, country_data, index, main_app, **kwargs):
        super().__init__(**kwargs)
        self.country_data = country_data
        self.index = index
        self.main_app = main_app
        self.orientation = 'horizontal'
        self.size_hint_y = None
        self.height = dp(60)
        self.spacing = dp(10)
        self.padding = [dp(10), dp(5)]
        
        # إضافة خلفية للعنصر
        with self.canvas.before:
            Color(1, 1, 1, 1)
            self.rect = Rectangle(pos=self.pos, size=self.size)
            Color(0.9, 0.9, 0.9, 1)
            Line(rectangle=(self.x, self.y, self.width, self.height), width=1)
        
        self.bind(pos=self.update_rect, size=self.update_rect)
        
        # نص الدولة
        country_text = ', '.join([str(item) for item in country_data])
        country_label = Label(
            text=self.reshape_text(country_text),
            font_name='ArabicFont',
            font_size=dp(16),
            color=COLORS['dark'],
            size_hint_x=0.7,
            halign='right',
            text_size=(None, None)
        )
        
        # أزرار التعديل والحذف
        buttons_layout = BoxLayout(orientation='horizontal', size_hint_x=0.3, spacing=dp(5))
        
        edit_btn = Button(
            text=self.reshape_text('تعديل'),
            size_hint_x=0.5,
            background_color=COLORS['warning'],
            background_normal='',
            font_name='ArabicFont',
            font_size=dp(14)
        )
        edit_btn.bind(on_press=self.edit_country)
        
        delete_btn = Button(
            text=self.reshape_text('حذف'),
            size_hint_x=0.5,
            background_color=COLORS['danger'],
            background_normal='',
            font_name='ArabicFont',
            font_size=dp(14)
        )
        delete_btn.bind(on_press=self.delete_country)
        
        buttons_layout.add_widget(edit_btn)
        buttons_layout.add_widget(delete_btn)
        
        self.add_widget(country_label)
        self.add_widget(buttons_layout)
    
    def update_rect(self, *args):
        self.rect.pos = self.pos
        self.rect.size = self.size
    
    def reshape_text(self, text):
        if text is None:
            return ""
        if isinstance(text, str):
            reshaped_text = arabic_reshaper.reshape(text)
            return get_display(reshaped_text)
        return str(text)
    
    def edit_country(self, instance):
        self.main_app.show_edit_popup(self.index, self.country_data)
    
    def delete_country(self, instance):
        self.main_app.delete_country(self.index)

class CountriesWidget(BoxLayout):
    """Widget لإدارة الدول للاستخدام في الشاشات الأخرى"""
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.orientation = 'vertical'
        self.padding = dp(15)
        self.spacing = dp(15)
        self.countries_file_path = '/storage/emulated/0/Bas/countries.txt'
        self.countries = []
        self.go_back_callback = None
        
        self.build_ui()
        self.load_countries()
    
    def build_ui(self):
        """بناء واجهة المستخدم"""
        # تنظيف الـ widgets الحالية
        self.clear_widgets()
        
        # إضافة خلفية
        with self.canvas.before:
            Color(*COLORS['background'])
            self.rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self.update_rect, size=self.update_rect)
        
        # شريط العودة والأعلى
        top_bar = BoxLayout(orientation='horizontal', size_hint=(1, None), height=dp(50), spacing=dp(10))
        
        # زر العودة إلى الرئيسية
        back_button = StyledButton(
            text=self.reshape_text('← العودة للقائمة الرئيسية'),
            size_hint=(0.4, 1)
        )
        back_button.background_color = COLORS['warning']
        back_button.bind(on_press=self.go_back)
        top_bar.add_widget(back_button)
        
        # عنوان التطبيق
        title_label = Label(
            text=self.reshape_text('إدارة الدول والمنشأ'),
            font_name='ArabicFont',
            font_size=dp(20),
            color=COLORS['dark'],
            size_hint=(0.6, 1),
            bold=True
        )
        top_bar.add_widget(title_label)
        
        self.add_widget(top_bar)
        
        # إضافة فاصل
        self.add_widget(self.create_separator())
        
        # زر إضافة جديد
        add_button = StyledButton(
            text=self.reshape_text('➕ إضافة دولة جديدة'),
            background_color=COLORS['success']
        )
        add_button.bind(on_press=self.show_add_popup)
        self.add_widget(add_button)
        
        # منطقة عرض الدول
        self.countries_layout = GridLayout(
            cols=1, 
            spacing=dp(10), 
            size_hint_y=None, 
            padding=[dp(5), dp(5), dp(5), dp(5)]
        )
        self.countries_layout.bind(minimum_height=self.countries_layout.setter('height'))

        self.scroll_view = ScrollView(
            size_hint=(1, 1), 
            bar_width=dp(10), 
            bar_color=COLORS['primary'],
            scroll_type=['bars', 'content']
        )
        self.scroll_view.add_widget(self.countries_layout)
        self.add_widget(self.scroll_view)
    
    def update_rect(self, instance, value):
        instance.rect.pos = instance.pos
        instance.rect.size = instance.size
    
    def create_separator(self, thickness=1, color=None):
        if color is None:
            color = COLORS['primary']
        separator = BoxLayout(size_hint_y=None, height=dp(thickness))
        with separator.canvas:
            Color(*color)
            Line(points=[separator.x, separator.y, separator.x + separator.width, separator.y], width=thickness)
        return separator
    
    def reshape_text(self, text):
        if text is None:
            return ""
        if isinstance(text, str):
            reshaped_text = arabic_reshaper.reshape(text)
            return get_display(reshaped_text)
        return str(text)
    
    def set_back_callback(self, callback):
        """تعيين دالة العودة"""
        self.go_back_callback = callback
    
    def go_back(self, instance):
        """العودة إلى الشاشة الرئيسية"""
        if self.go_back_callback:
            self.go_back_callback()
    
    def load_countries(self):
        """تحميل قائمة الدول من الملف"""
        try:
            if os.path.exists(self.countries_file_path):
                with open(self.countries_file_path, 'r', encoding='utf-8') as file:
                    self.countries = [line.strip().split(',') for line in file.readlines()]
            else:
                self.countries = []
                # إنشاء ملف مثال إذا لم يكن موجوداً
                with open(self.countries_file_path, 'w', encoding='utf-8') as file:
                    file.write("مصر,EG\n")
                    file.write("السعودية,SA\n")
                    file.write("الإمارات,AE\n")
                self.countries = [["مصر", "EG"], ["السعودية", "SA"], ["الإمارات", "AE"]]
            
            self.display_countries()
            
        except Exception as e:
            self.show_popup("خطأ", f"تعذر تحميل البيانات: {str(e)}")
    
    def display_countries(self):
        """عرض الدول في الواجهة"""
        self.countries_layout.clear_widgets()
        
        if not self.countries:
            no_data_label = Label(
                text=self.reshape_text('لا توجد بيانات'),
                font_name='ArabicFont',
                color=COLORS['dark'],
                size_hint_y=None,
                height=dp(50),
                font_size=dp(18)
            )
            self.countries_layout.add_widget(no_data_label)
            return
        
        for index, country_data in enumerate(self.countries):
            country_item = CountryItem(country_data, index, self)
            self.countries_layout.add_widget(country_item)
    
    def show_add_popup(self, instance):
        """عرض نافذة إضافة دولة جديدة"""
        content = BoxLayout(orientation='vertical', spacing=dp(15), padding=dp(20))
        
        # حقل إدخال البيانات
        input_field = StyledTextInput(
            hint_text=self.reshape_text('أدخل البيانات (مفصولة بفاصلة)'),
            size_hint=(1, None),
            height=dp(45)
        )
        
        buttons_layout = BoxLayout(orientation='horizontal', spacing=dp(10), size_hint=(1, None), height=dp(45))
        
        # زر الإضافة
        add_btn = Button(
            text=self.reshape_text('إضافة'),
            background_color=COLORS['success'],
            background_normal='',
            font_name='ArabicFont'
        )
        
        # زر الإلغاء
        cancel_btn = Button(
            text=self.reshape_text('إلغاء'),
            background_color=COLORS['danger'],
            background_normal='',
            font_name='ArabicFont'
        )
        
        def add_country(btn_instance):
            data = input_field.text.strip()
            if data:
                country_data = [item.strip() for item in data.split(',')]
                self.countries.append(country_data)
                self.save_countries()
                self.display_countries()
                popup.dismiss()
            else:
                self.show_popup("تحذير", "يرجى إدخال البيانات")
        
        add_btn.bind(on_press=add_country)
        cancel_btn.bind(on_press=lambda x: popup.dismiss())
        
        buttons_layout.add_widget(add_btn)
        buttons_layout.add_widget(cancel_btn)
        
        content.add_widget(input_field)
        content.add_widget(buttons_layout)
        
        popup = Popup(
            title=self.reshape_text('إضافة دولة جديدة'),
            content=content,
            size_hint=(0.8, 0.4),
            background_color=(1, 1, 1, 1)
        )
        popup.open()
    
    def show_edit_popup(self, index, current_data):
        """عرض نافذة تعديل البيانات"""
        content = BoxLayout(orientation='vertical', spacing=dp(15), padding=dp(20))
        
        # حقل إدخال البيانات
        input_field = StyledTextInput(
            text=', '.join(current_data),
            size_hint=(1, None),
            height=dp(45)
        )
        
        buttons_layout = BoxLayout(orientation='horizontal', spacing=dp(10), size_hint=(1, None), height=dp(45))
        
        # زر الحفظ
        save_btn = Button(
            text=self.reshape_text('حفظ'),
            background_color=COLORS['success'],
            background_normal='',
            font_name='ArabicFont'
        )
        
        # زر الإلغاء
        cancel_btn = Button(
            text=self.reshape_text('إلغاء'),
            background_color=COLORS['danger'],
            background_normal='',
            font_name='ArabicFont'
        )
        
        def save_changes(btn_instance):
            data = input_field.text.strip()
            if data:
                country_data = [item.strip() for item in data.split(',')]
                self.countries[index] = country_data
                self.save_countries()
                self.display_countries()
                popup.dismiss()
            else:
                self.show_popup("تحذير", "يرجى إدخال البيانات")
        
        save_btn.bind(on_press=save_changes)
        cancel_btn.bind(on_press=lambda x: popup.dismiss())
        
        buttons_layout.add_widget(save_btn)
        buttons_layout.add_widget(cancel_btn)
        
        content.add_widget(input_field)
        content.add_widget(buttons_layout)
        
        popup = Popup(
            title=self.reshape_text('تعديل البيانات'),
            content=content,
            size_hint=(0.8, 0.4),
            background_color=(1, 1, 1, 1)
        )
        popup.open()
    
    def delete_country(self, index):
        """حذف دولة مع التأكيد"""
        def confirm_delete(btn_instance):
            if 0 <= index < len(self.countries):
                del self.countries[index]
                self.save_countries()
                self.display_countries()
            popup.dismiss()
        
        content = BoxLayout(orientation='vertical', spacing=dp(15), padding=dp(20))
        
        message = Label(
            text=self.reshape_text('هل أنت متأكد من حذف هذا السجل؟'),
            font_name='ArabicFont',
            font_size=dp(18)
        )
        
        buttons_layout = BoxLayout(orientation='horizontal', spacing=dp(10), size_hint=(1, None), height=dp(45))
        
        yes_btn = Button(
            text=self.reshape_text('نعم'),
            background_color=COLORS['danger'],
            background_normal='',
            font_name='ArabicFont'
        )
        
        no_btn = Button(
            text=self.reshape_text('لا'),
            background_color=COLORS['primary'],
            background_normal='',
            font_name='ArabicFont'
        )
        
        yes_btn.bind(on_press=confirm_delete)
        no_btn.bind(on_press=lambda x: popup.dismiss())
        
        buttons_layout.add_widget(yes_btn)
        buttons_layout.add_widget(no_btn)
        
        content.add_widget(message)
        content.add_widget(buttons_layout)
        
        popup = Popup(
            title=self.reshape_text('تأكيد الحذف'),
            content=content,
            size_hint=(0.7, 0.3),
            background_color=(1, 1, 1, 1)
        )
        popup.open()
    
    def save_countries(self):
        """حفظ البيانات إلى الملف"""
        try:
            with open(self.countries_file_path, 'w', encoding='utf-8') as file:
                for country in self.countries:
                    file.write(','.join(country) + '\n')
        except Exception as e:
            self.show_popup("خطأ", f"تعذر حفظ البيانات: {str(e)}")
    
    def show_popup(self, title, message):
        """عرض نافذة منبثقة للرسائل"""
        content = BoxLayout(orientation='vertical', spacing=dp(15), padding=dp(20))
        
        message_label = Label(
            text=self.reshape_text(message),
            font_name='ArabicFont',
            font_size=dp(16)
        )
        
        ok_btn = Button(
            text=self.reshape_text('موافق'),
            background_color=COLORS['primary'],
            background_normal='',
            font_name='ArabicFont',
            size_hint=(1, None),
            height=dp(40)
        )
        
        content.add_widget(message_label)
        content.add_widget(ok_btn)
        
        popup = Popup(
            title=self.reshape_text(title),
            content=content,
            size_hint=(0.7, 0.3)
        )
        ok_btn.bind(on_press=popup.dismiss)
        popup.open()

# دالة لإنشاء الـ Widget للاستخدام من التطبيق الرئيسي
def create_countries_widget():
    """إنشاء واجهة إدارة الدول للاستخدام من التطبيق الرئيسي"""
    return CountriesWidget()

# للتشغيل المستقل
if __name__ == '__main__':
    from kivy.base import runTouchApp
    widget = CountriesWidget()
    runTouchApp(widget)