import sqlite3
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.scrollview import ScrollView
from kivy.uix.gridlayout import GridLayout
from kivy.core.text import LabelBase
from kivy.graphics import Color, Rectangle, Line
import arabic_reshaper
from bidi.algorithm import get_display
from kivy.metrics import dp
import logging

# إعداد التسجيل
logging.basicConfig(level=logging.DEBUG)

# مسار الخط العربي
ARABIC_FONT_PATH = "/storage/emulated/0/Bas/Fonts/arial/arfonts-arial.ttf"

# مسار قاعدة البيانات
DB_PATH = '/storage/emulated/0/Bas/costoms.db'

# ألوان التطبيق
COLORS = {
    'primary': (0.2, 0.6, 0.8, 1),
    'secondary': (0.3, 0.7, 0.9, 1),
    'success': (0.2, 0.8, 0.4, 1),
    'danger': (0.9, 0.3, 0.3, 1),
    'light': (1, 1, 1, 1),
    'dark': (0.2, 0.2, 0.2, 1),
    'warning': (1, 0.8, 0.2, 1),
    'info': (0.4, 0.7, 1, 1),
    'background': (0.95, 0.95, 0.95, 1),
    'card_bg': (1, 1, 1, 1),
    'border': (0.8, 0.8, 0.8, 1)
}

# تسجيل الخط العربي مرة واحدة عند التحميل
try:
    LabelBase.register(name='ArabicFont', fn_regular=ARABIC_FONT_PATH)
except Exception as e:
    logging.error(f"فشل تسجيل الخط العربي: {e}")


# ---------- دوال مساعدة ----------
def reshape_text(text):
    """إعادة تشكيل النص العربي لعرضه بشكل صحيح."""
    if text is None or text == '':
        return ''
    try:
        reshaped = arabic_reshaper.reshape(str(text))
        return get_display(reshaped)
    except Exception:
        return str(text)


def to_float(value):
    """تحويل قيمة نصية إلى float بأمان (يدعم الفواصل)."""
    if value is None:
        return None
    try:
        cleaned = str(value).replace(',', '').strip()
        if cleaned == '':
            return None
        return float(cleaned)
    except (ValueError, TypeError):
        return None


# ---------- عناصر مخصصة ----------
class StyledTextInput(TextInput):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ''
        self.background_color = (1, 1, 1, 1)
        self.foreground_color = (0.2, 0.2, 0.2, 1)
        self.font_name = 'ArabicFont'
        self.multiline = False
        self.padding = [dp(10), dp(10)]
        self.size_hint = (1, None)
        self.height = dp(45)
        self.halign = 'right'

        with self.canvas.before:
            Color(*COLORS['light'])
            self.bg_rect = Rectangle(pos=self.pos, size=self.size)
            Color(*COLORS['primary'])
            self.line_rect = Rectangle(pos=(self.x, self.y), size=(self.width, dp(2)))

        self.bind(pos=self.update_rect, size=self.update_rect)

    def update_rect(self, *args):
        self.bg_rect.pos = self.pos
        self.bg_rect.size = self.size
        self.line_rect.pos = (self.x, self.y - dp(1))
        self.line_rect.size = (self.width, dp(2))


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


class RecordCard(BoxLayout):
    """بطاقة بسيطة لعرض (عنوان - قيمة) داخل سجل."""
    def __init__(self, title, value, color=None, **kwargs):
        super().__init__(**kwargs)
        self.orientation = 'horizontal'
        self.size_hint_y = None
        self.height = dp(35)
        self.spacing = dp(5)

        if color is None:
            color = COLORS['dark']

        with self.canvas.before:
            Color(*COLORS['card_bg'])
            self.bg_rect = Rectangle(pos=self.pos, size=self.size)

        self.bind(pos=self._update_rect, size=self._update_rect)

        value_label = Label(
            text=reshape_text(value) if value else reshape_text('غير متوفر'),
            font_name='ArabicFont',
            color=color,
            size_hint_x=0.6,
            halign='right',
            valign='middle',
            text_size=(None, None),
        )
        title_label = Label(
            text=reshape_text(title),
            font_name='ArabicFont',
            color=COLORS['primary'],
            size_hint_x=0.4,
            halign='right',
            valign='middle',
            bold=True,
            text_size=(None, None),
        )

        self.add_widget(value_label)
        self.add_widget(title_label)

    def _update_rect(self, *args):
        self.bg_rect.pos = self.pos
        self.bg_rect.size = self.size


class RecordContainer(BoxLayout):
    """حاوية سجل كامل مع حدود."""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.orientation = 'vertical'
        self.size_hint_y = None
        self.padding = [dp(15), dp(15)]
        self.spacing = dp(8)

        with self.canvas.before:
            Color(*COLORS['card_bg'])
            self.bg_rect = Rectangle(pos=self.pos, size=self.size)
            Color(*COLORS['border'])
            self.border_line = Line(
                rectangle=(self.x, self.y, self.width, self.height),
                width=1.2,
            )

        self.bind(pos=self._update_canvas, size=self._update_canvas)

    def _update_canvas(self, *args):
        self.bg_rect.pos = self.pos
        self.bg_rect.size = self.size
        self.border_line.rectangle = (self.x, self.y, self.width, self.height)


# ---------- الواجهة الرئيسية ----------
class NosbaWidget(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.orientation = 'vertical'
        self.padding = dp(15)
        self.spacing = dp(15)

        with self.canvas.before:
            Color(*COLORS['background'])
            self.bg_rect = Rectangle(pos=self.pos, size=self.size)

        self.bind(pos=self.update_bg, size=self.update_bg)
        self.build_ui()

    def update_bg(self, *args):
        self.bg_rect.pos = self.pos
        self.bg_rect.size = self.size

    # ---------- بناء الواجهة ----------
    def build_ui(self):
        search_fields = BoxLayout(
            orientation='vertical', spacing=dp(10),
            size_hint_y=None, height=dp(250),
        )

        self.search_input_desc = StyledTextInput(hint_text=reshape_text('وصف البضاعة'))
        self.search_input_tax = StyledTextInput(hint_text=reshape_text('الرقم الضريبي (كامل أو جزء)'))
        self.search_input_tariff = StyledTextInput(hint_text=reshape_text('البند التعريفي (كامل أو جزء)'))
        self.search_input_origin = StyledTextInput(hint_text=reshape_text('بلد المنشأ'))
        self.search_input_extra = StyledTextInput(hint_text=reshape_text('الإجراء الإضافي'))

        for w in (self.search_input_desc, self.search_input_tax,
                  self.search_input_tariff, self.search_input_origin,
                  self.search_input_extra):
            search_fields.add_widget(w)

        self.add_widget(search_fields)

        search_button = StyledButton(text=reshape_text('ابحث الآن'))
        search_button.background_color = COLORS['success']
        search_button.bind(on_press=self.on_search)
        self.add_widget(search_button)

        self.results_layout = GridLayout(
            cols=1, spacing=dp(10), size_hint_y=None,
            padding=[dp(5), dp(5)],
        )
        self.results_layout.bind(minimum_height=self.results_layout.setter('height'))

        self.scroll_view = ScrollView(
            size_hint=(1, 1),
            bar_width=dp(8),
            scroll_type=['bars', 'content'],
            do_scroll_x=False,
        )
        self.scroll_view.add_widget(self.results_layout)
        self.add_widget(self.scroll_view)

    # ---------- إنشاء سجل ----------
    def create_record_container(self, row):
        """يبني حاوية سجل واحد من صف نتائج الاستعلام."""
        container = RecordContainer()

        fields = [
            ('العملة:', row[0], COLORS['dark']),
            ('القيمة اساس الاحتساب:', row[1], COLORS['dark']),
            ('رسوم و عوائد الصنف:', row[2], COLORS['dark']),
            ('وصف البضاعة:', row[3], COLORS['dark']),
            ('الرقم الضريبي:', row[4], COLORS['dark']),
            ('المنشأ:', row[5], COLORS['dark']),
            ('الفئة:', row[6], COLORS['dark']),
            ('تاريخ البيان:', row[7], COLORS['dark']),
            ('الحقل 13:', row[8], COLORS['dark']),
            ('الإجراء الإضافي:', row[9], COLORS['dark']),
            ('المركز:', row[10], COLORS['dark']),
            ('البند التعريفي:', row[11], COLORS['dark']),
            ('القيمة CIF:', row[12], COLORS['dark']),
        ]

        for title, value, color in fields:
            container.add_widget(RecordCard(title=title, value=value, color=color))

        # حساب نسبة الاحتساب (مع الرجوع إلى CIF عند الحاجة)
        ratio_card = self.calculate_ratio_card(row)
        if ratio_card is not None:
            container.add_widget(ratio_card)

        container.bind(minimum_height=container.setter('height'))
        return container

    def calculate_ratio_card(self, row):
        """
        يحسب نسبة الاحتساب:
        - الأساس = القيمة اساس الاحتساب إن كانت > 0
        - وإلا = القيمة CIF (إن كانت > 0)
        """
        try:
            base_raw = row[1]
            cif_raw = row[12] if len(row) > 12 else None
            fees_raw = row[2]

            base_value = to_float(base_raw)
            cif_value = to_float(cif_raw)
            fees_value = to_float(fees_raw) or 0.0

            if base_value is not None and base_value > 0:
                effective_base = base_value
                source_label = 'اساس الاحتساب'
            elif cif_value is not None and cif_value > 0:
                effective_base = cif_value
                source_label = 'CIF'
            else:
                return RecordCard(
                    title='نسبة الاحتساب:',
                    value='لا يمكن الحساب (الأساس صفر أو غير متوفر)',
                    color=COLORS['warning'],
                )

            ratio = (fees_value / effective_base) * 100

            return RecordCard(
                title=f'نسبة الاحتساب (أساس {source_label}):',
                value=f'{ratio:.2f}%',
                color=COLORS['danger'],
            )

        except Exception as e:
            logging.warning(f"تعذر حساب نسبة الاحتساب: {e}")
            return None

    # ---------- البحث ----------
    def on_search(self, instance):
        # تنظيف النتائج + تحرير الموارد الرسومية
        self.results_layout.clear_widgets()
        self.results_layout.canvas.clear()

        desc_value = self.search_input_desc.text.strip()
        tax_value = self.search_input_tax.text.strip()
        tariff_value = self.search_input_tariff.text.strip()
        origin_value = self.search_input_origin.text.strip()
        extra_value = self.search_input_extra.text.strip()

        if not any([desc_value, tax_value, tariff_value, origin_value, extra_value]):
            self.show_message('!يرجى إدخال معايير البحث', COLORS['danger'])
            return

        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()

            query = """
                SELECT "العملة", "القيمة اساس الاحتساب", "رسوم و عوائد الصنف",
                       "وصف البضاعه", "ر.ض.للشركة", "المنشأ", "الفئة",
                       "تاريخ البيان", "الحقل 13", "الاجراء الاصافي",
                       "المركز", "البند التعريفي", "القيمة CIF"
                FROM users
                WHERE 1=1
            """
            params = []
            conditions = []

            if desc_value:
                terms = desc_value.split()
                desc_conditions = ['"وصف البضاعه" LIKE ?' for _ in terms]
                conditions.append('(' + ' AND '.join(desc_conditions) + ')')
                params.extend([f'%{term}%' for term in terms])

            if tax_value:
                conditions.append('"ر.ض.للشركة" LIKE ?')
                params.append(f'%{tax_value}%')

            if tariff_value:
                conditions.append('"البند التعريفي" LIKE ?')
                params.append(f'%{tariff_value}%')

            if origin_value:
                conditions.append('"المنشأ" LIKE ?')
                params.append(f'%{origin_value}%')

            if extra_value:
                conditions.append('"الاجراء الاصافي" LIKE ?')
                params.append(f'%{extra_value}%')

            if conditions:
                query += ' AND ' + ' AND '.join(conditions)

            query += ' ORDER BY "تاريخ البيان" DESC LIMIT 100'

            cursor.execute(query, params)
            results = cursor.fetchall()
            conn.close()

            # عرض العدد
            self.show_message(f'تم العثور على {len(results)} سجل', COLORS['primary'], bold=True)

            if not results:
                self.show_message('لا توجد نتائج مطابقة لبحثك', COLORS['danger'])
                return

            for row in results:
                self.results_layout.add_widget(self.create_record_container(row))

        except sqlite3.Error as e:
            logging.error(f"خطأ قاعدة البيانات: {e}")
            self.show_message(f'حدث خطأ في قاعدة البيانات: {str(e)}', COLORS['danger'])
        except Exception as e:
            logging.error(f"خطأ في البحث: {e}")
            self.show_message(f'حدث خطأ في البحث: {str(e)}', COLORS['danger'])

    def show_message(self, text, color, bold=False, height=dp(40)):
        label = Label(
            text=reshape_text(text),
            font_name='ArabicFont',
            color=color,
            size_hint_y=None,
            height=height,
            font_size=dp(16),
            bold=bold,
            halign='center',
            valign='middle',
        )
        label.bind(size=lambda inst, val: setattr(inst, 'text_size', (val[0], None)))
        self.results_layout.add_widget(label)


# دالة مساعدة للاستخدام من التطبيق الرئيسي
def create_search_widget():
    return NosbaWidget()


# للتشغيل المباشر
if __name__ == '__main__':
    from kivy.app import App
    from kivy.core.window import Window

    class TestApp(App):
        def build(self):
            Window.clearcolor = COLORS['background']
            return NosbaWidget()

    TestApp().run()