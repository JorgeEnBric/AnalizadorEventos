import subprocess
import requests
import time
import os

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
    prompt = (
        "<start_of_turn>user\n"
        "Eres un asistente que genera nombres cortos para tickets de incidentes de TI.\n"
        "Analiza la descripcion y genera UN nombre de max. 80 caracteres con este formato:\n"
        "[Sistema/BD] Tipo de problema - Componente\n\n"
        "Solo responde con el nombre, sin explicaciones ni comillas.\n\n"
        f"Descripcion:\n{descripcion[:1000]}\n\n"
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
        return resultado if len(resultado) >= 5 else None
    except Exception as e:
        print(f"[LLM] Error en inferencia: {e}")
        return None
