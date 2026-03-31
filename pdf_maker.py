from fpdf import FPDF
import os
import re

class CustomPDF(FPDF):
    def __init__(self, student_data=None):
        self.student_data = student_data or {}
        self.format_type = self.student_data.get("format", "APA 7")
        
        if self.format_type == "IEEE":
            super().__init__(unit='mm', format='A4')
            self.set_margins(14.5, 19, 14.5)
            self.col = 0
        else:
            super().__init__(unit='mm', format='A4')
            self.set_margins(25.4, 25.4, 25.4)
        
        self.set_auto_page_break(auto=True, margin=25.4 if self.format_type != "IEEE" else 19)

    def header(self):
        if self.format_type == "APA 7":
            self.set_font("times", '', 12)
            self.set_text_color(0, 0, 0)
            if self.page_no() > 0:
                self.set_y(15)
                self.cell(0, 10, str(self.page_no()), 0, 0, 'R')
                self.set_y(25.4)

    def footer(self):
        pass

    def set_col(self, col):
        self.col = col
        x = 14.5 + col * (88 + 5)
        self.set_left_margin(x)
        self.set_x(x)

    def accept_page_break(self):
        if self.format_type == "IEEE":
            if self.col < 1:
                self.set_col(self.col + 1)
                self.set_y(19)
                return False
            else:
                self.set_col(0)
                return True
        return True

class PDFMaker:
    @staticmethod
    def sanitize_text(text):
        if not text: return ""
        # 1. Reemplazos de símbolos especiales
        replacements = {
            "→": "->", "←": "<-", "↔": "<->", "⇒": "=>", "⇐": "<=",
            "—": "-", "–": "-", "“": '"', "”": '"', "‘": "'", "’": "'",
            "…": "...", "•": "*", "▪": "-", "►": ">", "✅": "[V]", "❌": "[X]",
            "✔": "[V]", "✖": "[X]", "★": "*", "☆": "*", "⚠️": "[!]",
            "💡": "[TIP]", "🚀": "[=>]", "💎": "[+]", "💰": "[$]", "↓": "v", "↑": "^"
        }
        for k, v in replacements.items():
            text = text.replace(k, v)
        
        # 2. Eliminar asteriscos y guiones bajos sobrantes de Markdown (Limpieza profunda)
        # Esto quita los markers que la IA deja pero que no queremos ver en el PDF final
        # Solo dejamos los que no parecen ser formato (ej. listas con *)
        # text = text.replace("**", "").replace("__", "")
        
        return text.encode('latin-1', 'replace').decode('latin-1')

    @staticmethod
    def clean_markdown_markers(text):
        """Quita todos los símbolos de formato Markdown (** y _)"""
        return text.replace("**", "").replace("__", "").replace("*", "").replace("_", "").strip()

    @staticmethod
    def create_assignment_pdf(student_data, content, output_path, image_path=None):
        fmt = student_data.get("format", "APA 7")
        if fmt == "IEEE":
            return PDFMaker._create_ieee(student_data, content, output_path, image_path)
        else:
            return PDFMaker._create_apa(student_data, content, output_path, image_path)

    @staticmethod
    def _create_apa(student_data, content, output_path, image_path=None):
        pdf = CustomPDF(student_data)
        pdf.add_page()
        pdf.set_font("times", 'B', 12)
        pdf.ln(40)
        task_title = PDFMaker.clean_markdown_markers(student_data.get("title", "TAREA ACADÉMICA"))
        pdf.multi_cell(0, 10, task_title.upper(), align='C')
        pdf.ln(20)
        pdf.set_font("times", '', 12)
        pdf.cell(0, 10, student_data.get("fullname", "Estudiante"), 0, 1, 'C')
        pdf.cell(0, 10, f"{student_data.get('faculty', 'Facultad')}, {student_data.get('university', 'Universidad')}", 0, 1, 'C')
        pdf.cell(0, 10, f"Carrera: {student_data.get('career', 'Carrera')}", 0, 1, 'C')
        pdf.cell(0, 10, f"Asignatura: {student_data.get('course', 'Curso')}", 0, 1, 'C')
        pdf.cell(0, 10, f"Nivel: {student_data.get('level', 'Semestre')}", 0, 1, 'C')
        from datetime import datetime
        pdf.cell(0, 10, datetime.now().strftime("%d de %B de %Y"), 0, 1, 'C')
        
        pdf.add_page()
        pdf.set_font("times", 'B', 12)
        pdf.multi_cell(0, 10, task_title, align='C')
        pdf.ln(5)
        
        content = re.sub(r'\[MERMAID_START\].*?\[MERMAID_END\]', "[Diagrama Insertado]", content, flags=re.DOTALL)
        if image_path and os.path.exists(image_path):
            pdf.image(image_path, x=30, w=150)
            pdf.set_font("times", 'I', 10)
            pdf.cell(0, 10, "Figura 1. Representación visual de la tarea.", 0, 1, 'C')
            pdf.ln(10)

        content = PDFMaker.sanitize_text(content)
        paragraphs = content.split('\n')
        pdf.set_font("times", '', 12)
        
        for p in paragraphs:
            p = p.strip()
            if not p: continue
            
            # Detectar si es un título (Empieza con # o está todo entre **)
            is_header = False
            header_level = 0
            
            if p.startswith('#'):
                header_level = len(re.match(r'^#+', p).group())
                is_header = True
            elif p.startswith('**') and p.endswith('**') and len(p) < 200:
                is_header = True
                header_level = 2 # Asumimos nivel 2 por defecto
            
            if is_header:
                clean_p = PDFMaker.clean_markdown_markers(p)
                if header_level == 1:
                    pdf.ln(5); pdf.set_font("times", 'B', 12)
                    pdf.multi_cell(0, 10, clean_p, align='C')
                elif header_level == 2:
                    pdf.ln(5); pdf.set_font("times", 'B', 12)
                    pdf.multi_cell(0, 10, clean_p, align='L')
                else:
                    pdf.ln(5); pdf.set_font("times", 'BI', 12)
                    pdf.multi_cell(0, 10, clean_p, align='L')
                pdf.set_font("times", '', 12)
            else:
                # Texto normal: Si tiene asteriscos internos, los limpiamos para que no ensucien
                # APA 7: Sangría 1.27cm
                pdf.set_x(25.4 + 12.7)
                pdf.multi_cell(0, 10, PDFMaker.clean_markdown_markers(p), align='L')
        
        pdf.output(output_path)
        return output_path

    @staticmethod
    def _create_ieee(student_data, content, output_path, image_path=None):
        pdf = CustomPDF(student_data)
        pdf.add_page()
        
        pdf.set_font("times", 'B', 24)
        task_title = PDFMaker.clean_markdown_markers(student_data.get("title", "Tarea Académica"))
        pdf.multi_cell(0, 20, task_title, align='C')
        
        pdf.ln(5)
        pdf.set_font("times", '', 10)
        pdf.multi_cell(0, 5, f"{student_data.get('fullname')}\n{student_data.get('university')}\n{student_data.get('faculty')}\n{student_data.get('career')}", align='C')
        pdf.ln(10)
        
        pdf.set_col(0)
        
        content = re.sub(r'\[MERMAID_START\].*?\[MERMAID_END\]', "[Diagrama Insertado]", content, flags=re.DOTALL)
        content = PDFMaker.sanitize_text(content)
        
        if image_path and os.path.exists(image_path):
            pdf.image(image_path, w=80)
            pdf.set_font("times", 'I', 8)
            pdf.multi_cell(80, 5, "Fig. 1. Diagram representation.", align='C')
            pdf.ln(5)

        paragraphs = content.split('\n')
        h1_count = 0
        
        for p in paragraphs:
            p = p.strip()
            if not p: continue
            
            is_header = False
            header_level = 0
            
            if p.startswith('#'):
                header_level = len(re.match(r'^#+', p).group())
                is_header = True
            elif p.startswith('**') and p.endswith('**') and len(p) < 150:
                is_header = True
                header_level = 2

            if is_header:
                clean_p = PDFMaker.clean_markdown_markers(p)
                if header_level == 1:
                    h1_count += 1
                    roman = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"][min(h1_count, 10)]
                    pdf.ln(2); pdf.set_font("times", 'B', 10)
                    pdf.multi_cell(88, 10, f"{roman}. {clean_p.upper()}", align='C')
                else:
                    pdf.set_font("times", 'I', 10)
                    pdf.multi_cell(88, 5, clean_p, align='L')
                pdf.set_font("times", '', 10)
            else:
                pdf.set_font("times", '', 10)
                pdf.set_x(pdf.get_x() + 3.5)
                pdf.multi_cell(88, 5, PDFMaker.clean_markdown_markers(p), align='J')
        
        pdf.output(output_path)
        return output_path
