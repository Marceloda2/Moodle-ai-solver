"""
Debug: ver qué HTML recibe Playwright al navegar al foro.
"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from playwright.sync_api import sync_playwright
import time

FORUM_URL = "https://elearning.espoch.edu.ec/mod/forum/view.php?id=66484"
USER_DATA = os.path.join(os.getcwd(), "moodle_session")

with sync_playwright() as p:
    browser = p.chromium.launch_persistent_context(USER_DATA, headless=False)
    page = browser.new_page()
    page.goto(FORUM_URL, wait_until="domcontentloaded", timeout=30000)
    time.sleep(3)

    print(f"URL actual: {page.url}")
    print(f"Título: {page.title()}")

    # Ver todos los <a> y buttons
    links = page.locator('a, button').all()
    print(f"\nTotal elementos <a> y <button>: {len(links)}")
    for el in links[:30]:
        try:
            txt  = el.inner_text().strip()[:60]
            href = el.get_attribute("href") or ""
            cls  = el.get_attribute("class") or ""
            iid  = el.get_attribute("id") or ""
            if txt:
                print(f"  [{el.element_handle().get_property('tagName').json_value()}] text='{txt}' href='{href[:50]}' id='{iid}' class='{cls[:40]}'")
        except:
            pass

    # Probar los selectores específicos
    print("\n--- Probando selectores ---")
    s1 = page.locator('a[href*="collapseAddForm"]')
    print(f"a[href*='collapseAddForm']: {s1.count()}")
    s2 = page.locator('a:has-text("Añadir")')
    print(f"a:has-text('Añadir'): {s2.count()}")
    s3 = page.locator('a:has-text("nuevo tema")')
    print(f"a:has-text('nuevo tema'): {s3.count()}")
    s4 = page.locator('#id_advancedadddiscussion')
    print(f"#id_advancedadddiscussion: {s4.count()}")
    s5 = page.locator('button:has-text("Add")')
    print(f"button:has-text('Add'): {s5.count()}")

    # Guardar el HTML de la página
    html = page.content()
    with open("forum_debug.html", "w", encoding="utf-8") as f:
        f.write(html)
    print("\nHTML guardado en forum_debug.html")
    
    browser.close()
    print("Done.")
