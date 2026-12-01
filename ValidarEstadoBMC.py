from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
import time
import json
import re
import subprocess
import msvcrt
import winsound
import socket

def is_port_in_use(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(('localhost', port)) == 0


def beep_alerta():
    winsound.Beep(1000, 400)
    time.sleep(0.15)
    winsound.Beep(1000, 400)


def esperar_elemento(driver, by, valor, timeout=15):
    start = time.time()
    alertas_emitidas = 0
    max_alertas = 3
    while time.time() - start < timeout:
        try:
            el = driver.find_element(by, valor)
            if el.is_displayed() and el.is_enabled():
                return el
        except:
            pass
        tiempo_transcurrido = time.time() - start
        if alertas_emitidas < max_alertas and tiempo_transcurrido >= 15 * (alertas_emitidas + 1):
            print(f"  [ALERTA {alertas_emitidas+1}/{max_alertas}] Elemento no encontrado ({int(tiempo_transcurrido)}s)")
            beep_alerta()
            print("  Presione cualquier tecla para continuar...")
            while msvcrt.kbhit():
                msvcrt.getch()
            msvcrt.getch()
            alertas_emitidas += 1
        time.sleep(0.5)
    raise TimeoutException(f"Elemento no encontrado en {timeout}s")

# === LANZAR NAVEGADOR ===
navegador_ya_abierto = is_port_in_use(9222)

if navegador_ya_abierto:
    print("El navegador ya está abierto en modo debug (puerto 9222)")
else:
    print("Iniciando Edge en modo debug...")
    subprocess.Popen([
        "powershell", "-Command",
        '& "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe" '
        '--remote-debugging-port=9222 '
        '--user-data-dir="C:\\temp\\edge-debug"'
    ])
    print("Presione cualquier tecla cuando el navegador este listo...")
    msvcrt.getch()

print("Continuando...\n")

# === CONFIG ===
URL_CONSOLA = "https://surasoporteti-smartit.onbmc.com/smartit/app/#/ticket-consoleStudio"
SALIDA_JSON = "ValidarEstado_resultado.json"

# === DRIVER ===
options = Options()
options.add_experimental_option("debuggerAddress", "localhost:9222")
driver = webdriver.Edge(options=options)


# === EXTRAER TICKETS DE LA CONSOLA ===
def extract_visible():
    return driver.execute_script("""
        return [...document.querySelectorAll('td[data-testid^="adapt-table_column-1_row-"]')]
            .map(td => {
                const a = td.querySelector('a');
                const testid = td.getAttribute('data-testid');
                const col4id = testid.replace('column-1', 'column-6');
                const col4 = document.querySelector(`td[data-testid="${col4id}"]`);
                const col7id = testid.replace('column-1', 'column-7');
                const col7 = document.querySelector(`td[data-testid="${col7id}"]`);
                return {
                    testid: testid,
                    tarea: a ? a.innerText.trim() : 'N/A',
                    url: a ? a.href : 'N/A',
                    ResumenActual: col4 ? col4.innerText.trim() : 'N/A',
                    Status: col7 ? col7.innerText.trim() : 'N/A'
                };
            })
            .filter(t => t.tarea !== 'N/A');
    """)


def extraer_todos_tickets():
    driver.get(URL_CONSOLA)
    print("Esperando 20 segundos para que cargue el contenido...")
    time.sleep(20)

    WebDriverWait(driver, 20).until(
        EC.frame_to_be_available_and_switch_to_it((By.ID, "studio-frame"))
    )
    time.sleep(2)

    print("Llevando scroll al inicio...")
    driver.execute_script("""
        document.querySelectorAll('*').forEach(el => {
            if (el.scrollHeight > el.clientHeight) { el.scrollTop = 0; }
        });
    """)
    time.sleep(2)

    all_tareas = {}
    scroll_intentos = 0
    max_intentos_sin_nuevos = 5

    print("Extrayendo tickets de la consola...")
    while scroll_intentos < max_intentos_sin_nuevos:
        tareas_visibles = extract_visible()
        nuevas = False
        for t in tareas_visibles:
            if t['testid'] not in all_tareas:
                all_tareas[t['testid']] = t
                nuevas = True
        print(f"  Total acumuladas: {len(all_tareas)} | Visibles: {len(tareas_visibles)}", end='\r')
        if nuevas:
            scroll_intentos = 0
        else:
            scroll_intentos += 1
        driver.execute_script("""
            const containers = document.querySelectorAll('*');
            for (const el of containers) {
                if (el.scrollHeight > el.clientHeight && el.clientHeight > 100) {
                    el.scrollTop += 350;
                }
            }
        """)
        time.sleep(1.5)

    driver.switch_to.default_content()
    return list(all_tareas.values())


# === EXTRAER DESCRIPCION DE UN TICKET ===
def extract_fields():
    return driver.execute_script("""
        const labels = arguments[0];
        const results = [];
        const allEls = document.querySelectorAll('[id^="ar"]');
        for (const el of allEls) {
            if ((el.tagName === 'DIV' || el.tagName === 'A') && labels.includes(el.innerText.trim())) {
                const dataId = el.id.replace('_label', '_data');
                const dataEl = document.getElementById(dataId);
                results.push({
                    label: el.innerText.trim(),
                    data: dataEl ? dataEl.innerText.trim() : 'N/A'
                });
            }
        }
        return results;
    """, ["Descripción"])


def ClickDialogo():
    try:
        driver.switch_to.default_content()
    except:
        pass
    try:
        btn_si = WebDriverWait(driver, 5).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, 'button[ux-id="popup-btn_0"]'))
        )
        btn_si.click()
        print("  Click en Si (confirmacion)")
        time.sleep(3)
    except:
        pass


def seleccionar_iframe(view_id="pwa-frame", timeout=20):
    try:
        driver.switch_to.default_content()
    except:
        pass
    try:
        WebDriverWait(driver, timeout).until(
            EC.frame_to_be_available_and_switch_to_it((By.ID, view_id))
        )
    except Exception as e:
        raise RuntimeError(f"No se pudo seleccionar iframe {view_id}: {e}")


def click_con_fallback(css_selector, xpath, nombre, timeout=10):
    try:
        btn = esperar_elemento(driver, By.CSS_SELECTOR, css_selector, timeout=timeout)
        btn.click()
        print(f"  Click en {nombre} (CSS)")
        return btn
    except:
        btn = esperar_elemento(driver, By.XPATH, xpath, timeout=timeout)
        btn.click()
        print(f"  Click en {nombre} (XPath)")
        return btn


XPATH_ACTUALIZAR = '/html/body/smt-root/div/smt-form/form/div/smt-flow-panel-field[1]/div/div/div/smt-flow-panel-field/div/div/div[1]/smt-flow-panel-field/div/div/div[1]/smt-view-field/div/div/div/smt-form/form/div/smt-flow-panel-field/div/div/div/smt-flow-panel-field/div/div/div/smt-flow-panel-field/div/div/div[1]/smt-flow-panel-field/div/div/div[2]/smt-flow-panel-field/div/div/div[8]/smt-button/button'
XPATH_EDITAR = '/html/body/smt-root/div/smt-form/form/div/smt-flow-panel-field[1]/div/div/div/smt-flow-panel-field/div/div/div[1]/smt-flow-panel-field/div/div/div[1]/smt-view-field/div/div/div/smt-form/form/div/smt-flow-panel-field/div/div/div/smt-flow-panel-field/div/div/div/smt-flow-panel-field/div/div/div[1]/smt-flow-panel-field/div/div/div[2]/smt-flow-panel-field/div/div/div[10]/smt-button/button'


def extraer_descripcion(url_ticket):
    driver.get(url_ticket)
    time.sleep(10)
    ClickDialogo()
    seleccionar_iframe("pwa-frame", timeout=10)
    time.sleep(2)
    elements = extract_fields()
    driver.switch_to.default_content()
    for el in elements:
        if el["label"] == "Descripción":
            return el["data"]
    return ""


def extraer_url_solarwinds(descripcion):
    match = re.search(r"URL\s*:\s*(https?://[^\s]+)", descripcion)
    return match.group(1) if match else ""


def validar_solarwinds(url_solarwinds):
    driver.get(url_solarwinds)
    time.sleep(15)
    try:
        host = driver.find_element(
            By.XPATH,
            '//*[contains(@id,"Wrapper_resContent")]/table/tbody/tr[3]/td[2]'
        ).text.strip()
        estado = driver.find_element(
            By.XPATH,
            '//*[contains(@id,"Wrapper_resContent")]/table/tbody/tr[2]/td[2]'
        ).text.strip()
        print(f"    Host: {host} | Estado: {estado}")
        return "status is Up" in host and "status is Up" in estado
    except Exception as e:
        print(f"    [WARN] Error leyendo Solarwinds: {e}")
        return False


def renombrar_resolved(url_ticket, resumen_actual):
    driver.get(url_ticket)
    time.sleep(10)
    ClickDialogo()
    seleccionar_iframe("pwa-frame", timeout=10)
    time.sleep(2)

    click_con_fallback(
        'button[title="Actualizar"], button[aria-label="Actualizar"], button[automationid="1094719563"]',
        XPATH_ACTUALIZAR, "Actualizar (Resolved)", timeout=10)
    time.sleep(3)

    click_con_fallback(
        'button[automationid="1094718633"], button[title="Editar"], button[aria-label="Editar"]',
        XPATH_EDITAR, "Editar (Resolved)", timeout=10)
    time.sleep(5)

    input_resumen = esperar_elemento(driver, By.CSS_SELECTOR, 'input[arial-label="Resumen"], input[placeholder="Resumen"], input[testid="1000000000"]', timeout=25)
    input_resumen.clear()
    input_resumen.send_keys("[Resolved] " + resumen_actual)
    print(f"    Resumen: [Resolved] {resumen_actual}")
    time.sleep(2)

    btn_guardar = esperar_elemento(driver, By.CSS_SELECTOR, 'button[title="Guardar ticket"], button[title="Save"]', timeout=10)
    btn_guardar.click()
    print("    Guardado [Resolved]")
    time.sleep(5)
    driver.switch_to.default_content()


# === MAIN ===
def main():
    try:
        tickets = extraer_todos_tickets()
        print(f"\nTotal tareas encontradas: {len(tickets)}")

        resultados = []

        for i, ticket in enumerate(tickets):
            tarea = ticket.get("tarea", "N/A")
            url = ticket.get("url", "")
            resumen_actual = ticket.get("ResumenActual", "")

            print(f"\n[{i+1}/{len(tickets)}] {tarea}")

            if not url or url == "N/A":
                print("  [SKIP] Sin URL valida")
                resultados.append({"tarea": tarea, "accion": "skip", "motivo": "sin URL"})
                continue

            try:
                descripcion = extraer_descripcion(url)
                url_solarwinds = extraer_url_solarwinds(descripcion)

                if not url_solarwinds:
                    print("  Sin URL Solarwinds")
                    resultados.append({"tarea": tarea, "accion": "skip", "motivo": "sin Solarwinds"})
                    continue

                print(f"  Solarwinds: {url_solarwinds}")
                resuelto = validar_solarwinds(url_solarwinds)

                if resuelto:
                    print("  -> Resuelto! Renombrando...")
                    renombrar_resolved(url, resumen_actual)
                    resultados.append({
                        "tarea": tarea,
                        "accion": "resolved",
                        "solarwinds": url_solarwinds,
                        "nuevo_nombre": "[Resolved] " + resumen_actual
                    })
                else:
                    print("  -> No resuelto")
                    resultados.append({
                        "tarea": tarea,
                        "accion": "pendiente",
                        "solarwinds": url_solarwinds
                    })

            except Exception as e:
                print(f"  [ERROR] {e}")
                resultados.append({"tarea": tarea, "accion": "error", "motivo": str(e)})

        with open(SALIDA_JSON, "w", encoding="utf-8") as f:
            json.dump(resultados, f, indent=2, ensure_ascii=False)

        resueltos = sum(1 for r in resultados if r["accion"] == "resolved")
        print(f"\n{'='*60}")
        print(f"Finalizado. Resueltos: {resueltos}/{len(resultados)}")
        print(f"Resultado guardado en: {SALIDA_JSON}")

    finally:
        if not navegador_ya_abierto:
            driver.quit()


if __name__ == "__main__":
    main()
