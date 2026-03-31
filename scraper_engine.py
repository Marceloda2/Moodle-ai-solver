import os
import time
import re
from bs4 import BeautifulSoup
from urllib.parse import unquote
import threading
from playwright.sync_api import sync_playwright

def clean_filename(name):
    clean_name = re.sub(r'[\\/*?:"<>|]', "", name)
    return " ".join(clean_name.split()).strip()

def get_filename_from_headers(headers, fallback_name):
    content_disposition = headers.get('content-disposition', '')
    if content_disposition:
        fname_match = re.findall(r'filename="?([^"]+)"?', content_disposition)
        if fname_match:
            return clean_filename(unquote(fname_match[0]))
    return f"{fallback_name}.pdf"

class ScraperEngine:
    def __init__(self, log_callback):
        self.log = log_callback
        self.user_data_dir = os.path.join(os.getcwd(), "moodle_session")

    def run_scan(self, url, task_callback, file_callback, finished_callback):
        def _scan():
            try:
                self._scrape_core(url, task_callback, file_callback)
            except Exception as e:
                self.log(f"[!] Error fatal: {e}")
            finally:
                finished_callback()
                
        t = threading.Thread(target=_scan, daemon=True)
        t.start()
        
    def _scrape_core(self, url, task_callback, file_callback):
        if not url.startswith("http"):
            self.log("[!] URL inválida.")
            return

        self.log("\n[*] Iniciando motor de navegador...")
        needs_login = False
        
        # PASO 1: Prueba RÁPIDA en Headless
        with sync_playwright() as p:
            browser = p.chromium.launch_persistent_context(
                user_data_dir=self.user_data_dir,
                headless=True,
                viewport={"width": 1280, "height": 720}
            )
            page = browser.new_page()
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=30000)
                if ("login" in page.url.lower() or "cas" in page.url.lower() or 
                    "segu" in page.url.lower() or "identificarse" in page.title().lower()):
                    needs_login = True
            except:
                needs_login = True
            browser.close()

        # PASO 2: Ejecución Real (Visible si necesita login, Headless si no)
        with sync_playwright() as p:
            browser = p.chromium.launch_persistent_context(
                user_data_dir=self.user_data_dir,
                headless=not needs_login,  # Si necesita login, se abre visible
                viewport={"width": 1280, "height": 720}
            )
            page = browser.new_page()
            
            if needs_login:
                self.log("[!] Sesión expirada. Abriendo ventana para que INICIES SESIÓN...")
                page.goto(url, wait_until="domcontentloaded", timeout=60000)
                try:
                    # Esperar hasta que salga del login
                    page.wait_for_url(lambda u: "login" not in u.lower() and "cas" not in u.lower() and "segu" not in u.lower(), timeout=120000)
                    self.log("[+] Sesión iniciada. Escaneando la materia...")
                    page.goto(url, wait_until="domcontentloaded", timeout=60000)
                    time.sleep(2)
                except Exception as e:
                    self.log("[!] Tiempo de login agotado. Abortando.")
                    browser.close()
                    return
            else:
                self.log("[*] Ejecutando escaneo en SEGUNDO PLANO...")
                page.goto(url, wait_until="domcontentloaded", timeout=60000)

            # ── Extracción HTML ──
            html_content = page.content()
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Prevenir escaneo de la página de login
            if soup.find('input', {'name': 'username'}) or "Central Authentication" in page.title():
                self.log("[!] Error: El navegador sigue atrapado en la página de login.")
                browser.close()
                return

            header = soup.find('h1')
            course_name = clean_filename(header.get_text() if header else (soup.title.get_text() if soup.title else "Materia"))
            self.log(f"[+] Materia: {course_name}")
            os.makedirs(course_name, exist_ok=True)

            section_links = [page.url]
            for tab in page.locator("a[href*='&section=']").element_handles():
                href = tab.get_attribute('href')
                if href and href not in section_links:
                    section_links.append(href)

            processed_urls = set()
            activity_types = {'assign': 'Tarea', 'forum': 'Foro', 'quiz': 'Cuestionario', 'workshop': 'Taller'}

            for i, s_url in enumerate(section_links, start=1):
                if s_url != page.url:
                    page.goto(s_url, wait_until="domcontentloaded")
                    time.sleep(1)
                
                soup = BeautifulSoup(page.content(), 'html.parser')
                active_tab = soup.select_one('li.active a, .nav-link.active')
                section_name = clean_filename(active_tab.get_text() if active_tab else f"Unidad_{i}")

                main_region = soup.find(id='region-main') or soup
                
                # 1. BÚSQUEDA DE TAREAS Y FOROS
                activities = main_region.find_all('a', href=re.compile(r'mod/((?:' + '|'.join(activity_types.keys()) + r'))/view\.php'))
                
                for act in activities:
                    norm_href = act.get('href').split('#')[0]
                    if norm_href in processed_urls: continue
                    processed_urls.add(norm_href)
                    
                    match = re.search(r'mod/([a-z]+)/view', norm_href)
                    tipo = activity_types.get(match.group(1) if match else 'otro', 'Actividad')
                    
                    for hidden in act.find_all(class_='accesshide'): hidden.decompose()
                    span = act.find(class_='instancename')
                    nombre = clean_filename(span.get_text() if span else act.get_text(strip=True))

                    act_resp = page.request.get(norm_href)
                    resumen, fecha = "Sin resumen.", "Sin fecha."

                    if act_resp.ok:
                        s2 = BeautifulSoup(act_resp.text(), 'html.parser')
                        intro = s2.find('div', id='intro') or s2.find('div', class_=re.compile(r'box.+generalbox'))
                        if intro:
                            # Detectar imágenes
                            tiene_imagen = intro.find('img') is not None
                            txt = intro.get_text(separator=' ', strip=True)
                            resumen = (txt[:147] + '...') if len(txt) > 150 else txt
                            
                            if tiene_imagen:
                                self.log(f"    [⚠️] IMAGEN DETECTADA en '{nombre}'. Se recomienda usar un modelo con '✅ Soporta Imágenes'.")
                                resumen = f"[⚠️ CONTIENE IMAGEN] " + resumen
                            
                        for tr in s2.find_all('tr'):
                            if tr.find('th') and tr.find('td'):
                                if 'entrega' in tr.find('th').get_text(strip=True).lower() or 'cierre' in tr.find('th').get_text(strip=True).lower():
                                    fecha = tr.find('td').get_text(strip=True)
                                    break
                                    
                        if fecha == "Sin fecha.":
                            fechas = []
                            for p in s2.find_all(['p', 'div']):
                                if not p.find_all(['p', 'div']):
                                    t = p.get_text(separator=' ', strip=True)
                                    if t.startswith('Apertura:') or t.startswith('Cierre:'):
                                        if t not in fechas: fechas.append(t)
                            if fechas: fecha = " | ".join(fechas)

                    task_callback(course_name, section_name, tipo, nombre, fecha, resumen, norm_href)

                # 2. DESCARGA AUTOMÁTICA DE PDFs REINCORPORADA
                resources = main_region.find_all('a', href=re.compile(r'(resource/view\.php\?id=|pluginfile\.php)'))
                for resource_tag in resources:
                    href = resource_tag.get('href')
                    if not href: continue
                    
                    norm_href = href.split('#')[0]
                    if norm_href in processed_urls: continue
                    processed_urls.add(norm_href)
                    
                    lh = href.lower()
                    if "pdf" not in lh and "resource/view" not in lh and "pluginfile.php" not in lh and "folder/view" not in lh:
                        continue
                    
                    for hidden in resource_tag.find_all(class_='accesshide'): hidden.decompose()
                    span = resource_tag.find(class_='instancename')
                    resource_name = clean_filename(span.get_text() if span else resource_tag.get_text(strip=True))
                    if len(resource_name) < 2: resource_name = "Documento_PDF"

                    try:
                        self.log(f"[*] Evaluando recurso PDF: {resource_name}")
                        response = page.request.get(href, max_redirects=10)
                        if not response.ok: continue

                        content_type = response.headers.get('content-type', '').lower()
                        es_pdf = 'application/pdf' in content_type or '.pdf' in lh or '.pdf' in response.headers.get('content-disposition', '').lower()

                        buffer, final_filename = None, f"{resource_name}.pdf"

                        if es_pdf:
                            buffer = response.body()
                            final_filename = get_filename_from_headers(response.headers, resource_name)
                        elif 'text/html' in content_type:
                            res_soup = BeautifulSoup(response.text(), 'html.parser')
                            pdf_link = None
                            
                            obj = res_soup.find('object', type='application/pdf') or res_soup.find('iframe', id='resourceobject')
                            if obj and obj.has_attr('data'): pdf_link = obj['data']
                            elif obj and obj.has_attr('src'): pdf_link = obj['src']
                            else:
                                wk = res_soup.find('div', class_='resourceworkaround')
                                if wk and wk.find('a', href=True): pdf_link = wk.find('a')['href']
                                
                            if pdf_link:
                                pdf_resp = page.request.get(pdf_link, max_redirects=10)
                                if pdf_resp.ok and ('application/pdf' in pdf_resp.headers.get('content-type', '').lower() or '.pdf' in pdf_link.lower()):
                                    buffer = pdf_resp.body()
                                    final_filename = get_filename_from_headers(pdf_resp.headers, resource_name)
                                    if final_filename == f"{resource_name}.pdf":
                                        possible = unquote(pdf_link.split('?')[0].split('/')[-1])
                                        if possible.lower().endswith('.pdf'): final_filename = clean_filename(possible)

                        if buffer is not None:
                            sec_path = os.path.join(course_name, section_name)
                            os.makedirs(sec_path, exist_ok=True)
                            fpath = os.path.join(sec_path, final_filename)

                            if not os.path.exists(fpath):
                                self.log(f"    [↓] Guardando archivo: {final_filename}")
                                with open(fpath, 'wb') as f: f.write(buffer)
                            
                            file_callback(course_name, section_name, final_filename, fpath)
                                
                    except Exception as e:
                        self.log(f"    [!] Error descargando '{resource_name}': {e}")

            self.log("[★] Escaneo de PDFs, Tareas y Foros completado.")
            browser.close()

    def submit_forum_post(self, url, subject, message, finished_callback):
        def _post():
            self.log("[*] Verificando sesión para Foro...")
            needs_login = False
            
            # PASO 1: Prueba RÁPIDA
            with sync_playwright() as p:
                browser = p.chromium.launch_persistent_context(self.user_data_dir, headless=True)
                page = browser.new_page()
                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=30000)
                    if ("login" in page.url.lower() or "cas" in page.url.lower() or 
                        "segu" in page.url.lower() or "identificarse" in page.title().lower()):
                        needs_login = True
                except:
                    needs_login = True
                browser.close()

            self.log("[*] Lanzando automatización de Foro...")
            try:
                with sync_playwright() as p:
                    # Headless condicional
                    browser = p.chromium.launch_persistent_context(self.user_data_dir, headless=not needs_login)
                    page = browser.new_page()
                    
                    if needs_login:
                        self.log("[!] Por favor, INICIA SESIÓN en la ventana de navegación.")
                        page.goto(url, wait_until="domcontentloaded", timeout=60000)
                        try:
                            page.wait_for_url(lambda u: "login" not in u.lower() and "cas" not in u.lower() and "segu" not in u.lower(), timeout=120000)
                            self.log("[+] Sesión restaurada.")
                        except:
                            self.log("[!] Login fallido.")
                            browser.close()
                            finished_callback(False)
                            return
                            
                    # IR AL FORO FINAL
                    page.goto(url, wait_until="domcontentloaded", timeout=60000)
                    time.sleep(2)

                    # ── Detectar tipo de foro ──────────────────────────────
                    btn_nuevo = page.locator('a[href*="collapseAddForm"], a:has-text("Añadir un nuevo tema")')
                    btn_responder = page.locator('a[href*="reply"]:has-text("Responder"), a:has-text("Responder")')

                    if btn_nuevo.count() > 0:
                        self.log("[*] Tipo foro: nuevo tema de debate")
                        btn_nuevo.first.click()
                        time.sleep(1.5)

                        # Abrir formulario avanzado completo
                        avanzada = page.locator('#id_advancedadddiscussion')
                        if avanzada.count() > 0:
                            avanzada.first.click()
                            page.wait_for_load_state("domcontentloaded")
                            time.sleep(2)

                        # Rellenar asunto
                        subj_field = page.locator('#id_subject')
                        if subj_field.count() > 0:
                            subj_field.first.fill(subject)

                    elif btn_responder.count() > 0:
                        self.log("[*] Tipo foro: respuesta a debate")
                        btn_responder.first.click()
                        page.wait_for_load_state("domcontentloaded")
                        time.sleep(2)
                    else:
                        self.log("[!] Foro cerrado o sin opción de publicar.")
                        browser.close()
                        finished_callback(False)
                        return

                    # ── Rellenar el mensaje ────────────────────────────────
                    # Primero intentar TinyMCE (iframe)
                    try:
                        frame = page.frame_locator('iframe[id^="id_message_ifr"]')
                        editor = frame.locator('#tinymce')
                        if editor.count() > 0:
                            editor.click()
                            editor.fill(message)
                            self.log("[*] Texto insertado en editor TinyMCE.")
                        else:
                            raise Exception("TinyMCE body no encontrado")
                    except Exception:
                        # Fallback: textarea plano
                        self.log("[*] Fallback: intentando textarea plano...")
                        txt = page.locator('textarea#id_message, textarea[name="message"]')
                        if txt.count() > 0:
                            txt.first.fill(message)
                        else:
                            # Último recurso: contenteditable
                            ce = page.locator('[contenteditable="true"]')
                            if ce.count() > 0:
                                ce.first.fill(message)
                            else:
                                self.log("[!] No se encontró campo de texto.")
                                browser.close()
                                finished_callback(False)
                                return

                    time.sleep(1)

                    # ── Submit ─────────────────────────────────────────────
                    submit = page.locator('#id_submitbutton, button[name="submitbutton"], input[value="Enviar al foro"]')
                    if submit.count() > 0:
                        submit.first.click()
                        self.log("[+] Formulario enviado. Esperando confirmación...")
                        page.wait_for_load_state("domcontentloaded")
                        time.sleep(3)

                        # Verificar que no quedamos en la página de edición = éxito
                        if "post.php" not in page.url and "edit" not in page.url:
                            self.log("[+] ¡PUBLICACIÓN EXITOSA!")
                            finished_callback(True)
                        else:
                            self.log("[!] Posible error al enviar (seguimos en post.php).")
                            finished_callback(False)
                    else:
                        self.log("[!] No se encontró el botón de envío.")
                        finished_callback(False)

                    browser.close()

            except Exception as e:
                self.log(f"[!] Error publicando foro: {e}")
                finished_callback(False)

        threading.Thread(target=_post, daemon=True).start()
