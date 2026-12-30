import csv
import os
import sqlite3
import threading
from datetime import datetime

from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.popup import Popup
from kivy.uix.checkbox import CheckBox
from kivy.uix.progressbar import ProgressBar
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle, Line
from kivy.core.text import LabelBase
from kivy.resources import resource_find
from kivy.metrics import dp
from kivy.utils import platform
from kivy.clock import Clock
import arabic_reshaper
from bidi.algorithm import get_display


def request_android_storage_permissions():
    """يطلب صلاحيات التخزين على أندرويد إن أمكن."""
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


def get_fallback_dir():
    """مجلد بديل آمن داخل مساحة التطبيق في حال منع أندرويد الكتابة في /storage/emulated/0/Bas."""
    app = App.get_running_app()
    if app and getattr(app, 'user_data_dir', None):
        return app.user_data_dir
    return os.getcwd()


def _can_write_directory(dir_path):
    """يفحص فعلياً إمكانية إنشاء ملف وكتابته داخل المجلد."""
    if not dir_path:
        return False
    try:
        os.makedirs(dir_path, exist_ok=True)
        probe_path = os.path.join(dir_path, '.write_probe.tmp')
        with open(probe_path, 'w', encoding='utf-8') as f:
            f.write('ok')
        os.remove(probe_path)
        return True
    except (PermissionError, OSError):
        return False


def resolve_writable_output_path(desired_file_path, fallback_filename=None):
    """
    يحاول استخدام المسار المطلوب أولاً (مثل /storage/emulated/0/Bas/exported_data.csv).
    إذا منع النظام الكتابة، يعيد مساراً بديلاً داخل user_data_dir.
    """
    desired_file_path = (desired_file_path or '').strip()
    target_dir = os.path.dirname(desired_file_path) or '/storage/emulated/0/Bas'
    filename = fallback_filename or os.path.basename(desired_file_path) or 'exported_data.csv'

    if _can_write_directory(target_dir):
        return os.path.join(target_dir, filename), False

    fallback_dir = get_fallback_dir()
    os.makedirs(fallback_dir, exist_ok=True)
    return os.path.join(fallback_dir, filename), True


def _resolve_arabic_font():
    candidates = [
        resource_find('fonts/Amiri-Bold.ttf'),
        resource_find('fonts/Amiri-Regular.ttf'),
        '/storage/emulated/0/Bas/Fonts/Amiri-1.001/Amiri-1.001/Amiri-Bold.ttf',
        '/system/fonts/NotoNaskhArabic-Regular.ttf',
        '/system/fonts/DroidNaskh-Regular.ttf',
        '/system/fonts/NotoSansArabic-Regular.ttf',
    ]
    for p in candidates:
        if p and os.path.exists(p):
            try:
                LabelBase.register(name='ArabicFont', fn_regular=p)
                return 'ArabicFont'
            except Exception:
                pass
    return 'Roboto'


FONT_NAME = _resolve_arabic_font()

Window.clearcolor = (0.95, 0.95, 0.95, 1)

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
}


def reshape_text(text):
    try:
        if text:
            return get_display(arabic_reshaper.reshape(str(text)))
        return ''
    except Exception:
        return str(text) if text is not None else ''


class StyledTextInput(TextInput):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ''
        self.background_active = ''
        self.background_color = (1, 1, 1, 1)
        self.font_name = FONT_NAME
        self.multiline = False
        self.padding = [dp(10), dp(10)]
        self.size_hint = (1, None)
        self.height = dp(45)
        self.foreground_color = COLORS['dark']
        self.hint_text_color = [0.7, 0.7, 0.7, 1]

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
        self.font_name = FONT_NAME
        self.size_hint = (1, None)
        self.height = dp(45)
        self.bold = True


class StyledLabel(Label):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.font_name = FONT_NAME
        self.color = COLORS['dark']


class ExportProgressPopup(Popup):
    """نافذة منبثقة لعرض تقدم التصدير (النسبة %، المصدّر، المتبقي)."""

    def __init__(self, title='جاري التصدير...', **kwargs):
        super().__init__(
            title=reshape_text(title),
            title_font=FONT_NAME,
            size_hint=(0.88, 0.42),
            auto_dismiss=False,
            separator_color=COLORS['primary'],
            **kwargs,
        )
        layout = BoxLayout(orientation='vertical', padding=dp(14), spacing=dp(10))

        self.status_label = StyledLabel(
            text=reshape_text('جاري التحضير...'),
            halign='center',
            valign='middle',
            size_hint_y=None,
            height=dp(36),
        )
        self.status_label.bind(size=lambda inst, val: setattr(inst, 'text_size', (val[0], None)))
        layout.add_widget(self.status_label)

        self.progress_bar = ProgressBar(max=100, value=0, size_hint_y=None, height=dp(28))
        layout.add_widget(self.progress_bar)

        self.percent_label = StyledLabel(
            text='0%',
            font_size=dp(20),
            bold=True,
            color=COLORS['primary'],
            size_hint_y=None,
            height=dp(34),
        )
        layout.add_widget(self.percent_label)

        self.counts_label = StyledLabel(
            text=reshape_text('تم التصدير: 0 | المتبقي: 0 | الإجمالي: 0'),
            halign='center',
            size_hint_y=None,
            height=dp(36),
        )
        self.counts_label.bind(size=lambda inst, val: setattr(inst, 'text_size', (val[0], None)))
        layout.add_widget(self.counts_label)

        self.content = layout

    def update_progress(self, exported, total, status_text=None):
        total = max(int(total or 0), 0)
        exported = min(max(int(exported or 0), 0), total if total > 0 else exported)
        remaining = max(total - exported, 0)
        pct = (exported / total * 100.0) if total > 0 else 0.0

        self.progress_bar.max = total if total > 0 else 100
        self.progress_bar.value = exported
        self.percent_label.text = f"{pct:.1f}%"
        self.counts_label.text = reshape_text(
            f"تم التصدير: {exported} | المتبقي: {remaining} | الإجمالي: {total}"
        )
        if status_text:
            self.status_label.text = reshape_text(status_text)


class ExportScreen(BoxLayout):
    def __init__(self, main_app_instance=None, db_path=None, export_dir=None, on_back=None, **kwargs):
        super().__init__(**kwargs)
        self.main_app_instance = main_app_instance
        self.on_back = on_back
        self.orientation = 'vertical'
        self.padding = dp(15)
        self.spacing = dp(12)

        request_android_storage_permissions()

        base_dir = export_dir or '/storage/emulated/0/Bas'
        self.default_db_path = db_path or os.path.join(base_dir, 'costoms.db')
        self.default_csv_path = os.path.join(base_dir, 'exported_data.csv')

        with self.canvas.before:
            Color(*COLORS['background'])
            self.rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self.update_main_rect, size=self.update_main_rect)

        self.start_date = None
        self.end_date = None
        self._is_exporting = False
        self._progress_popup = None
        self.build_ui()

    def update_main_rect(self, instance, value):
        instance.rect.pos = instance.pos
        instance.rect.size = instance.size

    def build_ui(self):
        self.top_bar = BoxLayout(orientation='horizontal', size_hint=(1, None), height=dp(50), spacing=dp(10))

        if self.on_back or (self.main_app_instance and hasattr(self.main_app_instance, 'show_main_screen')):
            back_button = StyledButton(text=reshape_text('← العودة للقائمة الرئيسية'), size_hint=(0.4, 1))
            back_button.background_color = COLORS['warning']
            back_button.bind(on_press=self.go_back_to_main)
            self.top_bar.add_widget(back_button)

        title_label = StyledLabel(
            text=reshape_text('نظام تصدير البيانات الجمركية'),
            font_size=dp(18),
            bold=True,
        )
        self.top_bar.add_widget(title_label)
        self.add_widget(self.top_bar)

        db_layout = BoxLayout(orientation='horizontal', size_hint=(1, None), height=dp(48), spacing=dp(8))
        db_layout.add_widget(StyledLabel(text=reshape_text('مسار قاعدة البيانات:'), size_hint=(0.35, 1)))
        self.db_path = StyledTextInput(text=self.default_db_path)
        db_layout.add_widget(self.db_path)
        self.add_widget(db_layout)

        csv_layout = BoxLayout(orientation='horizontal', size_hint=(1, None), height=dp(48), spacing=dp(8))
        csv_layout.add_widget(StyledLabel(text=reshape_text('مسار ملف CSV:'), size_hint=(0.35, 1)))
        self.csv_path = StyledTextInput(text=self.default_csv_path)
        csv_layout.add_widget(self.csv_path)
        self.add_widget(csv_layout)

        export_layout = BoxLayout(orientation='horizontal', size_hint=(1, None), height=dp(44), spacing=dp(8))
        export_layout.add_widget(StyledLabel(text=reshape_text('تصدير كافة البيانات:'), size_hint=(0.75, 1)))
        self.export_all = CheckBox(active=True, size_hint=(0.25, 1))
        self.export_all.bind(active=self.toggle_date_range)
        export_layout.add_widget(self.export_all)
        self.add_widget(export_layout)

        self.start_date_layout = BoxLayout(orientation='horizontal', size_hint=(1, None), height=dp(45), spacing=dp(8))
        self.start_date_layout.add_widget(StyledLabel(text=reshape_text('تاريخ البيان من:'), size_hint=(0.35, 1)))
        self.start_date_btn = StyledButton(text=reshape_text('اختر تاريخ البداية'), background_color=(0.8, 0.8, 0.8, 1))
        self.start_date_btn.bind(on_press=lambda _: self.show_date_input('start'))
        self.start_date_layout.add_widget(self.start_date_btn)
        self.add_widget(self.start_date_layout)

        self.end_date_layout = BoxLayout(orientation='horizontal', size_hint=(1, None), height=dp(45), spacing=dp(8))
        self.end_date_layout.add_widget(StyledLabel(text=reshape_text('تاريخ البيان إلى:'), size_hint=(0.35, 1)))
        self.end_date_btn = StyledButton(text=reshape_text('اختر تاريخ النهاية'), background_color=(0.8, 0.8, 0.8, 1))
        self.end_date_btn.bind(on_press=lambda _: self.show_date_input('end'))
        self.end_date_layout.add_widget(self.end_date_btn)
        self.add_widget(self.end_date_layout)

        self.toggle_date_range(None, True)

        self.export_btn = StyledButton(text=reshape_text('تصدير إلى CSV'), background_color=COLORS['success'], font_size=dp(16))
        self.export_btn.bind(on_press=self.export_data)
        self.add_widget(self.export_btn)

        self.excel_btn = StyledButton(text=reshape_text('تصدير إلى Excel'), background_color=COLORS['info'], font_size=dp(16))
        self.excel_btn.bind(on_press=self.export_to_excel)
        self.add_widget(self.excel_btn)

        progress_box = BoxLayout(orientation='vertical', size_hint=(1, None), height=dp(58), spacing=dp(4))
        self.inline_progress_label = StyledLabel(
            text=reshape_text('الجاهزية: 0% (المتبقي: 0)'),
            halign='right',
            size_hint_y=None,
            height=dp(24),
        )
        self.inline_progress_label.bind(size=lambda inst, val: setattr(inst, 'text_size', (val[0], None)))
        self.inline_progress_bar = ProgressBar(max=100, value=0, size_hint_y=None, height=dp(24))
        progress_box.add_widget(self.inline_progress_label)
        progress_box.add_widget(self.inline_progress_bar)
        self.add_widget(progress_box)

        self.result_label = StyledLabel(text='', size_hint=(1, None), height=dp(90), halign='right', valign='middle')
        self.result_label.bind(size=lambda inst, val: setattr(inst, 'text_size', (val[0], None)))
        self.add_widget(self.result_label)

    def go_back_to_main(self, instance):
        if self._is_exporting:
            return
        if callable(self.on_back):
            self.on_back()
        elif self.main_app_instance and hasattr(self.main_app_instance, 'show_main_screen'):
            self.main_app_instance.show_main_screen()

    def toggle_date_range(self, instance, value):
        disabled = bool(value)
        for layout in (self.start_date_layout, self.end_date_layout):
            layout.opacity = 0.5 if disabled else 1.0
            layout.disabled = disabled

    def show_date_input(self, date_type):
        layout = BoxLayout(orientation='vertical', padding=dp(10), spacing=dp(10))
        title_text = 'اختر تاريخ البداية' if date_type == 'start' else 'اختر تاريخ النهاية'
        layout.add_widget(StyledLabel(text=reshape_text(title_text), size_hint=(1, 0.25), bold=True))
        date_input = StyledTextInput(hint_text='YYYY-MM-DD')
        layout.add_widget(date_input)

        btn_layout = BoxLayout(orientation='horizontal', size_hint=(1, 0.35), spacing=dp(10))
        confirm_btn = StyledButton(text=reshape_text('تأكيد'), background_color=COLORS['success'])
        cancel_btn = StyledButton(text=reshape_text('إلغاء'), background_color=COLORS['danger'])

        popup = Popup(title='', content=layout, size_hint=(0.8, 0.4), separator_color=COLORS['primary'])

        def confirm_date(_):
            try:
                dt = datetime.strptime(date_input.text.strip(), '%Y-%m-%d').date()
                if date_type == 'start':
                    self.start_date = dt
                    self.start_date_btn.text = dt.strftime('%Y-%m-%d')
                else:
                    self.end_date = dt
                    self.end_date_btn.text = dt.strftime('%Y-%m-%d')
                popup.dismiss()
            except ValueError:
                self.show_message('تنبيه', 'صيغة التاريخ يجب أن تكون YYYY-MM-DD')

        confirm_btn.bind(on_press=confirm_date)
        cancel_btn.bind(on_press=popup.dismiss)
        btn_layout.add_widget(confirm_btn)
        btn_layout.add_widget(cancel_btn)
        layout.add_widget(btn_layout)
        popup.open()

    def _build_query(self):
        if self.export_all.active:
            return "SELECT * FROM users", ()
        if not self.start_date or not self.end_date:
            raise ValueError('يرجى اختيار تاريخ البداية والنهاية!')
        return (
            'SELECT * FROM users WHERE "تاريخ البيان" BETWEEN ? AND ?',
            (self.start_date.strftime('%Y-%m-%d'), self.end_date.strftime('%Y-%m-%d')),
        )

    def _set_controls_enabled(self, enabled):
        self.export_btn.disabled = not enabled
        self.excel_btn.disabled = not enabled

    def _open_progress_popup(self, title):
        self._close_progress_popup()
        self._progress_popup = ExportProgressPopup(title=title)
        self._progress_popup.open()

    def _close_progress_popup(self):
        if self._progress_popup is not None:
            try:
                self._progress_popup.dismiss()
            except Exception:
                pass
            self._progress_popup = None

    def _update_progress_ui(self, exported, total, status_text=None):
        total = max(int(total or 0), 0)
        exported = min(max(int(exported or 0), 0), total if total > 0 else exported)
        remaining = max(total - exported, 0)
        pct = (exported / total * 100.0) if total > 0 else 0.0

        self.inline_progress_bar.max = total if total > 0 else 100
        self.inline_progress_bar.value = exported
        self.inline_progress_label.text = reshape_text(
            f"التقدم: {pct:.1f}% | المصدّر: {exported} | المتبقي: {remaining}"
        )
        if self._progress_popup is not None:
            self._progress_popup.update_progress(exported, total, status_text=status_text)

    def _finish_export_ui(self, success, message, fallback_path=None, is_csv=False):
        self._close_progress_popup()
        self._is_exporting = False
        self._set_controls_enabled(True)

        if fallback_path and is_csv:
            self.csv_path.text = fallback_path
            Clock.schedule_once(
                lambda _dt: self.show_message(
                    'تنبيه صلاحيات أندرويد',
                    'تعذرت الكتابة في المسار المطلوب بسبب قيود النظام؛ تم التحويل تلقائياً إلى:\n' + fallback_path,
                ),
                0.05,
            )

        self.result_label.text = reshape_text(message)
        self.result_label.color = COLORS['success'] if success else COLORS['danger']
        self.show_message('نجاح التصدير' if success else 'خطأ', message)

    def export_data(self, instance, excel_formula_for_display=False):
        if self._is_exporting:
            return
        database_path = self.db_path.text.strip()
        csv_file_path = self.csv_path.text.strip()

        if not os.path.exists(database_path):
            self.show_message('خطأ', 'مسار قاعدة البيانات غير صحيح!')
            return

        try:
            query, params = self._build_query()
        except ValueError as e:
            self.show_message('خطأ', str(e))
            return

        self._is_exporting = True
        self._set_controls_enabled(False)
        self._open_progress_popup('تصدير CSV')
        self._update_progress_ui(0, 0, 'جاري قراءة البيانات...')

        def worker():
            try:
                with sqlite3.connect(database_path) as conn:
                    cursor = conn.cursor()
                    cursor.execute(query, params)
                    columns = [d[0] for d in cursor.description]
                    rows = cursor.fetchall()

                total = len(rows)
                if total == 0:
                    Clock.schedule_once(
                        lambda _dt: self._finish_export_ui(False, 'لا توجد بيانات للتصدير في النطاق المحدد!'),
                        0,
                    )
                    return

                final_csv_path, used_fallback = resolve_writable_output_path(
                    csv_file_path,
                    fallback_filename=os.path.basename(csv_file_path) or 'exported_data.csv',
                )

                step = max(1, total // 100)
                with open(final_csv_path, 'w', newline='', encoding='utf-8-sig') as f:
                    writer = csv.writer(f)
                    writer.writerow(columns)
                    for idx, row in enumerate(rows, start=1):
                        out = []
                        for val in row:
                            if val is None:
                                out.append('')
                            else:
                                s = str(val)
                                if excel_formula_for_display and s.isdigit() and len(s) > 10:
                                    out.append(f'="{s}"')
                                else:
                                    out.append(s)
                        writer.writerow(out)
                        if idx % step == 0 or idx == total:
                            Clock.schedule_once(
                                lambda _dt, e=idx, t=total: self._update_progress_ui(e, t, 'جاري كتابة ملف CSV...'),
                                0,
                            )

                msg = f"تم تصدير {total} سجل إلى:\n{final_csv_path}"
                Clock.schedule_once(
                    lambda _dt: self._finish_export_ui(
                        True,
                        msg,
                        fallback_path=final_csv_path if used_fallback else None,
                        is_csv=True,
                    ),
                    0,
                )
            except (PermissionError, OSError) as e:
                msg = f"رفض أندرويد الكتابة في المسار المحدد: {e}"
                Clock.schedule_once(lambda _dt: self._finish_export_ui(False, msg), 0)
            except Exception as e:
                msg = f"خطأ أثناء التصدير: {e}"
                Clock.schedule_once(lambda _dt: self._finish_export_ui(False, msg), 0)

        threading.Thread(target=worker, daemon=True).start()

    def export_to_excel(self, instance):
        if self._is_exporting:
            return
        database_path = self.db_path.text.strip()
        csv_file_path = self.csv_path.text.strip()
        desired_xlsx = os.path.splitext(csv_file_path)[0] + '.xlsx'

        if not os.path.exists(database_path):
            self.show_message('خطأ', 'مسار قاعدة البيانات غير صحيح!')
            return

        try:
            query, params = self._build_query()
        except ValueError as e:
            self.show_message('خطأ', str(e))
            return

        self._is_exporting = True
        self._set_controls_enabled(False)
        self._open_progress_popup('تصدير Excel')
        self._update_progress_ui(0, 0, 'جاري قراءة البيانات...')

        def worker():
            try:
                from openpyxl import Workbook
                from openpyxl.utils import get_column_letter

                with sqlite3.connect(database_path) as conn:
                    cursor = conn.cursor()
                    cursor.execute(query, params)
                    columns = [d[0] for d in cursor.description]
                    rows = cursor.fetchall()

                total = len(rows)
                if total == 0:
                    Clock.schedule_once(
                        lambda _dt: self._finish_export_ui(False, 'لا توجد بيانات للتصدير!'),
                        0,
                    )
                    return

                final_xlsx_path, used_fallback = resolve_writable_output_path(
                    desired_xlsx,
                    fallback_filename=os.path.basename(desired_xlsx),
                )

                wb = Workbook()
                ws = wb.active
                ws.title = 'Data'

                ws.append(columns)
                max_lens = [max(len(str(col or '')), 10) for col in columns]

                step = max(1, total // 100)
                for idx, row in enumerate(rows, start=1):
                    clean_row = ['' if val is None else val for val in row]
                    ws.append(clean_row)

                    for i, val in enumerate(clean_row):
                        if i < len(max_lens):
                            val_len = len(str(val))
                            if val_len > max_lens[i]:
                                max_lens[i] = val_len

                    if idx % step == 0 or idx == total:
                        Clock.schedule_once(
                            lambda _dt, e=idx, t=total: self._update_progress_ui(
                                e, t, 'جاري إنشاء ملف Excel...'
                            ),
                            0,
                        )

                Clock.schedule_once(
                    lambda _dt, t=total: self._update_progress_ui(
                        t, t, 'جاري ضبط عرض الأعمدة وحفظ الملف...'
                    ),
                    0,
                )

                for i, max_len in enumerate(max_lens, start=1):
                    letter = get_column_letter(i)
                    ws.column_dimensions[letter].width = min(max_len + 2, 50)

                wb.save(final_xlsx_path)

                msg = f"تم تصدير {total} سجل إلى Excel:\n{final_xlsx_path}"
                Clock.schedule_once(
                    lambda _dt: self._finish_export_ui(
                        True,
                        msg,
                        fallback_path=final_xlsx_path if used_fallback else None,
                        is_csv=False,
                    ),
                    0,
                )
            except (PermissionError, OSError) as e:
                msg = f"رفض أندرويد الكتابة في المسار المحدد: {e}"
                Clock.schedule_once(lambda _dt: self._finish_export_ui(False, msg), 0)
            except Exception as e:
                msg = f"خطأ في تصدير Excel: {e}"
                Clock.schedule_once(lambda _dt: self._finish_export_ui(False, msg), 0)

        threading.Thread(target=worker, daemon=True).start()

    def show_message(self, title, message):
        content = BoxLayout(orientation='vertical', padding=dp(10), spacing=dp(10))
        lbl = StyledLabel(text=reshape_text(message), halign='center')
        lbl.bind(size=lambda inst, val: setattr(inst, 'text_size', (val[0], None)))
        content.add_widget(lbl)

        btn = StyledButton(text=reshape_text('موافق'))
        popup = Popup(title=reshape_text(title), title_font=FONT_NAME, content=content, size_hint=(0.8, 0.45))
        btn.bind(on_press=popup.dismiss)
        content.add_widget(btn)
        popup.open()


def create_export_widget(on_back=None, db_path=None, export_dir=None):
    return ExportScreen(db_path=db_path, export_dir=export_dir, on_back=on_back)


class ExportApp(App):
    def build(self):
        return ExportScreen()


if __name__ == '__main__':
    ExportApp().run()
