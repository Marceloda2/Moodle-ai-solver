import os
import threading
import re
import customtkinter as ctk
from tkinter import messagebox
from db_manager import DBManager
from ai_agent import AIAgent
from pdf_maker import PDFMaker
from scraper_engine import ScraperEngine
from diagram_engine import DiagramEngine

ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

class MoodleAIApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Moodle AI Auto-Solver v4.1 (Módulo de Archivos PDF)")
        self.geometry("1100x750")

        self.db = DBManager()
        self.ai = AIAgent(self.db.get_setting("api_key", ""))
        self.scraper = ScraperEngine(self.log)
        
        self.task_frames = {} 
        self.file_frames = {} 

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        # --- SIDEBAR ---
        self.sidebar_frame = ctk.CTkFrame(self, width=250, corner_radius=0)
        self.sidebar_frame.grid(row=0, column=0, sticky="nsew")
        self.sidebar_frame.grid_rowconfigure(4, weight=1)

        self.logo_label = ctk.CTkLabel(self.sidebar_frame, text="Moodle AI Solver", font=ctk.CTkFont(size=20, weight="bold"))
        self.logo_label.grid(row=0, column=0, padx=20, pady=(20, 10))

        self.url_entry = ctk.CTkEntry(self.sidebar_frame, placeholder_text="URL del Curso Moodle")
        self.url_entry.grid(row=1, column=0, padx=20, pady=10, sticky="ew")

        self.scan_btn = ctk.CTkButton(self.sidebar_frame, text="Escanear Curso", command=self.start_scan)
        self.scan_btn.grid(row=2, column=0, padx=20, pady=10, sticky="ew")

        ctk.CTkLabel(self.sidebar_frame, text="1. Configura tus Prompts\n2. Ingresa un Curso Moodle\n3. Escanea Tareas Nuevas\n4. Revisa PDFs y Foros", text_color="gray").grid(row=5, column=0, padx=20, pady=20)

        # --- MAIN AREA ---
        self.tabview = ctk.CTkTabview(self)
        self.tabview.grid(row=0, column=1, padx=20, pady=20, sticky="nsew")
        
        self.tab_tareas = self.tabview.add("Tareas / Asignaciones")
        self.tab_foros = self.tabview.add("Foros")
        self.tab_archivos = self.tabview.add("Archivos / PDFs")
        self.tab_log = self.tabview.add("Consola")
        self.tab_config = self.tabview.add("Configuración")
        self.tab_devtools = self.tabview.add("DevTools")

        # --------- PESTAÑA DEVTOOLS ----------
        dev_scroll = ctk.CTkScrollableFrame(self.tab_devtools)
        dev_scroll.pack(fill="both", expand=True, padx=20, pady=10)

        ctk.CTkLabel(dev_scroll, text="Herramientas de Desarrollador", font=ctk.CTkFont(size=18, weight="bold")).pack(pady=10)
        
        ctk.CTkLabel(dev_scroll, text="Probador de Mermaid.js (Diagramas):").pack(anchor="w")
        self.dev_mermaid_tb = ctk.CTkTextbox(dev_scroll, height=150)
        self.dev_mermaid_tb.pack(fill="x", pady=5)
        self.dev_mermaid_tb.insert("1.0", "graph TD\nA[Inicio] --> B(Proceso)\nB --> C{Decision}\nC -->|Si| D[Fin]\nC -->|No| B")

        dev_btns_frame = ctk.CTkFrame(dev_scroll, fg_color="transparent")
        dev_btns_frame.pack(fill="x", pady=10)

        self.dev_render_btn = ctk.CTkButton(dev_btns_frame, text="🎨 Probar Renderizado", command=self.dev_test_render)
        self.dev_render_btn.pack(side="left", padx=5)

        self.dev_pdf_btn = ctk.CTkButton(dev_btns_frame, text="📄 Probar PDF con Mapa", command=self.dev_test_pdf)
        self.dev_pdf_btn.pack(side="left", padx=5)

        ctk.CTkLabel(dev_scroll, text="Consola de Debug:", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", pady=(20, 5))
        self.dev_debug_tb = ctk.CTkTextbox(dev_scroll, height=100, state="disabled", fg_color="#1e1e1e", text_color="#00ff00")
        self.dev_debug_tb.pack(fill="x", pady=5)

        # --------- PESTAÑA CONFIGURACIÓN ----------
        conf_scroll = ctk.CTkScrollableFrame(self.tab_config)
        conf_scroll.pack(fill="both", expand=True, padx=20, pady=10)

        ctk.CTkLabel(conf_scroll, text="Credenciales del Bot", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", pady=(10, 5))
        
        self.api_entry = ctk.CTkEntry(conf_scroll, placeholder_text="Gemini API Key", show="*")
        self.api_entry.pack(fill="x", pady=5)
        self.api_entry.insert(0, self.db.get_setting("api_key", ""))

        ctk.CTkLabel(conf_scroll, text="Personalidad y Prompt Global", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", pady=(20, 5))
        
        ctk.CTkLabel(conf_scroll, text="Rol/Perfil que asumirá la IA:").pack(anchor="w")
        self.role_entry = ctk.CTkEntry(conf_scroll)
        self.role_entry.pack(fill="x", pady=5)
        self.role_entry.insert(0, self.db.get_setting("ai_role", "Estudiante de Ingeniería en Software de 6to semestre"))

        ctk.CTkLabel(conf_scroll, text="Tono de Redacción:").pack(anchor="w", pady=(10, 0))
        self.tono_option = ctk.CTkOptionMenu(conf_scroll, values=["Académico Formal", "Intermedio", "Relajado / Casual", "Reflexivo / Crítico", "Técnico Especializado"])
        self.tono_option.pack(fill="x", pady=5)
        self.tono_option.set(self.db.get_setting("tono", "Académico Formal"))

        ctk.CTkLabel(conf_scroll, text="Formato de Citas / Referencias:").pack(anchor="w", pady=(10, 0))
        self.citas_option = ctk.CTkOptionMenu(conf_scroll, values=["Ninguno", "Normas APA 7ma Edición", "Normas IEEE", "Vancouver", "Estilo Chicago"])
        self.citas_option.pack(fill="x", pady=5)
        self.citas_option.set(self.db.get_setting("formato", "Ninguno"))

        ctk.CTkLabel(conf_scroll, text="Instrucciones Adicionales del Estudiante (Extra Prompt):").pack(anchor="w", pady=(10, 0))
        self.extra_tb = ctk.CTkTextbox(conf_scroll, height=80)
        self.extra_tb.pack(fill="x", pady=5)
        self.extra_tb.insert("1.0", self.db.get_setting("extra_prompt", ""))

        self.save_cfg_btn = ctk.CTkButton(conf_scroll, text="💾 Guardar Cambios en Prompts", command=self.save_settings, fg_color="green", hover_color="darkgreen")
        self.save_cfg_btn.pack(pady=20)

        # --------- PESTAÑAS TAREAS, FOROS, ARCHIVOS ----------
        self.scroll_tareas = ctk.CTkScrollableFrame(self.tab_tareas)
        self.scroll_tareas.pack(fill="both", expand=True, padx=5, pady=5)
        
        self.scroll_foros = ctk.CTkScrollableFrame(self.tab_foros)
        self.scroll_foros.pack(fill="both", expand=True, padx=5, pady=5)

        self.scroll_archivos = ctk.CTkScrollableFrame(self.tab_archivos)
        self.scroll_archivos.pack(fill="both", expand=True, padx=5, pady=5)

        self.log_textbox = ctk.CTkTextbox(self.tab_log, state="disabled", font=("Consolas", 12))
        self.log_textbox.pack(fill="both", expand=True, padx=5, pady=5)

    def log(self, text):
        self.after(0, self._append_log, text)
        
    def _append_log(self, text):
        self.log_textbox.configure(state="normal")
        self.log_textbox.insert("end", text + "\n")
        self.log_textbox.see("end")
        self.log_textbox.configure(state="disabled")

    # --- DEVTOOLS LOGIC ---
    def dev_log(self, text):
        self.dev_debug_tb.configure(state="normal")
        self.dev_debug_tb.insert("end", f"> {text}\n")
        self.dev_debug_tb.see("end")
        self.dev_debug_tb.configure(state="disabled")

    def dev_test_render(self):
        code = self.dev_mermaid_tb.get("1.0", "end").strip()
        self.dev_log(f"Renderizando diagrama...")
        path = DiagramEngine.render_mermaid(code, "test_diagram.png")
        if path:
            self.dev_log(f"Éxito: {path}")
            os.startfile(path) if os.name == 'nt' else None
        else:
            self.dev_log("Error: Falló el renderizado.")

    def dev_test_pdf(self):
        code = self.dev_mermaid_tb.get("1.0", "end").strip()
        self.dev_log(f"Generando PDF de prueba...")
        img_path = DiagramEngine.render_mermaid(code, "test_diagram.png")
        
        output = "Test_DevTools_PDF.pdf"
        try:
            PDFMaker.create_assignment_pdf(
                "Dev User", "Curso Prueba", "Tarea con Diagrama",
                "Este es un texto de prueba para validar el diseño del PDF con diagramas.",
                output, img_path
            )
            self.dev_log(f"PDF Creado: {output}")
            os.startfile(output) if os.name == 'nt' else None
        except Exception as e:
            self.dev_log(f"Error PDF: {e}")

    def save_settings(self):
        api = self.api_entry.get().strip()
        self.db.save_setting("api_key", api)
        self.db.save_setting("ai_role", self.role_entry.get().strip())
        self.db.save_setting("tono", self.tono_option.get())
        self.db.save_setting("formato", self.citas_option.get())
        self.db.save_setting("extra_prompt", self.extra_tb.get("1.0", "end").strip())

        self.ai.update_key(api)
        messagebox.showinfo("Guardado", "Configuración y Prompts Guardados ✅")

    def start_scan(self):
        url = self.url_entry.get().strip()
        if not url: return
        
        for widget in self.scroll_tareas.winfo_children(): widget.destroy()
        for widget in self.scroll_foros.winfo_children(): widget.destroy()
        for widget in self.scroll_archivos.winfo_children(): widget.destroy()
        self.task_frames.clear()
        self.file_frames.clear()
        
        self.scan_btn.configure(state="disabled")
        self.log_textbox.configure(state="normal")
        self.log_textbox.delete("1.0", "end")
        self.log_textbox.configure(state="disabled")
        self.tabview.set("Consola")
        
        # Ojo: Añadimos on_file_found como tercer callback!
        self.scraper.run_scan(url, self.on_task_found, self.on_file_found, self.on_scan_finished)

    # --- LÓGICA ARCHIVOS/PDFs ---
    def _render_file(self, curso, unidad, filename, local_path):
        if local_path in self.file_frames:
            return
            
        frame = ctk.CTkFrame(self.scroll_archivos, corner_radius=10)
        frame.pack(fill="x", padx=10, pady=10)
        self.file_frames[local_path] = frame
        
        title_lbl = ctk.CTkLabel(frame, text=f"📄 {filename}", font=ctk.CTkFont(size=14, weight="bold"))
        title_lbl.pack(anchor="w", padx=10, pady=(10, 0))
        
        sub_lbl = ctk.CTkLabel(frame, text=f"{curso} | {unidad}", text_color="gray")
        sub_lbl.pack(anchor="w", padx=10)
        
        btn_abrir = ctk.CTkButton(frame, text="Abrir Archivo", fg_color="gray", hover_color="darkgray",
                                  command=lambda p=local_path: os.startfile(p) if os.name == 'nt' else None)
        btn_abrir.pack(side="right", padx=10, pady=10)

        folder = os.path.dirname(local_path)
        btn_folder = ctk.CTkButton(frame, text="Ver Carpeta", fg_color="transparent", border_width=1,
                                   command=lambda f=folder: os.startfile(f) if os.name == 'nt' else None)
        btn_folder.pack(side="right", padx=5, pady=10)

    def on_file_found(self, curso, unidad, filename, local_path):
        self.db.save_file(curso, unidad, filename, local_path)
        self.after(0, lambda: self._render_file(curso, unidad, filename, local_path))

    # --- LÓGICA TAREAS Y ESTADOS ---
    def _render_task(self, curso, unidad, tipo, nombre, fecha, resumen, enlace, estado):
        if enlace in self.task_frames:
            return
            
        frame = ctk.CTkFrame(self.scroll_foros if tipo == "Foro" else self.scroll_tareas, corner_radius=10)
        frame.pack(fill="x", padx=10, pady=10)
        self.task_frames[enlace] = frame
        
        is_done = ("RESUELTO" in estado)
        text_color = "lightgreen" if is_done else "white"
        
        title_lbl = ctk.CTkLabel(frame, text=f"[{estado}] {nombre}", text_color=text_color, font=ctk.CTkFont(size=14, weight="bold"))
        title_lbl.pack(anchor="w", padx=10, pady=(10, 0))
        
        sub_lbl = ctk.CTkLabel(frame, text=f"{curso} | Cierre: {fecha}", text_color="gray")
        sub_lbl.pack(anchor="w", padx=10)
        
        target_btn_row = (curso, unidad, tipo, nombre, fecha, resumen, enlace)
        
        if not is_done:
            if tipo == "Foro":
                btn = ctk.CTkButton(frame, text="🧠 Generar Respuesta", command=lambda r=target_btn_row: self.open_forum_solver(r))
                btn.pack(side="right", padx=10, pady=10)
            else:
                btn = ctk.CTkButton(frame, text="✨ Resolver Tarea IA -> PDF", command=lambda r=target_btn_row: self.solve_assignment(r))
                btn.pack(side="right", padx=10, pady=10)
        else:
            btn = ctk.CTkButton(frame, text="¡Ya está completado!", state="disabled", fg_color="gray")
            btn.pack(side="right", padx=10, pady=10)

    def on_task_found(self, curso, unidad, tipo, nombre, fecha, resumen, enlace):
        self.db.save_activity(curso, unidad, tipo, nombre, fecha, resumen, enlace)
        estado = self.db.get_status(enlace)
        self.after(0, lambda: self._render_task(curso, unidad, tipo, nombre, fecha, resumen, enlace, estado))

    def on_scan_finished(self):
        self.after(0, lambda: self.scan_btn.configure(state="normal"))
        self.log("[★] Escaneo listo. Revisa tus Tareas, Foros y la nueva pestaña de Archivos PDF.")

    def _mark_as_done_in_ui(self, enlace_id):
        self.db.update_status(enlace_id, "RESUELTO ✅")
        self.log(f"[+] Tarea finalizada. Re-escanea el curso para ver la actualización visual a 'Completado'.")
        
    def solve_assignment(self, row):
        curso, unidad, tipo, nombre, fecha, resumen, enlace = row
        rol, tono, formato, extra = self.role_entry.get().strip(), self.tono_option.get(), self.citas_option.get(), self.extra_tb.get("1.0", "end").strip()
        
        if not self.api_entry.get().strip():
            messagebox.showerror("Error", "Ve a Configuración y añade tu API Key.")
            return
            
        self.log(f"\n[*] Resolviendo {nombre} con IA...")
        self.tabview.set("Consola")
        
        def _process():
            ans = self.ai.generate_response(rol, nombre, resumen, False, formato, tono, extra)
            if ans.startswith("Error"): self.log(ans); return
            
            # --- MANEJO DE DIAGRAMAS ---
            img_path = None
            mermaid_code = DiagramEngine.extract_mermaid_code(ans)
            if mermaid_code:
                self.log("[*] Diagrama detectado. Renderizando...")
                temp_img = f"temp_diag_{int(threading.get_ident())}.png"
                img_path = DiagramEngine.render_mermaid(mermaid_code, temp_img)
            
            self.log("[+] Respuesta IA generada. Creando PDF...")
            
            safe_name = re.sub(r'[\\/*?:"<>|]', "", nombre).strip()
            folder = os.path.join(curso, unidad)
            os.makedirs(folder, exist_ok=True)
            output_path = os.path.join(folder, f"{safe_name}_Resuelto.pdf")
            
            try:
                PDFMaker.create_assignment_pdf(rol, curso, nombre, ans, output_path, img_path)
                self.log(f"[+] PDF de la Tarea guardado en: {output_path}")
                
                # Cleanup temp image
                if img_path and os.path.exists(img_path):
                    try: os.remove(img_path)
                    except: pass
                
                self._mark_as_done_in_ui(enlace)
                self.after(0, lambda: messagebox.showinfo("Éxito", f"Tarea resuelta en PDF:\n{output_path}\nEstado: RESUELTO ✅"))
                self.after(0, lambda: os.startfile(output_path) if os.name == 'nt' else None)
            except Exception as e:
                self.log(f"[!] Error creando PDF: {e}")
                
        threading.Thread(target=_process, daemon=True).start()

    def open_forum_solver(self, row):
        curso, unidad, tipo, nombre, fecha, resumen, enlace = row
        rol, tono, formato, extra = self.role_entry.get().strip(), self.tono_option.get(), self.citas_option.get(), self.extra_tb.get("1.0", "end").strip()
        
        if not self.api_entry.get().strip():
            messagebox.showerror("Error", "Ve a Configuración y añade tu API Key.")
            return
            
        self.log(f"\n[*] Generando participación para: {nombre}")
        self.tabview.set("Consola")
        
        def _generate():
            ans = self.ai.generate_response(rol, "Foro: " + nombre, resumen, True, formato, tono, extra)
            self.after(0, lambda: self.show_forum_editor(ans, enlace, nombre))
            
        threading.Thread(target=_generate, daemon=True).start()

    def show_forum_editor(self, text, url, nombre):
        editor = ctk.CTkToplevel(self)
        editor.title(f"Revisor de Foro: {nombre}")
        editor.geometry("750x550")
        editor.grab_set()
        
        ctk.CTkLabel(editor, text="Revisa y ajusta la respuesta de la IA (según tus settings):", font=ctk.CTkFont(size=14, weight="bold")).pack(pady=15)
        
        textbox = ctk.CTkTextbox(editor, font=ctk.CTkFont(size=12))
        textbox.pack(fill="both", expand=True, padx=20, pady=10)
        textbox.insert("1.0", text)
        
        def _publish():
            final_text = textbox.get("1.0", "end").strip()
            editor.destroy()
            self.log("[*] Inyectando respuesta en Moodle...")
            self.tabview.set("Consola")
            
            def on_finished(success):
                if success:
                    self.log("[+] Auto-publicación en Foro completada. Moodle actualizado.")
                    self._mark_as_done_in_ui(url)
                else:
                    self.log("[-] Terminó con errores")
            
            self.scraper.submit_forum_post(url, "Participación / Aporte", final_text, on_finished)
            
        ctk.CTkButton(editor, text="✅ Confirmar y Publicar directamente en Moodle", fg_color="green", hover_color="darkgreen", command=_publish, height=40).pack(pady=20)

if __name__ == "__main__":
    app = MoodleAIApp()
    app.mainloop()
