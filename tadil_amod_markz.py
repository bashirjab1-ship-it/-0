from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.popup import Popup
from kivy.core.text import LabelBase
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle, Line, RoundedRectangle
import sqlite3
import os
from kivy.lang import Builder
import arabic_reshaper
from bidi.algorithm import get_display

# تعيين خلفية النافذة غير شفافة
Window.clearcolor = (0.95, 0.95, 0.95, 1)  # خلفية رمادية فاتحة غير شفافة

# تأكد من صحة مسار الخط العربي
from kivy.resources import resource_find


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

# دالة معالجة النص العربي مع تحسينات
def arabic_text(text):
    try:
        reshaped_text = arabic_reshaper.reshape(text)
        bidi_text = get_display(reshaped_text)
        return bidi_text
    except Exception as e:
        print(f"خطأ في معالجة النص العربي: {e}")
        return text

Builder.load_string('''
<RTLLabel@Label>:
    font_name: 'ArabicFont'
    halign: 'right'
    text_size: self.size
    padding_x: 40
    font_size: 40
    color: 0, 0, 0, 1  # نص أسود غير شفاف

<FixedRTLTextInput@TextInput>:
    font_name: 'ArabicFont'
    halign: 'right'
    multiline: False
    padding: [30, (self.height - self.line_height)/2]
    size_hint_y: None
    height: 100
    background_color: 1, 1, 1, 1  # خلفية بيضاء غير شفافة
    foreground_color: 0, 0, 0, 1  # نص أسود
    font_size: 30
    write_tab: False
    base_direction: 'rtl'
    text_validate_unfocus: False
    background_normal: ''  # إزالة الخلفية الافتراضية
    background_active: ''   # إزالة الخلفية عند التفعيل
    
    canvas.before:
        Color:
            rgba: 1, 1, 1, 1  # خلفية بيضاء غير شفافة
        Rectangle:
            pos: self.pos
            size: self.size
        Color:
            rgba: 0.7, 0.7, 0.7, 1  # لون حدود الحقل
        Line:
            width: 1
            rectangle: (self.x, self.y, self.width, self.height)

<ActionButton@Button>:
    font_name: 'ArabicFont'
    size_hint_y: None
    height: 90
    font_size: 30
    background_color: 0.26, 0.65, 0.29, 1  # خلفية خضراء غير شفافة
    color: 1, 1, 1, 1  # نص أبيض
    bold: True
    background_normal: ''  # إزالة الخلفية الافتراضية الشفافة
    
    canvas.before:
        Color:
            rgba: self.background_color
        RoundedRectangle:
            size: self.size
            pos: self.pos
            radius: [10,]

<MainUI>:
    orientation: 'vertical'
    padding: [30, 30]
    spacing: 15
    
    canvas.before:
        Color:
            rgba: 0.95, 0.95, 0.95, 1  # خلفية رئيسية غير شفافة
        Rectangle:
            pos: self.pos
            size: self.size

    BoxLayout:
        orientation: 'vertical'
        size_hint_y: None
        height: self.minimum_height
        spacing: 20
        padding: [0, 0, 0, 30]

        canvas.before:
            Color:
                rgba: 1, 1, 1, 1  # خلفية بيضاء غير شفافة للمحتوى
            Rectangle:
                pos: self.pos
                size: self.size

        RTLLabel:
            text: root.arabic('أداة البحث والاستبدال')
            font_size: 26
            size_hint_y: None
            height: 60
            color: 0, 0, 0, 1  # نص أسود
            bold: True

        RTLLabel:
            text: root.arabic('الكلمة المراد البحث عنها:')
            size_hint_y: None
            height: 60
            color: 0, 0, 0, 1  # نص أسود

        FixedRTLTextInput:
            id: old_word
            hint_text: root.arabic('أدخل الكلمة القديمة هنا')
            hint_text_color: 0.5, 0.5, 0.5, 1  # نص تلميحة رمادي

        RTLLabel:
            text: root.arabic('الكلمة الجديدة للاستبدال:')
            size_hint_y: None
            height: 60
            color: 0, 0, 0, 1  # نص أسود

        FixedRTLTextInput:
            id: new_word
            hint_text: root.arabic('أدخل الكلمة الجديدة هنا')
            hint_text_color: 0.5, 0.5, 0.5, 1  # نص تلميحة رمادي

        ActionButton:
            text: root.arabic('تنفيذ الاستبدال')
            on_press: root.check_before_replace()
    
    Widget:
        size_hint_y: 1
''')

class MainUI(BoxLayout):
    def arabic(self, text):
        return arabic_text(text)

    def check_before_replace(self):
        old_word = self.ids.old_word.text.strip()
        new_word = self.ids.new_word.text.strip()

        if not old_word or not new_word:
            self.show_popup('خطأ', 'يجب إدخال الكلمتين!')
            return

        try:
            db_path = '/storage/emulated/0/Bas/costoms.db'
            if not os.path.exists(db_path):
                self.show_popup('خطأ', 'قاعدة البيانات غير موجودة!')
                return

            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()

            cursor.execute(
                "SELECT COUNT(*) FROM users WHERE المركز LIKE '%' || ? || '%'",
                (old_word,)
            )
            count = cursor.fetchone()[0]
            conn.close()

            if count == 0:
                self.show_popup('تحذير', 'لم يتم العثور على الكلمة في أي سجل!')
                return

            self.show_confirmation(count, old_word, new_word)

        except Exception as e:
            self.show_popup('خطأ', f'حدث خطأ: {str(e)}')

    def show_confirmation(self, count, old_word, new_word):
        content = BoxLayout(orientation='vertical', spacing=15, padding=15)
        
        # إضافة خلفية غير شفافة للبوب أب
        with content.canvas.before:
            Color(1, 1, 1, 1)  # خلفية بيضاء غير شفافة
            content.rect = Rectangle(pos=content.pos, size=content.size)
        content.bind(pos=self.update_rect, size=self.update_rect)
        
        message = f'سيتم تعديل {count} سجل.\nالكلمة: "{old_word}" → "{new_word}"\nهل تريد المتابعة؟'
        
        lbl = Label(
            text=self.arabic(message),
            font_name='ArabicFont',
            font_size=22,
            halign='center',
            size_hint_y=0.6,
            color=(0, 0, 0, 1)  # نص أسود
        )
        
        btn_layout = BoxLayout(spacing=15, size_hint=(1, 0.4))
        yes_btn = Button(
            text=self.arabic('نعم'),
            font_name='ArabicFont',
            font_size=22,
            background_color=(0.2, 0.7, 0.3, 1),  # خلفية خضراء غير شفافة
            background_normal='',  # إزالة الخلفية الافتراضية
            color=(1, 1, 1, 1)  # نص أبيض
        )
        no_btn = Button(
            text=self.arabic('لا'),
            font_name='ArabicFont',
            font_size=22,
            background_color=(0.8, 0.3, 0.3, 1),  # خلفية حمراء غير شفافة
            background_normal='',  # إزالة الخلفية الافتراضية
            color=(1, 1, 1, 1)  # نص أبيض
        )
        
        popup = Popup(
            title=self.arabic('تأكيد التعديل'),
            title_font='ArabicFont',
            content=content,
            size_hint=(0.85, 0.6),
            background='',  # إزالة الخلفية الشفافة للبوب أب
            separator_color=(0.7, 0.7, 0.7, 1)  # لون الفاصل
        )
        
        yes_btn.bind(on_press=lambda x: [self.perform_replace(old_word, new_word), popup.dismiss()])
        no_btn.bind(on_press=popup.dismiss)
        
        content.add_widget(lbl)
        btn_layout.add_widget(yes_btn)
        btn_layout.add_widget(no_btn)
        content.add_widget(btn_layout)
        popup.open()

    def update_rect(self, instance, value):
        instance.rect.pos = instance.pos
        instance.rect.size = instance.size

    def perform_replace(self, old_word, new_word):
        try:
            db_path = '/storage/emulated/0/Bas/costoms.db'
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()

            cursor.execute(
                "UPDATE users SET المركز = REPLACE(المركز, ?, ?) WHERE المركز LIKE '%' || ? || '%'",
                (old_word, new_word, old_word)
            )
            conn.commit()
            self.show_popup('نجاح', f'تم تحديث {cursor.rowcount} صف بنجاح.')

        except Exception as e:
            self.show_popup('خطأ', f'حدث خطأ: {str(e)}')
        finally:
            if 'conn' in locals():
                conn.close()

    def show_popup(self, title, message):
        content = BoxLayout(orientation='vertical', spacing=15, padding=15)
        
        # إضافة خلفية غير شفافة للبوب أب
        with content.canvas.before:
            Color(1, 1, 1, 1)  # خلفية بيضاء غير شفافة
            content.rect = Rectangle(pos=content.pos, size=content.size)
        content.bind(pos=self.update_rect, size=self.update_rect)
        
        content.add_widget(Label(
            text=self.arabic(message),
            font_name='ArabicFont',
            font_size=22,
            halign='center',
            size_hint_y=0.7,
            color=(0, 0, 0, 1)  # نص أسود
        ))
        
        close_btn = Button(
            text=self.arabic('إغلاق'),
            size_hint=(1, 0.3),
            font_name='ArabicFont',
            font_size=22,
            background_color=(0.8, 0.3, 0.3, 1),  # خلفية حمراء غير شفافة
            background_normal='',  # إزالة الخلفية الافتراضية
            color=(1, 1, 1, 1)  # نص أبيض
        )
        
        popup = Popup(
            title=self.arabic(title),
            title_font='ArabicFont',
            content=content,
            size_hint=(0.85, 0.5),
            background='',  # إزالة الخلفية الشفافة للبوب أب
            separator_color=(0.7, 0.7, 0.7, 1)  # لون الفاصل
        )
        
        close_btn.bind(on_press=popup.dismiss)
        content.add_widget(close_btn)
        popup.open()

class ReplaceApp(App):
    def build(self):
        return MainUI()

# أضف هذا الكود قبل السطر الأخير مباشرة
def create_countries_widget():
    """إنشاء واجهة تعديل المركز للتطبيق الرئيسي"""
    # إنشاء واجهة MainUI ولكن بدون تشغيل التطبيق
    main_ui = MainUI()
    
    # إضافة دالة للعودة للشاشة الرئيسية
    def set_back_callback(callback):
        main_ui.back_callback = callback
    
    # تعديل دالة show_popup لتستخدم callback العودة
    original_show_popup = main_ui.show_popup
    
    def new_show_popup(title, message):
        # إذا كانت رسالة نجاح، العودة تلقائياً بعد 2 ثانية
        if 'نجاح' in title or 'تم تحديث' in message:
            original_show_popup(title, message)
            # تأخير ثم العودة
            from kivy.clock import Clock
            Clock.schedule_once(lambda dt: main_ui.back_callback() if hasattr(main_ui, 'back_callback') else None, 2)
        else:
            original_show_popup(title, message)
    
    main_ui.show_popup = new_show_popup
    
    # إضافة زر العودة يدوياً
    back_button = Button(
        text=arabic_text('← العودة للرئيسية'),
        size_hint_y=None,
        height=50,
        background_color=(0.2, 0.5, 0.8, 1),
        color=(1, 1, 1, 1),
        font_name='ArabicFont'
    )
    
    def on_back_press(instance):
        if hasattr(main_ui, 'back_callback'):
            main_ui.back_callback()
    
    back_button.bind(on_press=on_back_press)
    
    # إنشاء حاوية جديدة تحتوي على زر العودة وMainUI
    container = BoxLayout(orientation='vertical')
    container.add_widget(back_button)
    container.add_widget(main_ui)
    
    # إضافة خاصية set_back_callback للحاوية
    container.set_back_callback = set_back_callback
    
    return container

if __name__ == '__main__':
    ReplaceApp().run()