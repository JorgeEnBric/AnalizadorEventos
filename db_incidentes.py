import sqlite3
import os
import re

DB_PATH = os.path.join(os.path.dirname(__file__), "incidentes.db")


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS incidentes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id TEXT,
            componente TEXT,
            problema TEXT,
            name_resumen TEXT,
            descripcion_completa TEXT,
            es_duplicado INTEGER DEFAULT 0,
            fecha TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()


def extraer_componente_problema(nombre):
    nombre_limpio = re.sub(r'^\[DUPLICADO\]\s*', '', nombre)

    comp_match = re.search(r'\[([^\]]+)\]', nombre_limpio)
    componente = comp_match.group(1) if comp_match else ""

    resto = nombre_limpio[comp_match.end():].strip() if comp_match else nombre_limpio
    resto = re.sub(r'^\[[^\]]+\]\s*', '', resto)

    prob_match = re.match(
        r'(Free Space|Tablespace|Diskgroup|Cache|Response Time|Connection|Bloqueo|Replicacion|Global Cache|Latch|Library Cache|Enqueue|Archive Log|Redo Log|CPU|Memory|Processes|Sessions|ASM|Datafile|Controlfile|Tempfile)',
        resto, re.IGNORECASE
    )
    if prob_match:
        problema = prob_match.group(1)
    else:
        palabras = resto.split()
        problema = " ".join(palabras[:2]) if len(palabras) >= 2 else (palabras[0] if palabras else "")

    return componente, problema


def es_duplicado(componente, problema):
    if not componente or not problema:
        return False
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute(
        "SELECT id FROM incidentes WHERE componente = ? AND problema = ? AND es_duplicado = 0 LIMIT 1",
        (componente, problema)
    ).fetchone()
    conn.close()
    return row is not None


def registrar_incidente(ticket_id, componente, problema, name_resumen, es_dup, descripcion_completa=""):
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "INSERT INTO incidentes (ticket_id, componente, problema, name_resumen, descripcion_completa, es_duplicado) VALUES (?, ?, ?, ?, ?, ?)",
        (ticket_id, componente, problema, name_resumen, descripcion_completa, 1 if es_dup else 0)
    )
    conn.commit()
    conn.close()
