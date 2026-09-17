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


def generar_resumen(descripcion):
    metadatos = []
    for patron in [r"Node name:\s*(.+)", r"IP address:\s*(.+)", r"Machine type:\s*(.+)", r"Application:\s*(.+)"]:
        m = re.search(patron, descripcion, re.IGNORECASE)
        if m:
            metadatos.append(m.group(0).strip())

    match_details = re.search(r"Details:\s*", descripcion, re.IGNORECASE)
    details = descripcion[match_details.end():] if match_details else ""

    descripcion = "\n".join(metadatos) + "\n\n" + details if metadatos else details

    prompt = (
        "<start_of_turn>user\n"
        "Genera UN nombre corto para un ticket de incidente de TI.\n\n"
        "IMPORTANTE: NO copies ni uses nombres de tickets anteriores. "
        "Genera un nombre NUEVO basado ÚNICAMENTE en la descripción provista.\n\n"
        "FORMATO OBLIGATORIO:\n"
        "[componente] [aplicacion_o_servidor] Descripcion del problema\n\n"
        "REGLAS:\n"
        "1. Primer corchete []: componente específico mencionado en Details (ej: DGMDEPOS_FLASH, DGATEP_DATA3)\n"
        "2. Si el campo 'Application' dice algo como 'ORACLE (SN) MDEPOS', usar solo 'MDEPOS' en segundo corchete\n"
        "3. Si NO hay Application, usar el Node name en segundo corchete\n"
        "4. Después de los corchetes: descripción corta del problema (Free Space, Cache, Bloqueo, etc.)\n"
        "5. Maximo 80 caracteres total\n"
        "6. Ejemplos:\n"
        "   Application: ORACLE (SN) MDEPOS + componente DGMDEPOS_FLASH → [DGMDEPOS_FLASH] [MDEPOS] Free Space\n"
        "   Application: ORACLE (SN) ATEP + componente DGATEP_DATA3 → [DGATEP_DATA3] [ATEP] Free Space\n"
        "   Sin Application, node epsorcbdp05.suramericana.com.co → [DGMDEPOS_FLASH] [epsorcbdp05.suramericana.com.co] Free Space\n\n"
        "Solo responde con el nombre, nada mas.\n\n"
        f"Descripcion del ticket:\n{descripcion[:1000]}\n\n"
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
                "stop": ["<end_of_turn>"]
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
        
        return resultado if len(resultado) <= 98 else resultado[:98]
    except Exception as e:
        print(f"[LLM] Error en inferencia: {e}")
        return None
