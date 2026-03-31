import sqlite3

class DBManager:
    def __init__(self, db_path='moodle_data.db'):
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.init_db()

    def init_db(self):
        c = self.conn.cursor()
        c.execute('''CREATE TABLE IF NOT EXISTS activities
                     (curso TEXT, unidad TEXT, tipo TEXT, nombre TEXT, fecha TEXT, resumen TEXT, enlace TEXT,
                      UNIQUE(curso, enlace))''')
        
        # Intentar añadir columna de estado si no existe (para versiones anteriores del DB)
        try:
            c.execute("ALTER TABLE activities ADD COLUMN status TEXT DEFAULT 'PENDIENTE'")
        except sqlite3.OperationalError:
            pass # Ya existe
            
        c.execute('''CREATE TABLE IF NOT EXISTS files
                     (curso TEXT, unidad TEXT, filename TEXT, local_path TEXT, 
                      UNIQUE(curso, local_path))''')
            
        c.execute('''CREATE TABLE IF NOT EXISTS settings
                     (key TEXT PRIMARY KEY, value TEXT)''')
        self.conn.commit()

    def save_activity(self, curso, unidad, tipo, nombre, fecha, resumen, enlace):
        c = self.conn.cursor()
        c.execute('''INSERT OR IGNORE INTO activities (curso, unidad, tipo, nombre, fecha, resumen, enlace, status)
                     VALUES (?, ?, ?, ?, ?, ?, ?, 'PENDIENTE')''', (curso, unidad, tipo, nombre, fecha, resumen, enlace))
        self.conn.commit()

    def update_status(self, enlace, new_status):
        c = self.conn.cursor()
        c.execute("UPDATE activities SET status = ? WHERE enlace = ?", (new_status, enlace))
        self.conn.commit()
        
    def get_status(self, enlace):
        c = self.conn.cursor()
        c.execute("SELECT status FROM activities WHERE enlace = ?", (enlace,))
        row = c.fetchone()
        return row[0] if row else "PENDIENTE"

    def save_setting(self, key, value):
        c = self.conn.cursor()
        c.execute('INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)', (key, value))
        self.conn.commit()

    def get_setting(self, key, default=""):
        c = self.conn.cursor()
        c.execute('SELECT value FROM settings WHERE key = ?', (key,))
        row = c.fetchone()
        return row[0] if row else default

    def save_file(self, curso, unidad, filename, local_path):
        c = self.conn.cursor()
        c.execute('''INSERT OR IGNORE INTO files (curso, unidad, filename, local_path)
                     VALUES (?, ?, ?, ?)''', (curso, unidad, filename, local_path))
        self.conn.commit()

    def load_files(self):
        c = self.conn.cursor()
        c.execute("SELECT curso, unidad, filename, local_path FROM files")
        return c.fetchall()
