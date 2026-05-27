"""
inicializar_bd.py
=================
Carga los resultados electorales presidenciales de la ONPE 2026 en SQLite.
"""

from __future__ import annotations

import sys
import json
import os
import sqlite3
from pathlib import Path
from typing import Any, Generator, Iterator

# ---------------------------------------------------------------------------
# Configuración
# ---------------------------------------------------------------------------

DB_PATH = Path("./database/db_resultados_electorales_presidenciales_onpe_2026_al_100_porciento.db")
SQL_PATH = Path("scheme_db.sql")

ARCHIVO_AGRUPACIONES = Path("agrupaciones_clean.json")
ARCHIVO_CANDIDATOS   = Path("candidatos_clean.json")
ARCHIVO_UBIGEOS      = Path("./ubigeos.json")
ARCHIVO_UNITARIOS    = Path("./unitarios.json")

DIR_RECUPERADO_PERU      = Path("./recuperado/peru")
DIR_RECUPERADO_EXTRANJERO = Path("./recuperado/extranjero")

TIPOS_AMBITO = [
    "TODO", 
    "PERU", 
    "DEPARTAMENTO", "PROVINCIA", "DISTRITO", 
    "EXTRANJERO", 
    "CONTINENTE", "PAIS", "CIUDAD",
]

# ---------------------------------------------------------------------------
# Utilidades de E/S
# ---------------------------------------------------------------------------

def leer_json(ruta: Path) -> Any:
    """Carga un archivo JSON; lanza FileNotFoundError si no existe."""
    if not ruta.exists():
        raise FileNotFoundError(f"Archivo no encontrado: {ruta}")
    return json.loads(ruta.read_text(encoding="utf-8"))


def archivos_ndjson(directorio: Path) -> Iterator[Path]:
    """Devuelve los archivos *_CLEAN.ndjson de un directorio, ordenados."""
    return sorted(directorio.glob("*_CLEAN.ndjson"))


def leer_ndjson(ruta: Path) -> Iterator[dict]:
    """Lee un archivo NDJSON línea a línea (útil para archivos grandes)."""
    with ruta.open(encoding="utf-8") as f:
        for linea in f:
            yield json.loads(linea)

# =============================================================================
# MANTENIMIENTO POST-CARGA SQLITE
# =============================================================================

def ejecutar_mantenimiento_sqlite(
    connection: sqlite3.Connection
) -> None:
    """
    Ejecuta tareas de mantenimiento y optimización
    luego de la carga masiva de datos.
    """

    print("\nEjecutando mantenimiento SQLite...")

    comandos = [
        (
            "PRAGMA optimize;",
            "Optimizando planificador de consultas..."
        ),
        (
            "ANALYZE;",
            "Generando estadísticas de tablas e índices..."
        ),
        (
            "VACUUM;",
            "Compactando archivo de base de datos..."
        )
    ]

    for sql, mensaje in comandos:
        print(f"→ {mensaje}")
        connection.execute(sql)

    print("✔ Mantenimiento SQLite completado correctamente.")

# ---------------------------------------------------------------------------
# Helpers de inserción
# ---------------------------------------------------------------------------

def insertar_ambito_geografico(
    cur: sqlite3.Cursor,
    *,
    tipo_ambito_id: int,
    parent_id: int | None,
    nombre: str,
    ubigeo_onpe: str | None,
) -> int:
    """Inserta un ámbito geográfico y devuelve su ID (via lastrowid)."""
    cur.execute(
        """
        INSERT INTO ambitos_geograficos (tipo_ambito_id, parent_id, nombre, ubigeo_onpe)
        VALUES (?, ?, ?, ?)
        """,
        (tipo_ambito_id, parent_id, nombre, ubigeo_onpe),
    )
    return cur.lastrowid


def insertar_resultados(
    cur: sqlite3.Cursor,
    ambito_id: int,
    mapa_agrupaciones: dict[str, int],
    resultados: list[dict],
) -> None:
    """Inserta los resultados de una lista de agrupaciones para un ámbito."""
    cur.executemany(
        """
        INSERT INTO resultados
            (ambito_geografico_id, agrupacion_politica_id,
             total_votos_validos, porcentaje_votos_validos, porcentaje_votos_emitidos)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            (
                ambito_id,
                mapa_agrupaciones[resultado["codigoAgrupacionPolitica"]],
                resultado["totalVotosValidos"],
                resultado.get("porcentajeVotosValidos"),
                resultado["porcentajeVotosEmitidos"],
            )
            for resultado in resultados
        ),
    )


def insertar_resumen(
    cur: sqlite3.Cursor,
    ambito_id: int,
    resumen: dict,
) -> None:
    """Inserta una fila en resumenes_totales para el ámbito indicado."""
    cur.execute(
        """
        INSERT INTO resumenes_totales
            (ambito_geografico_id, contabilizadas, total_actas,
             participacion_ciudadana, total_votos_emitidos, total_votos_validos,
             mesas_instaladas, mesas_no_instaladas, mesas_pendientes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            ambito_id,
            resumen["contabilizadas"],
            resumen["totalActas"],
            resumen["participacionCiudadana"],
            resumen["totalVotosEmitidos"],
            resumen["totalVotosValidos"],
            resumen.get("mesasInstaladas"),
            resumen.get("mesasNoInstaladas"),
            resumen.get("mesasPendientes"),
        ),
    )

# ---------------------------------------------------------------------------
# Inicialización de tablas maestras
# ---------------------------------------------------------------------------

def poblar_tipos_ambito(cur: sqlite3.Cursor) -> dict[str, int]:
    """Inserta los tipos de ámbito y devuelve un mapa {nombre: id}."""
    cur.executemany(
        "INSERT INTO tipos_ambito (nombre) VALUES (?)",
        [(t,) for t in TIPOS_AMBITO],
    )
    cur.execute("SELECT id, nombre FROM tipos_ambito")
    return {nombre: id_ for id_, nombre in cur.fetchall()}


def poblar_agrupaciones_politicas(cur: sqlite3.Cursor) -> dict[str, int]:
    """Inserta las agrupaciones políticas y devuelve un mapa {codigo_onpe: id}."""
    agrupaciones = leer_json(ARCHIVO_AGRUPACIONES)
    cur.executemany(
        "INSERT INTO agrupaciones_politicas (codigo_onpe, nombre) VALUES (?, ?)",
        (
            (a["codigoAgrupacionPolitica"], a["nombreAgrupacionPolitica"])
            for a in agrupaciones
        ),
    )
    cur.execute("SELECT id, codigo_onpe FROM agrupaciones_politicas")
    return {codigo: id_ for id_, codigo in cur.fetchall()}


def poblar_candidatos(cur: sqlite3.Cursor, mapa_agrupaciones: dict[str, int]) -> None:
    """Inserta los candidatos usando el mapa de agrupaciones ya cargado."""
    candidatos = leer_json(ARCHIVO_CANDIDATOS)
    cur.executemany(
        "INSERT INTO candidatos (agrupacion_politica_id, dni, nombre) VALUES (?, ?, ?)",
        (
            (
                mapa_agrupaciones[c["codigoAgrupacionPolitica"]],
                c["dniCandidato"],
                c["nombreCandidato"],
            )
            for c in candidatos
        ),
    )

# ---------------------------------------------------------------------------
# Construcción de la jerarquía geográfica
# ---------------------------------------------------------------------------

def poblar_jerarquia_peru(
    cur: sqlite3.Cursor,
    tipos: dict[str, int],
    id_peru: int,
    ubigeos: dict,
) -> dict[str, int]:
    """
    Inserta departamentos → provincias → distritos.
    Devuelve un mapa {ubigeo_onpe: id} con todos los ámbitos creados.
    """
    mapa: dict[str, int] = {}

    for i, (departamento_raw,) in enumerate(ubigeos["departamentos"]):
        dep_id = insertar_ambito_geografico(
            cur,
            tipo_ambito_id=tipos["DEPARTAMENTO"],
            parent_id=id_peru,
            nombre=departamento_raw["nombre"],
            ubigeo_onpe=departamento_raw["ubigeo"],
        )
        mapa[departamento_raw["ubigeo"]] = dep_id

        for e, (provincia_raw,) in enumerate(ubigeos["provincias"][i]):
            prov_id = insertar_ambito_geografico(
                cur,
                tipo_ambito_id=tipos["PROVINCIA"],
                parent_id=dep_id,
                nombre=provincia_raw["nombre"],
                ubigeo_onpe=provincia_raw["ubigeo"],
            )
            mapa[provincia_raw["ubigeo"]] = prov_id

            for (distrito_raw,) in ubigeos["distritos"][i][e]:
                dist_id = insertar_ambito_geografico(
                    cur,
                    tipo_ambito_id=tipos["DISTRITO"],
                    parent_id=prov_id,
                    nombre=distrito_raw["nombre"],
                    ubigeo_onpe=distrito_raw["ubigeo"],
                )
                mapa[distrito_raw["ubigeo"]] = dist_id

    return mapa


def poblar_jerarquia_extranjero(
    cur: sqlite3.Cursor,
    tipos: dict[str, int],
    id_extranjero: int,
    ubigeos: dict,
) -> dict[str, int]:
    """
    Inserta continentes → países → ciudades.
    Devuelve un mapa {ubigeo_onpe: id} con todos los ámbitos creados.
    """
    mapa: dict[str, int] = {}

    for i, (continente_raw,) in enumerate(ubigeos["continentes"]):
        cont_id = insertar_ambito_geografico(
            cur,
            tipo_ambito_id=tipos["CONTINENTE"],
            parent_id=id_extranjero,
            nombre=continente_raw["nombre"],
            ubigeo_onpe=continente_raw["ubigeo"],
        )
        mapa[continente_raw["ubigeo"]] = cont_id

        for e, (pais_raw,) in enumerate(ubigeos["paises"][i]):
            pais_id = insertar_ambito_geografico(
                cur,
                tipo_ambito_id=tipos["PAIS"],
                parent_id=cont_id,
                nombre=pais_raw["nombre"],
                ubigeo_onpe=pais_raw["ubigeo"],
            )
            mapa[pais_raw["ubigeo"]] = pais_id

            for (ciudad_raw,) in ubigeos["ciudades"][i][e]:
                ciudad_id = insertar_ambito_geografico(
                    cur,
                    tipo_ambito_id=tipos["CIUDAD"],
                    parent_id=pais_id,
                    nombre=ciudad_raw["nombre"],
                    ubigeo_onpe=ciudad_raw["ubigeo"],
                )
                mapa[ciudad_raw["ubigeo"]] = ciudad_id

    return mapa


def poblar_ambitos_geograficos(
    cur: sqlite3.Cursor,
    tipos: dict[str, int],
) -> tuple[dict[str, int], dict[str, int]]:
    """
    Crea la raíz TODO, PERU y EXTRANJERO, luego delega en las funciones
    de jerarquía específicas.

    Devuelve:
      - mapa_por_nombre: {nombre: id}  para los nodos sin ubigeo
      - mapa_por_ubigeo: {ubigeo_onpe: id}  para el resto
    """
    # Raíz
    id_todo = insertar_ambito_geografico(
        cur, tipo_ambito_id=tipos["TODO"], parent_id=None, nombre="TODO", ubigeo_onpe=None
    )
    id_peru = insertar_ambito_geografico(
        cur, tipo_ambito_id=tipos["PERU"], parent_id=id_todo, nombre="PERU", ubigeo_onpe=None
    )
    id_extranjero = insertar_ambito_geografico(
        cur, tipo_ambito_id=tipos["EXTRANJERO"], parent_id=id_todo, nombre="EXTRANJERO", ubigeo_onpe=None
    )

    mapa_por_nombre = {
        "TODO": id_todo,
        "PERU": id_peru,
        "EXTRANJERO": id_extranjero,
    }

    ubigeos = leer_json(ARCHIVO_UBIGEOS)
    mapa_por_ubigeo: dict[str, int] = {}
    mapa_por_ubigeo.update(poblar_jerarquia_peru(cur, tipos, id_peru, ubigeos))
    mapa_por_ubigeo.update(poblar_jerarquia_extranjero(cur, tipos, id_extranjero, ubigeos))

    return mapa_por_nombre, mapa_por_ubigeo

# ---------------------------------------------------------------------------
# Carga de resultados y resúmenes
# ---------------------------------------------------------------------------

def poblar_resultados_y_resumenes_globales(
    cur: sqlite3.Cursor,
    mapa_por_nombre: dict[str, int],
    mapa_agrupaciones: dict[str, int],
    unitarios: dict,
) -> None:
    """Inserta resultados y resúmenes para los ámbitos TODO, PERU y EXTRANJERO."""
    ambitos_globales = [
        ("TODO",       "resultadosTodos",     "resumenTodo"),
        ("PERU",       "resultadosPeru",      "resumenPeru"),
        ("EXTRANJERO", "resultadosExtranjero", "resumenExtranjero"),
    ]

    for nombre_ambito, clave_resultados, clave_resumen in ambitos_globales:
        ambito_id = mapa_por_nombre[nombre_ambito]
        insertar_resultados(cur, ambito_id, mapa_agrupaciones, unitarios[clave_resultados])
        insertar_resumen(cur, ambito_id, unitarios[clave_resumen])


def poblar_resultados_y_resumenes_por_ubigeo(
    cur: sqlite3.Cursor,
    mapa_por_ubigeo: dict[str, int],
    mapa_agrupaciones: dict[str, int],
) -> None:
    """
    Recorre los archivos NDJSON de cada ámbito geográfico con ubigeo e inserta
    sus resultados y resúmenes.
    """
    directorios = [DIR_RECUPERADO_PERU, DIR_RECUPERADO_EXTRANJERO]

    for directorio in directorios:
        for archivo in archivos_ndjson(directorio):
            for datos in leer_ndjson(archivo):
                tipo  = datos["tipo"]
                nodo  = datos[tipo]
                ambito_id = mapa_por_ubigeo[nodo["ubigeo"]]

                insertar_resultados(cur, ambito_id, mapa_agrupaciones, datos["resultados"])
                insertar_resumen(cur, ambito_id, datos["resumen"])

# ---------------------------------------------------------------------------
# Punto de entrada
# ---------------------------------------------------------------------------

def main() -> None:
    try:
        # Eliminar base de datos anterior si existe
        if DB_PATH.exists():
            print(f"Base de datos existente encontrada: '{DB_PATH.name}'")
            print("Eliminando base de datos anterior...")

            os.remove(DB_PATH)

            print("Base de datos eliminada correctamente.")

        with sqlite3.connect(DB_PATH) as conn:
            cur = conn.cursor()
            cur.execute("PRAGMA foreign_keys = ON;")
            cur.execute("PRAGMA synchronous = NORMAL;")

            # Crear estructura SQL
            print(f"Ejecutando script SQL: '{SQL_PATH.name}'...")

            if not SQL_PATH.exists():
                raise FileNotFoundError(
                    f"No se encontró el archivo SQL: {SQL_PATH}"
                )

            sql_script = SQL_PATH.read_text(encoding="utf-8")

            conn.executescript(sql_script)

            print("Estructura de base de datos creada correctamente.")

            # 1. Tablas maestras
            tipos           = poblar_tipos_ambito(cur)
            mapa_agrupaciones = poblar_agrupaciones_politicas(cur)
            poblar_candidatos(cur, mapa_agrupaciones)

            # 2. Jerarquía geográfica
            mapa_por_nombre, mapa_por_ubigeo = poblar_ambitos_geograficos(cur, tipos)

            # 3. Resultados y resúmenes
            unitarios = leer_json(ARCHIVO_UNITARIOS)
            poblar_resultados_y_resumenes_globales(cur, mapa_por_nombre, mapa_agrupaciones, unitarios)
            poblar_resultados_y_resumenes_por_ubigeo(cur, mapa_por_ubigeo, mapa_agrupaciones)

            # Guardar todos los cambios pendientes
            conn.commit()

            print("\n¡Éxito! Base de datos inicializada correctamente.")

            # Mantenimiento final SQLite
            ejecutar_mantenimiento_sqlite(conn)

    except sqlite3.IntegrityError as e:
        causa = (
            "El código ONPE o nombre ya existe (duplicado)."
            if "UNIQUE" in str(e)
            else "Se apunta a un ID de ámbito inexistente (FK inválida)."
            if "FOREIGN KEY" in str(e)
            else str(e)
        )
        print(f"\n❌ Error de integridad SQLite: {e}\n👉 Causa probable: {causa}")

    except sqlite3.Error as e:
        print(f"\n❌ Error de SQLite: {e}")
        print(f"   Código:  {getattr(e, 'sqlite_errorcode', 'N/A')}")
        print(f"   Nombre:  {getattr(e, 'sqlite_errorname', 'N/A')}")

    except FileNotFoundError as e:
        print(f"\n❌ Archivo de entrada no encontrado: {e}")

    except PermissionError as e:
        print(
            f"\n❌ No se pudo eliminar la base de datos.\n"
            f"👉 Verifica que ningún programa la esté usando.\n"
            f"Detalle: {e}"
        )

    except Exception as e:
        print(f"\n❌ Error inesperado: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()