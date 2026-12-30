# -*- coding: utf-8 -*-
from kivy.app import App
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.popup import Popup
from kivy.uix.textinput import TextInput
from kivy.core.window import Window
from kivy.core.text import LabelBase
from kivy.graphics import Color, Rectangle, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.animation import Animation
from kivy.clock import Clock
from kivy.resources import resource_find
from bidi.algorithm import get_display
import arabic_reshaper
import importlib
import sys
import os


# ==================== تسجيل الخط العربي ====================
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


# ==================== مسارات متوافقة مع Android ====================
def _compute_base_dir():
    pydroid_base = '/storage/emulated/0/Bas'
    pydroid_db = os.path.join(pydroid_base, 'costoms.db')
    if os.path.exists(pydroid_db):
        try:
            with open(pydroid_db, 'rb') as f:
                f.read(16)
            return pydroid_base
        except Exception:
            pass
    try:
        app = App.get_running_app()
        if app and getattr(app, 'user_data_dir', None):
            base = app.user_data_dir
            os.makedirs(base, exist_ok=True)
            return base
    except Exception:
        pass
    try:
        os.makedirs(pydroid_base, exist_ok=True)
        probe = os.path.join(pydroid_base, '.probe.tmp')
        with open(probe, 'w') as f:
            f.write('ok')
        os.remove(probe)
        return pydroid_base
    except Exception:
        pass
    return os.getcwd()


_APP_BASE_DIR = _compute_base_dir()
DATABASE_PATH = os.path.join(_APP_BASE_DIR, 'costoms.db')
COUNTRIES_FILE_PATH = os.path.join(_APP_BASE_DIR, 'countries.txt')
SAVE_DIR = os.path.join(_APP_BASE_DIR, 'reports')
ARABIC_FONT_PATH = None
try:
    os.makedirs(SAVE_DIR, exist_ok=True)
except Exception:
    pass


def _copy_countries_if_missing():
    try:
        if os.path.exists(COUNTRIES_FILE_PATH):
            return
        src = resource_find('countries.txt')
        if src and os.path.exists(src):
            import shutil
            shutil.copy2(src, COUNTRIES_FILE_PATH)
    except Exception:
        pass


_copy_countries_if_missing()


def _inject_paths(module):
    try:
        if not hasattr(module, 'DATABASE_PATH'):
            module.DATABASE_PATH = DATABASE_PATH
        if not hasattr(module, 'COUNTRIES_FILE_PATH'):
            module.COUNTRIES_FILE_PATH = COUNTRIES_FILE_PATH
        if not hasattr(module, 'SAVE_DIR'):
            module.SAVE_DIR = SAVE_DIR
        if not hasattr(module, 'ARABIC_FONT_PATH'):
            module.ARABIC_FONT_PATH = ARABIC_FONT_PATH
    except Exception:
        pass


# ==================== إدارة كلمات السر من ملفات خارجية ====================
SECRET_FILE_PATH = os.path.join(_APP_BASE_DIR, 'secret.key')
EXPORT_SECRET_FILE_PATH = os.path.join(_APP_BASE_DIR, 'export.key')

SECRET_SOURCE_PATH = resource_find('secret.key')
EXPORT_SECRET_SOURCE_PATH = resource_find('export.key')


def _ensure_key_file(target_path, source_path, default_value='admin'):
    """يتأكد من وجود ملف كلمة السر — ينسخه من APK أو ينشئه"""
    try:
        if os.path.exists(target_path):
            return True
        if source_path and os.path.exists(source_path):
            import shutil
            shutil.copy2(source_path, target_path)
            return True
        with open(target_path, 'w', encoding='utf-8') as f:
            f.write(default_value)
        return True
    except Exception as e:
        print(f"Error ensuring key file {target_path}: {e}")
        return False


def _read_secret(path):
    try:
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as f:
                return f.read().strip()
    except Exception:
        pass
    return None


def _write_secret(path, value):
    try:
        with open(path, 'w', encoding='utf-8') as f:
            f.write(value.strip())
        return True
    except Exception:
        return False


def get_open_password():
    """كلمة سر فتح البرنامج (افتراضياً: admin)"""
    _ensure_key_file(SECRET_FILE_PATH, SECRET_SOURCE_PATH, 'admin')
    pwd = _read_secret(SECRET_FILE_PATH)
    return pwd if pwd is not None else 'admin'


def get_export_password():
    """كلمة سر التصدير (افتراضياً: admin)"""
    _ensure_key_file(EXPORT_SECRET_FILE_PATH, EXPORT_SECRET_SOURCE_PATH, 'admin')
    return _read_secret(EXPORT_SECRET_FILE_PATH)


def set_open_password(new_pwd):
    return _write_secret(SECRET_FILE_PATH, new_pwd)


def set_export_password(new_pwd):
    return _write_secret(EXPORT_SECRET_FILE_PATH, new_pwd)


# ==================== الألوان ====================
COLORS = {
    'primary': (0.2, 0.4, 0.7, 1),
    'primary_light': (0.3, 0.5, 0.8, 1),
    'secondary': (0.95, 0.95, 0.95, 1),
    'accent': (0.9, 0.9, 0.9, 1),
    'light': (1, 1, 1, 1),
    'dark': (0.2, 0.2, 0.2, 1),
    'dark_light': (0.4, 0.4, 0.4, 1),
    'border': (0.6, 0.6, 0.8, 1),
    'header': (0.15, 0.35, 0.65, 1),
    'sidebar': (0.98, 0.98, 0.98, 1),
    'hover': (0.9, 0.95, 1, 1),
    'success': (0.2, 0.6, 0.3, 1),
    'warning': (0.9, 0.6, 0.1, 1),
    'error': (0.8, 0.2, 0.2, 1),
    'button_primary': (0.25, 0.45, 0.75, 1),
    'button_secondary': (0.4, 0.6, 0.9, 1),
    'button_accent': (0.7, 0.3, 0.5, 1),
}


def arabic_text(text):
    if text is None:
        return ""
    try:
        reshaped_text = arabic_reshaper.reshape(text)
        bidi_text = get_display(reshaped_text)
        return bidi_text
    except Exception:
        return str(text)


# ==================== إدخال نصي عربي ====================
class ArabicTextInput(TextInput):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.font_name = 'ArabicFont'
        self.font_size = dp(15)
        self.background_color = COLORS['light']
        self.foreground_color = COLORS['dark']
        self.cursor_color = COLORS['primary']
        self.padding = [dp(12), dp(10)]
        self.size_hint_y = None
        self.height = dp(45)


# ==================== عناصر واجهة ====================
class ModernButton(Button):
    def __init__(self, button_color=None, border_color=None, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ''
        self.background_color = (0, 0, 0, 0)
        self.color = COLORS['light']
        self.font_name = 'ArabicFont'
        self.font_size = dp(16)
        self.size_hint_y = None
        self.height = dp(40)
        self.border_radius = dp(10)

        self.button_color = button_color or COLORS['button_primary']
        self.border_color = border_color or COLORS['border']

        with self.canvas.before:
            self.bg_color = Color(*self.button_color)
            self.rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[self.border_radius])
            self.border_color_obj = Color(*self.border_color)
            self.border_rect = Line(
                rounded_rectangle=(self.x, self.y, self.width, self.height, self.border_radius),
                width=1.5
            )

        self.bind(pos=self.update_rect, size=self.update_rect)

    def update_rect(self, *args):
        self.rect.pos = self.pos
        self.rect.size = self.size
        self.border_rect.rounded_rectangle = (
            self.x, self.y, self.width, self.height, self.border_radius
        )

    def on_press(self):
        anim = Animation(background_color=(0.8, 0.8, 0.8, 0.3), duration=0.1)
        anim.start(self)

    def on_release(self):
        anim = Animation(background_color=(0, 0, 0, 0), duration=0.3)
        anim.start(self)


class ProfessionalBackButton(ModernButton):
    def __init__(self, **kwargs):
        super().__init__(
            text=arabic_text('← العودة للرئيسية'),
            button_color=COLORS['button_secondary'],
            border_color=COLORS['border'],
            **kwargs
        )
        self.size_hint_x = None
        self.width = dp(150)
        self.height = dp(33)
        self.font_size = dp(13)
        self.padding = [dp(10), dp(2)]
        self.border_radius = dp(8)


def create_back_header(callback):
    header = ColoredCardLayout(color=COLORS['primary'], orientation='horizontal')
    header.size_hint_y = None
    header.height = dp(45)
    header.padding = [dp(10), dp(6)]

    btn = ProfessionalBackButton()
    btn.bind(on_press=callback)
    header.add_widget(btn)
    return header


class SidebarButton(ModernButton):
    def __init__(self, **kwargs):
        super().__init__(
            button_color=COLORS['sidebar'],
            border_color=COLORS['border'],
            **kwargs
        )
        self.color = COLORS['dark']
        self.font_size = dp(15)
        self.height = dp(35)
        self.halign = 'right'
        self.valign = 'middle'
        self.text_size = (None, None)
        self.border_radius = dp(8)
        self.padding = [dp(15), dp(10)]

    def update_rect(self, *args):
        self.rect.pos = self.pos
        self.rect.size = self.size
        self.border_rect.rounded_rectangle = (
            self.x, self.y, self.width, self.height, self.border_radius
        )


class CardLayout(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.orientation = 'vertical'
        self.spacing = dp(5)
        self.padding = [dp(15), dp(15)]
        self.size_hint_y = None
        self.border_radius = dp(12)

        with self.canvas.before:
            self.bg_color = Color(*COLORS['light'])
            self.bg_rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[self.border_radius])
            self.border_color = Color(*COLORS['border'])
            self.border_rect = Line(
                rounded_rectangle=(self.x, self.y, self.width, self.height, self.border_radius),
                width=1.2
            )

        self.bind(pos=self.update_rect, size=self.update_rect)

    def update_rect(self, *args):
        self.bg_rect.pos = self.pos
        self.bg_rect.size = self.size
        self.border_rect.rounded_rectangle = (
            self.x, self.y, self.width, self.height, self.border_radius
        )


class ColoredCardLayout(CardLayout):
    def __init__(self, color=COLORS['light'], **kwargs):
        super().__init__(**kwargs)
        self.bg_color.rgba = color


class HeaderLabel(Label):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.font_name = 'ArabicFont'
        self.font_size = dp(18)
        self.color = COLORS['dark']
        self.bold = True
        self.size_hint_y = None
        self.height = dp(20)


class ContentLabel(Label):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.font_name = 'ArabicFont'
        self.font_size = dp(14)
        self.color = COLORS['dark_light']
        self.text_size = (None, None)
        self.valign = 'top'
        self.halign = 'right'


# ==================== شاشة القفل ====================
class LoginScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = 'login'
        self.build_ui()

    def build_ui(self):
        self.root_layout = BoxLayout(
            orientation='vertical',
            padding=[dp(12), dp(10), dp(12), dp(10)],
            spacing=dp(5)
        )

        self.top_spacer = BoxLayout(size_hint_y=0.05)
        self.root_layout.add_widget(self.top_spacer)

        self.card = ColoredCardLayout(color=COLORS['light'])
        self.card.size_hint_y = None
        self.card.height = dp(220)
        self.card.spacing = dp(3)
        self.card.padding = [dp(10), dp(8)]

        inner = BoxLayout(
            orientation='vertical',
            spacing=dp(4),
            size_hint_y=None
        )
        inner.bind(minimum_height=inner.setter('height'))

        inner.add_widget(HeaderLabel(
            text=arabic_text('🔒 النظام المتكامل'),
            color=COLORS['primary'],
            font_size=dp(15),
            size_hint_y=None,
            height=dp(22)
        ))

        inner.add_widget(ContentLabel(
            text=arabic_text('الرجاء إدخال كلمة السر للدخول'),
            color=COLORS['dark_light'],
            font_size=dp(11),
            size_hint_y=None,
            height=dp(16),
            halign='center'
        ))

        self.password_input = ArabicTextInput(
            password=True,
            hint_text=arabic_text('كلمة السر'),
            multiline=False
        )
        self.password_input.height = dp(36)
        self.password_input.bind(on_text_validate=self.try_login)
        inner.add_widget(self.password_input)

        self.error_label = Label(
            text='',
            font_name='ArabicFont',
            font_size=dp(10),
            color=COLORS['error'],
            size_hint_y=None,
            height=dp(14)
        )
        inner.add_widget(self.error_label)

        login_btn = ModernButton(
            text=arabic_text('دخول'),
            button_color=COLORS['button_primary']
        )
        login_btn.height = dp(36)
        login_btn.bind(on_press=self.try_login)
        inner.add_widget(login_btn)

        exit_btn = ModernButton(
            text=arabic_text('خروج'),
            button_color=COLORS['error']
        )
        exit_btn.height = dp(32)
        exit_btn.font_size = dp(13)
        exit_btn.bind(on_press=lambda *a: App.get_running_app().stop())
        inner.add_widget(exit_btn)

        self.card.add_widget(inner)
        self.root_layout.add_widget(self.card)

        self.bottom_spacer = BoxLayout(size_hint_y=0.6)
        self.root_layout.add_widget(self.bottom_spacer)

        self.add_widget(self.root_layout)

    def on_enter(self):
        Clock.schedule_once(
            lambda dt: setattr(self.password_input, 'focus', True), 0.3
        )

    def try_login(self, *args):
        pwd = self.password_input.text or ''
        if not pwd:
            self.error_label.text = arabic_text('الرجاء إدخال كلمة السر')
            return

        if pwd == get_open_password():
            self.error_label.text = ''
            self.password_input.text = ''
            try:
                Window.release_all_keyboards()
            except Exception:
                pass
            self.manager.current = 'main'
        else:
            self.error_label.text = arabic_text('كلمة السر غير صحيحة')
            self.password_input.text = ''


# ==================== الشاشة الرئيسية ====================
class MainScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = 'main'
        self.build_ui()

    def build_ui(self):
        main_layout = BoxLayout(orientation='horizontal', spacing=0)
        sidebar = self.create_sidebar()
        content_area = self.create_content_area()
        main_layout.add_widget(sidebar)
        main_layout.add_widget(content_area)
        self.add_widget(main_layout)

    def create_sidebar(self):
        sidebar = BoxLayout(
            orientation='vertical',
            size_hint=(0.5, 1),
            spacing=dp(8),
            padding=[dp(8), dp(12), dp(8), dp(12)]
        )
        sidebar.add_widget(self.create_sidebar_header())
        sidebar.add_widget(self.create_navigation_section())
        sidebar.add_widget(self.create_sidebar_footer())
        return sidebar

    def create_sidebar_header(self):
        header_card = ColoredCardLayout(color=COLORS['primary_light'])
        header_card.size_hint_y = 0.15
        header_card.padding = [dp(12), dp(10)]

        app_title = HeaderLabel(text=arabic_text('النظام المتكامل'), color=COLORS['light'], font_size=dp(16))
        user_info = ContentLabel(text=arabic_text('مدير النظام'), color=COLORS['light'], font_size=dp(13))

        header_card.add_widget(app_title)
        header_card.add_widget(user_info)
        return header_card

    def create_navigation_section(self):
        nav_card = CardLayout()
        nav_card.size_hint_y = 0.7

        nav_scroll = ScrollView(
            size_hint=(1, 1),
            do_scroll_x=False,
            bar_width=dp(4),
            bar_color=(0.7, 0.7, 0.7, 0.5)
        )

        nav_layout = BoxLayout(orientation='vertical', size_hint_y=None, spacing=dp(4))
        nav_layout.bind(minimum_height=nav_layout.setter('height'))

        menu_groups = [
            {
                'title': 'البحث والبيانات',
                'items': [
                    ('بحث بالمراجع', self.open_search_app),
                ]
            },
            {
                'title': 'الحسابات والإحصائيات',
                'items': [
                    ('حساب النسبة', self.run_nosba),
                    ('ارقام الأعمدة', self.run_R_amod),
                ]
            },
            {
                'title': 'إستيراد وتصدير البيانات',
                'items': [
                    ('استيراد البيانات', self.run_import),
                    ('تصدير CSV', self.run_export_module),
                ]
            },
            {
                'title': 'التعديل والإدارة',
                'items': [
                    ('تعديل المنشاء', self.run_t_mansha),
                    ('تعديل المركز', self.run_tadil_amod_markz),
                    ('حذف وترتيب المسلسل', self.run_hatf_imv4_imm),
                ]
            }
        ]

        for group in menu_groups:
            group_label = ContentLabel(
                text=arabic_text(group['title']),
                color=COLORS['primary'],
                font_size=dp(12),
                bold=True,
                size_hint_y=None,
                height=dp(15)
            )
            nav_layout.add_widget(group_label)

            for text, callback in group['items']:
                btn = SidebarButton(text=arabic_text(text))
                btn.bind(on_press=callback)
                nav_layout.add_widget(btn)

            nav_layout.add_widget(BoxLayout(size_hint_y=None, height=dp(8)))

        nav_scroll.add_widget(nav_layout)
        nav_card.add_widget(nav_scroll)
        return nav_card

    def create_sidebar_footer(self):
        footer_card = CardLayout()
        footer_card.size_hint_y = 0.18
        footer_card.spacing = dp(6)

        info_btn = SidebarButton(text=arabic_text('معلومات التطبيق'))
        info_btn.bind(on_press=self.show_app_info)

        pwd_btn = SidebarButton(text=arabic_text('🔑 تغيير كلمة السر'))
        pwd_btn.bind(on_press=self.show_change_password_popup)

        exit_btn = SidebarButton(text=arabic_text('الخروج من البرنامج'))
        exit_btn.bg_color.rgba = COLORS['error']
        exit_btn.color = COLORS['light']
        exit_btn.bind(on_press=self.exit_application)

        footer_card.add_widget(info_btn)
        footer_card.add_widget(pwd_btn)
        footer_card.add_widget(exit_btn)
        return footer_card

    def create_content_area(self):
        content_area = BoxLayout(
            orientation='vertical',
            size_hint=(0.7, 1),
            spacing=dp(12),
            padding=[dp(15), dp(15)]
        )
        content_area.add_widget(self.create_header_section())
        content_area.add_widget(self.create_welcome_section())
        content_area.add_widget(self.create_stats_section())
        content_area.add_widget(self.create_info_section())
        return content_area

    def create_header_section(self):
        header_card = ColoredCardLayout(color=COLORS['primary'])
        header_card.size_hint_y = 0.12
        header_card.orientation = 'horizontal'
        header_card.padding = [dp(20), dp(10)]
        header_card.add_widget(HeaderLabel(text=arabic_text('لوحة التحكم الرئيسية'), color=COLORS['light'], font_size=dp(20)))
        return header_card

    def create_welcome_section(self):
        welcome_card = CardLayout()
        welcome_card.size_hint_y = 0.28
        welcome_card.add_widget(HeaderLabel(text=arabic_text('مرحباً بك في النظام المتكامل'), color=COLORS['primary']))
        welcome_card.add_widget(ContentLabel(
            text=arabic_text('''• نظام متكامل لإدارة العمليات الجمركية
• واجهة مبسطة وسهلة الاستخدام
• أدوات متقدمة للبحث والحسابات
• إدارة شاملة للبيانات والباركود'''),
            font_size=dp(14),
            halign='right'
        ))
        return welcome_card

    def create_stats_section(self):
        stats_card = CardLayout()
        stats_card.size_hint_y = 0.25
        stats_card.orientation = 'vertical'
        stats_card.add_widget(HeaderLabel(text=arabic_text('إحصائيات سريعة'), color=COLORS['primary']))
        stats_grid = BoxLayout(orientation='horizontal', spacing=dp(10))
        stats_grid.add_widget(self.create_stat_card('الميزات المتاحة', '12', COLORS['primary']))
        stats_grid.add_widget(self.create_stat_card('حالة النظام', 'مستقر', COLORS['success']))
        stats_grid.add_widget(self.create_stat_card('الإصدار', '2.0', COLORS['warning']))
        stats_card.add_widget(stats_grid)
        return stats_card

    def create_stat_card(self, title, value, color):
        stat_card = ColoredCardLayout(color=color)
        stat_card.size_hint = (0.33, 1)
        stat_card.padding = [dp(10), dp(10)]
        stat_card.spacing = dp(5)
        stat_card.add_widget(HeaderLabel(text=str(value), color=COLORS['light'], font_size=dp(16)))
        stat_card.add_widget(ContentLabel(text=arabic_text(title), color=COLORS['light'], font_size=dp(11)))
        return stat_card

    def create_info_section(self):
        info_card = CardLayout()
        info_card.size_hint_y = 0.35
        info_card.add_widget(HeaderLabel(text=arabic_text('معلومات النظام'), color=COLORS['primary']))
        info_card.add_widget(ContentLabel(
            text=arabic_text(f'''حالة النظام:
• الخطوط العربية: ✅ مثبتة
• مكتبات النص: ✅ جاهزة
• المساحة المتاحة: {self.get_available_space()}
• الإصدار: 2.0 - التحديث الأخير: 2025

التحديثات القادمة:
• تحسينات في الأداء
• ميزات بحث متقدمة
• تقارير إحصائية'''),
            font_size=dp(13),
            halign='right'
        ))
        return info_card

    def get_available_space(self):
        try:
            stat = os.statvfs(_APP_BASE_DIR)
            available_gb = (stat.f_bavail * stat.f_frsize) / (1024 ** 3)
            return f"{available_gb:.1f} GB"
        except Exception:
            return "غير معروف"

    def show_app_info(self, instance):
        app_info = arabic_text(f"""
معلومات التطبيق:

التطبيق: النظام المتكامل
الإصدار: 2.0
الوصف: نظام متكامل لإدارة البيانات الجمركية

الميزات المتاحة:
• البحث في المراجع الجمركية
• استيراد وتصدير البيانات
• حسابات النسب والإحصائيات
• إدارة الباركود والمسلسلات

حالة النظام:
• الخطوط العربية: ✅ مثبتة
• المكتبات: ✅ جاهزة
• المساحة: {self.get_available_space()}
        """)
        self.show_modern_popup("معلومات التطبيق", app_info)

    def show_modern_popup(self, title, message):
        content = BoxLayout(orientation='vertical', spacing=dp(15), padding=dp(20))
        message_scroll = ScrollView(size_hint=(1, 0.8))
        message_label = ContentLabel(text=message, font_size=dp(15), halign='right')
        message_scroll.add_widget(message_label)

        btn_layout = BoxLayout(orientation='horizontal', spacing=dp(10), size_hint_y=0.2)
        ok_btn = ModernButton(text=arabic_text("موافق"))
        btn_layout.add_widget(ok_btn)

        content.add_widget(message_scroll)
        content.add_widget(btn_layout)

        popup = Popup(
            title=arabic_text(title),
            content=content,
            size_hint=(0.85, 0.7),
            title_size=dp(18),
            title_color=COLORS['primary'],
            separator_color=COLORS['primary'],
        )
        popup.background_normal = ''
        popup.background_color = COLORS['light']

        ok_btn.bind(on_press=popup.dismiss)
        popup.open()

    # ==================== تغيير كلمة سر فتح البرنامج ====================
    def show_change_password_popup(self, instance):
        content = BoxLayout(orientation='vertical', spacing=dp(10), padding=dp(20))

        content.add_widget(ContentLabel(text=arabic_text('كلمة السر الحالية:'),
                                        size_hint_y=None, height=dp(22), halign='right'))
        old_input = ArabicTextInput(password=True, hint_text=arabic_text('كلمة السر الحالية'))
        content.add_widget(old_input)

        content.add_widget(ContentLabel(text=arabic_text('كلمة السر الجديدة:'),
                                        size_hint_y=None, height=dp(22), halign='right'))
        new_input = ArabicTextInput(password=True, hint_text=arabic_text('كلمة السر الجديدة'))
        content.add_widget(new_input)

        content.add_widget(ContentLabel(text=arabic_text('تأكيد كلمة السر الجديدة:'),
                                        size_hint_y=None, height=dp(22), halign='right'))
        confirm_input = ArabicTextInput(password=True, hint_text=arabic_text('أعد كتابة كلمة السر'))
        content.add_widget(confirm_input)

        status_label = Label(text='', font_name='ArabicFont', font_size=dp(12),
                             color=COLORS['error'], size_hint_y=None, height=dp(18))
        content.add_widget(status_label)

        btn_row = BoxLayout(orientation='horizontal', spacing=dp(10),
                            size_hint_y=None, height=dp(42))
        save_btn = ModernButton(text=arabic_text('حفظ'), button_color=COLORS['success'])
        cancel_btn = ModernButton(text=arabic_text('إلغاء'), button_color=COLORS['button_secondary'])
        btn_row.add_widget(save_btn)
        btn_row.add_widget(cancel_btn)
        content.add_widget(btn_row)

        popup = Popup(
            title=arabic_text('تغيير كلمة السر'),
            content=content,
            size_hint=(0.9, 0.65),
            title_size=dp(18),
            title_color=COLORS['primary'],
            separator_color=COLORS['primary'],
        )
        popup.background_normal = ''
        popup.background_color = COLORS['light']

        def on_save(*args):
            old_p = old_input.text or ''
            new_p = new_input.text or ''
            conf_p = confirm_input.text or ''
            if not old_p or not new_p or not conf_p:
                status_label.text = arabic_text('يرجى ملء جميع الحقول')
                return
            if len(new_p) < 4:
                status_label.text = arabic_text('كلمة السر الجديدة قصيرة جداً')
                return
            if new_p != conf_p:
                status_label.text = arabic_text('كلمة السر الجديدة والتأكيد غير متطابقين')
                return
            if old_p != get_open_password():
                status_label.text = arabic_text('كلمة السر الحالية غير صحيحة')
                return
            if set_open_password(new_p):
                status_label.color = COLORS['success']
                status_label.text = arabic_text('تم تغيير كلمة السر بنجاح')
                Clock.schedule_once(lambda dt: popup.dismiss(), 1.2)
            else:
                status_label.color = COLORS['error']
                status_label.text = arabic_text('فشل حفظ كلمة السر')

        save_btn.bind(on_press=on_save)
        cancel_btn.bind(on_press=popup.dismiss)
        popup.open()

    # ==================== تصدير CSV ====================
    def run_export_module(self, instance):
        self.show_export_password_dialog()

    def show_export_password_dialog(self):
        content = BoxLayout(orientation='vertical', spacing=dp(10), padding=dp(20))

        content.add_widget(ContentLabel(
            text=arabic_text('أدخل كلمة سر التصدير للمتابعة'),
            size_hint_y=None, height=dp(22), halign='center'
        ))

        pwd_input = ArabicTextInput(password=True, hint_text=arabic_text('كلمة سر التصدير'))
        content.add_widget(pwd_input)

        status_label = Label(
            text='', font_name='ArabicFont', font_size=dp(12),
            color=COLORS['error'], size_hint_y=None, height=dp(18)
        )
        content.add_widget(status_label)

        btn_row = BoxLayout(orientation='horizontal', spacing=dp(10),
                            size_hint_y=None, height=dp(42))
        ok_btn = ModernButton(text=arabic_text('تحقق'), button_color=COLORS['success'])
        cancel_btn = ModernButton(text=arabic_text('إلغاء'), button_color=COLORS['button_secondary'])
        btn_row.add_widget(ok_btn)
        btn_row.add_widget(cancel_btn)
        content.add_widget(btn_row)

        change_btn = ModernButton(
            text=arabic_text('🔑 تغيير كلمة سر التصدير'),
            button_color=COLORS['warning']
        )
        change_btn.height = dp(36)
        change_btn.font_size = dp(13)
        content.add_widget(change_btn)

        popup = Popup(
            title=arabic_text('تأكيد التصدير'),
            content=content,
            size_hint=(0.9, 0.6),
            title_size=dp(18),
            title_color=COLORS['primary'],
            separator_color=COLORS['primary'],
        )
        popup.background_normal = ''
        popup.background_color = COLORS['light']

        def on_ok(*args):
            pwd = pwd_input.text or ''
            if not pwd:
                status_label.text = arabic_text('الرجاء إدخال كلمة السر')
                return
            if pwd == get_export_password():
                status_label.color = COLORS['success']
                status_label.text = arabic_text('تم التحقق ✅')
                Clock.schedule_once(
                    lambda dt: (popup.dismiss(), self._do_open_export()), 0.4
                )
            else:
                status_label.color = COLORS['error']
                status_label.text = arabic_text('كلمة السر غير صحيحة')
                pwd_input.text = ''

        def on_change_export_pwd(*args):
            popup.dismiss()
            self.show_change_export_password_dialog()

        ok_btn.bind(on_press=on_ok)
        cancel_btn.bind(on_press=popup.dismiss)
        pwd_input.bind(on_text_validate=on_ok)
        change_btn.bind(on_press=on_change_export_pwd)
        popup.open()

    def _do_open_export(self):
        screen = self.manager.load_export_module_screen()
        if screen:
            self.manager.current = 'export_module'

    def show_change_export_password_dialog(self):
        content = BoxLayout(orientation='vertical', spacing=dp(10), padding=dp(20))

        content.add_widget(ContentLabel(text=arabic_text('كلمة سر التصدير الحالية:'),
                                        size_hint_y=None, height=dp(22), halign='right'))
        old_input = ArabicTextInput(password=True, hint_text=arabic_text('كلمة سر التصدير الحالية'))
        content.add_widget(old_input)

        content.add_widget(ContentLabel(text=arabic_text('كلمة سر التصدير الجديدة:'),
                                        size_hint_y=None, height=dp(22), halign='right'))
        new_input = ArabicTextInput(password=True, hint_text=arabic_text('كلمة سر التصدير الجديدة'))
        content.add_widget(new_input)

        content.add_widget(ContentLabel(text=arabic_text('تأكيد كلمة سر التصدير:'),
                                        size_hint_y=None, height=dp(22), halign='right'))
        confirm_input = ArabicTextInput(password=True, hint_text=arabic_text('أعد كتابة كلمة سر التصدير'))
        content.add_widget(confirm_input)

        status_label = Label(text='', font_name='ArabicFont', font_size=dp(12),
                             color=COLORS['error'], size_hint_y=None, height=dp(18))
        content.add_widget(status_label)

        btn_row = BoxLayout(orientation='horizontal', spacing=dp(10),
                            size_hint_y=None, height=dp(42))
        save_btn = ModernButton(text=arabic_text('حفظ'), button_color=COLORS['success'])
        cancel_btn = ModernButton(text=arabic_text('إلغاء'), button_color=COLORS['button_secondary'])
        btn_row.add_widget(save_btn)
        btn_row.add_widget(cancel_btn)
        content.add_widget(btn_row)

        popup = Popup(
            title=arabic_text('تغيير كلمة سر التصدير'),
            content=content,
            size_hint=(0.9, 0.65),
            title_size=dp(18),
            title_color=COLORS['primary'],
            separator_color=COLORS['primary'],
        )
        popup.background_normal = ''
        popup.background_color = COLORS['light']

        def on_save(*args):
            old_p = old_input.text or ''
            new_p = new_input.text or ''
            conf_p = confirm_input.text or ''
            if not old_p or not new_p or not conf_p:
                status_label.text = arabic_text('يرجى ملء جميع الحقول')
                return
            if len(new_p) < 4:
                status_label.text = arabic_text('كلمة السر الجديدة قصيرة جداً')
                return
            if new_p != conf_p:
                status_label.text = arabic_text('كلمة السر الجديدة والتأكيد غير متطابقين')
                return
            if old_p != get_export_password():
                status_label.text = arabic_text('كلمة سر التصدير الحالية غير صحيحة')
                return
            if set_export_password(new_p):
                status_label.color = COLORS['success']
                status_label.text = arabic_text('تم تغيير كلمة سر التصدير بنجاح')
                Clock.schedule_once(lambda dt: popup.dismiss(), 1.2)
            else:
                status_label.color = COLORS['error']
                status_label.text = arabic_text('فشل حفظ كلمة السر')

        save_btn.bind(on_press=on_save)
        cancel_btn.bind(on_press=popup.dismiss)
        popup.open()

    # ==================== انتقالات الشاشات ====================
    def open_search_app(self, instance):
        screen = self.manager.load_search_screen()
        if screen:
            self.manager.current = 'search'

    def run_nosba(self, instance):
        screen = self.manager.load_nosba_screen()
        if screen:
            self.manager.current = 'nosba'

    def run_import(self, instance):
        screen = self.manager.load_import_screen()
        if screen:
            self.manager.current = 'import'

    def run_R_amod(self, instance):
        screen = self.manager.load_r_amod_screen()
        if screen:
            self.manager.current = 'R_amod'

    def run_t_mansha(self, instance):
        screen = self.manager.load_t_mansha_screen()
        if screen:
            self.manager.current = 't_mansha'

    def run_tadil_amod_markz(self, instance):
        screen = self.manager.load_tadil_amod_markz_screen()
        if screen:
            self.manager.current = 'tadil_amod_markz'

    def run_hatf_imv4_imm(self, instance):
        screen = self.manager.load_hatf_imv4_imm_screen()
        if screen:
            self.manager.current = 'hatf_imv4_imm'

    def exit_application(self, instance):
        if 'launcher_go_back' in globals():
            launcher_go_back()
        else:
            App.get_running_app().stop()


# ==================== الشاشات الفرعية ====================
class SearchScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = 'search'
        self.search_widget = None
        self.build_ui()

    def build_ui(self):
        self.main_layout = BoxLayout(orientation='vertical', spacing=0)
        self.main_layout.add_widget(create_back_header(self.go_back_to_main))
        self.content_container = BoxLayout()
        self.content_container.padding = [0, dp(8), 0, 0]
        self.main_layout.add_widget(self.content_container)
        self.add_widget(self.main_layout)

    def load_search_content(self):
        try:
            self.content_container.clear_widgets()
            mod = importlib.import_module('search_maraga')
            _inject_paths(mod)
            search_widget = mod.create_search_widget()
            self.content_container.add_widget(search_widget)
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.content_container.add_widget(Label(
                text=arabic_text(f'خطأ في تحميل البحث: {str(e)}'),
                font_name='ArabicFont',
                font_size='16sp',
                color=(0.9, 0.2, 0.2, 1)
            ))

    def on_enter(self):
        self.load_search_content()

    def go_back_to_main(self, instance=None):
        self.manager.current = 'main'


class NosbaScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = 'nosba'
        self.build_ui()

    def build_ui(self):
        main_layout = BoxLayout(orientation='vertical', spacing=0)
        main_layout.add_widget(create_back_header(self.go_back_to_main))
        self.content_container = BoxLayout()
        self.content_container.padding = [0, dp(8), 0, 0]
        main_layout.add_widget(self.content_container)
        self.add_widget(main_layout)

    def load_nosba_content(self):
        try:
            self.content_container.clear_widgets()
            mod = importlib.import_module('nospa')
            _inject_paths(mod)
            widget = mod.create_search_widget()
            self.content_container.add_widget(widget)
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.content_container.add_widget(Label(
                text=arabic_text(f'خطأ في تحميل حساب النسبة: {str(e)}'),
                font_name='ArabicFont',
                font_size='16sp',
                color=(0.9, 0.2, 0.2, 1)
            ))

    def on_enter(self):
        self.load_nosba_content()

    def go_back_to_main(self, instance=None):
        self.manager.current = 'main'


class ImportScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = 'import'
        self.build_ui()

    def build_ui(self):
        main_layout = BoxLayout(orientation='vertical', spacing=0)
        main_layout.add_widget(create_back_header(self.go_back_to_main))
        self.content_container = BoxLayout()
        self.content_container.padding = [0, dp(8), 0, 0]
        main_layout.add_widget(self.content_container)
        self.add_widget(main_layout)

    def load_import_content(self):
        try:
            self.content_container.clear_widgets()
            try:
                mod = importlib.import_module('db_import')
            except ImportError:
                mod = importlib.import_module('import')
            _inject_paths(mod)
            widget = mod.create_search_widget()
            self.content_container.add_widget(widget)
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.content_container.add_widget(Label(
                text=arabic_text(f'خطأ في تحميل الاستيراد: {str(e)}'),
                font_name='ArabicFont',
                font_size='16sp',
                color=(0.9, 0.2, 0.2, 1)
            ))

    def on_enter(self):
        self.load_import_content()

    def go_back_to_main(self, instance=None):
        self.manager.current = 'main'


class RAmodScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = 'R_amod'
        self.build_ui()

    def build_ui(self):
        main_layout = BoxLayout(orientation='vertical', spacing=0)
        main_layout.add_widget(create_back_header(self.go_back_to_main))
        self.content_container = BoxLayout()
        self.content_container.padding = [0, dp(8), 0, 0]
        main_layout.add_widget(self.content_container)
        self.add_widget(main_layout)

    def load_content(self):
        try:
            self.content_container.clear_widgets()
            mod = importlib.import_module('R_amod')
            _inject_paths(mod)
            widget = mod.create_columns_widget()
            if hasattr(widget, 'set_back_callback'):
                widget.set_back_callback(self.go_back_to_main)
            self.content_container.add_widget(widget)
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.content_container.add_widget(Label(
                text=arabic_text(f'خطأ في تحميل أرقام الأعمدة: {str(e)}'),
                font_name='ArabicFont',
                font_size='16sp',
                color=(0.9, 0.2, 0.2, 1)
            ))

    def on_enter(self):
        self.load_content()

    def go_back_to_main(self, instance=None):
        self.manager.current = 'main'


class TManshaScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = 't_mansha'
        self.build_ui()

    def build_ui(self):
        main_layout = BoxLayout(orientation='vertical', spacing=0)
        main_layout.add_widget(create_back_header(self.go_back_to_main))
        self.content_container = BoxLayout()
        self.content_container.padding = [0, dp(8), 0, 0]
        main_layout.add_widget(self.content_container)
        self.add_widget(main_layout)

    def load_content(self):
        try:
            self.content_container.clear_widgets()
            mod = importlib.import_module('t_mansha')
            _inject_paths(mod)
            widget = mod.create_countries_widget()
            if hasattr(widget, 'set_back_callback'):
                widget.set_back_callback(self.go_back_to_main)
            self.content_container.add_widget(widget)
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.content_container.add_widget(Label(
                text=arabic_text(f'خطأ في تحميل تعديل المنشاء: {str(e)}'),
                font_name='ArabicFont',
                font_size='16sp',
                color=(0.9, 0.2, 0.2, 1)
            ))

    def on_enter(self):
        self.load_content()

    def go_back_to_main(self, instance=None):
        self.manager.current = 'main'


class TadilAmodMarkzScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = 'tadil_amod_markz'
        self.build_ui()

    def build_ui(self):
        main_layout = BoxLayout(orientation='vertical', spacing=0)
        main_layout.add_widget(create_back_header(self.go_back_to_main))
        self.content_container = BoxLayout()
        self.content_container.padding = [0, dp(8), 0, 0]
        main_layout.add_widget(self.content_container)
        self.add_widget(main_layout)

    def load_content(self):
        try:
            self.content_container.clear_widgets()
            mod = importlib.import_module('tadil_amod_markz')
            _inject_paths(mod)
            widget = mod.create_countries_widget()
            if hasattr(widget, 'set_back_callback'):
                widget.set_back_callback(self.go_back_to_main)
            self.content_container.add_widget(widget)
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.content_container.add_widget(Label(
                text=arabic_text(f'خطأ في تحميل تعديل المركز: {str(e)}'),
                font_name='ArabicFont',
                font_size='16sp',
                color=(0.9, 0.2, 0.2, 1)
            ))

    def on_enter(self):
        self.load_content()

    def go_back_to_main(self, instance=None):
        self.manager.current = 'main'


class ExportModuleScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = 'export_module'
        self.build_ui()

    def build_ui(self):
        main_layout = BoxLayout(orientation='vertical', spacing=0)
        main_layout.add_widget(create_back_header(self.go_back_to_main))
        self.content_container = BoxLayout()
        self.content_container.padding = [0, dp(8), 0, 0]
        main_layout.add_widget(self.content_container)
        self.add_widget(main_layout)

    def load_content(self):
        try:
            self.content_container.clear_widgets()
            mod = importlib.import_module('export_module')
            _inject_paths(mod)
            widget = mod.create_export_widget()
            if hasattr(widget, 'set_back_callback'):
                widget.set_back_callback(self.go_back_to_main)
            self.content_container.add_widget(widget)
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.content_container.add_widget(Label(
                text=arabic_text(f'خطأ في تحميل التصدير: {str(e)}'),
                font_name='ArabicFont',
                font_size='16sp',
                color=(0.9, 0.2, 0.2, 1)
            ))

    def on_enter(self):
        self.load_content()

    def go_back_to_main(self, instance=None):
        self.manager.current = 'main'


class HatfImv4ImmScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = 'hatf_imv4_imm'
        self.build_ui()

    def build_ui(self):
        main_layout = BoxLayout(orientation='vertical', spacing=0)
        main_layout.add_widget(create_back_header(self.go_back_to_main))
        self.content_container = BoxLayout()
        self.content_container.padding = [0, dp(8), 0, 0]
        main_layout.add_widget(self.content_container)
        self.add_widget(main_layout)

    def load_content(self):
        try:
            self.content_container.clear_widgets()
            mod = importlib.import_module('hatf_imv4_imm')
            _inject_paths(mod)
            widget = mod.create_database_manager_widget()
            if hasattr(widget, 'set_back_callback'):
                widget.set_back_callback(self.go_back_to_main)
            self.content_container.add_widget(widget)
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.content_container.add_widget(Label(
                text=arabic_text(f'خطأ في تحميل حذف وترتيب المسلسل: {str(e)}'),
                font_name='ArabicFont',
                font_size='16sp',
                color=(0.9, 0.2, 0.2, 1)
            ))

    def on_enter(self):
        self.load_content()

    def go_back_to_main(self, instance=None):
        self.manager.current = 'main'


# ==================== إدارة الشاشات ====================
class CustomScreenManager(ScreenManager):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.loaded_screens = {}

    def load_screen(self, screen_name, screen_class):
        if screen_name not in self.loaded_screens:
            try:
                screen = screen_class()
                self.add_widget(screen)
                self.loaded_screens[screen_name] = True
                return screen
            except Exception as e:
                import traceback
                traceback.print_exc()
                return None
        return self.get_screen(screen_name)

    def load_search_screen(self):
        return self.load_screen('search', SearchScreen)

    def load_nosba_screen(self):
        return self.load_screen('nosba', NosbaScreen)

    def load_import_screen(self):
        return self.load_screen('import', ImportScreen)

    def load_r_amod_screen(self):
        return self.load_screen('R_amod', RAmodScreen)

    def load_t_mansha_screen(self):
        return self.load_screen('t_mansha', TManshaScreen)

    def load_tadil_amod_markz_screen(self):
        return self.load_screen('tadil_amod_markz', TadilAmodMarkzScreen)

    def load_export_module_screen(self):
        return self.load_screen('export_module', ExportModuleScreen)

    def load_hatf_imv4_imm_screen(self):
        return self.load_screen('hatf_imv4_imm', HatfImv4ImmScreen)


# ==================== التطبيق ====================
class MainApp(App):
    def build(self):
        Window.clearcolor = COLORS['secondary']
        Window.softinput_mode = 'resize'

        sm = CustomScreenManager()
        sm.add_widget(LoginScreen())
        sm.add_widget(MainScreen())
        sm.current = 'login'
        return sm


if __name__ == '__main__':
    MainApp().run()
