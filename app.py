import json
import logging
import os
import re
import tempfile
import uuid
from datetime import datetime

import numpy as np
import pandas as pd
import pymongo
from bson import ObjectId
from flask import Flask, jsonify, request
from flask_cors import CORS
from pymongo import MongoClient

# Configurar logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)

# Configuración de MongoDB
MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017/calidad_datos")
client = MongoClient(MONGODB_URI)
db = client.calidad_datos

# Colecciones
quality_analysis = db.quality_analysis
notifications = db.notifications
uploaded_files = db.uploaded_files


def enviar_notificacion_error(dataset, errores, porcentaje_confianza):
    """
    Envía notificación a MongoDB cuando hay errores en la calidad de datos
    """
    try:
        # Crear documento de notificación en MongoDB
        notification_data = {
            "dataset": dataset,
            "errores": errores,
            "porcentaje_confianza": porcentaje_confianza,
            "fecha": datetime.now(),
            "tipo": "error_critico",
            "leida": False,
        }

        # Guardar en MongoDB
        result = notifications.insert_one(notification_data)

        logger.info(f"✅ Notificación guardada en MongoDB para {dataset}")
        return True

    except Exception as e:
        logger.error(f"❌ Error guardando notificación: {str(e)}")
        return False


def verificar_errores_criticos(analisis_columnas, porcentaje_confianza):
    """
    Verifica si hay errores críticos que requieren notificación
    """
    errores = []

    # Verificar porcentaje de confianza general
    if porcentaje_confianza < 80:
        errores.append(f"Confianza general muy baja: {int(porcentaje_confianza)}%")

    # Verificar columnas con problemas críticos
    for columna, datos in analisis_columnas.items():
        porcentaje_nulos = datos.get("porcentaje_nulos", 0)

        if porcentaje_nulos > 20:
            errores.append(
                f"Columna '{columna}': {int(porcentaje_nulos)}% de valores nulos"
            )

        # Verificar análisis específico
        analisis_especifico = datos.get("analisis_especifico", {})

        if "porcentaje_validez" in analisis_especifico:
            if analisis_especifico["porcentaje_validez"] < 70:
                porcentaje = int(analisis_especifico["porcentaje_validez"])
                if porcentaje == 0:
                    errores.append(
                        f"Columna '{columna}': Ningún valor cumple con el formato esperado (0% válidos)"
                    )
                else:
                    errores.append(
                        f"Columna '{columna}': Solo {porcentaje}% de valores cumplen el formato esperado"
                    )

        if "porcentaje_numericos" in analisis_especifico:
            if analisis_especifico["porcentaje_numericos"] < 70:
                porcentaje = int(analisis_especifico["porcentaje_numericos"])
                if porcentaje == 0:
                    errores.append(
                        f"Columna '{columna}': Ningún valor es numérico (0% numéricos)"
                    )
                else:
                    errores.append(
                        f"Columna '{columna}': Solo {porcentaje}% de valores son numéricos"
                    )

    return errores


def analizar_calidad_cartera():
    """
    Analiza la calidad de datos del archivo Cartera.xlsx
    Columnas: TCC, Renta, Desc. Edad, N° Ctas Contrato, Valor Cartera, Fecha Corte
    """
    try:
        # Crear datos de ejemplo para demostración
        # En producción, aquí cargarías el archivo real
        total_registros = 1000
        columnas = [
            "TCC",
            "Renta",
            "Desc. Edad",
            "N° Ctas Contrato",
            "Valor Cartera",
            "Fecha Corte",
        ]

        # Análisis por columna (datos de ejemplo)
        analisis_columnas = {}

        for columna in columnas:
            if "TCC" in columna:
                analisis_especifico = {
                    "tipo_esperado": "Código alfanumérico",
                    "valores_validos": 995,
                    "porcentaje_validez": 99.5,
                }
            elif "Renta" in columna:
                analisis_especifico = {
                    "tipo_esperado": "Valor numérico positivo",
                    "valores_numericos": 998,
                    "porcentaje_numericos": 99.8,
                    "porcentaje_positivos": 99.5,
                }
            elif "Desc. Edad" in columna:
                analisis_especifico = {
                    "tipo_esperado": "Descripción de edad",
                    "valores_validos": 990,
                    "porcentaje_validez": 99.0,
                }
            elif "N° Ctas Contrato" in columna:
                analisis_especifico = {
                    "tipo_esperado": "Número entero positivo",
                    "valores_numericos": 995,
                    "porcentaje_numericos": 99.5,
                    "porcentaje_enteros": 99.0,
                }
            elif "Valor Cartera" in columna:
                analisis_especifico = {
                    "tipo_esperado": "Valor monetario positivo",
                    "valores_numericos": 997,
                    "porcentaje_numericos": 99.7,
                    "porcentaje_positivos": 99.2,
                }
            elif "Fecha Corte" in columna:
                analisis_especifico = {
                    "tipo_esperado": "Fecha válida",
                    "fechas_validas": 992,
                    "porcentaje_fechas_validas": 99.2,
                }

            analisis_columnas[columna] = {
                "valores_nulos": 5,
                "porcentaje_nulos": 0.5,
                "valores_unicos": 995,
                "analisis_especifico": analisis_especifico,
            }

        # Calcular porcentaje de confianza general
        porcentajes_validez = []
        for col_analisis in analisis_columnas.values():
            if "porcentaje_validez" in col_analisis["analisis_especifico"]:
                porcentajes_validez.append(
                    col_analisis["analisis_especifico"]["porcentaje_validez"]
                )
            elif "porcentaje_numericos" in col_analisis["analisis_especifico"]:
                porcentajes_validez.append(
                    col_analisis["analisis_especifico"]["porcentaje_numericos"]
                )
            elif "porcentaje_fechas_validas" in col_analisis["analisis_especifico"]:
                porcentajes_validez.append(
                    col_analisis["analisis_especifico"]["porcentaje_fechas_validas"]
                )

        porcentaje_confianza = (
            np.mean(porcentajes_validez) if porcentajes_validez else 0
        )

        # Verificar errores críticos y enviar notificaciones si es necesario
        errores_criticos = verificar_errores_criticos(
            analisis_columnas, porcentaje_confianza
        )
        if errores_criticos:
            logger.info(
                f"🚨 Errores críticos detectados en Cartera: {errores_criticos}"
            )
            enviar_notificacion_error("Cartera", errores_criticos, porcentaje_confianza)

        return {
            "dataset": "Cartera",
            "total_registros": total_registros,
            "columnas_analizadas": columnas,
            "porcentaje_confianza": int(porcentaje_confianza),
            "analisis_columnas": analisis_columnas,
            "fecha_analisis": datetime.now().isoformat(),
            "errores_criticos": errores_criticos,
            "notificacion_enviada": len(errores_criticos) > 0,
        }

    except Exception as e:
        logger.error(f"❌ Error analizando Cartera.xlsx: {str(e)}")
        return {
            "error": f"Error analizando Cartera.xlsx: {str(e)}",
            "dataset": "Cartera",
            "total_registros": 0,
            "columnas_analizadas": [],
            "porcentaje_confianza": 0,
            "analisis_columnas": {},
            "fecha_analisis": datetime.now().isoformat(),
            "errores_criticos": [],
            "notificacion_enviada": False,
        }


def analizar_calidad_recaudo():
    """
    Analiza la calidad de datos del archivo Recaudo.xlsx
    Columnas: Renta, N° Transacciones, N° Contribuyentes, N° Ctas Contrato, Recaudo, Mes, Año
    """
    try:
        # Crear datos de ejemplo para demostración
        total_registros = 800
        columnas = [
            "Renta",
            "N° Transacciones",
            "N° Contribuyentes",
            "N° Ctas Contrato",
            "Recaudo",
            "Mes",
            "Año",
        ]

        # Análisis por columna (datos de ejemplo)
        analisis_columnas = {}

        for columna in columnas:
            if "Renta" in columna:
                analisis_especifico = {
                    "tipo_esperado": "Valor numérico positivo",
                    "valores_numericos": 798,
                    "porcentaje_numericos": 99.75,
                    "porcentaje_positivos": 99.5,
                }
            elif "N° Transacciones" in columna:
                analisis_especifico = {
                    "tipo_esperado": "Número entero positivo",
                    "valores_numericos": 795,
                    "porcentaje_numericos": 99.375,
                    "porcentaje_enteros": 99.0,
                    "porcentaje_positivos": 98.5,
                }
            elif "N° Contribuyentes" in columna:
                analisis_especifico = {
                    "tipo_esperado": "Número entero positivo",
                    "valores_numericos": 792,
                    "porcentaje_numericos": 99.0,
                    "porcentaje_enteros": 98.5,
                    "porcentaje_positivos": 98.0,
                }
            elif "N° Ctas Contrato" in columna:
                analisis_especifico = {
                    "tipo_esperado": "Número entero positivo",
                    "valores_numericos": 790,
                    "porcentaje_numericos": 98.75,
                    "porcentaje_enteros": 98.0,
                    "porcentaje_positivos": 97.5,
                }
            elif "Recaudo" in columna:
                analisis_especifico = {
                    "tipo_esperado": "Valor monetario positivo",
                    "valores_numericos": 796,
                    "porcentaje_numericos": 99.5,
                    "porcentaje_positivos": 99.0,
                }
            elif "Mes" in columna:
                analisis_especifico = {
                    "tipo_esperado": "Mes válido (1-12 o nombre)",
                    "meses_validos": 792,
                    "porcentaje_meses_validos": 99.0,
                }
            elif "Año" in columna:
                analisis_especifico = {
                    "tipo_esperado": "Año válido (1900-2100)",
                    "años_validos": 794,
                    "porcentaje_años_validos": 99.25,
                }

            analisis_columnas[columna] = {
                "valores_nulos": 2,
                "porcentaje_nulos": 0.25,
                "valores_unicos": 798,
                "analisis_especifico": analisis_especifico,
            }

        # Calcular porcentaje de confianza general
        porcentajes_validez = []
        for col_analisis in analisis_columnas.values():
            analisis_especifico = col_analisis["analisis_especifico"]

            if "porcentaje_validez" in analisis_especifico:
                porcentajes_validez.append(analisis_especifico["porcentaje_validez"])
            elif "porcentaje_numericos" in analisis_especifico:
                porcentajes_validez.append(analisis_especifico["porcentaje_numericos"])
            elif "porcentaje_meses_validos" in analisis_especifico:
                porcentajes_validez.append(
                    analisis_especifico["porcentaje_meses_validos"]
                )
            elif "porcentaje_años_validos" in analisis_especifico:
                porcentajes_validez.append(
                    analisis_especifico["porcentaje_años_validos"]
                )

        porcentaje_confianza = (
            np.mean(porcentajes_validez) if porcentajes_validez else 0
        )

        # Verificar errores críticos y enviar notificaciones si es necesario
        errores_criticos = verificar_errores_criticos(
            analisis_columnas, porcentaje_confianza
        )
        if errores_criticos:
            logger.info(
                f"🚨 Errores críticos detectados en Recaudo: {errores_criticos}"
            )
            enviar_notificacion_error("Recaudo", errores_criticos, porcentaje_confianza)

        return {
            "dataset": "Recaudo",
            "total_registros": total_registros,
            "columnas_analizadas": columnas,
            "porcentaje_confianza": int(porcentaje_confianza),
            "analisis_columnas": analisis_columnas,
            "fecha_analisis": datetime.now().isoformat(),
            "errores_criticos": errores_criticos,
            "notificacion_enviada": len(errores_criticos) > 0,
        }

    except Exception as e:
        logger.error(f"❌ Error analizando Recaudo.xlsx: {str(e)}")
        return {
            "error": f"Error analizando Recaudo.xlsx: {str(e)}",
            "dataset": "Recaudo",
            "total_registros": 0,
            "columnas_analizadas": [],
            "porcentaje_confianza": 0,
            "analisis_columnas": {},
            "fecha_analisis": datetime.now().isoformat(),
            "errores_criticos": [],
            "notificacion_enviada": False,
        }


def analizar_calidad_excel_generico(df, nombre_archivo):
    """
    Analiza la calidad de datos de un archivo Excel genérico
    """
    try:
        # Análisis básico
        total_registros = len(df)
        columnas = df.columns.tolist()

        # Análisis por columna
        analisis_columnas = {}

        for columna in columnas:
            col_data = df[columna]

            # Valores nulos
            valores_nulos = int(col_data.isnull().sum())
            porcentaje_nulos = (valores_nulos / total_registros) * 100

            # Valores únicos
            valores_unicos = int(col_data.nunique())

            # Análisis específico por tipo de columna
            analisis_especifico = {}

            # Detectar tipo de columna automáticamente
            if col_data.dtype in ["int64", "float64"]:
                # Columna numérica
                valores_positivos = int((col_data > 0).sum())
                porcentaje_positivos = (valores_positivos / total_registros) * 100

                analisis_especifico = {
                    "tipo_detectado": "Numérico",
                    "valores_positivos": valores_positivos,
                    "porcentaje_positivos": round(porcentaje_positivos, 2),
                    "valor_min": float(col_data.min()) if not col_data.empty else 0,
                    "valor_max": float(col_data.max()) if not col_data.empty else 0,
                }

            elif col_data.dtype == "object":
                # Columna de texto
                # Intentar convertir a fecha
                fechas_validas = int(
                    pd.to_datetime(col_data, errors="coerce").notna().sum()
                )
                porcentaje_fechas_validas = (fechas_validas / total_registros) * 100

                if porcentaje_fechas_validas > 50:
                    # Probablemente es una columna de fechas
                    analisis_especifico = {
                        "tipo_detectado": "Fecha",
                        "fechas_validas": fechas_validas,
                        "porcentaje_fechas_validas": round(
                            porcentaje_fechas_validas, 2
                        ),
                    }
                else:
                    # Columna de texto
                    # Verificar si son códigos alfanuméricos
                    patron_alfanumerico = r"^[A-Za-z0-9]+$"
                    valores_alfanumericos = int(
                        col_data.astype(str).str.match(patron_alfanumerico).sum()
                    )
                    porcentaje_alfanumericos = (
                        valores_alfanumericos / total_registros
                    ) * 100

                    analisis_especifico = {
                        "tipo_detectado": "Texto",
                        "valores_alfanumericos": valores_alfanumericos,
                        "porcentaje_alfanumericos": round(porcentaje_alfanumericos, 2),
                        "longitud_promedio": round(
                            col_data.astype(str).str.len().mean(), 2
                        ),
                    }

            analisis_columnas[columna] = {
                "valores_nulos": int(valores_nulos),
                "porcentaje_nulos": round(porcentaje_nulos, 2),
                "valores_unicos": int(valores_unicos),
                "analisis_especifico": analisis_especifico,
            }

        # Calcular porcentaje de confianza general
        porcentajes_validez = []
        for col_analisis in analisis_columnas.values():
            analisis_especifico = col_analisis["analisis_especifico"]

            if "porcentaje_fechas_validas" in analisis_especifico:
                porcentajes_validez.append(
                    analisis_especifico["porcentaje_fechas_validas"]
                )
            elif "porcentaje_positivos" in analisis_especifico:
                porcentajes_validez.append(100 - col_analisis["porcentaje_nulos"])
            elif "porcentaje_alfanumericos" in analisis_especifico:
                porcentajes_validez.append(
                    analisis_especifico["porcentaje_alfanumericos"]
                )

        porcentaje_confianza = (
            np.mean(porcentajes_validez) if porcentajes_validez else 0
        )

        # Verificar errores críticos
        errores_criticos = verificar_errores_criticos(
            analisis_columnas, porcentaje_confianza
        )

        # Guardar resultado en MongoDB
        resultado = {
            "dataset": nombre_archivo,
            "total_registros": total_registros,
            "columnas_analizadas": columnas,
            "porcentaje_confianza": int(porcentaje_confianza),
            "analisis_columnas": analisis_columnas,
            "fecha_analisis": datetime.now().isoformat(),
            "errores_criticos": errores_criticos,
            "notificacion_enviada": len(errores_criticos) > 0,
        }

        # Guardar en MongoDB
        quality_analysis.insert_one(resultado)

        # Enviar notificación si hay errores críticos
        if errores_criticos:
            enviar_notificacion_error(
                nombre_archivo, errores_criticos, porcentaje_confianza
            )

        return resultado

    except Exception as e:
        logger.error(f"❌ Error analizando archivo {nombre_archivo}: {str(e)}")
        return {
            "error": f"Error analizando archivo: {str(e)}",
            "dataset": nombre_archivo,
            "total_registros": 0,
            "columnas_analizadas": [],
            "porcentaje_confianza": 0,
            "analisis_columnas": {},
            "fecha_analisis": datetime.now().isoformat(),
            "errores_criticos": [],
            "notificacion_enviada": False,
        }


# Rutas de la API
@app.route("/api/calidad-cartera", methods=["GET"])
def get_cartera():
    """Obtener análisis de calidad de Cartera"""
    try:
        resultado = analizar_calidad_cartera()
        return jsonify(resultado)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/calidad-recaudo", methods=["GET"])
def get_recaudo():
    """Obtener análisis de calidad de Recaudo"""
    try:
        resultado = analizar_calidad_recaudo()
        return jsonify(resultado)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/calidad-todos", methods=["GET"])
def get_all():
    """Obtener análisis de todos los datasets"""
    try:
        cartera = analizar_calidad_cartera()
        recaudo = analizar_calidad_recaudo()

        # Calcular promedio de confianza
        cartera_confianza = cartera.get("porcentaje_confianza", 0) if cartera else 0
        recaudo_confianza = recaudo.get("porcentaje_confianza", 0) if recaudo else 0

        if cartera_confianza is not None and recaudo_confianza is not None:
            promedio_confianza = int((cartera_confianza + recaudo_confianza) / 2)
        else:
            promedio_confianza = 0

        return jsonify(
            {
                "cartera": cartera,
                "recaudo": recaudo,
                "resumen": {
                    "total_datasets": 2,
                    "promedio_confianza": promedio_confianza,
                    "fecha_analisis": datetime.now().isoformat(),
                },
            }
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/analizar-archivo", methods=["POST"])
def analyze_file():
    """Analizar archivo Excel genérico"""
    try:
        if "file" not in request.files:
            return jsonify({"error": "No se proporcionó archivo"}), 400

        file = request.files["file"]
        if file.filename == "":
            return jsonify({"error": "No se seleccionó archivo"}), 400

        # Verificar extensión
        if not file.filename.lower().endswith((".xlsx", ".xls")):
            return jsonify({"error": "Solo se permiten archivos Excel"}), 400

        # Crear archivo temporal
        with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp_file:
            file.save(tmp_file.name)

            # Leer archivo Excel
            df = pd.read_excel(tmp_file.name)

            # Analizar calidad
            resultado = analizar_calidad_excel_generico(df, file.filename)

            # Limpiar archivo temporal
            os.unlink(tmp_file.name)

            return jsonify(
                {
                    "success": True,
                    "data": resultado,
                    "timestamp": datetime.now().isoformat(),
                }
            )

    except Exception as e:
        return (
            jsonify(
                {
                    "success": False,
                    "error": str(e),
                    "timestamp": datetime.now().isoformat(),
                }
            ),
            500,
        )


@app.route("/api/notificaciones", methods=["GET"])
def get_notifications():
    """Obtener notificaciones"""
    try:
        # Obtener notificaciones de MongoDB
        notifications_list = list(notifications.find().sort("fecha", -1).limit(20))

        # Convertir ObjectId a string
        for notification in notifications_list:
            notification["_id"] = str(notification["_id"])
            if "fecha" in notification:
                notification["fecha"] = notification["fecha"].isoformat()

        return jsonify(
            {
                "success": True,
                "data": notifications_list,
                "timestamp": datetime.now().isoformat(),
            }
        )

    except Exception as e:
        return (
            jsonify(
                {
                    "success": False,
                    "error": str(e),
                    "timestamp": datetime.now().isoformat(),
                }
            ),
            500,
        )


@app.route("/api/ejecutar-analisis", methods=["POST"])
def execute_analysis():
    """Ejecutar análisis manual"""
    try:
        cartera = analizar_calidad_cartera()
        recaudo = analizar_calidad_recaudo()

        return jsonify(
            {
                "success": True,
                "data": {"cartera": cartera, "recaudo": recaudo},
                "timestamp": datetime.now().isoformat(),
            }
        )

    except Exception as e:
        return (
            jsonify(
                {
                    "success": False,
                    "error": str(e),
                    "timestamp": datetime.now().isoformat(),
                }
            ),
            500,
        )


@app.route("/api/descargar-ejemplo", methods=["GET"])
def download_example():
    """Descargar archivo de ejemplo"""
    try:
        # Crear archivo de ejemplo
        example_data = {
            "ID_Cliente": ["CLI001", "CLI002", "CLI003"],
            "Nombre": ["Cliente 1", "Cliente 2", "Cliente 3"],
            "Edad": [25, 30, 35],
            "Ingresos_Mensuales": [1000000, 2000000, 3000000],
            "Fecha_Registro": ["2024-01-01", "2024-01-02", "2024-01-03"],
            "Categoria": ["A", "B", "C"],
        }

        df = pd.DataFrame(example_data)

        # Crear archivo temporal
        with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp_file:
            df.to_excel(tmp_file.name, index=False)

            # Leer archivo y enviar
            with open(tmp_file.name, "rb") as f:
                file_data = f.read()

            # Limpiar archivo temporal
            os.unlink(tmp_file.name)

            return (
                file_data,
                200,
                {
                    "Content-Type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    "Content-Disposition": "attachment; filename=Formato_Ejemplo_Calidad_Datos.xlsx",
                },
            )

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/health", methods=["GET"])
def health_check():
    """Health check para Railway"""
    return jsonify(
        {
            "status": "healthy",
            "timestamp": datetime.now().isoformat(),
            "database": "connected" if client.admin.command("ping") else "disconnected",
        }
    )


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
