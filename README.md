# Ruta Vital

Herramienta que sugiere qué móvil enviar a cada solicitud prehospitalaria: ambulancia medicalizada (TAM),
ambulancia básica (TAB) o vehículo médico domiciliario (VMD). Proyecto de la hackatón de IA de EstudIA.

> **Datos ficticios del reto. La herramienta sugiere; la decisión es del despachador.**

```
ruta-vital/
  backend/     API en Python (FastAPI) con el modelo y el motor de sugerencias → Render
  frontend/    React + TypeScript (Vite) → Vercel
  notebooks/   Ruta_Vital_modelo.ipynb: datos, limpieza, variables, entrenamiento, motor y exportación
  render.yaml  configuración del servicio en Render
```

## Cómo funciona

1. **Tiempo esperado de llegada:** red neuronal de Keras (embeddings + Dense 64-32), el modelo elegido en el
   notebook. Su MAE es de 2,58 min, empatado con la regresión lineal, pero se equivoca menos en 01 y 02
   (1,99 frente a 2,09 min).
2. **Tiempo pesimista:** XGBoost de cuantil 0,9 más un ajuste de calibración (+1,30 min). Nueve de cada
   diez móviles llegan antes de ese tiempo.
3. **Motor (`backend/app/motor.py`):** aplica los lineamientos del documento 03:
   - descarta las móviles fuera de servicio (R05) y las incompatibles con la clasificación;
   - suma penalidades por tipo de móvil (+3 PERMITIDA, +15 NO RECOMENDADA, +15 a la TAM en un 02 si hay una
     TAB a tiempo, D05);
   - suma el costo de oportunidad: +4 por cada zona de demanda ALTA que queda descubierta, hasta 12; no se
     aplica en los 01 (D03);
   - entre opciones cercanas prefiere la más barata (D02);
   - propone una VMD como primer respondiente en 01 y 02 si llega 12 min o más antes (R04);
   - permite preasignar móviles que se liberan en 60 min o menos.

**¿Cumple el objetivo?** (01: 15 · 02: 20 · 07: 45 · 03: 90 · 06: 180 min)

| Resultado | Condición |
|---|---|
| **sí** | el tiempo pesimista está dentro del objetivo |
| **justo** | el tiempo esperado cumple, pero el pesimista no |
| **no** | el tiempo esperado supera el objetivo |

### Por qué el backend no usa TensorFlow

El plan gratis de Render tiene 512 MB de RAM y TensorFlow solo, al importarse, ocupa casi todo eso. Por eso:

- **Red neuronal:** se ejecuta en NumPy con los mismos pesos de `red_neuronal.keras`. Son exactamente las
  mismas operaciones (embeddings → concatenación → Dense ReLU → Dense ReLU → salida; el dropout no actúa al
  predecir). En los 9.822 viajes del histórico, la diferencia máxima con Keras es de **0,00002 min**.
- **Modelo p90:** se carga desde el JSON nativo de XGBoost con `xgboost-cpu` 3.4.1, la misma versión del
  entrenamiento, sin pickle.
- **Resultado:** el servicio usa unos **150 MB** de RAM y responde `/sugerir` en unos 80 ms en un portátil.

La red **no se reentrena** en el backend. Los modelos de `backend/models/` se generaron una sola vez desde
los archivos exportados por el notebook (celda 104), con `backend/scripts/convertir_modelos.py`.

## Correr en local

Requisitos: Python 3.13 y Node 20 o superior.

### Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    ·    macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

- Documentación interactiva: <http://localhost:8000/docs>
- Pruebas: `pytest`

Las pruebas comprueban que el backend reproduce el notebook:

| Prueba | Notebook | Backend |
|---|---|---|
| ESC-02, 01 en Z-MED-01-02, 19/03 18:00 | MOV-014 TAB · 11,5 / 15,4 min | MOV-014 TAB · 11,4 / 15,4 min |
| 14 escenarios: llegada promedio motor / despachador | 17,1 / 19,6 min | 17,1 / 19,6 min |
| 14 escenarios: cumplen motor / despachador | 12 / 10 de 14 | 12 / 10 de 14 |
| Móvil sugerida en cada uno de los 14 escenarios | celda 101 | idéntica |

La diferencia de 0,1 min en ESC-02 se debe a que los modelos que están en `backend/models/` salen de una
ejecución del notebook en la que la red se reentrenó (MAE en prueba 2,577 frente a 2,578). El modelo
pesimista y las recomendaciones no cambian.

### Frontend

La app tiene tres vistas de trabajo y un apartado de información:

- **Solicitud** (`#solicitud`): una solicitud ingresada a mano. Al abrir, resuelve un caso de ejemplo.
- **Turno en vivo** (`#turno`): las solicitudes llegan solas con los patrones del histórico y se resuelven automáticamente; la flota cambia con cada asignación.
- **Escenarios del reto** (`#escenarios`): los 14 casos de prueba, Ruta Vital frente al despachador.
- **Cómo funciona** (`#info`): reglas, precisión del modelo y datos.

```bash
cd frontend
npm install
cp .env.example .env.local      # VITE_API_URL=http://localhost:8000
npm run dev                      # http://localhost:5173
```

## API

| Método | Ruta | Qué hace |
|---|---|---|
| GET | `/health` | Estado del servicio (el frontend lo llama al abrir) |
| GET | `/zonas` | 62 zonas con municipio, comuna y demanda |
| GET | `/moviles` | 26 móviles con su base y costos |
| GET | `/clasificaciones` | 01, 02, 07, 03 y 06 con su tiempo objetivo |
| GET | `/escenarios` | 14 escenarios del archivo 06, con el estado de la flota y su primera solicitud |
| POST | `/sugerir` | Móvil recomendada, primer respondiente VMD si aplica y las 3 mejores opciones |
| POST | `/predecir` | Tiempo esperado y pesimista de una móvil concreta hacia una zona |
| POST | `/simular` | Casos al azar (1 a 30) resueltos por el motor, con resumen; la `semilla` permite repetirlos. La interfaz ya no lo usa |
| GET | `/turno/parametros` | Patrones del histórico para el turno en vivo: solicitudes por hora, clasificaciones, zonas, motivos y tiempo típico de ocupación |
| GET | `/evaluacion` | Los 14 escenarios: Ruta Vital frente al despachador (celda 101) |
| GET | `/metricas` | Precisión del modelo en el conjunto de prueba y comparación de modelos |

Ejemplo:

```bash
curl -X POST http://localhost:8000/sugerir -H "Content-Type: application/json" \
  -d '{"zona_paciente":"Z-MED-01-02","clasificacion":"01","fecha_hora":"2026-03-19T18:00:00","id_escenario":"ESC-02"}'
```

En lugar de `id_escenario` se puede enviar `estado_flota`: una lista de
`{"id_movil", "estado", "zona", "min_para_liberarse"}`. Los errores de validación responden con código 422 y un
mensaje en español en el campo `detalle`.

## Desplegar

### 1. Subir el repositorio a GitHub

```bash
cd ruta-vital
git init
git add .
git commit -m "Ruta Vital: backend, frontend y notebook"
git branch -M main
git remote add origin https://github.com/<usuario>/ruta-vital.git
git push -u origin main
```

`.gitignore` excluye los archivos `.env`, `node_modules`, los entornos virtuales, la carpeta `datos/` cruda y
los `.keras` y `.joblib` originales. Los modelos convertidos de `backend/models/` (unos 4 MB) **sí se suben**.

### 2. Backend en Render

1. En <https://dashboard.render.com> elija **New → Blueprint** y conecte el repositorio. Render lee
   `render.yaml`, que define rootDir `backend`, Python 3.13.13, el comando de build, el de inicio y el
   health check `/health`.
2. Cuando pida las variables, ponga en `ALLOWED_ORIGINS` la URL de Vercel. Si todavía no la tiene, use
   `http://localhost:5173` por ahora:
   ```
   https://ruta-vital.vercel.app,http://localhost:5173
   ```
   Para las vistas previas de Vercel, configure también `ALLOWED_ORIGIN_REGEX` con
   `https://ruta-vital-.*\.vercel\.app`. Si no, déjela vacía.
3. Espere el deploy y abra `https://<su-servicio>.onrender.com/health`. Debe responder `{"estado":"ok",...}`.

Si Render dice que no encuentra Python 3.13.13, cambie `PYTHON_VERSION` por otra versión 3.13.x disponible.

### 3. Frontend en Vercel

1. En <https://vercel.com/new>, importe el mismo repositorio.
2. En **Root Directory**, elija `frontend`. El framework (Vite) se detecta solo: el build es `npm run build` y
   la salida es `dist`.
3. En **Environment Variables**, agregue `VITE_API_URL` con la URL de Render, sin `/` al final, por ejemplo
   `https://ruta-vital-api.onrender.com`.
4. Haga el deploy.

`VITE_API_URL` se lee al compilar. Si la cambia, vuelva a desplegar el frontend.

### 4. Probar que funcionan juntos

1. Copie la URL final de Vercel en `ALLOWED_ORIGINS` de Render (Environment → Save; Render reinicia el servicio).
2. Abra la app de Vercel:
   - Si el backend estaba dormido, verá "Conectando con el servidor…" con un contador. La primera vez puede
     tardar cerca de un minuto.
   - Después se cargan las listas.
3. Elija **ESC-02 · Hora pico de la tarde**, zona `Z-MED-01-02` (Popular), clasificación **01** y fecha
   **19/03/2026 18:00**, y presione **Sugerir móvil**. Debe recomendar **MOV-014 (TAB)**, unos 11,4 min
   esperados y 15,4 pesimista, con el resultado **"Justo"**.
4. Si ve "No se pudo conectar con el servidor", abra la consola del navegador. Si el error es de **CORS**, la
   URL de Vercel no está bien escrita en `ALLOWED_ORIGINS`: debe tener `https://` y no llevar `/` al final.

## Regenerar datos y modelos (solo si cambian)

Los archivos de `backend/data/` y `backend/models/` ya están generados. Si el notebook se vuelve a correr:

1. Ponga los archivos del reto (01, 02, 05 y 06) en `datos/` y lo que exporta la celda 104 en `datos/modelos/`.
   Ambas carpetas van junto a `ruta-vital/`.
2. En un entorno aparte con `pip install -r backend/scripts/requirements-conversion.txt`, ejecute:
   ```bash
   cd backend
   python scripts/preparar_datos.py --datos ../../datos --salida data
   python scripts/convertir_modelos.py --modelos ../../datos/modelos --salida models
   python scripts/verificar_conversion.py --datos ../../datos   # debe terminar en "TODO COINCIDE"
   pytest
   ```

Si se reentrena la red, los tiempos esperados pueden moverse unas décimas. Las pruebas tienen una tolerancia
de 0,15 min para eso.

## Limitaciones

- Los datos son ficticios y cubren 46 días (del 16 de marzo al 30 de abril de 2026).
- La comparación con el despachador usa solo la primera solicitud de cada escenario. No simula cómo cambia la
  flota con las siguientes.
- Los pesos de las penalidades son iniciales y falta validarlos con el acompañante de operación.

### Supuestos del turno en vivo

- **Llegadas:** en cada minuto llegan al azar en promedio las solicitudes de esa hora en el histórico, que
  ronda las 15 por hora en el pico de las 7 p. m. Con ×1,5 o ×2 llegan más.
- **Asignación:** la sugerencia del motor se acepta automáticamente. La móvil queda ocupada por la mediana
  histórica de su tipo (TAM 90, TAB 67 y VMD 46 min), contada desde que se libera si estaba preasignada.
- **Al liberarse:** la móvil queda libre en la zona del paciente y vuelve a su base 20 min después. Esto es un
  supuesto: el histórico no trae el tiempo de regreso.
- **Cola:** si no hay móvil compatible, la solicitud queda en cola y se reintenta cuando se libera una, por
  prioridad (R01).
- **Cumplimiento:** "a tiempo" significa que la primera móvil (ambulancia o VMD) llega dentro del objetivo,
  contando la espera en cola.
