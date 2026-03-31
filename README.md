# 🤖 Moodle AI Auto-Solver v4.1

Una herramienta avanzada de automatización para Moodle potenciada por Inteligencia Artificial. Diseñada para asistir en la resolución de tareas, participación en foros y gestión de contenido académico mediante múltiples proveedores de LLM.

## ✨ Características Principales

- **🔍 Escaneo Inteligente:** Extrae automáticamente tareas, cuestionarios y foros de cursos de Moodle.
- **🧠 Multi-Modelo IA:** Soporte para:
  - **OpenRouter:** Acceso a Llama 3, Mistral, etc. (incluye sistema de fallback gratuito).
  - **Google Gemini:** Modelos Flash y Pro.
  - **OpenAI:** GPT-4o y versiones mini.
- **📄 Generación de PDFs:** Crea automáticamente reportes y soluciones en formato PDF profesional.
- **💬 Automatización de Foros:** Genera y publica respuestas coherentes en foros de discusión.
- **📊 Gestión de Datos:** Base de datos local SQLite para el seguimiento de tareas y configuraciones.
- **🎨 Interfaz Moderna:** UI intuitiva construida con `customtkinter` y módulos en `Flet`.

## 🛠️ Instalación y Configuración

### 1. Clonar el repositorio
```bash
git clone https://github.com/TU_USUARIO/TU_REPOSITORIO.git
cd "Proyecto AI Moddle"
```

### 2. Crear un entorno virtual (Recomendado)
```bash
python -m venv venv
# En Windows:
.\venv\Scripts\activate
# En Linux/macOS:
source venv/bin/activate
```

### 3. Instalar dependencias
```bash
pip install customtkinter flet requests beautifulsoup4 playwright
playwright install chromium
```

### 4. Configuración inicial
- Ejecuta `main.py` para abrir la interfaz.
- Ve a la sección de configuración e ingresa tus API Keys (OpenRouter, Gemini u OpenAI).
- La base de datos `moodle_data.db` se creará automáticamente al iniciar.

## 🚀 Uso Rápido
1. **URL del Curso:** Ingresa el enlace directo al curso de Moodle.
2. **Escanear:** El sistema detectará las actividades pendientes.
3. **Generar Solución:** Selecciona el modelo de IA preferido y procesa la tarea.
4. **Exportar:** Obtén tu solución lista en PDF o publícala directamente si es un foro.

## ⚠️ Advertencia de Seguridad
**No compartas tu carpeta `moodle_session/` ni tu archivo `moodle_data.db`**, ya que contienen información de sesión y credenciales de acceso. Estos archivos están excluidos en el `.gitignore` por defecto.

## 📝 Licencia
Este proyecto es para fines educativos y de automatización personal. Consulta las políticas de tu institución antes de usarlo en entornos académicos reales.
