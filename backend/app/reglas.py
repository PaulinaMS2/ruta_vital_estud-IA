"""Constantes del notebook (secciones 3, 4 y 7) y reglas del documento 03 del reto."""

import pandas as pd

# Sección 3: los festivos cuentan como domingo
FESTIVOS = pd.to_datetime(["2026-03-23", "2026-04-02", "2026-04-03"])

# Sección 4: variables de entrada del modelo
CATEGORICAS = ["zona_origen_movil", "id_zona", "tipo_movil", "rol", "clasificacion_al_asignar", "tipo_dia"]
NUMERICAS = ["tiempo_valle_min", "distancia_km_matriz", "factor", "est_matriz_min", "urgente", "est_x_urgente",
             "hora_sin", "hora_cos", "dia_semana", "sale_de_base", "misma_zona"]

# Tiempo objetivo por clasificación (minutos)
OBJETIVO = {"01": 15, "02": 20, "07": 45, "03": 90, "06": 180}
ORDEN = ["01", "02", "07", "03", "06"]

# Nombres del documento 03, sección 2.1
NOMBRE_CLASIFICACION = {"01": "Emergencia", "02": "Urgencia", "07": "Priorizado",
                        "03": "Consulta", "06": "Consulta banal"}

# Sección 7: compatibilidad entre clasificación y tipo de móvil, penalidades y ventana de costo (D02)
COMPAT = {"01": {"TAM": "PREFERIDA", "TAB": "PERMITIDA", "VMD": "SOLO_ESTABILIZACION"},
          "02": {"TAM": "PERMITIDA", "TAB": "PREFERIDA", "VMD": "SOLO_ESTABILIZACION"},
          "07": {"TAM": "NO_RECOMENDADA", "TAB": "PERMITIDA", "VMD": "PREFERIDA"},
          "03": {"TAM": "NO_PERMITIDA", "TAB": "NO_RECOMENDADA", "VMD": "PREFERIDA"},
          "06": {"TAM": "NO_PERMITIDA", "TAB": "NO_PERMITIDA", "VMD": "PREFERIDA"}}
PENALIDAD = {"PREFERIDA": 0, "PERMITIDA": 3, "NO_RECOMENDADA": 15}
VENTANA_COSTO = {"01": 3, "02": 3, "07": 12, "03": 30, "06": 60}

ESTADOS_LIBRES = ["DISPONIBLE", "RETORNANDO"]
