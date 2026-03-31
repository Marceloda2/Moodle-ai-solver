import base64
import requests
import os

class DiagramEngine:
    @staticmethod
    def render_mermaid(mermaid_code, output_path):
        """
        Toma el código Mermaid y usa la API de mermaid.ink para generar un PNG.
        """
        try:
            # Codificar en base64 (UTF-8)
            message_bytes = mermaid_code.encode('utf-8')
            base64_bytes = base64.b64encode(message_bytes)
            base64_string = base64_bytes.decode('utf-8')
            
            url = f"https://mermaid.ink/img/{base64_string}"
            
            response = requests.get(url, timeout=30)
            if response.status_code == 200:
                with open(output_path, "wb") as f:
                    f.write(response.content)
                return output_path
            else:
                print(f"Error de API Mermaid: {response.status_code}")
                return None
        except Exception as e:
            print(f"Error en render_mermaid: {e}")
            return None

    @staticmethod
    def extract_mermaid_code(text):
        """
        Extrae el código Mermaid entre las etiquetas [MERMAID_START] y [MERMAID_END].
        Limpia bloques de código markdown si la IA los incluye por error.
        """
        import re
        match = re.search(r'\[MERMAID_START\](.*?)\[MERMAID_END\]', text, re.DOTALL)
        if match:
            code = match.group(1).strip()
            # Limpiar bloques ```mermaid ... ``` o ``` ... ```
            code = re.sub(r'```mermaid\s*', '', code)
            code = re.sub(r'```\s*', '', code)
            return code.strip()
        return None
