import subprocess
import requests
import time
import os
import re

LLAMA_SERVER = os.path.join(os.path.dirname(__file__), "llama-b10182-bin-win-cpu-x64", "llama-server.exe")
MODELO = os.path.join(os.path.dirname(__file__), "gemma-2-2b-it-q4_k_m", "gemma-2-2b-it-q4_k_m.gguf")
PUERTO = 8080
URL_BASE = f"http://localhost:{PUERTO}"

_proceso_servidor = None


def iniciar_servidor():
    global _proceso_servidor
    if _proceso_servidor and _proceso_servidor.poll() is None:
        print("[LLM] Servidor ya esta corriendo")
        return

    print(f"[LLM] Iniciando llama-server con Gemma 2 2B...")
    _proceso_servidor = subprocess.Popen(
        [
            LLAMA_SERVER,
            "-m", MODELO,
            "--port", str(PUERTO),
            "--threads", "4",
            "-c", "2048",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

    for i in range(30):
        try:
            resp = requests.get(f"{URL_BASE}/health", timeout=2)
            if resp.status_code == 200:
                print(f"[LLM] Servidor listo en {URL_BASE}")
                return
        except requests.ConnectionError:
            pass
        time.sleep(1)

    detener_servidor()
    raise RuntimeError("[LLM] Servidor no se pudo iniciar en 30 segundos")


def detener_servidor():
    global _proceso_servidor
    if _proceso_servidor and _proceso_servidor.poll() is None:
        print("[LLM] Deteniendo servidor...")
        _proceso_servidor.terminate()
        try:
            _proceso_servidor.wait(timeout=5)
        except subprocess.TimeoutExpired:
            _proceso_servidor.kill()
        print("[LLM] Servidor detenido")
    _proceso_servidor = None


_SYSTEM_PROMPT = (
    "<start_of_turn>user\n"
    "Genera UN nombre corto para un ticket de incidente de TI.\n\n"
    "FORMATO OBLIGATORIO:\n"
    "[componente] [aplicacion] Descripcion del problema\n\n"
    "REGLAS (en orden de prioridad):\n"
    "1. PRIMER CORCHETE []: componente específico encontrado en Details (ej: DGMDEPOS_FLASH, DGATEP_DATA3).\n"
    "   Si no se provee componente, extraer de la descripción el nombre que empiece con DG seguido de mayúsculas.\n"
    "2. SEGUNDO CORCHETE []: aplicación real provista.\n"
    "   Si no se provee aplicación, usar el Node name.\n"
    "3. DESCRIPCIÓN: si el tipo de problema dice 'TableSpace', usar 'TableSpace' (NO 'Free Space').\n"
    "4. Máximo 80 caracteres total.\n"
    "5. EJEMPLOS:\n"
    "   Comp=DGMDEPOS_FLASH, App=MDEPOS → [DGMDEPOS_FLASH] [MDEPOS] Free Space\n"
    "   Comp=DGADMIN_DATA, App=ADMIN → [DGADMIN_DATA] [ADMIN] Free Space\n"
    "   Comp=DGPDN_DATA7, App=PDN → [DGPDN_DATA7] [PDN] Free Space\n\n"
    "PROHIBIDO:\n"
    "- NO usar el nombre del cluster (cluster1b-scan, clustercsp01) como componente.\n"
    "- NO usar '1' como aplicación.\n"
    "- NO inventar nombres no mencionados.\n"
    "- NO copiar nombres de tickets anteriores.\n\n"
    "Solo responde con el nombre, nada más.\n\n"
)


def generar_resumen(descripcion, componente_extraido="", app_extraida=""):
    match_details = re.search(r"Details:\s*", descripcion, re.IGNORECASE)
    details = descripcion[match_details.end():] if match_details else ""

    comp_final = componente_extraido
    if not comp_final:
        m = re.search(r"\((\w+),", details)
        if not m:
            m = re.search(r"\b(DG\w+)\b", details)
        comp_final = m.group(1) if m else ""

    app_final = app_extraida
    if not app_final:
        m = re.search(r"Application:\s*ORACLE\s*\(SN\)\s*(\w+)", descripcion, re.IGNORECASE)
        if m:
            app_final = m.group(1)
        else:
            m = re.search(r"Node name:\s*(.+)", descripcion, re.IGNORECASE)
            app_final = m.group(1).strip() if m else ""

    tipo_problema = ""
    m = re.search(r"Component:\s*Alert\s*-\s*(Free Space|TableSpace)", descripcion, re.IGNORECASE)
    if m:
        tipo_problema = m.group(1)

    prompt = (
        _SYSTEM_PROMPT +
        f"DATOS CLAVE EXTRAIDOS DEL TICKET:\n"
        f"Componente encontrado en Details: {comp_final or 'NO ENCONTRADO'}\n"
        f"Aplicación real: {app_final or 'NO ENCONTRADO'}\n"
        f"Tipo de problema: {tipo_problema or 'NO ENCONTRADO'}\n\n"
        f"Descripción completa del ticket:\n{descripcion[:1000]}\n\n"
        "Nombre:<end_of_turn>\n"
        "<start_of_turn>model\n"
    )

    try:
        resp = requests.post(
            f"{URL_BASE}/completion",
            json={
                "prompt": prompt,
                "n_predict": 100,
                "temperature": 0.3,
                "repeat_penalty": 1.1,
                "stop": ["<end_of_turn>"],
                "cache_prompt": True
            },
            timeout=30
        )
        resp.raise_for_status()
        resultado = resp.json().get("content", "").strip()
        resultado = resultado.strip('"').strip("'").strip(".")

        if not resultado or len(resultado) < 5:
            return None

        if not resultado.startswith("["):
            print(f"  [LLM] Formato invalido (no empieza con [): {resultado[:50]}")
            return None

        if app_final and app_final != "1":
            resultado = re.sub(r'\[1\]\s', f'[{app_final}] ', resultado)

        if tipo_problema == "TableSpace" and "Free Space" in resultado:
            resultado = resultado.replace("Free Space", "TableSpace")

        if comp_final and f'[{comp_final}]' not in resultado:
            resultado = re.sub(r'\[([^\]]*cluster[^\]]*)\]', f'[{comp_final}]', resultado, flags=re.IGNORECASE)

        return resultado if len(resultado) <= 98 else resultado[:98]
    except Exception as e:
        print(f"[LLM] Error en inferencia: {e}")
        return None
