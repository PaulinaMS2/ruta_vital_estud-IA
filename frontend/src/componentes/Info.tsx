import { useEffect, useState } from "react";
import { api } from "../api/cliente";
import type { Metricas } from "../api/tipos";
import { fmtNum1, fmtNum2 } from "../formato";
import { Cargando, MensajeError } from "./comunes";

const ELEGIDO = "Red neuronal";

export function Info() {
  const [m, setM] = useState<Metricas | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.metricas().then(setM).catch((e: Error) => setError(e.message));
  }, []);

  return (
    <div className="vista vista-texto">
      <header className="vista-cabeza">
        <h1>Cómo funciona Ruta Vital</h1>
        <p>Qué calcula la herramienta, con qué reglas decide y qué tan preciso es su modelo.</p>
      </header>

      <section className="texto">
        <h2>Cómo decide</h2>
        <ol>
          <li>
            <b>Descarta</b> las móviles fuera de servicio y las que no sirven para la clasificación (por ejemplo, una
            ambulancia medicalizada para una consulta).
          </li>
          <li>
            <b>Estima cuánto tarda cada móvil en llegar.</b> Una red neuronal calcula el tiempo esperado con la zona de
            origen y destino, la distancia, el tráfico de la hora, el tipo de móvil y la urgencia. Un segundo modelo
            calcula el tiempo pesimista: 9 de cada 10 veces la móvil llega antes de ese tiempo.
          </li>
          <li>
            <b>Aplica las reglas del documento 03.</b> Penaliza el tipo de móvil no preferido, no usa una ambulancia
            medicalizada en una urgencia si hay una básica a tiempo y evita dejar zonas de alta demanda sin una
            ambulancia a menos de 20 minutos. Si dos opciones llegan con poca diferencia, prefiere la más económica.
          </li>
          <li>
            <b>Sugiere un primer respondiente.</b> En emergencias y urgencias, si un vehículo médico llega 12 minutos
            o más antes que la ambulancia, lo propone para estabilizar al paciente.
          </li>
        </ol>
        <p>La decisión final siempre es del despachador.</p>
      </section>

      {error ? <MensajeError titulo="No se pudieron cargar las métricas" texto={error} />
        : !m ? <Cargando texto="Cargando la precisión del modelo…" /> : <Precision m={m} />}

      <section className="texto">
        <h2>Datos</h2>
        <p>
          Todos los datos son ficticios y los entregó el reto EstudIA: 10.402 servicios del 16 de marzo al 30 de abril
          de 2026, 26 móviles en 8 bases, 62 zonas con su matriz de tiempos y distancias, y 14 escenarios de
          referencia. Los tiempos objetivo son 15 min para emergencias (01), 20 para urgencias (02), 45 para
          priorizados (07), 90 para consultas (03) y 180 para consultas banales (06).
        </p>
      </section>
    </div>
  );
}

function Precision({ m }: { m: Metricas }) {
  const r = m.red;
  const p = m.pesimista;
  const cp = m.conjunto_prueba;
  const modelos = [...m.comparacion_modelos].sort((a, b) => a.mae - b.mae);
  const lineal = m.comparacion_modelos.find((x) => x.modelo === "Regresión lineal");
  return (
    <section className="texto">
      <h2>Qué tan preciso es</h2>
      <p>
        Se midió con {cp.viajes.toLocaleString("es-CO")} viajes del {Number(cp.desde.slice(8))} al{" "}
        {Number(cp.hasta.slice(8))} de abril, días que el modelo no vio al entrenarse.
      </p>
      <dl className="cifras">
        <div><dt>Error promedio del tiempo de llegada</dt><dd className="mono">{fmtNum2(r.mae)} min</dd></div>
        <div><dt>Error en emergencias y urgencias</dt>
          <dd className="mono">{fmtNum2(r.mae_01_02)} min{lineal && <span className="tenue"> (regresión lineal: {fmtNum2(lineal.mae_01_02)})</span>}</dd></div>
        <div><dt>Variación de los tiempos que explica (R²)</dt><dd className="mono">{Math.round(r.r2 * 100)} %</dd></div>
        <div><dt>Viajes que llegan antes del tiempo pesimista</dt><dd className="mono">{fmtNum1(p.cobertura)} %</dd></div>
        <div><dt>Viajes con menos de 3 min de error*</dt><dd className="mono">{fmtNum1(r.pct_error_menor_3)} %</dd></div>
      </dl>
      <p className="ayuda">
        * Cálculo de la app sobre el mismo conjunto de prueba; no aparece en el notebook. Las demás cifras salen de
        los archivos que exporta el notebook.
      </p>

      <h3>Comparación con otros modelos</h3>
      <p>
        La red neuronal empata con la regresión lineal en el error general, pero se equivoca menos en emergencias y
        urgencias, que son los casos críticos. Por eso es el modelo elegido.
      </p>
      <div className="tabla-marco">
        <table>
          <thead>
            <tr>
              <th scope="col">Modelo</th>
              <th scope="col" className="num">Error promedio</th>
              <th scope="col" className="num">Error en 01 y 02</th>
              <th scope="col" className="num">Error en 9 de cada 10 viajes</th>
              <th scope="col" className="num">R²</th>
            </tr>
          </thead>
          <tbody>
            {modelos.map((x) => (
              <tr key={x.modelo} className={x.modelo === ELEGIDO ? "fila-sugerida" : undefined}>
                <th scope="row">{x.modelo}{x.modelo === ELEGIDO && <span className="marca-sugerida">Elegido</span>}</th>
                <td className="num mono">{fmtNum2(x.mae)} min</td>
                <td className="num mono">{fmtNum2(x.mae_01_02)} min</td>
                <td className="num mono">{fmtNum2(x.p90_error)} min</td>
                <td className="num mono">{fmtNum2(x.r2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
