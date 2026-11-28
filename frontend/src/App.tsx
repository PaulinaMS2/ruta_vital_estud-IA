import { useEffect, useState } from "react";
import { api } from "./api/cliente";
import type { ClasificacionInfo, Escenario, Zona } from "./api/tipos";
import { BotonTema } from "./componentes/BotonTema";
import { Despacho } from "./componentes/Despacho";
import { Escenarios } from "./componentes/Escenarios";
import { Info } from "./componentes/Info";
import { PantallaConexion } from "./componentes/PantallaConexion";
import { Turno } from "./componentes/Turno";
import { useConexion } from "./useConexion";

const AVISO = "Datos ficticios del reto. La herramienta sugiere; la decisión es del despachador.";

const VISTAS = [
  { id: "solicitud", nombre: "Solicitud" },
  { id: "turno", nombre: "Turno en vivo" },
  { id: "escenarios", nombre: "Escenarios del reto" },
] as const;
type Vista = (typeof VISTAS)[number]["id"] | "info";

interface Catalogos {
  zonas: Zona[];
  escenarios: Escenario[];
  clasificaciones: ClasificacionInfo[];
}

function vistaDeUrl(): Vista {
  const h = window.location.hash.replace("#", "");
  return h === "info" ? "info" : (VISTAS.find((v) => v.id === h)?.id ?? "solicitud");
}

export default function App() {
  const { estado, reintentar } = useConexion();
  const [catalogos, setCatalogos] = useState<Catalogos | null>(null);
  const [errorCatalogos, setErrorCatalogos] = useState<string | null>(null);
  const [vista, setVista] = useState<Vista>(vistaDeUrl);
  const [turnoAbierto, setTurnoAbierto] = useState(false);

  useEffect(() => {
    const alCambiar = () => { setVista(vistaDeUrl()); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", alCambiar);
    return () => window.removeEventListener("hashchange", alCambiar);
  }, []);
  useEffect(() => { if (vista === "turno") setTurnoAbierto(true); }, [vista]);

  useEffect(() => {
    if (estado.fase !== "lista" || catalogos || errorCatalogos) return;
    Promise.all([api.zonas(), api.escenarios(), api.clasificaciones()])
      .then(([zonas, escenarios, clasificaciones]) => setCatalogos({ zonas, escenarios, clasificaciones }))
      .catch((e: Error) => setErrorCatalogos(e.message));
  }, [estado.fase, catalogos, errorCatalogos]);

  const lista = estado.fase === "lista" && catalogos !== null;

  return (
    <div className="app">
      <header className="barra">
        <div className="barra-interior">
          <a className="marca" href="#solicitud" aria-label="Ruta Vital, inicio">
            <svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true"><path d="M7.5 2h5v5.5H18v5h-5.5V18h-5v-5.5H2v-5h5.5z" fill="currentColor" /></svg>
            Ruta Vital
          </a>
          {lista && (
            <nav className="navegacion" aria-label="Vistas">
              {VISTAS.map((v) => (
                <a key={v.id} href={`#${v.id}`} aria-current={vista === v.id ? "page" : undefined}>{v.nombre}</a>
              ))}
            </nav>
          )}
          <div className="acciones-barra">
            <a className="enlace-info" href="#info" aria-current={vista === "info" ? "page" : undefined}>Cómo funciona</a>
            <BotonTema />
          </div>
        </div>
        <p className="aviso-fijo barra-interior">{AVISO}</p>
      </header>

      <main className="principal">
        {estado.fase !== "lista" ? (
          <PantallaConexion estado={estado} onReintentar={reintentar} />
        ) : errorCatalogos ? (
          <section className="conexion" role="alert">
            <h1>No se pudieron cargar las listas</h1>
            <p>{errorCatalogos}</p>
            <button type="button" className="boton boton-primario"
                    onClick={() => { setErrorCatalogos(null); setCatalogos(null); }}>Reintentar</button>
          </section>
        ) : !catalogos ? (
          <PantallaConexion estado={{ fase: "conectando", segundos: 0 }} onReintentar={reintentar} />
        ) : (
          <>
            {/* El turno sigue corriendo aunque se cambie de vista */}
            {turnoAbierto && (
              <div hidden={vista !== "turno"}>
                <Turno zonas={catalogos.zonas} escenarios={catalogos.escenarios} />
              </div>
            )}
            {vista === "solicitud" && <Despacho {...catalogos} />}
            {vista === "escenarios" && <Escenarios />}
            {vista === "info" && <Info />}
          </>
        )}
      </main>

      <footer className="pie">
        <p>Ruta Vital · Reto EstudIA de asignación de móviles · {AVISO}</p>
      </footer>
    </div>
  );
}
