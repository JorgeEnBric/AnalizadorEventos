from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
import time
import json
import re

labels_to_find = ["Descripción", "Categoría de producto de resolución"]
bases_de_datos = ["PAGOEXPRESS", "OIPA","DATABRICKS", "SURA_DR", "TERADATA", "DR", "OIPAVIDALABSAT","ATEP","BODSUITE",
"CONTINGE","GCPDN","INTRANET","MDEPOS","AGENDA", "ADMIN1", "AGENDAWEB","IPSA","MPREP","TUTELAS","SALUDWEB","PDN","PDNADMIN",
"PDNAST","ADMIN","NOM","PDNAUDIT","PDNBANCA","PDNBIGDA","PDNCONGLOME","PDNCST","PDNCTM","PDNCVMGR","PDNFIN","OEMDB",
"PBIGARLD","PBIGEPS","PDNFNDMTO","PDNFORMS","PDNGWBC","PDNGWCC","PDNGWCM","PDNGWDWH","PDNGWPC","PDNGWSTAGE","PDNHA",
"PDNHYP","PDNIMAGE","PDNLIS","PDNLNF","PDNPORTALES","PDNSALSOAT","PDNSBK","PDNSIC","PDNSINFO","PDNSOAT","RMANSURA",
"SUSALUD","VERIDATA","WSRRPDN"]

MAX_RETRIES = 3
#Me Salto una ventana de confirmación molesta al editar que provoca errores
def ClickDialogo(driver=None):
    # Si se pasa driver, reusar esa instancia; si no, crear una temporal (compatibilidad con codigo legacy)
    driver_local = driver
    if driver_local is None:
        options = Options()
        options.add_experimental_option("debuggerAddress", "localhost:9222")
        driver_local = webdriver.Edge(options=options)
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
    options = Options()
    options.add_experimental_option("debuggerAddress", "localhost:9222")
    driver = webdriver.Edge(options=options)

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
            WebDriverWait(driver, 20).until(
                EC.frame_to_be_available_and_switch_to_it((By.ID, "pwa-frame"))
            )
            time.sleep(5)

            btn_editar = WebDriverWait(driver, 20).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, 'button[automationid="1094718633"], button[title="Editar"], button[aria-label="Editar"]'))
            )
            btn_editar.click()
            print("  Click en Editar")
            time.sleep(10)
        except Exception as e:
            raise RuntimeError(f"Error al hacer click en Editar: {e}")
        try:
            input_resumen = WebDriverWait(driver, 25).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, 'input[arial-label="Resumen"], input[placeholder="Resumen"], input[testid="1000000000"]'))
            )
            input_resumen.clear()
            input_resumen.send_keys(name_resumen)
            print(f"  Resumen escrito: {name_resumen}")
            time.sleep(2)
        except Exception as e:
            raise RuntimeError(f"Error al escribir resumen: {e}")
        try:
            btn_guardar = WebDriverWait(driver, 20).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, 'button[title="Guardar ticket"], button[title="Save"]'))
            )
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
            print(f"\n[{i+1}] Esperando 15 segundos para que cargue el contenido...")
            time.sleep(15)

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
            match = re.search(r"\)\((.*?)\)\s*-", descripcion)
            mensaje_linea1 = match.group(1) if match else ""
            diskgroup = f"[{match.group(1).split(',')[0]}]" if match else ""

            
            match = re.search(
                r"ha alcanzado el\s+(.*?)\,\s*superó",
                descripcion,
                re.IGNORECASE
            )
            filesystem = match.group(1).strip() if match else ""
            
            match = re.search(
                r"El componente\s+(.*?)\s+en el servidor",
                data.get("Descripción", "")
            )
            detailsComponente = match.group(1) if match else ""
            
            match = re.search(
                r"(response time\s+.*?\s+baseline)",
                data.get("Descripción", "")
            )
            responseTime = match.group(1).capitalize() if match else ""
            
            match = re.search(
                r"Message:\s*Dynatrace\s+P-\d+\s*-\s*(.+)",
                descripcion,
                re.IGNORECASE
            )

            dynatrace = match.group(1).strip() if match else ""

            # URL Solarwinds exporto la URL
            match = re.search(r"URL\s*:\s*(https?://[^\s]+)", descripcion)
            url_solarwinds = match.group(1) if match else ""
            print(f"URL Solarwinds: {url_solarwinds}")
            data["URL_Solarwinds"] = url_solarwinds

            #Escaneo de nombres de bases de datos
            pattern = r"\b(?:%s)\b" % "|".join(map(re.escape, bases_de_datos))
            match = re.search(pattern, descripcion, re.IGNORECASE)
            bd = "["+ match.group(0).strip().upper() + "]" if match else ""

            categoria = (
                        data.get("Categoría de producto de resolución", "").split("&gt;")[-1].strip()
                        if data.get("Categoría de producto de resolución", "") != "Nada establecido"
                        else ""
                    )
            
            alertaGG = (
                "Goldengate Alert"
                if "Se ha detectado un comportamiento inesperado con Goldengate"
                in data.get("Descripción", "")
                else ""
            )

            

            name_parts = [
                (
                    bd or ""
                ),
                (
                    alertaGG
                ),
                (
                    dynatrace
                ),
                (
                    " ".join(
                        data.get("Descripción", "")
                            .split("Afectacion general:", 1)[-1]
                            .splitlines()[0]
                            .strip()
                            .split()[:4]
                    )
                    if "Afectacion general:" in data.get("Descripción", "")
                    else ""
                ),          
                (
                    f"[{' '.join(data.get('Descripción', '').split('Application: ORACLE DATABASE')[-1].strip().split()[:2])}]"
                    if "Application: ORACLE DATABASE" in data.get("Descripción", "")
                    and data.get("Descripción", "").split("Application: ORACLE DATABASE")[-1].strip()
                    else ""
                ),
                (
                    responseTime or ""
                ),  
                (
                    detailsComponente or ""
                ),    
                (   
                    diskgroup
                    or (
                        data.get("Descripción", "")
                            .split("Component: Alert -", 1)[-1]
                            .splitlines()[0]
                            .strip()
                        if "Component: Alert -" in data.get("Descripción", "")
                        else ""
                    )
                ),
                (
                    f"[{data.get('Descripción', '').split('Node name:')[-1].strip().split()[0]}]"
                    if "Node name:" in data.get("Descripción", "")
                    and data.get("Descripción", "").split("Node name:")[-1].strip()
                    else ""
                ), 
                
                (
                    filesystem or ""
                ),                                 
                (
                    
                    "- " + categoria if categoria else ""

                )
               
            ]
            data["NameResumen"] = " ".join(filter(None, name_parts))+ "."
            if len(data["NameResumen"]) > 98:
                data["NameResumen"] = data["NameResumen"][:98] + "."

            all_results.append(data)
            print(f"  {len(elements)} campos extraidos | NameResumen: {data['NameResumen']}")

            driver.switch_to.default_content()

    finally:
        driver.quit()

    return all_results

def editar_tickets(resultados):
    options = Options()
    options.add_experimental_option("debuggerAddress", "localhost:9222")
    driver = webdriver.Edge(options=options)

    def editar_url(url, name_resumen, intento, url_solarwinds=""):
        # Esta funcion asume que driver ya navego a url y ClickDialogo ya fue ejecutado fuera,
        # pero por compatibilidad si se llama directamente tambien navega.
        # Ahora es fail-fast: cada paso critico lanza RuntimeError para activar reintento
        print(f"  Intento {intento}/{MAX_RETRIES} - Iniciando edicion")
        # Frame + Click Editar
        try:
            WebDriverWait(driver, 10).until(
                EC.frame_to_be_available_and_switch_to_it((By.ID, "pwa-frame"))
            )
            time.sleep(2)

            btn_editar = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, 'button[automationid="1094718633"], button[title="Editar"], button[aria-label="Editar"]'))
            )
            btn_editar.click()
            print("  Click en Editar")
            time.sleep(5)
        except Exception as e:
            raise RuntimeError(f"Error al hacer click en Editar: {e}")

        # Input Resumen
        try:
            input_resumen = WebDriverWait(driver, 25).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, 'input[arial-label="Resumen"], input[placeholder="Resumen"], input[testid="1000000000"]'))
            )
            input_resumen.clear()
            input_resumen.send_keys(name_resumen)
            print(f"  Resumen escrito: {name_resumen}")
            time.sleep(2)
        except Exception as e:
            raise RuntimeError(f"Error al escribir resumen: {e}")
        #Stage: En curso
        try:
            btn_estado = WebDriverWait(driver, 25).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, 'button[aria-label="Estado"], button[name="ar7"], button[data-testid="rx-select-330_button"]'))
            )
            btn_estado.click()
            print("  Click en lista desplegable Estado")
            time.sleep(1)

            btn_en_curso = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, 'button[data-testid^="rx-select-"][data-testid$="_item-2"]'))
            )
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
            categoria_resolucion.send_keys("INFRAESTRUCTURA > AFECTACION TEMPORAL > POR APLICATIVO DEPENDIENTE")
            time.sleep(1)
            categoria_resolucion.send_keys(Keys.ENTER)
            print("3. Categoria_resolucion configurada")
            categoria_producto_resolucion.clear()
            categoria_producto_resolucion.send_keys("Observabilidad")
            time.sleep(1)
            categoria_resolucion.send_keys(Keys.ENTER)
            categoria_producto_resolucion.clear()
            categoria_producto_resolucion.send_keys("Observabilidad > No Productivo > Aplicacion con recursos saturados")
            time.sleep(1)
            categoria_producto_resolucion.send_keys(Keys.ENTER)
            print("4. Categoria_producto_resolucion configurada")
        except Exception as e:
            raise RuntimeError(f"Error al configurar categorias: {e}")
        #Save
        try:
            btn_guardar = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, 'button[title="Guardar ticket"], button[title="Save"]'))
            )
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
                    WebDriverWait(driver, 10).until(
                        EC.frame_to_be_available_and_switch_to_it((By.ID, "pwa-frame"))
                    )
                    time.sleep(2)
                    
                    btn_editar = WebDriverWait(driver, 10).until(
                        EC.element_to_be_clickable((By.CSS_SELECTOR, 'button[automationid="1094718633"], button[title="Editar"], button[aria-label="Editar"]'))
                    )
                    btn_editar.click()
                    time.sleep(5)
                    
                    input_resumen = WebDriverWait(driver, 25).until(
                        EC.element_to_be_clickable((By.CSS_SELECTOR, 'input[arial-label="Resumen"], input[placeholder="Resumen"], input[testid="1000000000"]'))
                    )
                    resumen_actual = input_resumen.get_attribute("value")
                    if len(resumen_actual) < 4:
                        resumen_actual = "Anomaly detected on Oracle database"
                    input_resumen.clear()
                    input_resumen.send_keys("Resolved: " + resumen_actual)
                    print(f"\033[34m  Resumen actualizado: Resolved: {resumen_actual}\033[0m")
                    time.sleep(2)
                    
                    btn_guardar2 = WebDriverWait(driver, 10).until(
                        EC.element_to_be_clickable((By.CSS_SELECTOR, 'button[title="Guardar ticket"], button[title="Save"]'))
                    )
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
            tarea = item.get("tarea", "N/A")
            print(f"\n[{i+1}] Editando: {tarea} en {url}")

            for intento in range(1, MAX_RETRIES + 1):
                try:
                    # Recarga completa con driver.get entre intentos (solicitado)
                    if intento > 1:
                        print(f"  [REINTENTO {intento}/{MAX_RETRIES}] Recargando pagina para {tarea} -> {url}")
                    else:
                        print(f"  [Intento {intento}/{MAX_RETRIES}] Navegando a {url}")

                    try:
                        driver.switch_to.default_content()
                    except:
                        pass
                    driver.get(url)
                    time.sleep(5)
                    ClickDialogo(driver)

                    editar_url(url, name_resumen, intento, item.get("URL_Solarwinds", ""))
                    print(f"[{i+1}] Tarea {tarea} finalizada en intento {intento}")
                    break
                except Exception as e:
                    print(f"  [ERROR Intento {intento}/{MAX_RETRIES}] {tarea} - {e}")
                    if intento < MAX_RETRIES:
                        print(f"  -> Se recargara la pagina en 5s antes del siguiente intento...")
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
