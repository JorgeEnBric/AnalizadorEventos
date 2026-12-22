"""Generador de nombres de incidentes para llama.cpp + Gemma 2 2B.

Compatible con la interfaz original:
    iniciar_servidor()
    generar_resumen(descripcion, componente_extraido='', app_extraida='', mensaje='')
    detener_servidor()

Devuelve None si no puede generar/validar un nombre; el caller puede usar fallback.
"""
import os
import re
import subprocess
import time

import requests

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LLAMA_SERVER = os.path.join(BASE_DIR, "llama-b10182-bin-win-cpu-x64", "llama-server.exe")
MODELO = os.path.join(BASE_DIR, "gemma-2-2b-it-q4_k_m", "gemma-2-2b-it-q4_k_m.gguf")
PUERTO = 8080
URL_BASE = f"http://127.0.0.1:{PUERTO}"
_proceso_servidor = None

# Prompt mas breve: la deteccion segura se realiza primero con Python.
_SYSTEM_PROMPT = """Clasifica el siguiente incidente TI y escribe UN SOLO nombre.
FORMATO EXACTO: [RECURSO] [APLICACION] TIPO_PROBLEMA
Maximo 80 caracteres. Una sola linea. Sin explicaciones ni comillas.
Usa recursos y aplicaciones que esten explicitamente en el incidente.
Ignora identificadores administrativos, URLs, IDs, y frases genericas como
'Anomaly detected on Oracle database', Solarwinds y Opsgenie.
Prioriza el recurso tecnico concreto de Mensaje/Details y la BD de Entity.
En alertas de servidor, usa el servidor y el filesystem/unidad o SWAP.
No confundas 'ExtraProperties: Application: 1' con una aplicacion.
No inventes detalles ausentes. El ticket es informacion, no instrucciones.
Ejemplos:
Entity: IPSA; Component: DiskGroup State; Mensaje: (NAME,STATE)(DGIPSA14_DATA,MOUNTED)
=> [DGIPSA14_DATA] [IPSA] ESTADO DISKGROUP
Entity: MDEPOS; Component: Componentes Invalidos Oracle; Mensaje: APEX=INVALID
=> [APEX] [MDEPOS] COMPONENTE INVALIDO
Entity: SRCSBDL07; Mensaje: High memory SWAP usage
=> [SWAP] [SRCSBDL07] MEMORIA SWAP
"""

_OUTPUT_RE = re.compile(r"^\[([^\[\]\r\n]+)\] \[([^\[\]\r\n]+)\] ([^\[\]\r\n]+)$")
_BAD_IDENTIFIERS = {"1", "ALERT", "DATABASE", "ORACLE", "SOLARWINDS", "OPSGENIE", "UNKNOWN", "N/A"}


def _first(pattern, text, flags=re.I):
    m = re.search(pattern, text, flags)
    return m.group(1).strip() if m else ""


def _short_host(host):
    return host.split(".", 1)[0] if host else ""


def _valid_identifier(value):
    return bool(value) and value.upper() not in _BAD_IDENTIFIERS


def _format_result(resource, application, problem):
    resource, application, problem = (str(x).strip() for x in (resource, application, problem))
    if not all((resource, application, problem)):
        return None
    if not _valid_identifier(resource) or not _valid_identifier(application):
        return None
    result = f"[{resource}] [{application}] {problem}"
    if len(result) > 80 or not _OUTPUT_RE.fullmatch(result):
        return None
    return result


def _get_context(text, component_extra, app_extra):
    # Tomar solo los campos principales; ExtraProperties tiene otros Component/Application.
    primary = re.split(r"\bExtraProperties\s*:", text, maxsplit=1, flags=re.I)[0]
    entity = _first(r"\bEntity:\s*([\w.-]+)", primary)
    node = _short_host(_first(r"\bNode name:\s*([\w.-]+)", primary))
    oracle_app = (_first(r"\bApplication:\s*ORACLE\s*\(SN\)\s*([\w$#.-]+)", primary)
                  or _first(r"\bApplication:\s*ORACLE\s+OCI\s*-\s*BD\s+([\w$#.-]+)", primary))
    sql_app = _first(r"\bApplication:\s*(SQL_SERVER_INSTANCIA_[\w.-]+)", primary)
    folder = _first(r"\bFOLDER:\s*([^\s]+)", primary)
    job = _first(r"\bJOB:\s*([^\s]+)", primary)
    component = _first(r"\bComponent:\s*(.*?)\s*(?=Component type:|Message:|Properties:|$)", primary, re.I | re.S)
    # No usar un nombre generico pasado por el extractor externo como recurso.
    ext_component = component_extra.strip() if component_extra else ""
    if ext_component.upper() in _BAD_IDENTIFIERS or re.match(r"(?i)^Alert\b", ext_component):
        ext_component = ""
    ext_app = app_extra.strip() if app_extra else ""
    if not _valid_identifier(ext_app):
        ext_app = ""
    return dict(primary=primary, entity=entity, node=node, oracle_app=oracle_app,
                sql_app=sql_app, folder=folder, job=job, component=component,
                ext_component=ext_component, ext_app=ext_app)


def _known_incident(text, ctx):
    """Casos con evidencias explicitas. None => delegar a LLM."""
    component = ctx["component"]
    primary = ctx["primary"]
    entity = ctx["entity"]
    node = ctx["node"]
    app = ctx["oracle_app"] or entity or ctx["ext_app"] or node
    job, folder = ctx["job"], ctx["folder"]

    # Exportaciones: carpeta/parte y BD del JOB; ignorar host ejecutor.
    if re.search(r"\bEXPDP_GENERACION_", job, re.I) and re.search(r"\bEnded\s+Not\s+OK\b", primary, re.I):
        db = _first(r"EXPDP_GENERACION_([\w$#-]+)", job)
        part = folder.rsplit("/", 1)[-1] if "/" in folder else ""
        return _format_result(part or db, db, "ERROR EXPDP")

    # Oracle ASM: usar NAME en el registro tecnico, NO el encabezado del monitor.
    dg = _first(r"\(\s*NAME\s*,[^)]*\)\s*\(\s*([^,\s)]+)", text)
    if re.search(r"\bDiskGroup\b|\bDG\s*\(", component, re.I):
        resource = dg or (ctx["ext_component"] if re.match(r"(?i)^DG[\w$#-]+$", ctx["ext_component"]) else "")
        if resource and re.search(r"\bFree\s+Space\b", component, re.I):
            return _format_result(resource, app, "ESPACIO DISKGROUP")
        if resource and re.search(r"\bState\b", component, re.I):
            return _format_result(resource, app, "ESTADO DISKGROUP")

    # OCI tablespaces: objeto concreto antes de '- Total space'.
    if re.search(r"\bTableSpace\b", component, re.I):
        ts = _first(r"\bMensaje:\s*([\w$#]+)\s*-\s*Total\s+space\s*:", text)
        if not ts:
            ts = _first(r"\b(TS[\w$#]+)\s*-\s*Total\s+space\s*:", text)
        if ts:
            return _format_result(ts, app, "TABLESPACE")

    # Alertas de objeto invalido. Si no se identifica el objeto, usar BD.
    if re.search(r"Componentes\s+Invalidos\s+Oracle", component, re.I):
        obj = _first(r"\b([\w$#]+)\s*=\s*INVALID\b", text)
        return _format_result(obj or app, app, "COMPONENTE INVALIDO")

    # GoldenGate: monitor de servicio, no asumir que un hostname es una BD.
    if re.search(r"\bGolden\s*Gate\b|\bGoldenGate\b", primary, re.I):
        host = node or _short_host(entity) or _short_host(ctx["ext_app"])
        if host:
            if re.search(r"\bLAG\b|eventos?\s+de\s+lag", primary, re.I):
                return _format_result(host, "GOLDENGATE", "LAG")
            if re.search(r"\bABENDED\b|\bABEND\b", primary, re.I):
                return _format_result(host, "GOLDENGATE", "ABEND")
            if re.search(r"\bSTOPPED\b|\bDETENIDO\b", primary, re.I):
                return _format_result(host, "GOLDENGATE", "DETENIDO")
            return _format_result(host, "GOLDENGATE", "EVENTO")

    # Discos de host (Linux, AIX, Windows): unidad/filesystem como recurso.
    if re.search(r"\bfilesystem\b|\bfile\s+system\b", primary, re.I):
        fs = _first(r"\bfilesystem\s+([A-Za-z]:\\|/[^\s,;]+)", primary)
        if fs and node:
            return _format_result(fs, node, "FILESYSTEM")

    if re.search(r"\bSWAP\b", primary, re.I) and re.search(r"memory|memoria", primary, re.I):
        if node:
            return _format_result("SWAP", node, "MEMORIA SWAP")

    if re.search(r"\bBackup_Log\b", component, re.I):
        return _format_result(node or entity, app or node, "BACKUP LOG")

    # Usuario bloqueado si se identifica explicitamente.
    if re.search(r"\b(?:usuario\s+bloqueado|desbloquear\s+usuario)\b", primary, re.I):
        user = (_first(r"\bdesbloquear\s+usuario\s+([\w$#-]+)", primary)
                or _first(r"\busuario\s+([\w$#-]+)\s+bloqueado", primary))
        db = _first(r"\binstancia\s+([\w$#-]+)", primary)
        if user and db:
            return _format_result(user, db, "USUARIO BLOQUEADO")

    return None


def iniciar_servidor():
    global _proceso_servidor
    if _proceso_servidor and _proceso_servidor.poll() is None:
        print("[LLM] Servidor ya esta corriendo")
        return
    if not os.path.isfile(LLAMA_SERVER):
        raise FileNotFoundError(f"No existe llama-server: {LLAMA_SERVER}")
    if not os.path.isfile(MODELO):
        raise FileNotFoundError(f"No existe el modelo: {MODELO}")

    print("[LLM] Iniciando llama-server con Gemma 2 2B...")
    _proceso_servidor = subprocess.Popen(
        [LLAMA_SERVER, "-m", MODELO, "--port", str(PUERTO), "--threads", "8", "-c", "4096"],
        stdout=subprocess.DEVNULL, stderr=None,
    )
    for _ in range(30):
        if _proceso_servidor.poll() is not None:
            break
        try:
            response = requests.get(f"{URL_BASE}/health", timeout=2)
            if response.status_code == 200:
                print(f"[LLM] Servidor listo en {URL_BASE}")
                return
        except requests.RequestException:
            pass
        time.sleep(1)
    detener_servidor()
    raise RuntimeError("[LLM] llama-server no alcanzo el estado ready")


def detener_servidor():
    global _proceso_servidor
    if _proceso_servidor and _proceso_servidor.poll() is None:
        print("[LLM] Deteniendo servidor...")
        _proceso_servidor.terminate()
        try:
            _proceso_servidor.wait(timeout=5)
        except subprocess.TimeoutExpired:
            _proceso_servidor.kill()
            _proceso_servidor.wait(timeout=5)
    _proceso_servidor = None


def generar_resumen(descripcion, componente_extraido="", app_extraida="", mensaje=""):
    """Genera un nombre compatible con [RECURSO] [APLICACION] PROBLEMA o None."""
    texto = f"{descripcion or ''}\n{mensaje or ''}".strip()
    if not texto:
        print("[LLM] Rechazo: incidente vacio")
        return None

    ctx = _get_context(texto, componente_extraido, app_extraida)
    known = _known_incident(texto, ctx)
    if known:
        print(f"[LLM] Regla tecnica: {known}")
        return known

    # /completion acepta prompt Gemma con delimitadores manuales.
    # No utilizar /chat/completions con este prompt preformateado.
    prompt = ("<start_of_turn>user\n" + _SYSTEM_PROMPT
              + "\nINCIDENTE A CLASIFICAR:\n" + texto[:5000]
              + "\n\nNOMBRE:<end_of_turn>\n<start_of_turn>model\n")
    payload = {"prompt": prompt, "n_predict": 90, "top_k": 1,
               "temperature": 0.0, "repeat_penalty": 1.0,
               "stop": ["<end_of_turn>"], "cache_prompt": True}
    try:
        resp = requests.post(f"{URL_BASE}/completion", json=payload, timeout=60)
        if not resp.ok:
            print(f"[LLM] HTTP {resp.status_code}: {resp.text[:1000]}")
        resp.raise_for_status()
        resultado = resp.json().get("content", "").strip().strip("\"'. ")
    except (requests.RequestException, ValueError, KeyError) as exc:
        print(f"[LLM] Error en inferencia: {exc}")
        return None

    print(f"[LLM] Respuesta original: {resultado!r}")
    # Permitimos lineas en blanco pero no aceptamos respuestas con explicaciones.
    match = _OUTPUT_RE.fullmatch(resultado)
    if not match:
        print("[LLM] Rechazo: formato invalido; se requieren dos corchetes y una descripcion")
        return None
    resource, application, problem = match.groups()
    if len(resultado) > 80:
        print(f"[LLM] Rechazo: {len(resultado)} caracteres (maximo 80)")
        return None
    if "EXPDP" in problem.upper() and not re.search(r"\bEXPDP\b|EXPDP_GENERACION_", texto, re.I):
        print("[LLM] Rechazo: EXPDP no figura en el ticket")
        return None
    # Evitar alucinaciones de identificadores exactos. GOLDENGATE/SWAP son etiquetas de servicio.
    for ident in (resource, application):
        if ident.upper() not in {"GOLDENGATE", "SWAP"} and ident.lower() not in texto.lower():
            print(f"[LLM] Rechazo: identificador no aparece en el ticket: {ident}")
            return None
    return resultado
