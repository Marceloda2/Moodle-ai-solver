import flet as ft
import os
import threading
import re
import time
from plyer import notification
from db_manager import DBManager
from ai_agent import AIAgent
from pdf_maker import PDFMaker
from scraper_engine import ScraperEngine
from diagram_engine import DiagramEngine

# --- UI/UX PRO MAX: DESIGN SYSTEM TOKENS ---
THEMES = {
    "light": {
        "primary": "#E11D48",
        "success": "#10B981",
        "bg": "#F4F4F5",
        "surface": "#FFFFFF",
        "border": "#E4E4E7",
        "text": "#09090B",
        "text_sub": "#52525B",
        "glass": "#E6F4F5",
    },
    "dark": {
        "primary": "#F43F5E",
        "success": "#059669",
        "bg": "#09090B",
        "surface": "#18181B",
        "border": "#27272A",
        "text": "#FAFAFA",
        "text_sub": "#A1A1AA",
        "glass": "#09090B",
    }
}

class MoodleFletApp:
    def __init__(self, page: ft.Page):
        self.page = page
        self.page.title = "ESPOCH | Moodle AI Commander v6.0 PRO"
        self.page.theme_mode = ft.ThemeMode.LIGHT
        self.page.window.width = 1350
        self.page.window.height = 950
        self.page.padding = 0
        self.page.spacing = 0
        
        self.current_nav_index = 0

        self.page.fonts = {
            "TechMono": "https://github.com/google/fonts/raw/main/apache/jetbrainsmono/JetBrainsMono%5Bwght%5D.ttf",
            "Outfit": "https://github.com/google/fonts/raw/main/ofl/outfit/Outfit%5Bwght%5D.ttf"
        }

        # PRO MAX Dynamic Semantic Theme
        def create_scheme(mode):
            return ft.ColorScheme(
                primary=THEMES[mode]["primary"],
                on_primary_container=THEMES[mode]["success"],
                background=THEMES[mode]["bg"],
                surface=THEMES[mode]["surface"],
                outline=THEMES[mode]["border"],
                on_background=THEMES[mode]["text"],
                on_surface_variant=THEMES[mode]["text_sub"],
            )

        self.page.theme = ft.Theme(font_family="Outfit", visual_density=ft.VisualDensity.COMPACT, color_scheme=create_scheme("light"))
        self.page.dark_theme = ft.Theme(font_family="Outfit", visual_density=ft.VisualDensity.COMPACT, color_scheme=create_scheme("dark"))

        self.apply_theme_colors()

        self.db = DBManager()
        self.ai_model = self.db.get_setting("ai_model", "meta-llama/llama-3.3-70b-instruct:free")
        self.ai_provider = self.db.get_setting("ai_provider", "openrouter")
        self.ai = AIAgent(self.db.get_setting("api_key", ""), self.ai_model, self.ai_provider)
        self.scraper = ScraperEngine(self.log)

        self.setup_ui()

    def apply_theme_colors(self):
        mode = "dark" if self.page.theme_mode == ft.ThemeMode.DARK else "light"
        c = THEMES[mode]
        self.cl_primary  = c["primary"]
        self.cl_success  = c["success"]
        self.cl_bg       = c["bg"]
        self.cl_surface  = c["surface"]
        self.cl_border   = c["border"]
        self.cl_text     = c["text"]
        self.cl_text_sub = c["text_sub"]
        self.page.bgcolor = self.cl_bg

    def toggle_theme(self, e):
        self.page.theme_mode = ft.ThemeMode.DARK if self.page.theme_mode == ft.ThemeMode.LIGHT else ft.ThemeMode.LIGHT
        self.apply_theme_colors()  # Actualiza las variables Python con los nuevos colores
        e.control.icon = ft.Icons.LIGHT_MODE if self.page.theme_mode == ft.ThemeMode.DARK else ft.Icons.DARK_MODE

        # Propagar los nuevos colores a todos los contenedores ya renderizados
        for container in [self.tasks_container, self.forums_container,
                          self.files_container, self.content_container]:
            container.bgcolor = self.cl_bg

        self.header.bgcolor = self.cl_bg
        self.header.border = ft.border.only(bottom=ft.border.BorderSide(1, self.cl_border))
        self.rail.bgcolor = self.cl_bg

        self.log_view.bgcolor = self.cl_surface
        self.log_view.border = ft.border.all(1, self.cl_border)

        self.url_input.bgcolor = self.cl_surface
        self.url_input.border_color = self.cl_border
        self.url_input.focused_border_color = self.cl_primary

        self.config_view.content.controls[0].color = self.cl_text  # Title

        self.page.update()

    def notify(self, title, msg, type="info"):
        try:
            notification.notify(title=title, message=msg, app_name="Moodle AI", timeout=5)
        except: pass
        
        colors = {"info": self.cl_text, "success": self.cl_success, "error": self.cl_primary}
        icons = {"info": ft.Icons.INFO_OUTLINE, "success": ft.Icons.CHECK_CIRCLE_OUTLINE, "error": ft.Icons.ERROR_OUTLINE}
        
        self.page.open(
            ft.SnackBar(
                content=ft.Row([
                    ft.Icon(icons.get(type, ft.Icons.INFO), color=colors.get(type, self.cl_text), size=28),
                    ft.Column([
                        ft.Text(title, weight=ft.FontWeight.BOLD, color=self.cl_text, size=15),
                        ft.Text(msg, color=self.cl_text_sub, size=13)
                    ], spacing=2, expand=True)
                ]),
                bgcolor=self.cl_surface,
                behavior=ft.SnackBarBehavior.FLOATING,
                margin=24,
                elevation=16,
                shape=ft.RoundedRectangleBorder(radius=16),
                show_close_icon=True,
                close_icon_color=self.cl_text_sub,
                duration=4000
            )
        )

    def setup_ui(self):
        # 1. SIDEBAR
        self.rail = ft.NavigationRail(
            selected_index=0,
            label_type=ft.NavigationRailLabelType.ALL,
            min_width=110,
            extended=False,
            bgcolor=self.cl_bg,
            indicator_color=self.cl_primary,
            destinations=[
                ft.NavigationRailDestination(icon=ft.Icons.DASHBOARD, label="Tareas"),
                ft.NavigationRailDestination(icon=ft.Icons.FORUM, label="Foros"),
                ft.NavigationRailDestination(icon=ft.Icons.FOLDER_ZIP, label="PDFs"),
                ft.NavigationRailDestination(icon=ft.Icons.TERMINAL, label="Consola"),
                ft.NavigationRailDestination(icon=ft.Icons.TUNE, label="Ajustes"),
                ft.NavigationRailDestination(icon=ft.Icons.DATA_OBJECT, label="Dev"),
            ],
            on_change=self.on_nav_change,
        )

        # 2. HEADER
        self.url_input = ft.TextField(
            hint_text="URL del curso Moodle...",
            expand=True,
            bgcolor=self.cl_surface,
            border_color=self.cl_border,
            focused_border_color=self.cl_primary,
            border_radius=10,
            prefix_icon=ft.Icons.LINK,
            content_padding=ft.padding.only(left=15, top=10, right=15, bottom=10),
            text_size=14,
        )

        self.scan_btn = ft.Container(
            content=ft.Row([
                ft.Icon(ft.Icons.RADAR, color="white", size=20),
                ft.Text("INICIAR ESCANEO", weight=ft.FontWeight.BOLD, size=13, color="white")
            ], alignment=ft.MainAxisAlignment.CENTER),
            width=200,
            on_click=self.start_scan,
            bgcolor=self.cl_primary,
            padding=ft.padding.only(left=15, top=10, right=15, bottom=10),
            border_radius=10,
            ink=True,
            border=ft.border.all(1, "transparent")
        )

        self.header = ft.Container(
            content=ft.Row([
                ft.Container(
                    content=ft.Column([
                        ft.Text("ESPOCH", size=10, weight=ft.FontWeight.BOLD, color=self.cl_primary),
                        ft.Text("MOODLE COMMANDER", size=22, weight=ft.FontWeight.BOLD, color=self.cl_text),
                    ], spacing=0),
                    width=250
                ),
                self.url_input,
                ft.Container(width=15),
                self.scan_btn,
                ft.Container(width=20),
                ft.IconButton(
                    icon=ft.Icons.DARK_MODE if self.page.theme_mode == ft.ThemeMode.LIGHT else ft.Icons.LIGHT_MODE,
                    icon_color=self.cl_text_sub,
                    icon_size=24,
                    tooltip="Cambiar Tema",
                    on_click=self.toggle_theme,
                ),
            ], alignment=ft.MainAxisAlignment.START, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            padding=ft.padding.only(left=30, top=20, right=30, bottom=20),
            bgcolor=self.cl_bg,
            border=ft.border.only(bottom=ft.border.BorderSide(1, self.cl_border)),
        )

        # 3. VIEWS
        self.task_list  = ft.GridView(expand=True, max_extent=500, child_aspect_ratio=2.2, spacing=20, run_spacing=20, padding=30)
        self.forum_list = ft.GridView(expand=True, max_extent=500, child_aspect_ratio=2.2, spacing=20, run_spacing=20, padding=30)
        self.file_list  = ft.ListView(expand=True, spacing=15, padding=30)

        # Wrap each list view in a bgcolor container to prevent black canvas
        self.tasks_container  = ft.Container(content=self.task_list,  expand=True, bgcolor=self.cl_bg)
        self.forums_container = ft.Container(content=self.forum_list, expand=True, bgcolor=self.cl_bg)
        self.files_container  = ft.Container(content=self.file_list,  expand=True, bgcolor=self.cl_bg)

        self.log_text = ft.Text(value="", font_family="TechMono", size=13, color=self.cl_success)
        self.log_view = ft.Container(
            content=ft.Column([
                ft.Text("SYSTEM LOG", size=15, weight=ft.FontWeight.BOLD, color=self.cl_text_sub),
                ft.Divider(color=self.cl_border, height=15),
                ft.Column([self.log_text], scroll=ft.ScrollMode.ALWAYS, expand=True)
            ], expand=True),
            padding=30, bgcolor=self.cl_surface, margin=20, border_radius=12, border=ft.border.all(1, self.cl_border)
        )

        self.setup_config_view()
        self.setup_devtools_view()

        self.views = [self.tasks_container, self.forums_container, self.files_container, self.log_view, self.config_view, self.devtools_view]
        self.content_container = ft.Container(content=self.views[0], expand=True, bgcolor=self.cl_bg)

        self.page.add(
            ft.Row([
                self.rail,
                ft.VerticalDivider(width=1, color=self.cl_border),
                ft.Column([
                    self.header,
                    self.content_container
                ], expand=True, spacing=0, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
            ], expand=True, spacing=0)
        )

    def create_technical_card(self, title, subtitle, status, icon, on_action, is_done=False):
        status_color = self.cl_success if is_done else self.cl_primary

        progress_bar = ft.ProgressBar(value=None, color=self.cl_primary, bgcolor=self.cl_border, visible=False, height=5, border_radius=5)
        progress_label = ft.Text("", size=11, color=self.cl_text_sub, visible=False, weight=ft.FontWeight.W_500)

        def show_progress(step_text, value=None):
            progress_bar.visible = True
            progress_label.visible = True
            progress_label.value = step_text
            progress_bar.value = value
            self.page.update()

        def hide_progress():
            progress_bar.visible = False
            progress_label.visible = False
            self.page.update()

        def handle_action(e):
            on_action(e, show_progress, hide_progress)

        card_container = ft.Container(
            content=ft.Column([
                ft.Row([
                    ft.Icon(icon, color=status_color, size=30),
                    ft.Column([
                        ft.Text(title, size=16, weight=ft.FontWeight.BOLD, color=self.cl_text, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                        ft.Text(subtitle, size=13, color=self.cl_text_sub),
                    ], expand=True, spacing=2),
                ], alignment=ft.MainAxisAlignment.START, vertical_alignment=ft.CrossAxisAlignment.START),
                ft.Container(expand=True),
                ft.Row([
                    ft.Container(
                        content=ft.Text(status, size=11, weight=ft.FontWeight.BOLD, color="white"), 
                        padding=ft.padding.only(left=10, top=5, right=10, bottom=5), bgcolor=status_color, border_radius=10
                    ),
                    ft.Container(expand=True),
                    ft.IconButton(icon=ft.Icons.REFRESH, icon_color=self.cl_text_sub, tooltip="Re-resolver", on_click=handle_action, visible=is_done),
                    ft.IconButton(
                        icon=ft.Icons.AUTO_AWESOME if not is_done else ft.Icons.CHECK_CIRCLE, 
                        icon_color=self.cl_primary if not is_done else self.cl_success, 
                        on_click=handle_action, disabled=is_done
                    )
                ], vertical_alignment=ft.CrossAxisAlignment.CENTER),
                progress_label,
                progress_bar,
            ]),
            padding=20, bgcolor=self.cl_surface, border_radius=12, border=ft.border.all(1, self.cl_border),
            animate=ft.Animation(200, "easeIn"),
            scale=1.0
        )

        def on_hover_card(e):
            card_container.scale = 1.01 if e.data == "true" else 1.0
            card_container.border = ft.border.all(1, status_color) if e.data == "true" else ft.border.all(1, self.cl_border)
            card_container.update()

        card_container.on_hover = on_hover_card
        return card_container

    def setup_config_view(self):
        def custom_field(label, value, multiline=False):
            return ft.TextField(
                label=label, value=value, multiline=multiline, min_lines=3 if multiline else 1,
                bgcolor=self.cl_surface, border_color=self.cl_border, focused_border_color=self.cl_primary,
                border_radius=10, content_padding=ft.padding.only(left=15, top=10, right=15, bottom=10), text_size=14, expand=True
            )

        # ── Información de usuario ────────────────────────────────────────────
        self.user_fullname = custom_field("Nombre Completo", self.db.get_setting("user_fullname", "Estudiante"))
        self.user_university = custom_field("Universidad", self.db.get_setting("user_university", "ESPOCH"))
        self.user_faculty = custom_field("Facultad", self.db.get_setting("user_faculty", "FIE"))
        self.user_career = custom_field("Carrera", self.db.get_setting("user_career", "Software"))
        self.user_level = custom_field("Semestre", self.db.get_setting("user_level", "Sexto"))

        self.citation_dropdown = ft.Dropdown(
            label="Formato de Documento",
            value=self.db.get_setting("citation_format", "APA 7"),
            bgcolor=self.cl_surface, border_color=self.cl_border, focused_border_color=self.cl_primary,
            border_radius=10, content_padding=ft.padding.only(left=15, top=10, right=15, bottom=10), text_size=14,
            options=[
                ft.dropdown.Option("APA 7", "Normas APA 7ma"),
                ft.dropdown.Option("IEEE", "Estilo IEEE"),
                ft.dropdown.Option("Ninguno", "Básico"),
            ]
        )

        # ── Modelos por proveedor ────────────────────────────────────────────
        PROVIDER_MODELS = {
            "openrouter": {
                "google/gemma-3-27b-it:free":                          "Google: Gemma 3 27B (free)",
                "google/gemma-3-12b-it:free":                          "Google: Gemma 3 12B (free)",
                "meta-llama/llama-3.3-70b-instruct:free":             "Meta: Llama 3.3 70B (free)",
                "openai/gpt-oss-120b:free":                            "OpenAI: GPT OSS 120B (free)",
                "openai/gpt-oss-20b:free":                             "OpenAI: GPT OSS 20B (free)",
                "qwen/qwen3-coder:free":                               "Qwen: Qwen3 Coder 480B (free)",
                "qwen/qwen3-next-80b-a3b-instruct:free":              "Qwen: Qwen3 Next 80B (free)",
                "qwen/qwen3-4b:free":                                  "Qwen: Qwen3 4B (free)",
                "nvidia/nemotron-3-super-120b-a12b:free":             "NVIDIA: Nemotron 3 Super 120B (free)",
                "nvidia/nemotron-3-nano-30b-a3b:free":                "NVIDIA: Nemotron 3 Nano 30B (free)",
                "nvidia/nemotron-nano-9b-v2:free":                    "NVIDIA: Nemotron Nano 9B V2 (free)",
                "mistralai/mistral-small-3.1-24b-instruct:free":      "Mistral: Small 3.1 24B (free)",
                "nousresearch/hermes-3-llama-3.1-405b:free":          "Nous: Hermes 3 405B (free)",
                "minimax/minimax-m2.5:free":                           "MiniMax: M2.5 (free)",
                "liquid/lfm-2.5-1.2b-instruct:free":                  "LiquidAI: LFM2.5 1.2B (free)",
                "arcee-ai/trinity-large-preview:free":                 "Arcee: Trinity Large (free)",
                "stepfun/step-3.5-flash:free":                         "StepFun: Step 3.5 Flash (free)",
                "z-ai/glm-4.5-air:free":                               "Z.ai: GLM 4.5 Air (free)",
                "cognitivecomputations/dolphin-mistral-24b-venice-edition:free": "Venice: Uncensored 24B (free)",
                "openrouter/free":                                     "Router Libre (Auto-selección)",
            },
            "google": {
                "gemini-2.0-flash":                   "Gemini 2.0 Flash",
                "gemini-2.0-flash-thinking-exp":      "Gemini 2.0 Flash Thinking",
                "gemini-1.5-pro":                     "Gemini 1.5 Pro",
                "gemini-1.5-flash":                   "Gemini 1.5 Flash",
                "gemini-1.0-pro":                     "Gemini 1.0 Pro",
            },
            "openai": {
                "gpt-4o":           "GPT-4o",
                "gpt-4o-mini":      "GPT-4o Mini",
                "gpt-4-turbo":      "GPT-4 Turbo",
                "gpt-3.5-turbo":    "GPT-3.5 Turbo",
            },
            "anthropic": {
                "claude-3-7-sonnet-20250219":    "Claude 3.7 Sonnet",
                "claude-3-5-sonnet-20241022":    "Claude 3.5 Sonnet",
                "claude-3-5-haiku-20241022":     "Claude 3.5 Haiku",
                "claude-3-haiku-20240307":       "Claude 3 Haiku",
                "claude-3-opus-20240229":        "Claude 3 Opus",
            },
        }
        self.PROVIDER_MODELS = PROVIDER_MODELS

        # ── Hints de API key por proveedor ───────────────────────────────────
        API_HINTS = {
            "openrouter": "OpenRouter API Key  (openrouter.ai/keys)",
            "google":     "Google AI Studio API Key  (aistudio.google.com)",
            "openai":     "OpenAI API Key  (platform.openai.com/api-keys)",
            "anthropic":  "Anthropic API Key  (console.anthropic.com)",
        }

        self.model_info_data = {
            # --- GOOGLE ---
            "google/gemma-3-27b-it:free":                          "Google: Gemma 3 27B (free)",
            "google/gemma-3-12b-it:free":                          "Google: Gemma 3 12B (free)",
            "google/gemma-3-4b-it:free":                           "Google: Gemma 3 4B (free)",
            "google/gemma-3n-e4b-it:free":                         "Google: Gemma 3n 4B (free)",
            "google/gemma-3n-e2b-it:free":                         "Google: Gemma 3n 2B (free)",
            # --- OPENAI ---
            "openai/gpt-oss-120b:free":                            "OpenAI: GPT OSS 120B (free)",
            "openai/gpt-oss-20b:free":                             "OpenAI: GPT OSS 20B (free)",
            # --- META / LLAMA ---
            "meta-llama/llama-3.3-70b-instruct:free":             "Meta: Llama 3.3 70B (free)",
            "meta-llama/llama-3.2-3b-instruct:free":              "Meta: Llama 3.2 3B (free)",
            # --- QWEN ---
            "qwen/qwen3-coder:free":                               "Qwen: Qwen3 Coder 480B (free)",
            "qwen/qwen3-next-80b-a3b-instruct:free":              "Qwen: Qwen3 Next 80B (free)",
            "qwen/qwen3-4b:free":                                  "Qwen: Qwen3 4B (free)",
            # --- MISTRAL ---
            "mistralai/mistral-small-3.1-24b-instruct:free":      "Mistral: Small 3.1 24B (free)",
            # --- NVIDIA ---
            "nvidia/nemotron-3-super-120b-a12b:free":             "NVIDIA: Nemotron 3 Super 120B (free)",
            "nvidia/nemotron-3-nano-30b-a3b:free":                "NVIDIA: Nemotron 3 Nano 30B (free)",
            "nvidia/nemotron-nano-12b-v2-vl:free":                "NVIDIA: Nemotron Nano 12B V2 (free)",
            "nvidia/nemotron-nano-9b-v2:free":                    "NVIDIA: Nemotron Nano 9B V2 (free)",
            # --- NOUS RESEARCH ---
            "nousresearch/hermes-3-llama-3.1-405b:free":          "Nous: Hermes 3 405B (free)",
            # --- MINIMAX ---
            "minimax/minimax-m2.5:free":                           "MiniMax: M2.5 (free)",
            # --- LIQUIDAI ---
            "liquid/lfm-2.5-1.2b-instruct:free":                  "LiquidAI: LFM2.5 1.2B (free)",
            "liquid/lfm-2.5-1.2b-thinking:free":                  "LiquidAI: LFM2.5 1.2B Thinking (free)",
            # --- ARCEE ---
            "arcee-ai/trinity-large-preview:free":                 "Arcee: Trinity Large (free)",
            "arcee-ai/trinity-mini:free":                          "Arcee: Trinity Mini (free)",
            # --- OTROS ---
            "stepfun/step-3.5-flash:free":                         "StepFun: Step 3.5 Flash (free)",
            "z-ai/glm-4.5-air:free":                               "Z.ai: GLM 4.5 Air (free)",
            "cognitivecomputations/dolphin-mistral-24b-venice-edition:free": "Venice: Uncensored 24B (free)",
            "openrouter/free":                                     "Router Libre (Auto-selección)",
        }

        saved_provider = self.db.get_setting("ai_provider", "openrouter")
        saved_model    = self.db.get_setting("ai_model", "meta-llama/llama-3.3-70b-instruct:free")

        def _make_model_opts(provider):
            return [ft.dropdown.Option(k, v) for k, v in PROVIDER_MODELS[provider].items()]

        # Modelo – se actualiza dinámicamente al cambiar proveedor
        self.model_dropdown = ft.Dropdown(
            label="Modelo de IA",
            value=saved_model if saved_model in PROVIDER_MODELS.get(saved_provider, {}) else list(PROVIDER_MODELS[saved_provider].keys())[0],
            bgcolor=self.cl_surface, border_color=self.cl_border, focused_border_color=self.cl_primary,
            border_radius=10, content_padding=ft.padding.only(left=15, top=10, right=15, bottom=10), text_size=14,
            options=_make_model_opts(saved_provider), expand=True
        )

        # API Key – label cambia según proveedor
        self.api_key_field = ft.TextField(
            label=API_HINTS.get(saved_provider, "API Key"),
            value=self.db.get_setting("api_key", ""),
            password=True, can_reveal_password=True,
            bgcolor=self.cl_surface, border_color=self.cl_border, focused_border_color=self.cl_primary,
            border_radius=10, content_padding=ft.padding.only(left=15, top=10, right=15, bottom=10), text_size=14, expand=True
        )

        # Proveedor
        PROVIDER_OPTS = [
            ("openrouter", ft.Icons.HUB,          "OpenRouter  (27+ modelos gratis)"),
            ("google",     ft.Icons.SMART_TOY,     "Google AI Studio  (Gemini)"),
            ("openai",     ft.Icons.BOLT,          "OpenAI  (GPT-4o, etc.)"),
            ("anthropic",  ft.Icons.PSYCHOLOGY,    "Anthropic  (Claude)"),
        ]

        provider_buttons = []
        def _make_provider_handler(prov):
            def _on_click(e):
                for btn in provider_buttons:
                    btn.style = ft.ButtonStyle(bgcolor=self.cl_surface, color=self.cl_text)
                e.control.style = ft.ButtonStyle(bgcolor=self.cl_primary, color="white")
                self.model_dropdown.options = _make_model_opts(prov)
                self.model_dropdown.value = list(PROVIDER_MODELS[prov].keys())[0]
                self.api_key_field.label = API_HINTS.get(prov, "API Key")
                self.page.update()
            return _on_click

        for prov_id, icon, label in PROVIDER_OPTS:
            is_active = prov_id == saved_provider
            btn = ft.ElevatedButton(
                text=label, icon=icon,
                on_click=_make_provider_handler(prov_id),
                style=ft.ButtonStyle(
                    bgcolor=self.cl_primary if is_active else self.cl_surface,
                    color="white" if is_active else self.cl_text
                )
            )
            provider_buttons.append(btn)

        self.provider_buttons = provider_buttons  # Save for save_settings

        self.ai_role_field = custom_field("Identidad de la IA", self.db.get_setting("ai_role", "Experto"))
        self.extra_tb = custom_field("Instrucciones Extra", self.db.get_setting("extra_prompt", ""), multiline=True)

        self.config_view = ft.Container(
            content=ft.Column([
                ft.Text("PREFERENCIAS", size=24, weight=ft.FontWeight.BOLD, color=self.cl_text),
                ft.Row([self.user_fullname, self.user_university]),
                ft.Row([self.user_faculty, self.user_career]),
                ft.Row([self.user_level, self.citation_dropdown]),
                ft.Divider(color=self.cl_border),
                # ── Sección IA ────────────────────────────────────────────────
                ft.Text("🤖 Proveedor de Inteligencia Artificial", size=16, weight=ft.FontWeight.BOLD, color=self.cl_text),
                ft.Text("Selecciona el servicio de IA que quieres usar y pega tu clave API.", size=13, color=self.cl_text_sub),
                ft.Row(provider_buttons, wrap=True, spacing=10),
                ft.Row([self.api_key_field, self.model_dropdown]),
                self.ai_role_field,
                self.extra_tb,
                ft.FilledButton("GUARDAR", icon=ft.Icons.SAVE, on_click=self.save_settings, style=ft.ButtonStyle(bgcolor=self.cl_success, color="white", padding=ft.padding.only(left=20, top=15, right=20, bottom=15), shape=ft.RoundedRectangleBorder(radius=10)))
            ], spacing=15, scroll=ft.ScrollMode.ALWAYS),
            padding=40
        )

    def setup_devtools_view(self):
        self.dev_mermaid_tb = ft.TextField(label="Mermaid Logic", multiline=True, min_lines=5, value="graph TD\nA-->B", bgcolor=self.cl_surface, border_color=self.cl_border, border_radius=10)
        self.dev_log_text = ft.Text(value="> Ready.", font_family="TechMono", color=self.cl_success)
        self.dev_preview_img = ft.Image(src="", height=200, visible=False)
        self.devtools_view = ft.Container(
            content=ft.Column([
                ft.Text("DEV TOOLS", size=20, weight=ft.FontWeight.BOLD), 
                self.dev_mermaid_tb, 
                ft.Row([
                    ft.FilledButton("RENDER", on_click=self.dev_test_render), 
                    ft.FilledButton("TEST PDF", on_click=self.dev_test_pdf)
                ]), 
                self.dev_preview_img, 
                ft.Container(content=self.dev_log_text, bgcolor="#09090B", padding=15, border_radius=10)
            ], spacing=15, scroll=ft.ScrollMode.ALWAYS), 
            padding=40
        )

    def on_nav_change(self, e):
        self.content_container.content = self.views[e.control.selected_index]
        self.page.update()

    def log(self, text):
        timestamp = time.strftime("%H:%M:%S")
        self.log_text.value += f"[{timestamp}] {text}\n"
        self.page.update()

    def save_settings(self, e):
        # Detectar el proveedor activo buscando cuál botón tiene color primario
        PROV_IDS = ["openrouter", "google", "openai", "anthropic"]
        active_provider = self.db.get_setting("ai_provider", "openrouter")
        for idx, btn in enumerate(self.provider_buttons):
            if btn.style and btn.style.bgcolor == self.cl_primary:
                active_provider = PROV_IDS[idx]
                break

        self.db.save_setting("api_key",         self.api_key_field.value)
        self.db.save_setting("ai_model",         self.model_dropdown.value)
        self.db.save_setting("ai_provider",      active_provider)
        self.db.save_setting("ai_role",          self.ai_role_field.value)
        self.db.save_setting("extra_prompt",     self.extra_tb.value)
        self.db.save_setting("user_fullname",    self.user_fullname.value)
        self.db.save_setting("user_university",  self.user_university.value)
        self.db.save_setting("user_faculty",     self.user_faculty.value)
        self.db.save_setting("user_career",      self.user_career.value)
        self.db.save_setting("user_level",       self.user_level.value)
        self.db.save_setting("citation_format",  self.citation_dropdown.value)
        self.ai.update_key(self.api_key_field.value, self.model_dropdown.value, active_provider)
        self.page.open(ft.SnackBar(content=ft.Text(f"✅ Guardado — Proveedor: {active_provider}", weight=ft.FontWeight.BOLD), bgcolor=self.cl_success))
        self.page.update()

    def start_scan(self, e):
        url = self.url_input.value.strip()
        if not url: return
        self.task_list.controls.clear()
        self.forum_list.controls.clear()
        self.file_list.controls.clear()
        self.log("[*] Buscando...")
        self.rail.selected_index = 3
        self.content_container.content = self.log_view
        self.scan_btn.disabled = True
        self.page.update()
        threading.Thread(target=lambda: self.scraper.run_scan(url, self.on_task_found, self.on_file_found, self.on_scan_finished), daemon=True).start()

    def on_task_found(self, curso, unidad, tipo, nombre, fecha, resumen, enlace):
        self.db.save_activity(curso, unidad, tipo, nombre, fecha, resumen, enlace)
        estado = self.db.get_status(enlace)
        is_done = "RESUELTO" in estado
        card = self.create_technical_card(title=nombre, subtitle=f"{curso} | Cierre: {fecha}", status=estado, icon=ft.Icons.ASSIGNMENT if tipo != "Foro" else ft.Icons.FORUM, on_action=lambda e, sp, hp: self.solve_task_logic(nombre, resumen, enlace, curso, unidad, tipo, sp, hp), is_done=is_done)
        if tipo == "Foro": self.forum_list.controls.append(card)
        else: self.task_list.controls.append(card)
        self.page.update()

    def on_file_found(self, curso, unidad, filename, local_path):
        self.db.save_file(curso, unidad, filename, local_path)
        item = ft.Container(content=ft.Row([ft.Icon(ft.Icons.PICTURE_AS_PDF, color=self.cl_primary, size=24), ft.Column([ft.Text(filename, size=15, weight=ft.FontWeight.BOLD, color=self.cl_text), ft.Text(f"{curso} | {unidad}", size=12, color=self.cl_text_sub)], expand=True), ft.IconButton(ft.Icons.VISIBILITY, on_click=lambda _: os.startfile(local_path) if os.name == 'nt' else None)]), padding=15, bgcolor=self.cl_surface, border_radius=10, border=ft.border.all(1, self.cl_border))
        self.file_list.controls.append(item)
        self.page.update()

    def on_scan_finished(self):
        self.scan_btn.disabled = False
        self.page.update()

    def solve_task_logic(self, nombre, resumen, enlace, curso, unidad, tipo, show_progress=None, hide_progress=None):
        if tipo == "Foro": self.open_forum_workflow(nombre, resumen, enlace, show_progress, hide_progress); return
        sp = show_progress or (lambda t, v=None: self.log(t))
        hp = hide_progress or (lambda: None)
        self.page.update()
        def _process():
            rol = self.ai_role_field.value
            fmt = self.citation_dropdown.value
            sp("Consultando IA...", None)
            ans = self.ai.generate_response(rol, nombre, resumen, False, fmt, "Académico", self.extra_tb.value)
            img_path = None
            mermaid_code = DiagramEngine.extract_mermaid_code(ans)
            if mermaid_code:
                sp("Renderizando diagrama...", 0.6)
                img_path = DiagramEngine.render_mermaid(mermaid_code, f"temp_{int(time.time())}.png")
            safe_name = re.sub(r'[\\/*?:"<>|]', "", nombre).strip()
            folder = os.path.join(curso, unidad)
            os.makedirs(folder, exist_ok=True)
            output_path = os.path.join(folder, f"{safe_name}_Resuelto.pdf")
            sp("Generando PDF Profesio...", 0.85)
            try:
                PDFMaker.create_assignment_pdf({"fullname": self.user_fullname.value, "university": self.user_university.value, "faculty": self.user_faculty.value, "career": self.user_career.value, "level": self.user_level.value, "course": curso, "title": nombre, "format": fmt}, ans, output_path, img_path)
                if img_path and os.path.exists(img_path): os.remove(img_path)
                self.db.update_status(enlace, "RESUELTO ✅")
                sp("Completado", 1.0)
                time.sleep(1)
                hp()
                if os.name == 'nt': os.startfile(os.path.abspath(output_path))
            except Exception as ex:
                sp(f"Error: {ex}", 0)
                time.sleep(3)
                hp()
        threading.Thread(target=_process, daemon=True).start()

    def open_forum_workflow(self, nombre, resumen, enlace, show_progress=None, hide_progress=None):
        sp = show_progress or (lambda t, v=None: self.log(t))
        hp = hide_progress or (lambda: None)
        def _generate():
            sp("Generando respuesta IA...", None)
            ans = self.ai.generate_response(self.ai_role_field.value, "Foro: " + nombre, resumen, True, self.citation_dropdown.value, "Académico", self.extra_tb.value)
            self.show_forum_editor(ans, enlace, nombre, sp, hp)
        threading.Thread(target=_generate, daemon=True).start()

    def show_forum_editor(self, text, url, nombre, sp, hp):
        editor_text = ft.TextField(value=text, multiline=True, min_lines=15, expand=True, bgcolor=self.cl_surface, border_color=self.cl_border)
        def publish_forum(e):
            final_text = editor_text.value.strip()
            self.page.close(self.forum_dlg)
            sp("Subiendo al foro...", 0.8)
            def on_finished(success):
                if success:
                    self.db.update_status(url, "RESUELTO ✅")
                    sp("¡Publicado!", 1.0)
                else: sp("Falla al subir", 0.0)
                time.sleep(2)
                hp()
            self.scraper.submit_forum_post(url, "Aporte Académico", final_text, on_finished)
        self.forum_dlg = ft.AlertDialog(title=ft.Text(f"EDITAR FORO", weight=ft.FontWeight.BOLD), content=ft.Container(content=editor_text, width=900, height=600), actions=[ft.TextButton("CANCELAR", on_click=lambda _: self.page.close(self.forum_dlg)), ft.FilledButton("SUBIR", on_click=publish_forum)])
        self.page.open(self.forum_dlg)

    def dev_test_render(self, e):
        path = DiagramEngine.render_mermaid(self.dev_mermaid_tb.value.strip(), "dev_test.png")
        if path:
            self.dev_log_text.value = "> SUCCESS"
            self.dev_preview_img.src = path
            self.dev_preview_img.visible = True
        else: self.dev_log_text.value = "> ERROR"
        self.page.update()

    def dev_test_pdf(self, e):
        img_path = DiagramEngine.render_mermaid(self.dev_mermaid_tb.value.strip(), "dev_test.png")
        PDFMaker.create_assignment_pdf({"fullname": "Dev User", "university": "Test", "faculty": "ENG", "career": "Dev", "level": "1", "course": "Test", "title": "Automated PDF Test", "format": "none"}, "Test", "Test_DevTools_PDF.pdf", img_path)
        if os.name == 'nt': os.startfile("Test_DevTools_PDF.pdf")

if __name__ == "__main__":
    ft.app(target=MoodleFletApp)
