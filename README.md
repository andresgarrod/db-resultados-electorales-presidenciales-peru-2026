# Base de Datos de Resultados Electorales Presidenciales Perú 2026

Base de datos relacional en SQLite 3 con resultados electorales presidenciales del Perú 2026 al 100%, construida a partir de información pública oficial de la ONPE.

El proyecto fue desarrollado con un enfoque orientado a análisis, integridad de datos y automatización de procesamiento masivo de información electoral.

---

# Objetivo

Proporcionar una base de datos estructurada y reutilizable para:

- análisis electoral,
- visualización de datos,
- dashboards,
- periodismo de datos,
- investigación,
- y proyectos de ciencia de datos.

---

# Desafíos abordados

Durante el desarrollo fue necesario resolver problemas relacionados con:

- modelado relacional de estructuras geográficas,
- procesamiento masivo de datos,
- automatización ETL,
- normalización de ubigeos,
- validación de integridad referencial,
- manejo de votos válidos, nulos y blancos,
- y optimización para consultas analíticas.

---

# Tecnologías utilizadas

## Python

Utilizado para:

- transformación y limpieza de datos,
- validaciones,
- automatización ETL,
- carga masiva,
- generación de SQL,
- y control de errores.

---

## JavaScript (Node.js)

Utilizado durante la etapa de extracción para:

- automatizar requests,
- consumir endpoints web,
- recorrer jerarquías geográficas,
- y generar datasets iniciales.

---

## SQLite 3

Utilizado como motor principal para:

- almacenamiento estructurado,
- relaciones mediante foreign keys,
- consultas analíticas,
- y consolidación final de la información.

---

## SQL

Utilizado para:

- modelado relacional,
- constraints,
- índices,
- validaciones,
- y optimización de consultas.

---

## JSON / NDJSON

Utilizados como formato intermedio para:

- almacenamiento temporal,
- separación de etapas del pipeline,
- debugging,
- y procesamiento eficiente de información.

---

## dbdiagram.io

Utilizado para diseñar y documentar visualmente el modelo relacional.

---

# Fuente de datos

Los datos fueron obtenidos a partir de información pública oficial publicada por la:

- Oficina Nacional de Procesos Electorales (ONPE)

Correspondientes a resultados presidenciales procesados al 100%.

---

# Sobre el código de extracción

El código completo de extracción no se encuentra publicado íntegramente.

Parte del proceso involucró interacción con endpoints no documentados del portal:

- resultadoselectorales.onpe.gob.pe

La decisión de no publicar completamente esa etapa busca evitar abuso automatizado y consumo indebido de servicios públicos.

El objetivo del repositorio es compartir principalmente:

- la base de datos final,
- el esquema SQL,
- y la documentación del modelo relacional.

---

# Contenido del repositorio

```txt
.
├── database/
│   └── resultados_electorales_presidenciales_peru_2026_onpe_100.db
│
├── sql/
│   └── schema.sql
│
├── docs/
│   └── modelo_relacional_resultados_2026.png
│
└── README.md
```

---

# Modelo relacional

![Modelo relacional](./docs/modelo_relacional_resultados_2026.png)

---

# Características

- Modelo relacional normalizado
- Integridad referencial
- Optimización orientada a lectura y análisis
- Estructura jerárquica geográfica
- Carga masiva controlada
- Índices para mejora de rendimiento

---

# Uso

Compatible con herramientas como:

- DB Browser for SQLite
- DBeaver
- SQLiteStudio
- Python sqlite3

---

# Ejemplo de consulta

```sql
SELECT
    departamento,
    SUM(total_votos) AS votos_totales
FROM resultados
GROUP BY departamento
ORDER BY votos_totales DESC;
```

---

# Licencia

Este proyecto se distribuye bajo la licencia Creative Commons Attribution-NonCommercial 4.0 International (CC BY-NC 4.0).

Los datos originales pertenecen a la ONPE.
