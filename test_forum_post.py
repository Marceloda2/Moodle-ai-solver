"""
Test de submit_forum_post usando la sesión existente de Playwright.
Foro: https://elearning.espoch.edu.ec/mod/forum/view.php?id=66484
"""
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from scraper_engine import ScraperEngine
import time

FORUM_URL = "https://elearning.espoch.edu.ec/mod/forum/view.php?id=66484"
SUBJECT   = "Test de automatización - Pueden ignorar este mensaje"
MESSAGE   = "Este es un test automático del motor de publicación. Por favor ignorar."

results = {}

def log(msg):
    print(msg, flush=True)

def on_finished(success):
    results["success"] = success
    print(f"\n{'✅ ÉXITO' if success else '❌ FALLO'}: submit_forum_post returned {success}")

engine = ScraperEngine(log)

print("=== TEST: submit_forum_post ===")
print(f"URL  : {FORUM_URL}")
print(f"Asunto: {SUBJECT}")
print(f"Mensaje: {MESSAGE}")
print("Iniciando...")

engine.submit_forum_post(FORUM_URL, SUBJECT, MESSAGE, on_finished)

# Esperar resultado (máx 90s)
for i in range(90):
    if "success" in results:
        break
    time.sleep(1)
    print(f"  [{i+1}s] esperando...", end="\r")

if "success" not in results:
    print("\n❌ TIMEOUT - no se recibió respuesta en 90 segundos")
