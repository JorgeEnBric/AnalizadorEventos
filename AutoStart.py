from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import json
import subprocess
import msvcrt
import socket
import os
import shutil


def eliminar_pycache_raiz():
    pycache_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "__pycache__")
    if os.path.isdir(pycache_dir):
        shutil.rmtree(pycache_dir)


eliminar_pycache_raiz()

def is_port_in_use(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(('localhost', port)) == 0

# === PREPARO EL NAVEGADOR MAGICO ===
navegador_ya_abierto = is_port_in_use(9222)

if navegador_ya_abierto:
    print("El navegador ya está abierto en modo debug (puerto 9222)")
else:
    print("Iniciando Edge en modo debug...")
    subprocess.Popen([
        "powershell",
        "-Command",
        '& "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe" '
        '--remote-debugging-port=9222 '
        '--user-data-dir="C:\\temp\\edge-debug"'
    ])
    print("\nPresione cualquier tecla cuando el navegador esté listo...")
    msvcrt.getch()

print("Continuando con la automatización...")

# === PREGUNTA AL USUARIO ===
print("\n" + "=" * 60)
print("MODOS DE PROCESAMIENTO:")
print("=" * 60)
print("  [1] Revisar SOLO tickets sin nombre (que NO finalicen en '.')")
print("  [2] Revisar TODOS los tickets (incluyendo los que ya tienen nombre)")
print("=" * 60)

while True:
    opcion = input("Seleccione modo (1 o 2): ").strip()
    if opcion in ("1", "2"):
        break
    print("Opcion invalida, ingrese 1 o 2")

procesar_todos = (opcion == "2")

# === CONFIG ===
url = "https://surasoporteti-smartit.onbmc.com/smartit/app/#/ticket-consoleStudio"

# Lista de exclusión
excluir = [
    "Pendiente"
]

# === DRIVER ===
options = Options()
options.add_experimental_option("debuggerAddress", "localhost:9222")
driver = webdriver.Edge(options=options)

try:
    driver.get(url)
    print("Esperando 20 segundos para que cargue el contenido...")
    time.sleep(20)

    # Entrar al iframe
    WebDriverWait(driver, 20).until(
        EC.frame_to_be_available_and_switch_to_it((By.ID, "studio-frame"))
    )

    time.sleep(2)

    # Diccionario acumulador
    all_tareas = {}

    # Scroll al inicio
    print("Llevando scroll al inicio...")
    driver.execute_script("""
        document.querySelectorAll('*').forEach(el => {
            if (el.scrollHeight > el.clientHeight) {
                el.scrollTop = 0;
            }
        });
    """)

    time.sleep(2)

    # === FUNCIÓN DE EXTRACCIÓN ===
    def extract_visible():
        return driver.execute_script("""
            return [...document.querySelectorAll('td[data-testid^="adapt-table_column-1_row-"]')]
                .map(td => {
                    const a = td.querySelector('a');

                    const testid = td.getAttribute('data-testid');

                    // Construir ID de columna 4
                    const col4id = testid.replace('column-1', 'column-6');
                    const col4 = document.querySelector(`td[data-testid="${col4id}"]`);
                    
                    //Construir ID de columna 7 
                    const col7id = testid.replace('column-1', 'column-7');
                    const col7 = document.querySelector(`td[data-testid="${col7id}"]`);

                    // Construir ID de columna 10
                    const col10id = testid.replace('column-1', 'column-10');
                    const col10 = document.querySelector(`td[data-testid="${col10id}"]`);

                    return {
                        testid: testid,
                        tarea: a ? a.innerText.trim() : 'N/A',
                        url: a ? a.href : 'N/A',
                        ResumenActual: col4 ? col4.innerText.trim() : 'N/A',
                        Status: col7 ? col7.innerText.trim() : 'N/A',
                        DescripcionColumna10: col10 ? col10.innerText.trim() : ''
                    };
                })
                .filter(t => t.tarea !== 'N/A');
        """)

    print("Comenzando extracción incremental...")

    scroll_intentos = 0
    max_intentos_sin_nuevos = 5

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

        # Scroll controlado
        driver.execute_script("""
            const containers = document.querySelectorAll('*');
            for (const el of containers) {
                if (el.scrollHeight > el.clientHeight && el.clientHeight > 100) {
                    el.scrollTop += 350;
                }
            }
        """)

        time.sleep(1.5)

    # === RESULTADO ORIGINAL ===
    result = list(all_tareas.values())

    print(f"\n\nTotal tareas encontradas: {len(result)}")

    # === FILTRADO ===
    if procesar_todos:
        filtrado = [
            item for item in result
            if not any(exc in item.get("Status", "") for exc in excluir)
        ]
        print(f"Tareas (todos): {len(filtrado)}")
    else:
        filtrado = [
            item for item in result
            if not any(exc in item.get("Status", "") for exc in excluir)
            and not item.get("ResumenActual", "").strip().endswith(".")
        ]
        print(f"Tareas (sin nombre): {len(filtrado)}")

    # === GUARDAR JSONs ===
    with open("INC_Detalle.json", "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    with open("INC_SinNombre.json", "w", encoding="utf-8") as f:
        json.dump(filtrado, f, indent=2, ensure_ascii=False)

    print("\nArchivos generados:")
    print(" - INC_Detalle.json")
    print(" - INC_SinNombre.json")

    print ("Iniciando extracción...")
    subprocess.run(["python", "BMC_Extraccion_INC.py"], check=True)
    

finally:
    if not navegador_ya_abierto:
        driver.quit()
