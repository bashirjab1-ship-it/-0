import sqlite3
import os

from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.popup import Popup
from kivy.uix.progressbar import ProgressBar
from kivy.clock import Clock
from kivy.core.text import LabelBase
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.resources import resource_find

import arabic_reshaper
from bidi.algorithm import get_display

# خلفية النافذة
Window.clearcolor = (0.95, 0.95, 0.95, 1)


def register_arabic_font_safe():
    if 'ArabicFont' in LabelBase._fonts:
        return 'ArabicFont'

    candidates = [
        resource_find('fonts/Amiri-Bold.ttf'),
        resource_find('fonts/Amiri-Regular.ttf'),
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
                continue
    return 'Roboto'


FONT_NAME = register_arabic_font_safe()

COLORS = {
    'primary': (0.2, 0.6, 0.8, 1),
    'success': (0.2, 0.8, 0.4, 1),
    'danger': (0.9, 0.3, 0.3, 1),
    'warning': (1, 0.8, 0.2, 1),
    'background': (0.95, 0.95, 0.95, 1),
    'white': (1, 1, 1, 1),
    'dark': (0.2, 0.2, 0.2, 1),
    'delete': (0.9, 0.3, 0.3, 1),
}


def reshape_text(text):
    """إعادة تشكيل النص العربي"""
    try:
        if text:
            reshaped = arabic_reshaper.reshape(text)
            return get_display(reshaped)
        return text
    except Exception:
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

class DatabaseManagerApp(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.orientation = 'vertical'
        self.padding = dp(20)
        self.spacing = dp(15)
        self.size_hint = (1, 1)
        self.progress_popup = None
        self.progress_content = None
        
        # إضافة خلفية غير شفافة
        with self.canvas.before:
            Color(*COLORS['background'])
            self.rect = Rectangle(pos=self.pos, size=self.size)
        
        self.bind(pos=self.update_rect, size=self.update_rect)
        self.build_ui()
    
    def update_rect(self, instance, value):
        instance.rect.pos = instance.pos
        instance.rect.size = instance.size
    
    def show_simple_progress(self, title, message):
        """عرض شاشة المعالجة التفاعلية المؤقتة"""
        self.progress_content = BoxLayout(orientation='vertical', spacing=dp(15), padding=dp(20))
        
        self.status_lbl = Label(text=reshape_text(message), font_name=FONT_NAME, font_size=dp(16), color=COLORS['primary'], halign='center')
        self.p_bar = ProgressBar(max=100, value=50, size_hint_y=None, height=dp(30))
        
        self.progress_content.add_widget(self.status_lbl)
        self.progress_content.add_widget(self.p_bar)
        
        self.progress_popup = Popup(
            title=reshape_text(title), content=self.progress_content, size_hint=(0.8, 0.4),
            title_size=dp(18), separator_color=COLORS['primary'], auto_dismiss=False, background=''
        )
        self.progress_popup.open()

    def build_ui(self):
        """بناء واجهة المستخدم"""
        title_label = StyledLabel(
            text=reshape_text("إدارة قاعدة البيانات الجمركية"),
            font_size=dp(24),
            size_hint=(1, 0.15),
            bold=True
        )
        self.add_widget(title_label)
        
        delete_section_label = StyledLabel(
            text=reshape_text("حذف السجلات"),
            font_size=dp(20),
            size_hint=(1, 0.1),
            bold=True,
            color=COLORS['delete']
        )
        self.add_widget(delete_section_label)
        
        desc_label = StyledLabel(
            text=reshape_text("حذف السجلات التي تحتوي على 'imv4' أو 'imm4'"),
            font_size=dp(16),
            size_hint=(1, 0.08)
        )
        self.add_widget(desc_label)
        
        self.check_delete_button = StyledButton(
            text=reshape_text("فحص السجلات للحذف"),
            background_color=COLORS['warning']
        )
        self.check_delete_button.bind(on_press=self.check_records_for_deletion)
        self.add_widget(self.check_delete_button)
        
        self.delete_button = StyledButton(
            text=reshape_text("حذف سجلات imv4 و imm4"),
            background_color=COLORS['delete']
        )
        self.delete_button.bind(on_press=self.delete_imv_records)
        self.add_widget(self.delete_button)
        
        reorder_section_label = StyledLabel(
            text=reshape_text("إعادة ترتيب المعرفات ذكياً (فائق السرعة)"),
            font_size=dp(20),
            size_hint=(1, 0.1),
            bold=True,
            color=COLORS['primary']
        )
        self.add_widget(reorder_section_label)
        
        self.check_order_button = StyledButton(
            text=reshape_text("التحقق من ترتيب ID"),
            background_color=COLORS['primary']
        )
        self.check_order_button.bind(on_press=self.check_id_order)
        self.add_widget(self.check_order_button)
        
        self.reorder_button = StyledButton(
            text=reshape_text("إعادة ترتيب ID"),
            background_color=COLORS['success']
        )
        self.reorder_button.bind(on_press=self.trigger_fast_reorder)
        self.add_widget(self.reorder_button)
        
        self.result_label = StyledLabel(
            text=reshape_text("النتائج ستظهر هنا..."),
            font_size=dp(16),
            size_hint=(1, 0.3),
            text_size=(Window.width - dp(40), None)
        )
        self.add_widget(self.result_label)
    
    def check_records_for_deletion(self, instance):
        try:
            with sqlite3.connect('/storage/emulated/0/Bas/costoms.db') as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT COUNT(*) FROM users 
                    WHERE LOWER("ن.البيان") IN (LOWER(?), LOWER(?))
                """, ("imv4", "imm4"))
                count = cursor.fetchone()[0]

                if count > 0:
                    result_text = f"تم العثور على {count} سجل يحتوي على 'imv4' أو 'imm4'"
                    self.result_label.text = reshape_text(result_text)
                    self.result_label.color = COLORS['warning']
                else:
                    result_text = "لا توجد سجلات تحتوي على 'imv4' أو 'imm4'"
                    self.result_label.text = reshape_text(result_text)
                    self.result_label.color = COLORS['success']
        except sqlite3.Error as e:
            self.result_label.text = reshape_text(f"خطأ في قاعدة البيانات: {str(e)}")
            self.result_label.color = COLORS['danger']
    
    def delete_imv_records(self, instance):
        try:
            with sqlite3.connect('/storage/emulated/0/Bas/costoms.db') as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT COUNT(*) FROM users 
                    WHERE LOWER("ن.البيان") IN (LOWER(?), LOWER(?))
                """, ("imv4", "imm4"))
                count = cursor.fetchone()[0]

                if count > 0:
                    self.show_deletion_confirmation(count)
                else:
                    self.result_label.text = reshape_text("لا توجد سجلات تحتوي على 'imv4' أو 'imm4'")
                    self.result_label.color = COLORS['success']
        except sqlite3.Error as e:
            self.result_label.text = reshape_text(f"خطأ في قاعدة البيانات: {str(e)}")
            self.result_label.color = COLORS['danger']
    
    def show_deletion_confirmation(self, count):
        content = BoxLayout(orientation='vertical', spacing=dp(15), padding=dp(15))
        with content.canvas.before:
            Color(*COLORS['white'])
            content.rect = Rectangle(pos=content.pos, size=content.size)
        content.bind(pos=self.update_popup_rect, size=self.update_popup_rect)
        
        message = f"سيتم حذف {count} سجل\nهل أنت متأكد من المتابعة؟"
        message_label = StyledLabel(text=reshape_text(message), font_size=dp(18), size_hint=(1, 0.6), text_size=(dp(350), None))
        content.add_widget(message_label)
        
        button_layout = BoxLayout(spacing=dp(10), size_hint=(1, 0.4))
        yes_button = StyledButton(text=reshape_text("نعم، احذف"), background_color=COLORS['danger'], size_hint=(0.5, 1))
        no_button = StyledButton(text=reshape_text("إلغاء"), background_color=COLORS['primary'], size_hint=(0.5, 1))
        
        popup = Popup(title=reshape_text("تأكيد الحذف"), content=content, size_hint=(0.8, 0.5), background='', separator_color=COLORS['danger'])
        yes_button.bind(on_press=lambda x: [self.perform_deletion(count), popup.dismiss()])
        no_button.bind(on_press=popup.dismiss)
        
        button_layout.add_widget(yes_button)
        button_layout.add_widget(no_button)
        content.add_widget(button_layout)
        popup.open()
    
    def perform_deletion(self, count):
        try:
            with sqlite3.connect('/storage/emulated/0/Bas/costoms.db') as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM users WHERE LOWER(\"ن.البيان\") IN (LOWER(?), LOWER(?))", ("imv4", "imm4"))
                conn.commit()
                self.result_label.text = reshape_text(f"تم حذف {count} سجل بنجاح")
                self.result_label.color = COLORS['success']
                self.show_reorder_question()
        except sqlite3.Error as e:
            self.result_label.text = reshape_text(f"خطأ في قاعدة البيانات: {str(e)}")
            self.result_label.color = COLORS['danger']
            self.show_message_popup("خطأ", str(e))
    
    def show_reorder_question(self):
        content = BoxLayout(orientation='vertical', spacing=dp(15), padding=dp(15))
        with content.canvas.before:
            Color(*COLORS['white'])
            content.rect = Rectangle(pos=content.pos, size=content.size)
        content.bind(pos=self.update_popup_rect, size=self.update_popup_rect)
        
        message = "تم الحذف بنجاح\nهل تريد إعادة ترتيب المسلسل بطريقة فائقة السرعة؟"
        message_label = StyledLabel(text=reshape_text(message), font_size=dp(18), size_hint=(1, 0.6), text_size=(dp(350), None))
        content.add_widget(message_label)
        
        button_layout = BoxLayout(spacing=dp(10), size_hint=(1, 0.4))
        yes_button = StyledButton(text=reshape_text("نعم، ترتيب فوري"), background_color=COLORS['success'], size_hint=(0.5, 1))
        no_button = StyledButton(text=reshape_text("لا، شكراً"), background_color=COLORS['primary'], size_hint=(0.5, 1))
        
        popup = Popup(title=reshape_text("إعادة الترتيب"), content=content, size_hint=(0.8, 0.5), background='', separator_color=COLORS['primary'])
        yes_button.bind(on_press=lambda x: [popup.dismiss(), self.trigger_fast_reorder(None)])
        no_button.bind(on_press=popup.dismiss)
        
        button_layout.add_widget(yes_button)
        button_layout.add_widget(no_button)
        content.add_widget(button_layout)
        popup.open()
    
    def check_id_order(self, instance):
        try:
            with sqlite3.connect('/storage/emulated/0/Bas/costoms.db') as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT id FROM users ORDER BY id")
                ids = cursor.fetchall()
                ids_list = [row[0] for row in ids]

                expected_id = 1
                missing_count = 0
                last_valid_id = 0  
                first_broken_id = None 

                for id_value in ids_list:
                    if id_value == expected_id and first_broken_id is None:
                        last_valid_id = id_value
                    
                    while expected_id < id_value:
                        if first_broken_id is None:
                            first_broken_id = expected_id
                        missing_count += 1
                        expected_id += 1
                    expected_id += 1

                if missing_count > 0:
                    result_text = f"آخر معرف مرتب صحيح هو: {last_valid_id}\nسيتم بدء إعادة الترقيم من السجل رقم: {last_valid_id + 1}"
                    self.result_label.text = reshape_text(result_text)
                    self.result_label.color = COLORS['warning']
                    self.show_reorder_confirmation(last_valid_id, last_valid_id + 1)
                else:
                    self.result_label.text = reshape_text("جميع القيم في ID مرتبة ومتسلسلة تماماً")
                    self.result_label.color = COLORS['success']
        except sqlite3.Error as e:
            self.result_label.text = reshape_text(f"خطأ في قاعدة البيانات: {str(e)}")
            self.result_label.color = COLORS['danger']
    
    def show_reorder_confirmation(self, last_valid, next_start):
        content = BoxLayout(orientation='vertical', spacing=dp(15), padding=dp(15))
        with content.canvas.before:
            Color(*COLORS['white'])
            content.rect = Rectangle(pos=content.pos, size=content.size)
        content.bind(pos=self.update_popup_rect, size=self.update_popup_rect)
        
        message = f"آخر رقم سليم: {last_valid}\nسيتم إعادة الترتيب الفوري من السجل رقم: {next_start}"
        message_label = StyledLabel(text=reshape_text(message), font_size=dp(18), size_hint=(1, 0.6), text_size=(dp(350), None))
        content.add_widget(message_label)
        
        button_layout = BoxLayout(spacing=dp(10), size_hint=(1, 0.4))
        yes_button = StyledButton(text=reshape_text("ابدأ الإصلاح السريع"), background_color=COLORS['success'], size_hint=(0.5, 1))
        no_button = StyledButton(text=reshape_text("إلغاء"), background_color=COLORS['danger'], size_hint=(0.5, 1))
        
        popup = Popup(title=reshape_text("تأكيد بدء الإصلاح"), content=content, size_hint=(0.8, 0.5), background='', separator_color=COLORS['primary'])
        yes_button.bind(on_press=lambda x: [popup.dismiss(), self.trigger_fast_reorder(None)])
        no_button.bind(on_press=popup.dismiss)
        
        button_layout.add_widget(yes_button)
        button_layout.add_widget(no_button)
        content.add_widget(button_layout)
        popup.open()

    def trigger_fast_reorder(self, instance):
        """التعديل الذكي الجديد: الفحص المسبق السريع قبل شاشة التحميل"""
        try:
            with sqlite3.connect('/storage/emulated/0/Bas/costoms.db') as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT id FROM users ORDER BY id")
                all_rows = cursor.fetchall()
            
            if not all_rows:
                self.show_message_popup("تنبيه", "لا توجد بيانات أساساً لإعادة ترتيبها!")
                return
            
            # التحقق هل الترتيب متسلسل 1، 2، 3... بدون أي سقوط للأرقام
            is_already_ordered = True
            expected = 1
            for (id_val,) in all_rows:
                if id_val != expected:
                    is_already_ordered = False
                    break
                expected += 1
            
            # إذا كانت البيانات مرتبة تماماً، أظهر نافذة النجاح فوراً بدون شاشة تحميل
            if is_already_ordered:
                self.show_message_popup("حالة الترتيب", "قاعدة البيانات مكتملة ومرتبة بالكامل بالفعل!")
                self.result_label.text = reshape_text("البيانات مرتبة مسبقاً، لا داعي للمعالجة.")
                self.result_label.color = COLORS['success']
                return
                
        except Exception as e:
            self.show_message_popup("خطأ في الفحص", str(e))
            return

        # في حال وجود خلل، يتم تشغيل شاشة التحميل والمعالجة كالمعتاد
        self.show_simple_progress("إصلاح فائق السرعة", "جاري تعديل قاعدة البيانات دفعة واحدة في جزء من الثانية...")
        Clock.schedule_once(self.reorder_ids_ultra_fast, 0.1)
    
    def reorder_ids_ultra_fast(self, dt):
        try:
            conn = sqlite3.connect('/storage/emulated/0/Bas/costoms.db')
            cursor = conn.cursor()
            
            cursor.execute("SELECT id, rowid FROM users ORDER BY id")
            all_rows = cursor.fetchall()
            
            target_start_idx = -1
            last_valid_id = 0
            expected = 1
            
            for idx, (id_val, rowid) in enumerate(all_rows):
                if id_val != expected:
                    target_start_idx = idx
                    break
                last_valid_id = id_val
                expected += 1

            cursor.execute("SELECT rowid FROM users ORDER BY id")
            full_list = cursor.fetchall()
            affected_rows = full_list[target_start_idx:]
            
            start_id_val = last_valid_id + 1
            
            update_data = []
            for i, row in enumerate(affected_rows):
                new_id = start_id_val + i
                rowid = row[0]
                update_data.append((new_id, rowid))
            
            cursor.execute("BEGIN TRANSACTION")
            cursor.executemany("UPDATE users SET id = ? WHERE rowid = ?", update_data)
            conn.commit()
            
            total_reordered = len(update_data)
            conn.close()
            
            # إظهار التقرير الإجمالي مع زر إغلاق يدوي
            self.progress_content.clear_widgets()
            
            success_text = f"اكتملت العملية بنجاح فائق!\n\nتم إصلاح وإعادة ترتيب:\n[ {total_reordered} ] سجل متضرر كلياً.\n\nبدايةً من المعرف: {start_id_val}\nوحتى المعرف: {start_id_val + total_reordered - 1}"
            
            info_lbl = Label(text=reshape_text(success_text), font_name=FONT_NAME, font_size=dp(16), color=COLORS['success'], halign='center', size_hint_y=0.7)
            ok_btn = StyledButton(text=reshape_text("موافق، شكراً"), background_color=COLORS['primary'], size_hint=(1, 0.3))
            ok_btn.bind(on_press=self.progress_popup.dismiss)
            
            self.progress_content.add_widget(info_lbl)
            self.progress_content.add_widget(ok_btn)
            
            self.result_label.text = reshape_text(f"تم بنجاح تنظيم {total_reordered} سجل تلقائياً.")
            self.result_label.color = COLORS['success']
            
        except Exception as e:
            if self.progress_popup: self.progress_popup.dismiss()
            self.result_label.text = reshape_text(f"حدث خطأ: {str(e)}")
            self.result_label.color = COLORS['danger']
            self.show_message_popup("خطأ في العملية", str(e))
    
    def show_message_popup(self, title, message):
        content = BoxLayout(orientation='vertical', spacing=dp(15), padding=dp(15))
        with content.canvas.before:
            Color(*COLORS['white'])
            content.rect = Rectangle(pos=content.pos, size=content.size)
        content.bind(pos=self.update_popup_rect, size=self.update_popup_rect)
        
        message_label = StyledLabel(text=reshape_text(message), font_size=dp(18), size_hint=(1, 0.7), text_size=(dp(350), None))
        content.add_widget(message_label)
        
        ok_button = StyledButton(text=reshape_text("موافق"), background_color=COLORS['primary'], size_hint=(1, 0.3))
        popup = Popup(title=reshape_text(title), content=content, size_hint=(0.8, 0.4), background='', separator_color=COLORS['primary'])
        
        ok_button.bind(on_press=popup.dismiss)
        content.add_widget(ok_button)
        popup.open()
    
    def update_popup_rect(self, instance, value):
        instance.rect.pos = instance.pos
        instance.rect.size = instance.size

class DatabaseManagerAppKivy(App):
    def build(self):
        return DatabaseManagerApp()

def create_database_manager_widget():
    db_manager_widget = DatabaseManagerApp()
    
    def set_back_callback(callback):
        db_manager_widget.go_back_callback = callback
    
    back_button = StyledButton(
        text=reshape_text('← العودة للرئيسية'),
        size_hint=(0.8, None),
        height=dp(50),
        background_color=COLORS['warning']
    )
    
    def on_back_press(instance):
        if hasattr(db_manager_widget, 'go_back_callback'):
            db_manager_widget.go_back_callback()
    
    back_button.bind(on_press=on_back_press)
    container = BoxLayout(orientation='vertical', spacing=dp(10), padding=dp(10))
    
    with container.canvas.before:
        Color(*COLORS['background'])
        container.rect = Rectangle(pos=container.pos, size=container.size)
    
    def update_rect(instance, value):
        instance.rect.pos = instance.pos
        instance.rect.size = instance.size
    
    container.bind(pos=update_rect, size=update_rect)
    container.add_widget(back_button)
    container.add_widget(db_manager_widget)
    container.set_back_callback = set_back_callback
    
    return container

def create_search_widget():
    return create_database_manager_widget()

if __name__ == '__main__':
    DatabaseManagerAppKivy().run()