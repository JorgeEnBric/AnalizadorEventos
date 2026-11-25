from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
import time
import json
import re
import winsound
import msvcrt
import llm_client
import db_incidentes


def beep_alerta():
    winsound.Beep(1000, 400)
    time.sleep(0.15)
    winsound.Beep(1000, 400)

from selenium.common.exceptions import (
    NoSuchElementException,
    StaleElementReferenceException
)


def esperar_elemento(driver, by, valor, timeout=15, max_alertas=3):

    alertas_emitidas = 0

    while True:

        inicio = time.monotonic()

        # Buscar el elemento durante el tiempo configurado
        while time.monotonic() - inicio < timeout:

            try:
                elemento = driver.find_element(by, valor)

                if elemento.is_displayed() and elemento.is_enabled():
                    return elemento

            except (NoSuchElementException,
                    StaleElementReferenceException):
                pass

            time.sleep(0.5)

        # Se agotó el tiempo de búsqueda
        if alertas_emitidas >= max_alertas:
            raise TimeoutException(
                f"Elemento '{valor}' no encontrado "
                f"después de {max_alertas + 1} intentos "
                f"de {timeout} segundos."
            )

        alertas_emitidas += 1

        print(
            f"\n[ALERTA {alertas_emitidas}/{max_alertas}] "
            f"Elemento no encontrado después de {timeout}s"
        )

        beep_alerta()

        print("Presione cualquier tecla para continuar...")

        # Limpiar teclas pendientes
        while msvcrt.kbhit():
            msvcrt.getch()

        # Esperar intervención manual
        msvcrt.getch()

        print("Reanudando búsqueda...\n")

""" def esperar_elemento(driver, by, valor, timeout=15):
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
    raise TimeoutException(f"Elemento no encontrado en {timeout}s") """



labels_to_find = ["Descripción", "Categoría de producto de resolución"]
bases_de_datos = ["PAGOEXPRESS", "OIPA","DATABRICKS", "SURA_DR", "TERADATA", "DR", "OIPAVIDALABSAT","ATEP","BODSUITE",
"CONTINGE","GCPDN","INTRANET","MDEPOS","AGENDA", "ADMIN1", "AGENDAWEB","IPSA","MPREP","TUTELAS","SALUDWEB","PDN","PDNADMIN",
"PDNAST","ADMIN","NOM","PDNAUDIT","PDNBANCA","PDNBIGDA","PDNCONGLOME","PDNCST","PDNCTM","PDNCVMGR","PDNFIN","OEMDB",
"PBIGARLD","PBIGEPS","PDNFNDMTO","PDNFORMS","PDNGWBC","PDNGWCC","PDNGWCM","PDNGWDWH","PDNGWPC","PDNGWSTAGE","PDNHA",
"PDNHYP","PDNIMAGE","PDNLIS","PDNLNF","PDNPORTALES","PDNSALSOAT","PDNSBK","PDNSIC","PDNSINFO","PDNSOAT","RMANSURA",
"SUSALUD","VERIDATA","WSRRPDN"]

MAX_RETRIES = 3
BASE_CONSOLA_URL = "https://surasoporteti-smartit.onbmc.com/smartit/app/#/"
XPATH_ACTUALIZAR = '/html/body/smt-root/div/smt-form/form/div/smt-flow-panel-field[1]/div/div/div/smt-flow-panel-field/div/div/div[1]/smt-flow-panel-field/div/div/div[1]/smt-view-field/div/div/div/smt-form/form/div/smt-flow-panel-field/div/div/div/smt-flow-panel-field/div/div/div/smt-flow-panel-field/div/div/div[1]/smt-flow-panel-field/div/div/div[2]/smt-flow-panel-field/div/div/div[8]/smt-button/button'
XPATH_EDITAR = '/html/body/smt-root/div/smt-form/form/div/smt-flow-panel-field[1]/div/div/div/smt-flow-panel-field/div/div/div[1]/smt-flow-panel-field/div/div/div[1]/smt-view-field/div/div/div/smt-form/form/div/smt-flow-panel-field/div/div/div/smt-flow-panel-field/div/div/div/smt-flow-panel-field/div/div/div[1]/smt-flow-panel-field/div/div/div[2]/smt-flow-panel-field/div/div/div[10]/smt-button/button'
HEADLESS = False  # Flag para probar headless: True = sin ventana, False = con debuggerAddress
DUPLICADOS_HABILITADOS = False  # Flag para habilitar/deshabilitar detección de duplicados
def crear_driver():
    options = Options()
    if HEADLESS:
        options.add_argument("--headless=new")
        options.add_argument("--disable-gpu")
        options.add_argument("--window-size=1920,1080")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option("useAutomationExtension", False)
        print("  [HEADLESS] Iniciando Edge en modo headless (sin ventana)")
    else:
        options.add_experimental_option("debuggerAddress", "localhost:9222")
        print("  [HEADLESS] Modo visible - attach a Edge en localhost:9222")
    return webdriver.Edge(options=options)
def detectar_view(driver):
    candidatos = ["pwa-frame", "studio-frame"]
    try:
        driver.switch_to.default_content()
    except:
        pass
    for vid in candidatos:
        try:
            driver.find_element(By.ID, vid)
            return vid
        except:
            continue
    try:
        iframes = driver.find_elements(By.TAG_NAME, "iframe")
        if iframes:
            for f in iframes:
                fid = f.get_attribute("id")
                if fid:
                    return fid
                fname = f.get_attribute("name")
                if fname:
                    return fname
            return iframes[0].get_attribute("id") or iframes[0].get_attribute("name") or "iframe-sin-id"
    except:
        pass
    return "pwa-frame"
def seleccionar_iframe(driver, view_id="pwa-frame", timeout=20):
    try:
        driver.switch_to.default_content()
    except:
        pass
    try:
        WebDriverWait(driver, timeout).until(EC.frame_to_be_available_and_switch_to_it((By.ID, view_id)))
        print(f"  [IFRAME] {view_id} seleccionado con éxito")
        try:
            WebDriverWait(driver, 3).until(EC.presence_of_element_located((By.CSS_SELECTOR, 'button[title="Actualizar"], button[automationid="1094719563"], button[automationid="1094718633"]')))
            print(f"  [IFRAME] Verificación interna {view_id}: contenido accesible")
        except:
            print(f"  [IFRAME] WARN: {view_id} seleccionado pero botón Actualizar/Editar no detectado en 3s")
        return True
    except Exception as e:
        print(f"  [IFRAME] ERROR: no se pudo seleccionar {view_id} en {timeout}s: {e}")
        try:
            iframes = driver.find_elements(By.TAG_NAME, "iframe")
            ids = [f.get_attribute("id") or f.get_attribute("name") or "sin-id" for f in iframes]
            print(f"  [IFRAME] Iframes disponibles: {ids}")
            print(f"  [IFRAME] URL actual: {driver.current_url}")
        except Exception as e2:
            print(f"  [IFRAME] Error listando iframes: {e2}")
        raise RuntimeError(f"No se pudo seleccionar iframe {view_id}: {e}")
def click_con_fallback(driver, css_selector, xpath, nombre, timeout=10):
    try:
        btn = esperar_elemento(driver, By.CSS_SELECTOR, css_selector, timeout=timeout)
        btn.click()
        print(f"  Click en {nombre} (CSS)")
        return btn
    except Exception as e_css:
        print(f"  [WARN] {nombre} CSS falló: {e_css} -> probando XPath")
        try:
            btn = esperar_elemento(driver, By.XPATH, xpath, timeout=timeout)
            btn.click()
            print(f"  Click en {nombre} (XPath)")
            return btn
        except Exception as e_xpath:
            print(f"  [ERROR] {nombre} XPath también falló: {e_xpath}")
            raise RuntimeError(f"Error al hacer click en {nombre} (CSS y XPath fallaron): {e_xpath}")
TEMP_DEBUG_IFRAME = True
def verificar_y_remover_iframe_temporal(driver, intento, tarea):
    if not TEMP_DEBUG_IFRAME:
        return
    try:
        driver.switch_to.default_content()
    except:
        pass
    try:
        n_before = len(driver.find_elements(By.TAG_NAME, "iframe"))
    except:
        n_before = -1
    view_before = detectar_view(driver)
    print(f"  [DEBUG Iframe {intento}] Antes: view={view_before} | iframes={n_before} | tarea={tarea}")
    try:
        removed = driver.execute_script("""
            const f = document.getElementById('pwa-frame') || document.querySelector('iframe[name=\"pwa-frame\"]');
            if(f){ f.remove(); return true; }
            return false;
        """)
        print(f"  [DEBUG Iframe {intento}] iframe pwa-frame eliminado del DOM: {removed}")
    except Exception as e:
        print(f"  [DEBUG Iframe {intento}] Error eliminando iframe: {e}")
    try:
        n_after = len(driver.find_elements(By.TAG_NAME, "iframe"))
    except:
        n_after = -1
    try:
        view_after = detectar_view(driver)
    except:
        view_after = "error"
    print(f"  [DEBUG Iframe {intento}] Después: view={view_after} | iframes={n_after}")
#Me Salto una ventana de confirmación molesta al editar que provoca errores
def ClickDialogo(driver=None):
    # Si se pasa driver, reusar esa instancia; si no, crear una temporal (compatibilidad con codigo legacy)
    driver_local = driver
    if driver_local is None:
        driver_local = crear_driver()
    try:
        driver_local.switch_to.default_content()
    except:
        pass
    try:
        btn_si = WebDriverWait(driver_local, 5).until(
        EC.element_to_be_clickable((By.CSS_SELECTOR, 'button[ux-id="popup-btn_0"]'))
        )
        btn_si.click()
        print("  Click en Sí (confirmación)")
        time.sleep(3)
    except:
        pass
    try:
        driver_local.switch_to.frame("pwa-frame")
    except:
        pass
def ejecutar(crqs):
    driver = crear_driver()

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
        """, labels_to_find)

    def editar_ticket(url, name_resumen, intento):
        # Ahora fail-fast: cualquier paso crítico lanza excepción para permitir reintento externo si se usa
        print(f"  Intento {intento}/{MAX_RETRIES}")
        driver.get(url)
        time.sleep(10)
        ClickDialogo(driver)
        try:        
            seleccionar_iframe(driver, "pwa-frame", timeout=20)
            time.sleep(5)

            click_con_fallback(driver, 'button[title="Actualizar"], button[aria-label="Actualizar"], button[automationid="1094719563"]', XPATH_ACTUALIZAR, "Actualizar", timeout=10)
            time.sleep(6)

            click_con_fallback(driver, 'button[automationid="1094718633"], button[title="Editar"], button[aria-label="Editar"]', XPATH_EDITAR, "Editar", timeout=20)
            time.sleep(10)
        except Exception as e:
            raise RuntimeError(f"Error al hacer click en Actualizar/Editar: {e}")
        try:
            input_resumen = esperar_elemento(driver, By.CSS_SELECTOR, 'input[arial-label="Resumen"], input[placeholder="Resumen"], input[testid="1000000000"]', timeout=25)
            input_resumen.clear()
            input_resumen.send_keys(name_resumen)
            print(f"  Resumen escrito: {name_resumen}")
            time.sleep(2)
        except Exception as e:
            raise RuntimeError(f"Error al escribir resumen: {e}")
        try:
            btn_guardar = esperar_elemento(driver, By.CSS_SELECTOR, 'button[title="Guardar ticket"], button[title="Save"]', timeout=20)
            btn_guardar.click()
            print("  Click en Guardar ticket")
            time.sleep(10)
        except Exception as e:
            raise RuntimeError(f"Error al guardar ticket: {e}")

        return True

    all_results = []

    try:
        for i, crq in enumerate(crqs):
            url = crq["URL"]
            driver.get(url)
            print(f"\n[{i+1}] Esperando 6 segundos para que cargue el contenido...")
            time.sleep(6)

            try:
                driver.switch_to.frame("pwa-frame")
            except:
                pass

            try:
                elements = extract_fields()
            except Exception as e:
                print(f"  Error al extraer campos: {e}")
                elements = []

            data = {"URL": url, "tarea": crq.get("tarea", ""), "ResumenActual": crq.get("ResumenActual", "")}
            for el in elements:
                data[el["label"]] = el["data"]
            
            
            descripcion = data.get("Descripción", "")

            match = re.search(r"URL\s*:\s*(https?://[^\s]+)", descripcion)
            url_solarwinds = match.group(1) if match else ""
            print(f"URL Solarwinds: {url_solarwinds}")
            data["URL_Solarwinds"] = url_solarwinds

            print(f"  Consultando Gemma para generar nombre...")
            try:
                match_comp = re.search(r"\((\w+),", descripcion)
                if not match_comp:
                    match_comp = re.search(r"\b(DG\w+)\b", descripcion)
                comp_ctx = match_comp.group(1) if match_comp else ""

                match_app = re.search(r"Application:\s*ORACLE\s*\(SN\)\s*(\w+)", descripcion, re.IGNORECASE)
                if not match_app:
                    match_app = re.search(r"Node name:\s*(.+)", descripcion, re.IGNORECASE)
                app_ctx = match_app.group(1).strip() if match_app else ""

                resumen_ia = llm_client.generar_resumen(descripcion, componente_extraido=comp_ctx, app_extraida=app_ctx)
                if resumen_ia and len(resumen_ia.strip()) >= 3:
                    data["NameResumen"] = resumen_ia[:98]
                    if not data["NameResumen"].endswith("."):
                        data["NameResumen"] += "."
                    print(f"  [IA] Nombre generado: {data['NameResumen']}")
                else:
                    print(f"  [IA] Respuesta invalida, usando fallback")
                    data["NameResumen"] = "Database - Evento/Incidente sin especificar."
            except Exception as e:
                print(f"  [ERROR] IA fallo: {e} -> usando fallback")
                data["NameResumen"] = "Database - Evento/Incidente sin especificar."

            match_details = re.search(r"Details:\s*", descripcion, re.IGNORECASE)
            if match_details:
                detalle_parte = descripcion[:match_details.start()].strip()
                mensaje_parte = descripcion[match_details.end():].strip()
            else:
                detalle_parte = descripcion.strip()
                mensaje_parte = ""

            print(f"\033[3m")
            print(f"  ┌─ Detalle:")
            for linea in detalle_parte.split('\n'):
                if linea.strip():
                    print(f"  │ {linea.strip()}")
            print(f"  └─────────────────────────────")
            print(f"  ┌─ Mensaje:")
            for linea in mensaje_parte.split('\n'):
                if linea.strip():
                    print(f"  │ {linea.strip()}")
            print(f"  └─────────────────────────────\033[0m")
            print(f"  \033[32mLLM interpretó: {data['NameResumen']}\033[0m")

            componente, problema = db_incidentes.extraer_componente_problema(data["NameResumen"])
            if DUPLICADOS_HABILITADOS and db_incidentes.es_duplicado(componente, problema):
                data["NameResumen"] = "[DUPLICADO] " + data["NameResumen"]
                data["es_duplicado"] = True
                print(f"  [DUPLICADO] Detectado: mismo componente '{componente}' + problema '{problema}'")
            else:
                data["es_duplicado"] = False

            db_incidentes.registrar_incidente(
                data.get("tarea", ""), componente, problema, data["NameResumen"], data["es_duplicado"], descripcion
            )

            all_results.append(data)
            print(f"  {len(elements)} campos extraidos | NameResumen: {data['NameResumen']}")

            driver.switch_to.default_content()

    finally:
        driver.quit()

    return all_results

def editar_tickets(resultados):
    driver = crear_driver()

    def recargar_con_fallback(url, tarea, intento):
        """Recarga base -> ticket + hard reload"""
        try:
            driver.switch_to.default_content()
        except:
            pass
        print(f"  [Recarga {intento}] Navegando a base {BASE_CONSOLA_URL}")
        driver.get(BASE_CONSOLA_URL)
        time.sleep(7)
        print(f"  [Recarga {intento}] Retornando a ticket {url}")
        try:
            driver.switch_to.default_content()
        except:
            pass
        driver.get(url)
        time.sleep(5)
        print(f"  [Recarga {intento}] Recargando pagina ticket (hard reload)")
        try:
            driver.execute_script("location.reload(true);")
            time.sleep(5)
            WebDriverWait(driver, 7).until(EC.presence_of_element_located((By.ID, "pwa-frame")))
            print(f"  [Recarga {intento}] Hard reload OK")
        except Exception as e:
            print(f"  [WARN] Hard reload falló: {e} -> continúa con pwa-frame actual")
        return "base_y_retorno"

    def editar_url(url, name_resumen, intento, url_solarwinds=""):
        # Esta funcion asume que driver ya navego a url y ClickDialogo ya fue ejecutado fuera,
        # pero por compatibilidad si se llama directamente tambien navega.
        # Ahora es fail-fast: cada paso critico lanza RuntimeError para activar reintento
        if not name_resumen or len(name_resumen.strip()) < 5:
            print(f"  [WARN] name_resumen '{name_resumen}' incompleto -> fallback")
            name_resumen = "Database - Evento/Incidente sin especificar."
        print(f"  Intento {intento}/{MAX_RETRIES} - Iniciando edicion")
        # Frame + Click Actualizar + Click Editar con validación y fallback XPath
        try:
            seleccionar_iframe(driver, "pwa-frame", timeout=10)
            time.sleep(4)

            #click_con_fallback(driver, 'button[title="Actualizar"], button[aria-label="Actualizar"], button[automationid="1094719563"]', XPATH_ACTUALIZAR, "Actualizar", timeout=10)
            #time.sleep(6)

            click_con_fallback(driver, 'button[automationid="1094718633"], button[title="Editar"], button[aria-label="Editar"]', XPATH_EDITAR, "Editar", timeout=20)
            time.sleep(3)
        except Exception as e:
            raise RuntimeError(f"Error al hacer click en Actualizar/Editar: {e}")

        # Input Resumen
        try:
            input_resumen = esperar_elemento(driver, By.CSS_SELECTOR, 'input[arial-label="Resumen"], input[placeholder="Resumen"], input[testid="1000000000"]', timeout=25)
            input_resumen.clear()
            input_resumen.send_keys(name_resumen)
            print(f"  Resumen escrito: {name_resumen}")
            time.sleep(2)
        except Exception as e:
            raise RuntimeError(f"Error al escribir resumen: {e}")
        #Stage: En curso
        try:
            btn_estado = esperar_elemento(driver, By.CSS_SELECTOR, 'button[aria-label="Estado"], button[name="ar7"], button[data-testid="rx-select-330_button"]', timeout=25)
            btn_estado.click()
            print("  Click en lista desplegable Estado")
            time.sleep(1)

            btn_en_curso = esperar_elemento(driver, By.CSS_SELECTOR, 'button[data-testid^="rx-select-"][data-testid$="_item-2"]', timeout=10)
            btn_en_curso.click()
            print("  Seleccionado: En curso")
            time.sleep(1)
        except Exception as e:
            raise RuntimeError(f"Error al seleccionar estado En curso: {e}")
        #Setear categorías
        try:
            categoria_operacional = WebDriverWait(driver, 5).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, 'input[data-testid="ar304420021_input"]'))
            )
            categoria_productos = WebDriverWait(driver, 5).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, 'input[data-testid="ar304420031_input"]'))
            )
            categoria_resolucion = WebDriverWait(driver, 5).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, 'input[data-testid="ar304425641_input"]'))
            )
            categoria_producto_resolucion = WebDriverWait(driver, 5).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, 'input[data-testid="ar304425651_input"]'))
            )
            categoria_operacional.clear()
            categoria_operacional.send_keys("Observabilidad")
            time.sleep(1)
            categoria_operacional.clear()
            categoria_operacional.send_keys("Observabilidad > Solarwinds > Bloqueos-Lentitudes")
            time.sleep(1)
            categoria_operacional.send_keys(Keys.ENTER)
            print("1. Categoria_operacional configurada")
            categoria_productos.clear()
            categoria_productos.send_keys("Observabilidad")
            time.sleep(1)
            categoria_productos.clear()
            categoria_productos.send_keys("Observabilidad > Productivo > Infraestructura con recursos saturados")
            time.sleep(1)
            categoria_productos.send_keys(Keys.ENTER)
            print("2. Categoria_productos configurada")
            
            categoria_resolucion.clear()
            categoria_resolucion.send_keys("INFRAESTRUCTURA")
            time.sleep(1)
            categoria_resolucion.clear()
            categoria_resolucion.send_keys("INFRAESTRUCTURA > ANALIZAR > LOG")
            time.sleep(1)
            categoria_resolucion.send_keys(Keys.ENTER)
            print("3. Categoria_resolucion configurada")
            categoria_producto_resolucion.clear()
            categoria_producto_resolucion.send_keys("Observabilidad")
            time.sleep(1)
            categoria_resolucion.send_keys(Keys.ENTER)
            categoria_producto_resolucion.clear()
            categoria_producto_resolucion.send_keys("Observabilidad > Productivo > Base de datos con evento inesperado")
            time.sleep(1)
            categoria_producto_resolucion.send_keys(Keys.ENTER)
            print("4. Categoria_producto_resolucion configurada")
        except Exception as e:
            raise RuntimeError(f"Error al configurar categorias: {e}")
        #Save
        try:
            btn_guardar = esperar_elemento(driver, By.CSS_SELECTOR, 'button[title="Guardar ticket"], button[title="Save"]', timeout=10)
            btn_guardar.click()
            print("  Click en Guardar ticket")
            time.sleep(5)
        except Exception as e:
            raise RuntimeError(f"Error al guardar ticket: {e}")

        # Visitar Solarwinds - solo warning, no provoca reintento
        if url_solarwinds:
            print(f"  Visitando Solarwinds: {url_solarwinds}")
            try:
                driver.switch_to.default_content()
                driver.get(url_solarwinds)
                time.sleep(15)
                host = driver.find_element(
                    By.XPATH,
                    '//*[contains(@id,"Wrapper_resContent")]/table/tbody/tr[3]/td[2]'
                ).text.strip()
                estado = driver.find_element(
                    By.XPATH,
                    '//*[contains(@id,"Wrapper_resContent")]/table/tbody/tr[2]/td[2]'
                ).text.strip()
                print(f"  Host: {host} | Estado: {estado}")

                # Validar si ambos tienen "status is Up"
                if "status is Up" in host and "status is Up" in estado:
                    print("  Host y Estado UP - Editando para agregar (Resuelto)")
                    driver.get(url)
                    time.sleep(10)
                    ClickDialogo(driver)
                    seleccionar_iframe(driver, "pwa-frame", timeout=10)
                    time.sleep(2)
                    
                    click_con_fallback(driver, 'button[title="Actualizar"], button[aria-label="Actualizar"], button[automationid="1094719563"]', XPATH_ACTUALIZAR, "Actualizar (Resuelto)", timeout=10)
                    time.sleep(3)

                    click_con_fallback(driver, 'button[automationid="1094718633"], button[title="Editar"], button[aria-label="Editar"]', XPATH_EDITAR, "Editar (Resuelto)", timeout=10)
                    time.sleep(5)
                    
                    input_resumen = esperar_elemento(driver, By.CSS_SELECTOR, 'input[arial-label="Resumen"], input[placeholder="Resumen"], input[testid="1000000000"]', timeout=25)
                    resumen_actual = input_resumen.get_attribute("value") or ""
                    if len(resumen_actual.strip()) < 10:
                        print(f"  [WARN] resumen_actual '{resumen_actual}' <10 chars -> fallback 'Database - Evento/Incidente sin especificar.'")
                        resumen_actual = "Database - Evento/Incidente sin especificar."
                    input_resumen.clear()
                    input_resumen.send_keys("Resolved: " + resumen_actual)
                    print(f"\033[34m  Resumen actualizado: Resolved: {resumen_actual}\033[0m")
                    time.sleep(2)
                    
                    btn_guardar2 = esperar_elemento(driver, By.CSS_SELECTOR, 'button[title="Guardar ticket"], button[title="Save"]', timeout=10)
                    btn_guardar2.click()
                    print("  Click en Guardar ticket (Resuelto)")
                    time.sleep(5)

            except Exception as e:
                print(f"  [WARN] Error al extraer/actualizar Solarwinds (no reintenta ticket): {e}")

        return True

    try:
        for i, item in enumerate(resultados):
            url = item["URL"]
            name_resumen = item["NameResumen"]
            resumen_actual = item.get("ResumenActual", "")
            tarea = item.get("tarea", "N/A")

            if resumen_actual.strip() == name_resumen.strip():
                print(f"\n[{i+1}] {tarea} - [SKIP] Resumen actual ya coincide: {resumen_actual}")
                continue

            print(f"\n[{i+1}] Editando: {tarea}")
            print(f"  Actual:    {resumen_actual}")
            print(f"  Nuevo:     {name_resumen}")
            print("  Presione ESC para saltar (5s)...")
            while msvcrt.kbhit():
                msvcrt.getch()
            tecla = None
            for _ in range(50):
                if msvcrt.kbhit():
                    tecla = msvcrt.getch()
                    break
                time.sleep(0.1)
            if tecla == b'\x1b':
                print(f"  [SKIP] Ticket saltado por usuario")
                continue

            for intento in range(1, MAX_RETRIES + 1):
                try:
                    if TEMP_DEBUG_IFRAME:
                        # Modo debug: solo en 2do y 3er intento se hace validación recarga base->ticket
                        if intento == 1:
                            print(f"  [Intento {intento}/{MAX_RETRIES}] Navegando a {url}")
                            try:
                                driver.switch_to.default_content()
                            except:
                                pass
                            driver.get(url)
                            time.sleep(5)
                            try:
                                view = detectar_view(driver)
                                print(f"  Se está usando el view {view}")
                            except Exception as e:
                                print(f"  Se está usando el view pwa-frame (deteccion falló: {e})")
                        else:
                            print(f"  [REINTENTO {intento}/{MAX_RETRIES}] Recargando pagina para {tarea} -> {url}")
                            try:
                                view = detectar_view(driver)
                                print(f"  Se está usando el view {view}")
                            except Exception as e:
                                print(f"  Se está usando el view pwa-frame (deteccion falló: {e})")
                            verificar_y_remover_iframe_temporal(driver, intento, tarea)
                            print(f"  [DEBUG Iframe {intento}] Restaurando base->ticket tras eliminación")
                            recargar_con_fallback(url, tarea, intento)
                            try:
                                view2 = detectar_view(driver)
                                print(f"  Se está usando el view {view2} (restaurado)")
                            except Exception as e:
                                print(f"  Se está usando el view pwa-frame (restaurado, deteccion falló: {e})")
                    else:
                        # Modo normal: solo base->ticket en reintentos, sin eliminar iframe
                        if intento == 1:
                            print(f"  [Intento {intento}/{MAX_RETRIES}] Navegando a {url}")
                            try:
                                driver.switch_to.default_content()
                            except:
                                pass
                            driver.get(url)
                            time.sleep(5)
                        else:
                            print(f"  [REINTENTO {intento}/{MAX_RETRIES}] Recargando pagina para {tarea} -> {url}")
                            recargar_con_fallback(url, tarea, intento)
                        try:
                            view = detectar_view(driver)
                            print(f"  Se está usando el view {view}")
                        except Exception as e:
                            print(f"  Se está usando el view pwa-frame (deteccion falló: {e})")
                    ClickDialogo(driver)

                    editar_url(url, name_resumen, intento, item.get("URL_Solarwinds", ""))
                    print(f"[{i+1}] Tarea {tarea} finalizada en intento {intento}")
                    break
                except Exception as e:
                    print(f"  [ERROR Intento {intento}/{MAX_RETRIES}] {tarea} - {e}")
                    if intento < MAX_RETRIES:
                        print(f"  -> Se navegara a {BASE_CONSOLA_URL} y se retornara a {url} en 5s...")
                        try:
                            driver.switch_to.default_content()
                        except:
                            pass
                        time.sleep(5)
                    else:
                        print(f"[{i+1}] [FALLIDO] {tarea} - Todos los {MAX_RETRIES} intentos fallaron. Continuando con el siguiente ticket...")

    finally:
        driver.quit()

    return resultados

if __name__ == "__main__":
    crqs = [
        
    ]
    resultado = ejecutar(crqs)
    print("\n" + json.dumps(resultado, indent=2, ensure_ascii=False))
    # Nota: editar_ticket es funcion interna de ejecutar; para editar el lote usar editar_tickets
    if resultado:
        editar_tickets(resultado)
