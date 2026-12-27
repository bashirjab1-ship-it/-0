import sqlite3
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.popup import Popup
from kivy.core.text import LabelBase
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
import arabic_reshaper
from bidi.algorithm import get_display
import os

# تعيين خلفية النافذة غير شفافة
Window.clearcolor = (0.95, 0.95, 0.95, 1)  # خلفية رمادية فاتحة غير شفافة

# تسجيل الخط العربي
try:
    ARABIC_FONT_PATH = '/storage/emulated/0/Bas/Fonts/Amiri-1.001/Amiri-1.001/Amiri-Bold.ttf'
    if os.path.exists(ARABIC_FONT_PATH):
        LabelBase.register(name='ArabicFont', fn_regular=ARABIC_FONT_PATH)
        FONT_NAME = 'ArabicFont'
    else:
        FONT_NAME = 'Arial'
except:
    FONT_NAME = 'Arial'

# ألوان التطبيق
COLORS = {
    'primary': (0.2, 0.6, 0.8, 1),
    'success': (0.2, 0.8, 0.4, 1),
    'danger': (0.9, 0.3, 0.3, 1),
    'warning': (1, 0.8, 0.2, 1),
    'background': (0.95, 0.95, 0.95, 1),
    'white': (1, 1, 1, 1),
    'dark': (0.2, 0.2, 0.2, 1)
}

def reshape_text(text):
    """إعادة تشكيل النص العربي"""
    try:
        if text:
            reshaped_text = arabic_reshaper.reshape(text)
            bidi_text = get_display(reshaped_text)
            return bidi_text
        return text
    except:
        return text

class StyledButton(Button):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ''
        self.background_color = COLORS['primary']
        self.color = COLORS['white']
        self.font_name = FONT_NAME
        self.size_hint = (0.8, None)
        self.height = dp(50)
        self.bold = True
        self.font_size = dp(18)

class StyledLabel(Label):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.font_name = FONT_NAME
        self.color = COLORS['dark']
        self.halign = 'center'
        self.valign = 'middle'

class DatabaseApp(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.orientation = 'vertical'
        self.padding = dp(20)
        self.spacing = dp(20)
        self.size_hint = (1, 1)
        
        # إضافة خلفية غير شفافة
        with self.canvas.before:
            Color(*COLORS['background'])
            self.rect = Rectangle(pos=self.pos, size=self.size)
        
        self.bind(pos=self.update_rect, size=self.update_rect)
        self.build_ui()
    
    def update_rect(self, instance, value):
        instance.rect.pos = instance.pos
        instance.rect.size = instance.size
    
    def build_ui(self):
        """بناء واجهة المستخدم"""
        # العنوان
        title_label = StyledLabel(
            text=reshape_text("التحقق من قيم المفقودة وإعادة الترتيب"),
            font_size=dp(24),
            size_hint=(1, 0.2),
            bold=True
        )
        self.add_widget(title_label)
        
        # زر التحقق من الترتيب
        self.check_button = StyledButton(
            text=reshape_text("التحقق من ترتيب ID"),
            background_color=COLORS['primary']
        )
        self.check_button.bind(on_press=self.check_id_order)
        self.add_widget(self.check_button)
        
        # زر إعادة الترتيب
        self.reorder_button = StyledButton(
            text=reshape_text("إعادة ترتيب ID"),
            background_color=COLORS['success']
        )
        self.reorder_button.bind(on_press=self.reorder_ids)
        self.add_widget(self.reorder_button)
        
        # منطقة النتائج
        self.result_label = StyledLabel(
            text='',
            font_size=dp(16),
            size_hint=(1, 0.3),
            text_size=(Window.width - dp(40), None)
        )
        self.add_widget(self.result_label)
    
    def check_id_order(self, instance):
        """التحقق من ترتيب المعرفات"""
        try:
            with sqlite3.connect('/storage/emulated/0/Bas/costoms.db') as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT id FROM users ORDER BY id")
                ids = cursor.fetchall()

                # تحويل القيم إلى قائمة
                ids_list = [row[0] for row in ids]

                # التحقق من التسلسل
                expected_id = 1
                missing_count = 0
                missing_ids = []

                for id_value in ids_list:
                    while expected_id < id_value:
                        missing_count += 1
                        missing_ids.append(expected_id)
                        expected_id += 1
                    expected_id += 1

                if missing_count > 0:
                    result_text = f"تم العثور على {missing_count} قيم مفقودة\n"
                    result_text += f"الأرقام المفقودة: {missing_ids[:10]}"  # عرض أول 10 أرقام فقط
                    if len(missing_ids) > 10:
                        result_text += f" ...و {len(missing_ids) - 10} أكثر"
                    
                    self.result_label.text = reshape_text(result_text)
                    self.result_label.color = COLORS['warning']
                    
                    # عرض تأكيد لإعادة الترتيب
                    self.show_confirmation_popup(missing_count)
                else:
                    self.result_label.text = reshape_text("جميع القيم في ID مرتبة ومتسلسلة")
                    self.result_label.color = COLORS['success']

        except sqlite3.Error as e:
            error_msg = f"خطأ في قاعدة البيانات: {str(e)}"
            self.result_label.text = reshape_text(error_msg)
            self.result_label.color = COLORS['danger']
    
    def reorder_ids(self, instance):
        """إعادة ترتيب معرفات السجلات"""
        try:
            with sqlite3.connect('/storage/emulated/0/Bas/costoms.db') as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT rowid FROM users ORDER BY rowid")
                rows = cursor.fetchall()

                for new_id, (old_id,) in enumerate(rows, start=1):
                    cursor.execute("UPDATE users SET id = ? WHERE rowid = ?", (new_id, old_id))
                conn.commit()

                success_msg = "تم إعادة ترتيب معرفات ID بنجاح"
                self.result_label.text = reshape_text(success_msg)
                self.result_label.color = COLORS['success']
                
                self.show_message_popup("نجاح", success_msg)

        except sqlite3.Error as e:
            error_msg = f"خطأ في قاعدة البيانات: {str(e)}"
            self.result_label.text = reshape_text(error_msg)
            self.result_label.color = COLORS['danger']
            self.show_message_popup("خطأ", error_msg)
    
    def show_confirmation_popup(self, missing_count):
        """عرض نافذة تأكيد لإعادة الترتيب"""
        content = BoxLayout(orientation='vertical', spacing=dp(15), padding=dp(15))
        
        # إضافة خلفية غير شفافة
        with content.canvas.before:
            Color(*COLORS['white'])
            content.rect = Rectangle(pos=content.pos, size=content.size)
        content.bind(pos=self.update_popup_rect, size=self.update_popup_rect)
        
        message = f"عدد القيم المفقودة هو: {missing_count}\nهل ترغب في إعادة ترتيب معرفات ID؟"
        
        message_label = StyledLabel(
            text=reshape_text(message),
            font_size=dp(18),
            size_hint=(1, 0.6),
            text_size=(dp(350), None)
        )
        content.add_widget(message_label)
        
        # أزرار التأكيد
        button_layout = BoxLayout(spacing=dp(10), size_hint=(1, 0.4))
        
        yes_button = StyledButton(
            text=reshape_text("نعم"),
            background_color=COLORS['success'],
            size_hint=(0.5, 1)
        )
        
        no_button = StyledButton(
            text=reshape_text("لا"),
            background_color=COLORS['danger'],
            size_hint=(0.5, 1)
        )
        
        popup = Popup(
            title=reshape_text("قيم مفقودة"),
            content=content,
            size_hint=(0.8, 0.5),
            background='',
            separator_color=COLORS['primary']
        )
        
        yes_button.bind(on_press=lambda x: [self.reorder_ids(None), popup.dismiss()])
        no_button.bind(on_press=popup.dismiss)
        
        button_layout.add_widget(yes_button)
        button_layout.add_widget(no_button)
        content.add_widget(button_layout)
        popup.open()
    
    def show_message_popup(self, title, message):
        """عرض نافذة رسالة"""
        content = BoxLayout(orientation='vertical', spacing=dp(15), padding=dp(15))
        
        # إضافة خلفية غير شفافة
        with content.canvas.before:
            Color(*COLORS['white'])
            content.rect = Rectangle(pos=content.pos, size=content.size)
        content.bind(pos=self.update_popup_rect, size=self.update_popup_rect)
        
        message_label = StyledLabel(
            text=reshape_text(message),
            font_size=dp(18),
            size_hint=(1, 0.7),
            text_size=(dp(350), None)
        )
        content.add_widget(message_label)
        
        ok_button = StyledButton(
            text=reshape_text("موافق"),
            background_color=COLORS['primary'],
            size_hint=(1, 0.3)
        )
        
        popup = Popup(
            title=reshape_text(title),
            content=content,
            size_hint=(0.8, 0.4),
            background='',
            separator_color=COLORS['primary']
        )
        
        ok_button.bind(on_press=popup.dismiss)
        content.add_widget(ok_button)
        popup.open()
    
    def update_popup_rect(self, instance, value):
        instance.rect.pos = instance.pos
        instance.rect.size = instance.size

class DatabaseOrderApp(App):
    def build(self):
        return DatabaseApp()

if __name__ == '__main__':
    DatabaseOrderApp().run()