-- =============================================================================
-- BASE DE DATOS DE RESULTADOS ELECTORALES PRESIDENCIALES
-- Primera vuelta 2026 · ONPE · 100%
-- =============================================================================
--
-- Motor:          SQLite 3
-- Propósito:      Análisis y lectura. Carga masiva única y controlada.
-- Autor:          Andres Garro Doroteo
-- LinkedIn:       https://www.linkedin.com/in/andres-garro-doroteo/
-- Fuente:         https://resultadoelectoral.onpe.gob.pe/
-- Versión:        1.1.0
-- Fecha:          26/05/2026
--
-- NOTAS SOBRE PRAGMAS:
--   Los PRAGMAs no se persisten en el archivo .db;
--   deben ejecutarse en cada nueva conexión:
--
--       PRAGMA foreign_keys = ON;
--       PRAGMA journal_mode  = WAL;
--
-- =============================================================================

PRAGMA foreign_keys = ON;

-- WAL mejora la velocidad de lectura concurrente y la carga masiva.
PRAGMA journal_mode = WAL;

BEGIN TRANSACTION;

-- =============================================================================
-- TIPOS DE ÁMBITO
-- =============================================================================
-- Valores esperados:
--   TODO | PERU | DEPARTAMENTO | PROVINCIA | DISTRITO
--   EXTRANJERO | CONTINENTE | PAIS | CIUDAD

CREATE TABLE tipos_ambito (
    id     INTEGER PRIMARY KEY,   -- AUTOINCREMENT innecesario: carga controlada
    nombre TEXT    NOT NULL UNIQUE
);

-- =============================================================================
-- ÁMBITOS GEOGRÁFICOS
-- =============================================================================
-- Jerarquía:
--   TODO
--   ├── PERU        → DEPARTAMENTO → PROVINCIA → DISTRITO
--   └── EXTRANJERO  → CONTINENTE   → PAIS      → CIUDAD
--
-- Nodos sin ubigeo (ubigeo_onpe IS NULL):
--   TODO, PERU, EXTRANJERO
--   (SQLite permite múltiples NULL en columna UNIQUE)

CREATE TABLE ambitos_geograficos (
    id             INTEGER PRIMARY KEY,
    tipo_ambito_id INTEGER NOT NULL,
    parent_id      INTEGER,                 -- NULL solo en el nodo raíz (TODO)
    nombre         TEXT    NOT NULL,
    ubigeo_onpe    TEXT    UNIQUE,          -- NULL para TODO / PERU / EXTRANJERO
    FOREIGN KEY (tipo_ambito_id) REFERENCES tipos_ambito(id),
    FOREIGN KEY (parent_id)      REFERENCES ambitos_geograficos(id)
);

CREATE INDEX idx_ag_tipo   ON ambitos_geograficos(tipo_ambito_id);
CREATE INDEX idx_ag_parent ON ambitos_geograficos(parent_id);
CREATE INDEX idx_ag_nombre ON ambitos_geograficos(nombre);

-- =============================================================================
-- AGRUPACIONES POLÍTICAS
-- =============================================================================
-- Incluye entradas especiales como "VOTOS NULOS" y "VOTOS EN BLANCO",
-- que no tienen candidatos asociados en la tabla candidatos.

CREATE TABLE agrupaciones_politicas (
    id          INTEGER PRIMARY KEY,
    codigo_onpe TEXT    NOT NULL UNIQUE,
    nombre      TEXT    NOT NULL UNIQUE
);

CREATE INDEX idx_ap_nombre ON agrupaciones_politicas(nombre);

-- =============================================================================
-- CANDIDATOS
-- =============================================================================
-- Las agrupaciones especiales (votos nulos / en blanco) no tienen candidatos,
-- por lo que esta tabla solo contendrá filas para partidos con fórmula real.
--
-- "dni" es NULL para candidatos sin DNI registrado en la fuente.
-- El UNIQUE (agrupacion_politica_id, dni) funciona correctamente con NULLs
-- en SQLite: cada NULL se considera distinto, no genera conflicto de unicidad.

CREATE TABLE candidatos (
    id                     INTEGER PRIMARY KEY,
    agrupacion_politica_id INTEGER NOT NULL,
    dni                    TEXT    NOT NULL,
    nombre                 TEXT    NOT NULL,
    FOREIGN KEY (agrupacion_politica_id) REFERENCES agrupaciones_politicas(id),
    UNIQUE (agrupacion_politica_id, dni)
);

CREATE INDEX idx_cand_agrupacion ON candidatos(agrupacion_politica_id);
CREATE INDEX idx_cand_nombre     ON candidatos(nombre);

-- =============================================================================
-- RESULTADOS ELECTORALES
-- =============================================================================
-- "porcentaje_votos_validos" puede ser NULL:
--   la fuente omite este valor para algunas agrupaciones especiales
--   (votos nulos / en blanco).
--
-- Los porcentajes se almacenan como REAL con 2 decimales de precisión efectiva.
-- SQLite no puede garantizar decimales exactos en REAL (IEEE 754);
-- el redondeo se realiza en la capa de presentación/consulta:
--
--       SELECT ROUND(porcentaje_votos_validos, 2) ...
--
-- BUG CORREGIDO: CHECK sobre columna nullable debe contemplar el caso IS NULL.
--   Versión anterior:  CHECK (porcentaje_votos_validos >= 0 AND ... <= 100)
--   → Esto ya funcionaba en SQLite porque CHECK(NULL) = TRUE,
--     pero se documenta explícitamente para evitar confusión.

CREATE TABLE resultados (
    id                         INTEGER PRIMARY KEY,
    ambito_geografico_id       INTEGER NOT NULL,
    agrupacion_politica_id     INTEGER NOT NULL,
    total_votos_validos        INTEGER NOT NULL CHECK (total_votos_validos        >= 0),
    porcentaje_votos_validos   REAL             CHECK (porcentaje_votos_validos   IS NULL
                                                    OR (porcentaje_votos_validos  >= 0
                                                    AND porcentaje_votos_validos  <= 100)),
    porcentaje_votos_emitidos  REAL    NOT NULL CHECK (porcentaje_votos_emitidos  >= 0
                                                   AND porcentaje_votos_emitidos  <= 100),
    FOREIGN KEY (ambito_geografico_id)   REFERENCES ambitos_geograficos(id),
    FOREIGN KEY (agrupacion_politica_id) REFERENCES agrupaciones_politicas(id),
    UNIQUE (ambito_geografico_id, agrupacion_politica_id)
);

CREATE INDEX idx_res_ambito     ON resultados(ambito_geografico_id);
CREATE INDEX idx_res_agrupacion ON resultados(agrupacion_politica_id);

-- Índice compuesto para rankings por ámbito:
--   SELECT ... WHERE ambito_geografico_id = ? ORDER BY total_votos_validos DESC
CREATE INDEX idx_res_ambito_votos
    ON resultados(ambito_geografico_id, total_votos_validos DESC);

-- =============================================================================
-- RESÚMENES TOTALES
-- =============================================================================

CREATE TABLE resumenes_totales (
    id                     INTEGER PRIMARY KEY,
    ambito_geografico_id   INTEGER NOT NULL,
    contabilizadas         INTEGER NOT NULL CHECK (contabilizadas        >= 0),
    total_actas            INTEGER NOT NULL CHECK (total_actas            >= 0),
    participacion_ciudadana REAL   NOT NULL CHECK (participacion_ciudadana >= 0
                                               AND participacion_ciudadana <= 100),
    total_votos_emitidos   INTEGER NOT NULL CHECK (total_votos_emitidos   >= 0),
    total_votos_validos    INTEGER NOT NULL CHECK (total_votos_validos    >= 0),

    mesas_instaladas       INTEGER          CHECK (mesas_instaladas    IS NULL OR mesas_instaladas    >= 0),
    mesas_no_instaladas    INTEGER          CHECK (mesas_no_instaladas IS NULL OR mesas_no_instaladas >= 0),
    mesas_pendientes       INTEGER          CHECK (mesas_pendientes    IS NULL OR mesas_pendientes    >= 0),

    -- Consistencia: actas contabilizadas no puede superar el total
    CHECK (contabilizadas <= total_actas),

    FOREIGN KEY (ambito_geografico_id) REFERENCES ambitos_geograficos(id),
    UNIQUE (ambito_geografico_id)
);

CREATE INDEX idx_res_tot_ambito ON resumenes_totales(ambito_geografico_id);

-- =============================================================================
-- METADATOS DEL PROYECTO
-- =============================================================================

CREATE TABLE metadata (
    clave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);

INSERT INTO metadata (clave, valor) VALUES
    ('nombre_del_autor',  'Andres Garro Doroteo'),
    ('url_del_autor',     'https://www.linkedin.com/in/andres-garro-doroteo/'),
    ('descripcion',       'Resultados electorales presidenciales · Primera vuelta 2026 · 100% de actas contabilizadas'),
    ('fuente_de_datos',   'https://resultadoelectoral.onpe.gob.pe/'),
    ('version',           '1.1.0'),
    ('fecha_creacion',    '26/05/2026');

-- =============================================================================
-- COMANDOS DE MANTENIMIENTO (ejecutar tras la carga masiva)
-- =============================================================================
--
--   PRAGMA optimize;   → actualiza estadísticas internas del planificador
--   ANALYZE;           → recopila estadísticas para el optimizador de queries
--   VACUUM;            → compacta el archivo y elimina páginas libres
--
-- =============================================================================