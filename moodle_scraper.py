import os
import sys
import time
import re
import threading
import sqlite3
import csv
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import webbrowser
from urllib.parse import unquote
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

ESPOCH_ROJO = "#B01E2E" # Un rojo similar al institucional
ESPOCH_AZUL = "#002F6C" # Un azul marino oscuro
FONDO_CLARO = "#F8F9FA"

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

# --- MÓDULO BASE DE DATOS (Arquitecto / Backend) ---
def init_db():
    conn = sqlite3.connect('moodle_data.db', check_same_thread=False)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS activities
                 (curso TEXT, unidad TEXT, tipo TEXT, nombre TEXT, fecha TEXT, resumen TEXT, enlace TEXT,
                  UNIQUE(curso, enlace))''')
    conn.commit()
    return conn

def save_activity(conn, curso, unidad, tipo, nombre, fecha, resumen, enlace):
    c = conn.cursor()
    c.execute('''INSERT OR IGNORE INTO activities (curso, unidad, tipo, nombre, fecha, resumen, enlace)
                 VALUES (?, ?, ?, ?, ?, ?, ?)''', (curso, unidad, tipo, nombre, fecha, resumen, enlace))
    conn.commit()

class ScraperThread(threading.Thread):
    def __init__(self, url, log_callback, task_callback, finished_callback):
        super().__init__(daemon=True)
        self.url = url
        self.log = log_callback
        self.add_task = task_callback
        self.finished = finished_callback

    def run(self):
        try:
            self.scrape()
        except Exception as e:
            self.log(f"[!] Error fatal en el proceso: {e}")
            import traceback
            traceback.print_exc()
        finally:
            self.finished()

    def scrape(self):
        if not self.url.startswith("http"):
            self.log("[!] URL inválida. Debe comenzar con http...")
            return

        self.log("\n[*] Iniciando navegador automatizado...")
        with sync_playwright() as p:
            user_data_dir = os.path.join(os.getcwd(), "moodle_session")
            
            browser = p.chromium.launch_persistent_context(
                user_data_dir=user_data_dir,
                headless=False,
                viewport={"width": 1280, "height": 720}
            )
            
            page = browser.new_page()
            self.log(f"[*] Accediendo al curso: {self.url}")
            
            try:
                page.goto(self.url, wait_until="domcontentloaded", timeout=60000)
            except Exception as e:
                self.log(f"[!] No se pudo cargar la URL: {e}")
                browser.close()
                return

            if "login" in page.url.lower() or "cas" in page.title().lower() or "identificarse" in page.title().lower():
                self.log("="*60)
                self.log("[!] Moodle solicita autenticación.")
                self.log("[*] 👉 POR FAVOR: Inicia sesión en la ventana del navegador que se acaba de abrir.")
                self.log("[*] 👉 El script está EN PAUSA esperando a que termines de loguearte...")
                self.log("="*60)
                
                try:
                    page.wait_for_url("**/course/view.php*", timeout=0)
                except:
                    pass
                self.log("[+] Inicio de sesión detectado. Continuamos...")
                time.sleep(2)
            
            self.log("[+] Analizando el portal Moodle...")
            html_content = page.content()
            soup = BeautifulSoup(html_content, 'html.parser')

            header = soup.find('h1')
            if header:
                course_name = clean_filename(header.get_text())
            else:
                course_name = clean_filename(soup.title.get_text() if soup.title else "Materia_Desconocida")
                
            self.log(f"[+] Materia identificada: {course_name}")
            os.makedirs(course_name, exist_ok=True)

            self.log("[*] Detectando formato del curso...")
            section_links = [page.url]
            tab_links = page.locator("a[href*='&section=']").element_handles()
            
            for tab in tab_links:
                href = tab.get_attribute('href')
                if href and href not in section_links:
                    section_links.append(href)

            self.log(f"[*] Se detectaron {len(section_links)} páginas de unidades/pestañas.")

            processed_urls = set()

            for i, s_url in enumerate(section_links, start=1):
                if s_url != page.url:
                    self.log(f"\n[*] Navegando a pestaña: {s_url}")
                    page.goto(s_url, wait_until="domcontentloaded", timeout=60000)
                    time.sleep(1.5)
                
                html_content = page.content()
                soup = BeautifulSoup(html_content, 'html.parser')

                active_tab = soup.select_one('li.active a, .nav-link.active')
                if active_tab:
                    section_name = active_tab.get_text()
                else:
                    first_section = soup.select_one('h3.sectionname')
                    if first_section:
                        section_name = first_section.get_text()
                    else:
                        section_name = f"Unidad_{i}"
                        
                section_name = clean_filename(section_name)
                section_folder_created = False

                main_region = soup.find(id='region-main') or soup.find(role='main')
                search_area = main_region if main_region else soup
                
                # --- Procesar Tareas/Actividades ---
                activity_types = {
                    'assign': 'Tarea',
                    'forum': 'Foro',
                    'quiz': 'Cuestionario',
                    'workshop': 'Taller',
                    'choice': 'Elección'
                }
                activities = search_area.find_all('a', href=re.compile(r'mod/((?:' + '|'.join(activity_types.keys()) + r'))/view\.php'))
                
                for act in activities:
                    act_href = act.get('href')
                    norm_href = act_href.split('#')[0]
                    if norm_href in processed_urls:
                        continue
                    processed_urls.add(norm_href)
                    
                    match = re.search(r'mod/([a-z]+)/view', norm_href)
                    tipo_ingles = match.group(1) if match else 'otro'
                    tipo = activity_types.get(tipo_ingles, 'Actividad')
                    
                    for hidden in act.find_all(class_='accesshide'):
                        hidden.decompose()
                    inst_span = act.find(class_='instancename')
                    if inst_span:
                        nombre = clean_filename(inst_span.get_text())
                    else:
                        raw_text = act.get_text(strip=True)
                        nombre = clean_filename(raw_text) if raw_text else f"{tipo} Desconocida"

                    self.log(f"[*] Extrayendo detalles de la actividad: {nombre}")
                    act_resp = page.request.get(norm_href, max_redirects=5)
                    resumen = "Sin descripción."
                    fecha = "Sin fecha."

                    if act_resp.ok:
                        act_html = act_resp.text()
                        act_soup = BeautifulSoup(act_html, 'html.parser')
                        
                        intro_div = act_soup.find('div', id='intro') or act_soup.find('div', class_=re.compile(r'box.+generalbox'))
                        if intro_div:
                            resumen_texto = intro_div.get_text(separator=' ', strip=True)
                            resumen = (resumen_texto[:147] + '...') if len(resumen_texto) > 150 else resumen_texto
                            if not resumen.strip():
                                resumen = "Sin resumen disponible."
                                
                        # 1. Fecha en tablas (Usualmente Asignaciones)
                        for tr in act_soup.find_all('tr'):
                            th = tr.find('th')
                            td = tr.find('td')
                            if th and td:
                                th_t = th.get_text(strip=True).lower()
                                if 'entrega' in th_t or 'due date' in th_t or 'vencimiento' in th_t or 'cierre' in th_t:
                                    fecha = td.get_text(strip=True)
                                    break
                                    
                        # 2. Fechas de apertura/cierre (Usalmente Foros / Quizzes)
                        if fecha == "Sin fecha.":
                            fechas_encontradas = []
                            for tag in act_soup.find_all(['p', 'div']):
                                if not tag.find_all(['p', 'div']):
                                    texto = tag.get_text(separator=' ', strip=True)
                                    t_low = texto.lower()
                                    
                                    if texto.startswith('Apertura:') or texto.startswith('Cierre:'):
                                        if texto not in fechas_encontradas:
                                            fechas_encontradas.append(texto)
                                    elif 'cierra el' in t_low or 'se cerrará el' in t_low or 'vence el' in t_low:
                                        if len(texto) < 150 and texto not in fechas_encontradas:
                                            fechas_encontradas.append(texto)

                            if fechas_encontradas:
                                fecha = " | ".join(fechas_encontradas)
                                    
                    self.add_task(course_name, section_name, tipo, nombre, fecha, resumen, norm_href)

                # --- Procesar PDFs ---
                resources = search_area.find_all('a', href=re.compile(r'(resource/view\.php\?id=|pluginfile\.php)'))
                
                if not resources and not activities and i == 1 and len(section_links) == 1:
                    self.log("[-] No se encontraron PDFs ni Tareas en el área principal.")
                    continue
                    
                for resource_tag in resources:
                    href = resource_tag.get('href')
                    if not href:
                        continue
                        
                    norm_href = href.split('#')[0]
                    if norm_href in processed_urls:
                        continue
                    processed_urls.add(norm_href)
                    
                    lh = href.lower()
                    if "pdf" not in lh and "resource/view" not in lh and "pluginfile.php" not in lh and "folder/view" not in lh:
                        continue
                    
                    for hidden in resource_tag.find_all(class_='accesshide'):
                        hidden.decompose()
                    
                    inst_span = resource_tag.find(class_='instancename')
                    if inst_span:
                        resource_name = clean_filename(inst_span.get_text())
                    else:
                        raw_text = resource_tag.get_text().strip()
                        resource_name = clean_filename(raw_text) if raw_text else "Documento_PDF"

                    if len(resource_name) < 2:
                        resource_name = "Documento_PDF"

                    time.sleep(0.5)

                    try:
                        self.log(f"[*] Evaluando recurso PDF: {resource_name}")
                        
                        response = page.request.get(href, max_redirects=10)
                        if not response.ok:
                            continue

                        content_type = response.headers.get('content-type', '').lower()
                        content_disp = response.headers.get('content-disposition', '').lower()

                        es_pdf = False
                        if 'application/pdf' in content_type or '.pdf' in lh or '.pdf' in content_disp:
                            es_pdf = True

                        buffer = None
                        final_filename = None

                        if es_pdf:
                            buffer = response.body()
                            final_filename = get_filename_from_headers(response.headers, resource_name)
                        elif 'text/html' in content_type:
                            html_text = response.text()
                            res_soup = BeautifulSoup(html_text, 'html.parser')
                            pdf_link = None
                            
                            obj = res_soup.find('object', id='resourceobject') or res_soup.find('object', type='application/pdf')
                            if obj and obj.has_attr('data'):
                                pdf_link = obj['data']
                            
                            if not pdf_link:
                                iframe = res_soup.find('iframe', id='resourceobject')
                                if iframe and iframe.has_attr('src'):
                                    pdf_link = iframe['src']
                                    
                            if not pdf_link:
                                workaround = res_soup.find('div', class_='resourceworkaround')
                                if workaround:
                                    a_tag = workaround.find('a', href=True)
                                    if a_tag:
                                        pdf_link = a_tag['href']
                                        
                            if not pdf_link:
                                div_content = res_soup.find('div', class_='resourcecontent')
                                if div_content:
                                    a_tag = div_content.find('a', href=True)
                                    if a_tag:
                                        pdf_link = a_tag['href']

                            if not pdf_link:
                                for a_tag in res_soup.find_all('a', href=True):
                                    if 'pluginfile.php' in a_tag['href'] and ('.pdf' in a_tag['href'].lower() or 'forcedownload=1' in a_tag['href'].lower()):
                                        pdf_link = a_tag['href']
                                        break
                                        
                            if pdf_link:
                                pdf_resp = page.request.get(pdf_link, max_redirects=10)
                                if pdf_resp.ok:
                                    p_content_type = pdf_resp.headers.get('content-type', '').lower()
                                    p_content_disp = pdf_resp.headers.get('content-disposition', '').lower()
                                    
                                    if 'application/pdf' in p_content_type or 'octet-stream' in p_content_type or 'forcedownload' in p_content_type or '.pdf' in pdf_link.lower() or '.pdf' in p_content_disp:
                                        es_pdf = True
                                        buffer = pdf_resp.body()
                                        final_filename = get_filename_from_headers(pdf_resp.headers, resource_name)
                                        
                                        if final_filename == f"{resource_name}.pdf" and '.pdf' in pdf_link.lower():
                                            possible_name = unquote(pdf_link.split('?')[0].split('/')[-1])
                                            if possible_name.lower().endswith('.pdf'):
                                                final_filename = clean_filename(possible_name)

                        if es_pdf and buffer is not None:
                            if not section_folder_created:
                                section_name_clean = clean_filename(section_name)
                                section_path = os.path.join(course_name, section_name_clean)
                                os.makedirs(section_path, exist_ok=True)
                                section_folder_created = True

                            file_path = os.path.join(section_path, final_filename)

                            if not os.path.exists(file_path):
                                self.log(f"    [↓] Guardando archivo: {final_filename}")
                                with open(file_path, 'wb') as f:
                                    f.write(buffer)
                        
                    except Exception as e:
                        self.log(f"    [!] Error procesando '{resource_name}': {e}")
                        
            self.log(f"\n[★] Proceso completado exitosamente.")
            browser.close()

class MoodleScraperApp:
    def __init__(self, root):
        self.root = root
        self.root.title("ESPOCH Moodle Downloader v3.0 (Powered by Equipo Alejabot)")
        self.root.geometry("900x650") 
        self.root.configure(bg=FONDO_CLARO)

        # Base de datos SQLite
        self.conn = init_db()

        # Estilos ESPOCH
        style = ttk.Style()
        style.theme_use('clam')
        
        style.configure("TButton", padding=6, font=('Segoe UI', 10, 'bold'), background=ESPOCH_AZUL, foreground="white")
        style.map("TButton", background=[('active', ESPOCH_ROJO)])
        
        style.configure("BtnExport.TButton", background="#107C41", foreground="white") # Verde Excel
        style.map("BtnExport.TButton", background=[('active', "#0B5B30")])

        style.configure("TLabel", font=('Segoe UI', 10), background=FONDO_CLARO)
        style.configure("TLabelframe", background=FONDO_CLARO)
        style.configure("TLabelframe.Label", font=('Segoe UI', 10, 'bold'), foreground=ESPOCH_AZUL, background=FONDO_CLARO)
        style.configure("TNotebook", background=FONDO_CLARO)
        style.configure("TFrame", background=FONDO_CLARO)

        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(2, weight=1)

        # Header - Branding
        head_frame = tk.Frame(root, bg=ESPOCH_ROJO, pady=10)
        head_frame.grid(row=0, column=0, sticky="ew")
        
        title_lbl = tk.Label(head_frame, text="ESPOCH Campus Virtual - Automated Tool", font=('Segoe UI', 14, 'bold'), fg="white", bg=ESPOCH_ROJO)
        title_lbl.pack()

        # Input Frame
        input_frame = ttk.LabelFrame(root, text=" Escanear Nuevo Curso ", padding="15")
        input_frame.grid(row=1, column=0, sticky="ew", padx=10, pady=10)
        input_frame.columnconfigure(1, weight=1)

        ttk.Label(input_frame, text="URL del Curso:").grid(row=0, column=0, sticky="w", padx=(0, 10))
        self.url_var = tk.StringVar()
        self.url_entry = ttk.Entry(input_frame, textvariable=self.url_var, font=('Segoe UI', 10))
        self.url_entry.grid(row=0, column=1, sticky="ew", padx=(0, 10))

        self.start_btn = ttk.Button(input_frame, text="Buscar Archivos y Tareas", command=self.start_scraping)
        self.start_btn.grid(row=0, column=2)

        # Pestañas
        self.notebook = ttk.Notebook(root)
        self.notebook.grid(row=2, column=0, sticky="nsew", padx=10, pady=5)

        # Tab: TAREAS (Base de Datos)
        tab_tasks = ttk.Frame(self.notebook)
        self.notebook.add(tab_tasks, text=" 📚 Mis Tareas y Actividades ")
        tab_tasks.columnconfigure(0, weight=1)
        tab_tasks.rowconfigure(1, weight=1)
        
        # Tools toolbar in Tasks Tab
        tools_frame = ttk.Frame(tab_tasks)
        tools_frame.grid(row=0, column=0, sticky="ew", padx=5, pady=5)
        
        ttk.Label(tools_frame, text="* Doble clic en una tarea para abrirla en el navegador.").pack(side=tk.LEFT)
        btn_export = ttk.Button(tools_frame, text="Exportar a CSV", style="BtnExport.TButton", command=self.exportar_csv)
        btn_export.pack(side=tk.RIGHT)

        columns = ("Curso", "Unidad", "Tipo", "Nombre", "Fecha", "Resumen", "Enlace")
        self.tree = ttk.Treeview(tab_tasks, columns=columns, show="headings", selectmode="browse")
        
        self.tree.heading("Curso", text="Materia")
        self.tree.column("Curso", width=100, anchor=tk.W)
        self.tree.heading("Unidad", text="Sección")
        self.tree.column("Unidad", width=120, anchor=tk.W)
        self.tree.heading("Tipo", text="Tipo")
        self.tree.column("Tipo", width=90, anchor=tk.CENTER)
        self.tree.heading("Nombre", text="Nombre")
        self.tree.column("Nombre", width=150, anchor=tk.W)
        self.tree.heading("Fecha", text="Fecha Límite")
        self.tree.column("Fecha", width=160, anchor=tk.CENTER)
        self.tree.heading("Resumen", text="Resumen / Descripción")
        self.tree.column("Resumen", width=200, anchor=tk.W)
        self.tree.heading("Enlace", text="URL")
        self.tree.column("Enlace", width=0, stretch=tk.NO) # Oculto en GUI, guardado para el doble clic
        
        self.tree.grid(row=1, column=0, sticky="nsew", padx=5, pady=5)
        self.tree.bind("<Double-1>", self.on_tree_double_click)
        scrollbar_tree = ttk.Scrollbar(tab_tasks, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscroll=scrollbar_tree.set)
        scrollbar_tree.grid(row=1, column=1, sticky='ns', pady=5)

        # Tab: LOG
        tab_log = ttk.Frame(self.notebook)
        self.notebook.add(tab_log, text=" ⚙️ Consola de Descargas ")
        tab_log.columnconfigure(0, weight=1)
        tab_log.rowconfigure(0, weight=1)

        self.log_text = tk.Text(tab_log, state='disabled', wrap='word', font=('Consolas', 10), bg="#222222", fg="#00FF00")
        self.log_text.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        scrollbar_log = ttk.Scrollbar(tab_log, command=self.log_text.yview)
        scrollbar_log.grid(row=0, column=1, sticky="ns", pady=5)
        self.log_text.configure(yscrollcommand=scrollbar_log.set)
        
        # Status Bar
        self.status_var = tk.StringVar()
        self.status_var.set("Listo. Cargando historial de la base de datos...")
        status_bar = ttk.Label(root, textvariable=self.status_var, font=('Segoe UI', 9), padding=5, background="#E0E0E0")
        status_bar.grid(row=3, column=0, sticky="ew")

        # Cargar historial
        self.cargar_historial_db()

    def cargar_historial_db(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        c = self.conn.cursor()
        c.execute('SELECT curso, unidad, tipo, nombre, fecha, resumen, enlace FROM activities')
        count = 0
        for row in c.fetchall():
            self.tree.insert("", tk.END, values=row)
            count += 1
            
        if count > 0:
            self.status_var.set(f"Historial cargado: {count} actividades recuperadas permanentemente.")
        else:
            self.status_var.set("Base de datos limpia. Ingresa un curso para comenzar a llenar el historial.")

    def exportar_csv(self):
        rows = []
        for child in self.tree.get_children():
            rows.append(self.tree.item(child)["values"])
            
        if not rows:
            messagebox.showinfo("Tabla Vacía", "No hay tareas para exportar aún.")
            return
            
        filepath = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")], title="Exportar Tareas a CSV")
        if filepath:
            try:
                with open(filepath, 'w', newline='', encoding='utf-8-sig') as f:
                    writer = csv.writer(f)
                    writer.writerow(["Materia", "Unidad", "Tipo", "Nombre", "Fecha de Cierre", "Resumen", "Enlace URL"])
                    writer.writerows(rows)
                messagebox.showinfo("Excel / CSV", f"¡Tareas exportadas correctamente!\n\nSe guardaron en: {filepath}")
            except Exception as e:
                messagebox.showerror("Error", f"Fallo al guardar archivo:\n{e}")

    def log(self, text):
        self.root.after(0, self._append_log, text)
        
    def _append_log(self, text):
        self.log_text.config(state='normal')
        self.log_text.insert(tk.END, text + "\n")
        self.log_text.see(tk.END)
        self.log_text.config(state='disabled')
        if text.strip() and not text.startswith("    "):
            self.status_var.set(text.strip()[:100])

    def add_task(self, curso, unidad, tipo, nombre, fecha, resumen, enlace):
        # Especialista Backend: Guardar en SQLite
        save_activity(self.conn, curso, unidad, tipo, nombre, fecha, resumen, enlace)
        
        # Especialista Frontend: Actualizar tabla
        def _update_ui():
            exists = False
            for item in self.tree.get_children():
                if self.tree.item(item, "values")[6] == enlace:
                    exists = True
                    break
            if not exists:
                self.tree.insert("", tk.END, values=(curso, unidad, tipo, nombre, fecha, resumen, enlace))
                
        self.root.after(0, _update_ui)

    def on_tree_double_click(self, event):
        item = self.tree.selection()[0]
        url = self.tree.item(item, "values")[6]
        if url.startswith("http"):
            webbrowser.open(url)

    def start_scraping(self):
        url = self.url_var.get().strip()
        if not url:
            messagebox.showwarning("Información faltante", "Por favor ingresa la URL del curso en Moodle.")
            return

        self.start_btn.config(state='disabled')
        self.url_entry.config(state='disabled')
        
        self.notebook.select(1) # Cambiar a la pestaña de LOG
        
        self.log_text.config(state='normal')
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state='disabled')
        
        thread = ScraperThread(url, self.log, self.add_task, self.on_finished)
        thread.start()

    def on_finished(self):
        self.root.after(0, self._reset_ui_after_finish)

    def _reset_ui_after_finish(self):
        self.start_btn.config(state='normal')
        self.url_entry.config(state='normal')
        self.status_var.set("✅ Escaneo completado. Revisa la pestaña de tareas y tu carpeta.")
        self.notebook.select(0)
        messagebox.showinfo("Completado", "El proceso de actualización y guardado de tareas y archivos ha finalizado.")

def main():
    root = tk.Tk()
    app = MoodleScraperApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
