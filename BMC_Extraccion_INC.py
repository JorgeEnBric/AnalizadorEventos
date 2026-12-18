from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.options import Options
import time
import json
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

import db_incidentes
db_incidentes.init_db()

options = Options()
options.add_experimental_option("debuggerAddress", "localhost:9222")
driver = webdriver.Edge(options=options)

with open("INC_SinNombre.json", "r", encoding="utf-8") as f:
    tareas_filtradas = json.load(f)


urls = [{
    "URL": item["url"],
    "ResumenActual": item.get("ResumenActual", ""),
    "DescripcionColumna10": item.get("DescripcionColumna10", ""),
    "tarea": item.get("tarea", ""),
    "Status": item.get("Status", "")
} for item in tareas_filtradas if item.get("url")]

print("\n" + "=" * 60)
print("JSON_LINKS:")
print("=" * 60)
print(json.dumps(urls, indent=3, ensure_ascii=False))


from BMC_Util import ejecutar, editar_tickets
import llm_client

llm_client.iniciar_servidor()

try:
    resultado_accciones = ejecutar(urls)
finally:
    llm_client.detener_servidor()

print("\n" + "=" * 60)
print("RESULTADO FINAL:")
print("=" * 60)
print(json.dumps(resultado_accciones, indent=3, ensure_ascii=False))

with open("NombresNuevos.json", "w", encoding="utf-8") as f:
        json.dump(resultado_accciones, f, indent=2, ensure_ascii=False)



print("\n" + "=" * 60)
print("EDITANDO TICKETS:")
print("=" * 60)

editar_tickets(resultado_accciones)
