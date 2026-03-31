import requests
import re
import math

def format_number(n):
    if n >= 1000000:
        return f"{n // 1000000}M"
    elif n >= 1000:
        return f"{n // 1000}K"
    return str(n)

def update_flet_main():
    print("Obteniendo modelos de OpenRouter...")
    try:
        res = requests.get("https://openrouter.ai/api/v1/models").json()
    except Exception as e:
        print("Error fetching models:", e)
        return

    free_models = []
    for m in res.get("data", []):
        pricing = m.get("pricing", {})
        if str(pricing.get("prompt", "")).strip() in ["0", "0.0"] and str(pricing.get("completion", "")).strip() in ["0", "0.0"]:
            # If the ID doesn't contain 'free', it might still be free, but let's just include all of them.
            free_models.append(m)

    # Ordenar por context_length descendente para priorizar los mejores, luego los más recientes/populares (usualmente vienen en orden de openrouter)
    free_models.sort(key=lambda x: x.get("context_length", 0), reverse=True)

    dict_lines = []
    option_lines = []
    
    dict_lines.append('        self.model_info_data = {')
    option_lines.append('            options=[')

    for m in free_models:
        m_id = m["id"]
        m_name = m["name"].replace('"', '\\"')
        m_context = format_number(m.get("context_length", 0))
        m_architecture = m.get("architecture", {})
        m_modality = str(m_architecture.get("modality", "")).lower()
        m_input_mods = m_architecture.get("input_modalities", [])
        
        # Generar descripción
        # Soporta imágenes si "image" está en la modalidad o en las modalidades de entrada
        soporta_imagenes = ""
        if "image" in m_modality or (isinstance(m_input_mods, list) and "image" in m_input_mods):
            soporta_imagenes = " ✅ Soporta Imágenes"
            
        desc = f"💎 GRATIS | CONTEXTO: {m_context} tokens.{soporta_imagenes}"
        if ":free" in m_id.lower() or "free" in m_name.lower():
            desc = f"💎 GRATIS | CONTEXTO: {m_context} tokens | Ideal para tareas sin costo.{soporta_imagenes}"

        dict_lines.append(f'            "{m_id}": "{desc}",')
        option_lines.append(f'                ft.dropdown.Option("{m_id}", "{m_name[:60]}"),')

    dict_lines.append('        }')
    option_lines.append('            ]')

    dict_snippet = "\n".join(dict_lines)
    option_snippet = "\n".join(option_lines)

    print(f"Generados {len(free_models)} modelos gratuitos.")

    with open("flet_main.py", "r", encoding="utf-8") as f:
        content = f.read()

    # Reemplazar diccionarios con indentación fija
    # Usamos regex para encontrar el bloque y reemplazarlo asegurando 8 espacios de indentación
    # Reemplazo del diccionario model_info_data
    content = re.sub(
        r'([ ]+)# Diccionario de información de modelos \(ACTUALIZADO 2025\)\n\s+self\.model_info_data\s*=\s*\{.*?\}(?=\s*self\.model_info_text)',
        f'        # Diccionario de información de modelos (ACTUALIZADO 2025)\n{dict_snippet}',
        content,
        flags=re.DOTALL
    )

    # Buscar: options=[ ... ] dentro de model_dropdown
    content = re.sub(
        r'options=\[.*?\](?=\n\s*\)\n)',
        option_snippet,
        content,
        flags=re.DOTALL
    )

    with open("flet_main.py", "w", encoding="utf-8") as f:
        f.write(content)
    
    print("flet_main.py actualizado correctamente.")

if __name__ == "__main__":
    update_flet_main()
