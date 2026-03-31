import warnings
warnings.filterwarnings("ignore", category=FutureWarning)
import requests
import json
import time

# Modelos de respaldo para OpenRouter (todos gratuitos) en caso de 429
OPENROUTER_FALLBACKS = [
    "meta-llama/llama-3.3-70b-instruct:free",
    "nvidia/nemotron-3-super-120b-a12b:free",
    "google/gemma-3-27b-it:free",
    "mistralai/mistral-small-3.1-24b-instruct:free",
    "openai/gpt-oss-20b:free",
    "nousresearch/hermes-3-llama-3.1-405b:free",
]

# Modelos disponibles por proveedor propio
PROVIDER_MODELS = {
    "openrouter": [],  # Se llena desde flet_main con model_info_data
    "google": [
        "gemini-2.0-flash",
        "gemini-2.0-flash-thinking-exp",
        "gemini-1.5-pro",
        "gemini-1.5-flash",
        "gemini-1.0-pro",
    ],
    "openai": [
        "gpt-4o",
        "gpt-4o-mini",
        "gpt-4-turbo",
        "gpt-3.5-turbo",
    ],
    "anthropic": [
        "claude-3-5-sonnet-20241022",
        "claude-3-5-haiku-20241022",
        "claude-3-7-sonnet-20250219",
        "claude-3-haiku-20240307",
        "claude-3-opus-20240229",
    ],
}


class AIAgent:
    def __init__(self, api_key="", model="meta-llama/llama-3.3-70b-instruct:free", provider="openrouter"):
        self.api_key = api_key
        self.model = model
        self.provider = provider  # "openrouter" | "google" | "openai" | "anthropic"
        self.base_url = "https://openrouter.ai/api/v1/chat/completions"

    def update_key(self, api_key, model=None, provider=None):
        self.api_key = api_key
        if model:
            self.model = model
        if provider:
            self.provider = provider

    # ─────────────────────────────────────────────────────────────────────────
    # LLAMADAS POR PROVEEDOR
    # ─────────────────────────────────────────────────────────────────────────
    def _call_openrouter(self, model_id, prompt):
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/moodle-ai-commander",
            "X-Title": "Moodle AI Commander",
        }
        payload = {"model": model_id, "messages": [{"role": "user", "content": prompt}]}
        resp = requests.post("https://openrouter.ai/api/v1/chat/completions",
                             headers=headers, data=json.dumps(payload), timeout=90)
        return resp

    def _call_google(self, model_id, prompt):
        url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
               f"{model_id}:generateContent?key={self.api_key}")
        payload = {"contents": [{"parts": [{"text": prompt}]}]}
        resp = requests.post(url, json=payload, timeout=90)
        return resp

    def _call_openai(self, model_id, prompt):
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {"model": model_id, "messages": [{"role": "user", "content": prompt}]}
        resp = requests.post("https://api.openai.com/v1/chat/completions",
                             headers=headers, json=payload, timeout=90)
        return resp

    def _call_anthropic(self, model_id, prompt):
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        payload = {
            "model": model_id,
            "max_tokens": 4096,
            "messages": [{"role": "user", "content": prompt}],
        }
        resp = requests.post("https://api.anthropic.com/v1/messages",
                             headers=headers, json=payload, timeout=90)
        return resp

    def _parse_response(self, provider, resp):
        """Extrae el texto de la respuesta según el proveedor."""
        data = resp.json()
        if provider == "google":
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
        elif provider == "anthropic":
            return data["content"][0]["text"].strip()
        else:  # openrouter / openai
            return data["choices"][0]["message"]["content"].strip()

    # ─────────────────────────────────────────────────────────────────────────
    # MÉTODO PRINCIPAL
    # ─────────────────────────────────────────────────────────────────────────
    def generate_response(self, role_context, task_title, task_description,
                          is_forum=False, formato="Ninguno", tono="Académico", extra=""):
        if not self.api_key:
            return "❌ Falta configurar la API Key en los Ajustes."

        # ── Construir prompt ──────────────────────────────────────────────────
        citas_prompt = ""
        if formato == "APA 7":
            citas_prompt = ("Utiliza estrictamente las Normas APA 7ma Edición para las citas "
                            "en el texto y la lista de referencias final.")
        elif formato == "IEEE":
            citas_prompt = ("Utiliza estrictamente el estilo IEEE para las citas "
                            "(números entre corchetes [1]) y la lista final.")

        extra_prompt = f"Instrucciones adicionales: {extra}" if extra else ""

        if is_forum:
            prompt = f"""
Actúa como: {role_context}
Escribe una respuesta académica para el siguiente FORO. Tono: {tono}.
Sin saludos genéricos. Ve directo al contenido.
{citas_prompt}
{extra_prompt}

Título del Foro: {task_title}
Instrucciones:
{task_description}
"""
        else:
            prompt = f"""
Actúa como: {role_context}
Resuelve la siguiente TAREA académica universitaria de ALTA CALIDAD.
El resultado se guardará en un PDF profesional.

ESTRUCTURA OBLIGATORIA:
- Introducción, Desarrollo (con subtítulos en negrita **X. Título**), Conclusiones, Referencias.
- Tono: {tono}. Usa negritas para conceptos clave.
- {citas_prompt}

DIAGRAMAS: Si se pide mapa/esquema/diagrama, incluye código Mermaid.js entre [MERMAID_START] y [MERMAID_END].

{extra_prompt}

Título: {task_title}
Instrucciones de la tarea:
{task_description}

DEVUELVE SOLO EL CONTENIDO DEL TRABAJO. Listo para imprimir.
"""

        # ── Llamar API según proveedor ────────────────────────────────────────
        try:
            if self.provider == "openrouter":
                return self._call_with_fallback(prompt)
            elif self.provider == "google":
                resp = self._call_google(self.model, prompt)
            elif self.provider == "openai":
                resp = self._call_openai(self.model, prompt)
            elif self.provider == "anthropic":
                resp = self._call_anthropic(self.model, prompt)
            else:
                return f"❌ Proveedor desconocido: {self.provider}"

            if resp.status_code == 200:
                return self._parse_response(self.provider, resp)
            else:
                return f"❌ Error del proveedor ({resp.status_code}): {resp.text}"

        except Exception as e:
            return f"❌ Error de conexión: {str(e)}"

    def _call_with_fallback(self, prompt):
        """OpenRouter con retry y fallback automático ante 429."""
        models_to_try = [self.model] + [m for m in OPENROUTER_FALLBACKS if m != self.model]

        for attempt, model_id in enumerate(models_to_try):
            try:
                resp = self._call_openrouter(model_id, prompt)

                if resp.status_code == 200:
                    if attempt > 0:
                        print(f"[AIAgent] ✅ Éxito con modelo de respaldo: {model_id}")
                    return self._parse_response("openrouter", resp)

                elif resp.status_code == 429:
                    wait = 2 if attempt == 0 else 1
                    print(f"[AIAgent] ⚠️ 429 en {model_id}. Cambiando en {wait}s…")
                    time.sleep(wait)
                    continue

                elif resp.status_code in (502, 503, 504):
                    print(f"[AIAgent] ⚠️ Error servidor {resp.status_code} en {model_id}.")
                    time.sleep(1)
                    continue

                else:
                    return f"❌ Error de OpenRouter ({resp.status_code}): {resp.text}"

            except requests.exceptions.Timeout:
                print(f"[AIAgent] ⏱️ Timeout en {model_id}. Cambiando…")
                continue
            except Exception as e:
                print(f"[AIAgent] ❌ Excepción en {model_id}: {e}")
                continue

        return ("❌ Todos los modelos gratuitos están con límite de tasa (429). "
                "Espera unos segundos e intenta de nuevo, o usa tu propia API Key.")
