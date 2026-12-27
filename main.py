from kivy.app import App
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.popup import Popup
from kivy.core.window import Window
from kivy.core.text import LabelBase
from kivy.graphics import Color, Rectangle, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.animation import Animation
from bidi.algorithm import get_display
import arabic_reshaper
import importlib.util
import sys
import os

# تسجيل الخط العربي
import os
from kivy.core.text import LabelBase
from kivy.resources import resource_find

def register_arabic_font_safe():
    # إذا كان مسجلاً مسبقاً في Kivy لا تفعل شيئاً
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

    # احتياطي أخير حتى لا ينهار Kivy أبداً
    return 'Roboto'

FONT_NAME = register_arabic_font_safe()

# ألوان التصميم المحسّن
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
    """دالة لمعالجة النص العربي وعرضه بشكل صحيح"""
    if text is None:
        return ""
    try:
        reshaped_text = arabic_reshaper.reshape(text)
        bidi_text = get_display(reshaped_text)
        return bidi_text
    except:
        return str(text)

class ModernButton(Button):
    """زر عصري بزوايا مستديرة وتأثيرات"""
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
            self.rect = RoundedRectangle(
                pos=self.pos, 
                size=self.size,
                radius=[self.border_radius]
            )
            self.border_color_obj = Color(*self.border_color)
            self.border_rect = Line(
                rounded_rectangle=(
                    self.x, self.y, self.width, self.height, self.border_radius
                ),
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
    """زر عودة محترف بحجم متوافق مع الشريط العلوي لمنع التداخل"""
    def __init__(self, **kwargs):
        super().__init__(
            text=arabic_text('← العودة للرئيسية'),
            button_color=COLORS['button_secondary'],
            border_color=COLORS['border'],
            **kwargs
        )
        self.size_hint_x = None
        self.width = dp(150)
        # تعديل الارتفاع ليكون أصغر من الشريط لكي لا يبرز
        self.height = dp(33)  
        self.font_size = dp(13)
        self.padding = [dp(10), dp(2)]
        self.border_radius = dp(8)

def create_back_header(callback):
    """
    دالة موحدة لإنشاء شريط العودة العلوي
    تضمن عدم تداخل الزر مع المحتوى الذي يليه
    """
    header = ColoredCardLayout(color=COLORS['primary'], orientation='horizontal')
    header.size_hint_y = None
    header.height = dp(45)  # ارتفاع الشريط
    header.padding = [dp(10), dp(6)]  # هوامش داخلية تمنع خروج الزر
    
    btn = ProfessionalBackButton()
    btn.bind(on_press=callback)
    
    header.add_widget(btn)
    return header

class SidebarButton(ModernButton):
    """زر القائمة الجانبية المحسّن"""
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
    """بطاقة محسنة بمظهر حديث"""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.orientation = 'vertical'
        self.spacing = dp(5)
        self.padding = [dp(15), dp(15)]
        self.size_hint_y = None
        self.border_radius = dp(12)
        
        with self.canvas.before:
            self.bg_color = Color(*COLORS['light'])
            self.bg_rect = RoundedRectangle(
                pos=self.pos, 
                size=self.size,
                radius=[self.border_radius]
            )
            self.border_color = Color(*COLORS['border'])
            self.border_rect = Line(
                rounded_rectangle=(
                    self.x, self.y, self.width, self.height, self.border_radius
                ),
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
    """بطاقة ملونة"""
    def __init__(self, color=COLORS['light'], **kwargs):
        super().__init__(**kwargs)
        self.bg_color.rgba = color

class HeaderLabel(Label):
    """تسمية للعناوين"""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.font_name = 'ArabicFont'
        self.font_size = dp(18)
        self.color = COLORS['dark']
        self.bold = True
        self.size_hint_y = None
        self.height = dp(20)

class ContentLabel(Label):
    """تسمية للمحتوى"""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.font_name = 'ArabicFont'
        self.font_size = dp(14)
        self.color = COLORS['dark_light']
        self.text_size = (None, None)
        self.valign = 'top'
        self.halign = 'right'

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
        sidebar_header = self.create_sidebar_header()
        sidebar.add_widget(sidebar_header)
        nav_section = self.create_navigation_section()
        sidebar.add_widget(nav_section)
        sidebar_footer = self.create_sidebar_footer()
        sidebar.add_widget(sidebar_footer)
        return sidebar

    def create_sidebar_header(self):
        header_card = ColoredCardLayout(color=COLORS['primary_light'])
        header_card.size_hint_y = 0.15
        header_card.padding = [dp(12), dp(10)]
        
        app_title = HeaderLabel(
            text=arabic_text('النظام المتكامل'),
            color=COLORS['light'],
            font_size=dp(16)
        )
        
        user_info = ContentLabel(
            text=arabic_text('مدير النظام'),
            color=COLORS['light'],
            font_size=dp(13)
        )
        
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
        
        nav_layout = BoxLayout(
            orientation='vertical', 
            size_hint_y=None, 
            spacing=dp(4)
        )
        nav_layout.bind(minimum_height=nav_layout.setter('height'))
        
        menu_groups = [
            {
                'title': 'البحث والبيانات',
                'items': [
                    ('بحث بالمراجع', self.open_search_app),
                    ('باركود متعدد المنشاء', self.run_barkod_mtadd_mansha),
                    ('باركود مختلف القيم', self.run_barkod_kim_mkhtlfa),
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
            
            spacer = BoxLayout(size_hint_y=None, height=dp(8))
            nav_layout.add_widget(spacer)
        
        nav_scroll.add_widget(nav_layout)
        nav_card.add_widget(nav_scroll)
        return nav_card

    def create_sidebar_footer(self):
        footer_card = CardLayout()
        footer_card.size_hint_y = 0.12
        footer_card.spacing = dp(6)
        
        info_btn = SidebarButton(
            text=arabic_text('معلومات التطبيق'),
            background_color=(0, 0, 0, 0)
        )
        info_btn.bind(on_press=self.show_app_info)
        
        exit_btn = SidebarButton(
            text=arabic_text('الرجوع للواجهه')
        )
        with exit_btn.canvas.before:
            exit_btn.bg_color.rgba = COLORS['error']
        exit_btn.color = COLORS['light']
        exit_btn.bind(on_press=self.exit_application)
        
        footer_card.add_widget(info_btn)
        footer_card.add_widget(exit_btn)
        return footer_card

    def create_content_area(self):
        content_area = BoxLayout(
            orientation='vertical',
            size_hint=(0.7, 1),
            spacing=dp(12),
            padding=[dp(15), dp(15)]
        )
        header_section = self.create_header_section()
        content_area.add_widget(header_section)
        
        welcome_section = self.create_welcome_section()
        content_area.add_widget(welcome_section)
        
        stats_section = self.create_stats_section()
        content_area.add_widget(stats_section)
        
        info_section = self.create_info_section()
        content_area.add_widget(info_section)
        return content_area

    def create_header_section(self):
        header_card = ColoredCardLayout(color=COLORS['primary'])
        header_card.size_hint_y = 0.12
        header_card.orientation = 'horizontal'
        header_card.padding = [dp(20), dp(10)]
        
        title_label = HeaderLabel(
            text=arabic_text('لوحة التحكم الرئيسية'),
            color=COLORS['light'],
            font_size=dp(20)
        )
        header_card.add_widget(title_label)
        return header_card

    def create_welcome_section(self):
        welcome_card = CardLayout()
        welcome_card.size_hint_y = 0.28
        
        welcome_title = HeaderLabel(
            text=arabic_text('مرحباً بك في النظام المتكامل'),
            color=COLORS['primary']
        )
        
        welcome_content = ContentLabel(
            text=arabic_text('''• نظام متكامل لإدارة العمليات الجمركية
• واجهة مبسطة وسهلة الاستخدام
• أدوات متقدمة للبحث والحسابات
• إدارة شاملة للبيانات والباركود'''),
            font_size=dp(14),
            halign='right'
        )
        
        welcome_card.add_widget(welcome_title)
        welcome_card.add_widget(welcome_content)
        return welcome_card

    def create_stats_section(self):
        stats_card = CardLayout()
        stats_card.size_hint_y = 0.25
        stats_card.orientation = 'vertical'
        
        stats_title = HeaderLabel(
            text=arabic_text('إحصائيات سريعة'),
            color=COLORS['primary']
        )
        
        stats_grid = BoxLayout(orientation='horizontal', spacing=dp(10))
        
        stat1 = self.create_stat_card('الميزات المتاحة', '12', COLORS['primary'])
        stat2 = self.create_stat_card('حالة النظام', 'مستقر', COLORS['success'])
        stat3 = self.create_stat_card('الإصدار', '2.0', COLORS['warning'])
        
        stats_grid.add_widget(stat1)
        stats_grid.add_widget(stat2)
        stats_grid.add_widget(stat3)
        
        stats_card.add_widget(stats_title)
        stats_card.add_widget(stats_grid)
        return stats_card

    def create_stat_card(self, title, value, color):
        stat_card = ColoredCardLayout(color=color)
        stat_card.size_hint = (0.33, 1)
        stat_card.padding = [dp(10), dp(10)]
        stat_card.spacing = dp(5)
        
        value_label = HeaderLabel(
            text=str(value),
            color=COLORS['light'],
            font_size=dp(16)
        )
        
        title_label = ContentLabel(
            text=arabic_text(title),
            color=COLORS['light'],
            font_size=dp(11)
        )
        
        stat_card.add_widget(value_label)
        stat_card.add_widget(title_label)
        return stat_card

    def create_info_section(self):
        info_card = CardLayout()
        info_card.size_hint_y = 0.35
        
        info_title = HeaderLabel(
            text=arabic_text('معلومات النظام'),
            color=COLORS['primary']
        )
        
        system_info = ContentLabel(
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
        )
        
        info_card.add_widget(info_title)
        info_card.add_widget(system_info)
        return info_card

    def get_available_space(self):
        try:
            stat = os.statvfs('/storage/emulated/0')
            available_gb = (stat.f_bavail * stat.f_frsize) / (1024 ** 3)
            return f"{available_gb:.1f} GB"
        except:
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
        message_label = ContentLabel(
            text=message,
            font_size=dp(15),
            halign='right'
        )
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
            background=''
        )
        
        ok_btn.bind(on_press=popup.dismiss)
        popup.open()

    def open_search_app(self, instance):
        search_screen = self.manager.load_search_screen()
        if search_screen:
            self.manager.current = 'search'

    def run_nosba(self, instance):
        nosba_screen = self.manager.load_nosba_screen()
        if nosba_screen:
            self.manager.current = 'nosba'

    def run_import(self, instance):
        import_screen = self.manager.load_import_screen()
        if import_screen:
            self.manager.current = 'import'
    
    def run_barkod_mtadd_mansha(self, instance):
        barkod_mtadd_mansha_screen = self.manager.load_barkod_mtadd_mansha_screen()
        if barkod_mtadd_mansha_screen:
            self.manager.current = 'barkod_mtadd_mansha'
    
    def run_barkod_kim_mkhtlfa(self, instance):
        screen = self.manager.load_barkod_kim_mkhtlfa_screen()
        if screen:
            self.manager.current = 'barkod_kim_mkhtlfa'
    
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
    
    def run_export_module(self, instance):
        screen = self.manager.load_export_module_screen()
        if screen:
            self.manager.current = 'export_module'
    
    def run_hatf_imv4_imm(self, instance):
        screen = self.manager.load_hatf_imv4_imm_screen()
        if screen:
            self.manager.current = 'hatf_imv4_imm'
    
    def get_available_files(self):
        try:
            bas_path = "/storage/emulated/0/bas"
            if os.path.exists(bas_path):
                files = os.listdir(bas_path)
                py_files = [f for f in files if f.endswith('.py')]
                return "\n".join([f"• {f}" for f in py_files])
            else:
                return "المجلد غير موجود"
        except Exception as e:
            return f"خطأ في قراءة الملفات: {str(e)}"
    
    def exit_application(self, instance):
        if 'launcher_go_back' in globals():
            launcher_go_back()
        else:
            App.get_running_app().stop()


# ==========================================
# الشاشات الأخرى مع تصحيح أزرار العودة
# ==========================================

class SearchScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = 'search'
        self.search_widget = None
        self.build_ui()
    
    def build_ui(self):
        self.main_layout = BoxLayout(orientation='vertical', spacing=0)
        
        # استخدام الدالة الموحدة لشريط العودة
        back_header = create_back_header(self.go_back_to_main)
        self.main_layout.add_widget(back_header)
        
        # مساحة لمحتوى البحث مع هامش علوي لمنع التداخل
        self.content_container = BoxLayout()
        self.content_container.padding = [0, dp(8), 0, 0]
        self.main_layout.add_widget(self.content_container)
        
        self.add_widget(self.main_layout)
    
    def load_search_content(self):
        try:
            self.content_container.clear_widgets()
            spec = importlib.util.spec_from_file_location("search_maraga", "search_maraga.py")
            search_module = importlib.util.module_from_spec(spec)
            sys.modules["search_maraga"] = search_module
            spec.loader.exec_module(search_module)
            
            search_widget = search_module.create_search_widget()
            self.content_container.add_widget(search_widget)
        except Exception as e:
            error_label = Label(
                text=arabic_text(f'خطأ في تحميل البحث: {str(e)}'),
                font_name='ArabicFont',
                font_size='18sp',
                color=(0.9, 0.2, 0.2, 1)
            )
            self.content_container.add_widget(error_label)
            print(f"Error loading search: {e}")
    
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
        
        back_header = create_back_header(self.go_back_to_main)
        main_layout.add_widget(back_header)
        
        self.content_container = BoxLayout()
        self.content_container.padding = [0, dp(8), 0, 0]
        main_layout.add_widget(self.content_container)
        
        self.add_widget(main_layout)
    
    def load_nosba_content(self):
        try:
            self.content_container.clear_widgets()
            spec = importlib.util.spec_from_file_location("nospa", "nospa.py")
            nosba_module = importlib.util.module_from_spec(spec)
            sys.modules["nospa"] = nosba_module
            spec.loader.exec_module(nosba_module)
            
            nosba_widget = nosba_module.create_search_widget()
            self.content_container.add_widget(nosba_widget)
        except Exception as e:
            error_label = Label(
                text=arabic_text(f'خطأ في تحميل حساب النسبة: {str(e)}'),
                font_name='ArabicFont',
                font_size='18sp',
                color=(0.9, 0.2, 0.2, 1)
            )
            self.content_container.add_widget(error_label)
            print(f"Error loading nosba: {e}")
    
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
        
        back_header = create_back_header(self.go_back_to_main)
        main_layout.add_widget(back_header)
        
        self.content_container = BoxLayout()
        self.content_container.padding = [0, dp(8), 0, 0]
        main_layout.add_widget(self.content_container)
        
        self.add_widget(main_layout)
    
    def load_import_content(self):
        try:
            self.content_container.clear_widgets()
            spec = importlib.util.spec_from_file_location("import", "import.py")
            import_module = importlib.util.module_from_spec(spec)
            sys.modules["import"] = import_module
            spec.loader.exec_module(import_module)
            
            import_widget = import_module.create_search_widget()
            self.content_container.add_widget(import_widget)
        except Exception as e:
            error_label = Label(
                text=arabic_text(f'خطأ في تحميل الاستيراد: {str(e)}'),
                font_name='ArabicFont',
                font_size='18sp',
                color=(0.9, 0.2, 0.2, 1)
            )
            self.content_container.add_widget(error_label)
            print(f"Error loading import: {e}")
    
    def on_enter(self):
        self.load_import_content()
    
    def go_back_to_main(self, instance=None):
        self.manager.current = 'main'


class BarkodMtaddManshaScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = 'barkod_mtadd_mansha'
        self.build_ui()
    
    def build_ui(self):
        main_layout = BoxLayout(orientation='vertical', spacing=0)
        
        back_header = create_back_header(self.go_back_to_main)
        main_layout.add_widget(back_header)
        
        self.content_container = BoxLayout()
        self.content_container.padding = [0, dp(8), 0, 0]
        main_layout.add_widget(self.content_container)
        
        self.add_widget(main_layout)
    
    def load_barkod_mtadd_mansha_content(self):
        try:
            self.content_container.clear_widgets()
            from barkod_mtadd_mansha import create_barcode_widget
            barkod_widget = create_barcode_widget()
            
            if hasattr(barkod_widget, 'on_back_callback'):
                barkod_widget.on_back_callback = self.go_back_to_main
            
            self.content_container.add_widget(barkod_widget)
        except Exception as e:
            error_label = Label(
                text=arabic_text(f'خطأ في تحميل باركود متعدد المنشاء: {str(e)}'),
                font_name='ArabicFont',
                font_size='18sp',
                color=(0.9, 0.2, 0.2, 1)
            )
            self.content_container.add_widget(error_label)
            print(f"Error loading barkod_mtadd_mansha: {e}")
    
    def on_enter(self):
        self.load_barkod_mtadd_mansha_content()
    
    def go_back_to_main(self, instance=None):
        self.manager.current = 'main'


class BarkodKimMkhtlfaScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = 'barkod_kim_mkhtlfa'
        self.search_term = ""
        self.build_ui()
    
    def build_ui(self):
        main_layout = BoxLayout(orientation='vertical', spacing=0)
        
        back_header = create_back_header(self.go_back_to_main)
        main_layout.add_widget(back_header)
        
        self.content_container = BoxLayout()
        self.content_container.padding = [0, dp(8), 0, 0]
        main_layout.add_widget(self.content_container)
        
        self.add_widget(main_layout)
    
    def load_barkod_kim_mkhtlfa_content(self):
        try:
            self.content_container.clear_widgets()
            from barkod_kim_mkhtlfa import create_kima_widget
            barkod_widget = create_kima_widget()
            
            if hasattr(barkod_widget, 'set_search_term') and self.search_term:
                barkod_widget.set_search_term(self.search_term)
            
            if hasattr(barkod_widget, 'set_back_callback'):
                barkod_widget.set_back_callback(self.go_back_to_main)
            
            self.content_container.add_widget(barkod_widget)
        except ImportError as e:
            self.show_error(arabic_text(f'لم يتم العثور على ملف باركود متعدد القيم: {str(e)}'))
        except Exception as e:
            self.show_error(arabic_text(f'خطأ في تحميل باركود متعدد القيم: {str(e)}'))
    
    def set_search_term(self, search_term):
        self.search_term = search_term
    
    def show_error(self, error_message):
        self.content_container.clear_widgets()
        error_label = Label(
            text=error_message,
            font_name='ArabicFont',
            font_size='18sp',
            color=(0.9, 0.2, 0.2, 1)
        )
        self.content_container.add_widget(error_label)
    
    def on_enter(self):
        self.load_barkod_kim_mkhtlfa_content()
    
    def go_back_to_main(self, instance=None):
        self.manager.current = 'main'
        

class RAmodScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = 'R_amod'
        self.build_ui()
    
    def build_ui(self):
        main_layout = BoxLayout(orientation='vertical', spacing=0)
        
        back_header = create_back_header(self.go_back_to_main)
        main_layout.add_widget(back_header)
        
        self.content_container = BoxLayout()
        self.content_container.padding = [0, dp(8), 0, 0]
        main_layout.add_widget(self.content_container)
        
        self.add_widget(main_layout)
    
    def load_r_amod_content(self):
        try:
            self.content_container.clear_widgets()
            from R_amod import create_columns_widget
            columns_widget = create_columns_widget()
            
            if hasattr(columns_widget, 'set_back_callback'):
                columns_widget.set_back_callback(self.go_back_to_main)
            
            self.content_container.add_widget(columns_widget)
        except ImportError as e:
            self.show_error(arabic_text(f'لم يتم العثور على ملف ارقام الاعمده: {str(e)}'))
        except Exception as e:
            self.show_error(arabic_text(f'خطأ في تحميل ارقام الاعمده: {str(e)}'))
    
    def show_error(self, error_message):
        self.content_container.clear_widgets()
        error_label = Label(
            text=error_message,
            font_name='ArabicFont',
            font_size='18sp',
            color=(0.9, 0.2, 0.2, 1)
        )
        self.content_container.add_widget(error_label)
    
    def on_enter(self):
        self.load_r_amod_content()
    
    def go_back_to_main(self, instance=None):
        self.manager.current = 'main'


class TManshaScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = 't_mansha'
        self.build_ui()
    
    def build_ui(self):
        main_layout = BoxLayout(orientation='vertical', spacing=0)
        
        back_header = create_back_header(self.go_back_to_main)
        main_layout.add_widget(back_header)
        
        self.content_container = BoxLayout()
        self.content_container.padding = [0, dp(8), 0, 0]
        main_layout.add_widget(self.content_container)
        
        self.add_widget(main_layout)
    
    def load_tmansha_content(self):
        try:
            self.content_container.clear_widgets()
            from t_mansha import create_countries_widget
            countries_widget = create_countries_widget()
            
            if hasattr(countries_widget, 'set_back_callback'):
                countries_widget.set_back_callback(self.go_back_to_main)
            
            self.content_container.add_widget(countries_widget)
        except ImportError as e:
            self.show_error(arabic_text(f'لم يتم العثور على ملف تعديل المنشاء: {str(e)}'))
        except Exception as e:
            self.show_error(arabic_text(f'خطأ في تحميل تعديل المنشاء: {str(e)}'))
            import traceback
            print(f"تفاصيل الخطأ: {traceback.format_exc()}")
    
    def show_error(self, error_message):
        self.content_container.clear_widgets()
        error_label = Label(
            text=error_message,
            font_name='ArabicFont',
            font_size='18sp',
            color=(0.9, 0.2, 0.2, 1)
        )
        self.content_container.add_widget(error_label)
    
    def on_enter(self):
        self.load_tmansha_content()
    
    def go_back_to_main(self, instance=None):
        self.manager.current = 'main'


class TadilAmodMarkzScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = 'tadil_amod_markz'
        self.build_ui()
    
    def build_ui(self):
        main_layout = BoxLayout(orientation='vertical', spacing=0)
        
        back_header = create_back_header(self.go_back_to_main)
        main_layout.add_widget(back_header)
        
        self.content_container = BoxLayout()
        self.content_container.padding = [0, dp(8), 0, 0]
        main_layout.add_widget(self.content_container)
        
        self.add_widget(main_layout)
    
    def load_tadil_amod_markz_content(self):
        try:
            self.content_container.clear_widgets()
            from tadil_amod_markz import create_countries_widget
            countries_widget = create_countries_widget()
            
            if hasattr(countries_widget, 'set_back_callback'):
                countries_widget.set_back_callback(self.go_back_to_main)
            
            self.content_container.add_widget(countries_widget)
        except ImportError as e:
            self.show_error(arabic_text(f'لم يتم العثور على ملف تعديل المركز: {str(e)}'))
        except Exception as e:
            self.show_error(arabic_text(f'خطأ في تحميل تعديل المركز: {str(e)}'))
    
    def show_error(self, error_message):
        self.content_container.clear_widgets()
        error_label = Label(
            text=error_message,
            font_name='ArabicFont',
            font_size='18sp',
            color=(0.9, 0.2, 0.2, 1)
        )
        self.content_container.add_widget(error_label)
    
    def on_enter(self):
        self.load_tadil_amod_markz_content()
    
    def go_back_to_main(self, instance=None):
        self.manager.current = 'main'


class ExportModuleScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = 'export_module'
        self.build_ui()
    
    def build_ui(self):
        main_layout = BoxLayout(orientation='vertical', spacing=0)
        
        back_header = create_back_header(self.go_back_to_main)
        main_layout.add_widget(back_header)
        
        self.content_container = BoxLayout()
        self.content_container.padding = [0, dp(8), 0, 0]
        main_layout.add_widget(self.content_container)
        
        self.add_widget(main_layout)
    
    def load_export_content(self):
        try:
            self.content_container.clear_widgets()
            from export_module import create_export_widget
            export_widget = create_export_widget()
            
            if hasattr(export_widget, 'set_back_callback'):
                export_widget.set_back_callback(self.go_back_to_main)
            
            self.content_container.add_widget(export_widget)
        except ImportError as e:
            self.show_error(arabic_text(f'لم يتم العثور على ملف التصدير: {str(e)}'))
        except Exception as e:
            self.show_error(arabic_text(f'خطأ في تحميل التصدير: {str(e)}'))
    
    def show_error(self, error_message):
        self.content_container.clear_widgets()
        error_label = Label(
            text=error_message,
            font_name='ArabicFont',
            font_size='18sp',
            color=(0.9, 0.2, 0.2, 1)
        )
        self.content_container.add_widget(error_label)
    
    def on_enter(self):
        self.load_export_content()
    
    def go_back_to_main(self, instance=None):
        self.manager.current = 'main'


class HatfImv4ImmScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = 'hatf_imv4_imm'
        self.build_ui()
    
    def build_ui(self):
        main_layout = BoxLayout(orientation='vertical', spacing=0)
        
        back_header = create_back_header(self.go_back_to_main)
        main_layout.add_widget(back_header)
        
        self.content_container = BoxLayout()
        self.content_container.padding = [0, dp(8), 0, 0]
        main_layout.add_widget(self.content_container)
        
        self.add_widget(main_layout)
    
    def load_hatf_imv4_imm_content(self):
        try:
            self.content_container.clear_widgets()
            from hatf_imv4_imm import create_database_manager_widget
            db_manager_widget = create_database_manager_widget()
            
            if hasattr(db_manager_widget, 'set_back_callback'):
                db_manager_widget.set_back_callback(self.go_back_to_main)
            
            self.content_container.add_widget(db_manager_widget)
        except ImportError as e:
            self.show_error(arabic_text(f'لم يتم العثور على ملف حذف وترتيب المسلسل: {str(e)}'))
        except Exception as e:
            self.show_error(arabic_text(f'خطأ في تحميل حذف وترتيب المسلسل: {str(e)}'))
    
    def show_error(self, error_message):
        self.content_container.clear_widgets()
        error_label = Label(
            text=error_message,
            font_name='ArabicFont',
            font_size='18sp',
            color=(0.9, 0.2, 0.2, 1)
        )
        self.content_container.add_widget(error_label)
    
    def on_enter(self):
        self.load_hatf_imv4_imm_content()
    
    def go_back_to_main(self, instance=None):
        self.manager.current = 'main'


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
                print(f"Error loading {screen_name} screen: {e}")
                return None
        else:
            return self.get_screen(screen_name)
    
    def load_search_screen(self):
        return self.load_screen('search', SearchScreen)
    
    def load_nosba_screen(self):
        return self.load_screen('nosba', NosbaScreen)
    
    def load_import_screen(self):
        return self.load_screen('import', ImportScreen)
    
    def load_barkod_mtadd_mansha_screen(self):
        return self.load_screen('barkod_mtadd_mansha', BarkodMtaddManshaScreen)
    
    def load_barkod_kim_mkhtlfa_screen(self):
        return self.load_screen('barkod_kim_mkhtlfa', BarkodKimMkhtlfaScreen)
    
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


class MainApp(App):
    def build(self):
        Window.clearcolor = COLORS['secondary']
        sm = CustomScreenManager()
        sm.add_widget(MainScreen())
        return sm

if __name__ == '__main__':
    MainApp().run()
