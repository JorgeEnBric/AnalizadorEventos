from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import json
import sys
import os

from BMC_Util import ejecutar, editar_tickets

with open("NombresNuevos.json", "r", encoding="utf-8") as f:
    tareas_filtradas = json.load(f)

editar_tickets(tareas_filtradas)