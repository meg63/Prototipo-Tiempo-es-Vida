"""Recomendación personalizada del ECG con Gemini.

Complementa las orientaciones fijas (ecg_orientaciones.py): esas siguen visibles siempre,
incluida la alerta de síntomas, y son el respaldo si Gemini no responde.

Datos enviados a Gemini: puntajes del modelo ECG, edad, sexo y el perfil cardiovascular
(etiquetas legibles). NUNCA se envían nombre, correo, código de participante ni el
archivo del ECG. Los síntomas no se envían: de ellos se ocupa la alerta fija del 123.
"""

from __future__ import annotations

import json
import logging

from django.conf import settings
from django.utils import timezone
from pydantic import BaseModel, Field

from api.models import PerfilCardiovascular

logger = logging.getLogger(__name__)

TIMEOUT_MS = 30_000

CONDICIONES_LEGIBLES = {
    "hipertension": "Hipertensión",
    "diabetes": "Diabetes",
    "colesterol_trigliceridos_altos": "Colesterol o triglicéridos altos",
    "enfermedad_cardiaca_infarto_previo": "Enfermedad del corazón o infarto previo",
    "ninguna": "Ninguna",
}

INSTRUCCIONES = """\
Usted redacta orientaciones preventivas para CuidaCor, una app piloto de bienestar
cardiovascular en Colombia. Recibe el resultado de un modelo experimental de IA que leyó
un ECG de 12 derivaciones (superclases de PTB-XL) y el perfil que reportó el participante.

Reglas obligatorias:
- Escriba en español de Colombia, trato de "usted", lenguaje sencillo, sin tecnicismos.
- No diagnostique. El modelo es experimental y no está calibrado: hable de "patrones que
  el modelo marcó" o "este resultado", nunca afirme que la persona tiene una enfermedad.
- No mencione medicamentos, dosis, suplementos ni tratamientos específicos.
- No indique niveles de urgencia ni plazos; la app ya muestra aparte qué hacer ante
  síntomas de alarma (llamar al 123).
- Si alguna superclase distinta de NORM está marcada, una recomendación debe invitar a
  revisar este resultado con un profesional de salud.
- Las demás recomendaciones deben ser hábitos concretos y alcanzables que conecten el
  resultado con lo que la persona reportó (tabaco, presión, sal, actividad, sueño,
  estrés, alcohol...). Mencione el dato del perfil que motiva cada una.
- Si la persona tiene más de 60 años, enfermedad del corazón o infarto previo,
  insuficiencia cardíaca, enfermedad renal o embarazo: no dé metas numéricas de
  ejercicio, líquidos ni sueño; pida seguir las indicaciones de su equipo médico.
- Si un dato del perfil falta, no lo suponga.
- Sea breve: resumen de 2 frases como máximo; cada recomendación con un título corto y
  un texto de 1 a 2 frases.
"""


class RecomendacionItem(BaseModel):
    titulo: str = Field(description="Título corto, en imperativo, máximo 8 palabras.")
    texto: str = Field(description="Una o dos frases concretas y personalizadas.")


class RecomendacionIA(BaseModel):
    resumen: str = Field(description="Qué significa este resultado para la persona, en 1 o 2 frases.")
    recomendaciones: list[RecomendacionItem] = Field(description="Entre 2 y 4 recomendaciones.")


class ErrorRecomendacionIA(Exception):
    def __init__(self, mensaje):
        super().__init__(mensaje)
        self.mensaje = mensaje


def disponible() -> bool:
    return bool(settings.GEMINI_API_KEY)


def _etiqueta(perfil, campo):
    valor = getattr(perfil, campo)
    if valor in (None, ""):
        return None
    return getattr(perfil, f"get_{campo}_display")()


def construir_contexto(caso) -> dict:
    """Datos que se envían a Gemini. Sin identificadores personales."""
    paciente = caso.paciente
    contexto = {
        "resultado_ecg": [
            {
                "superclase": fila["superclase"],
                "nombre": fila["nombre_orientacion"],
                "puntaje_0_100": round((fila["probabilidad"] or 0) * 100),
                "linea_de_alerta_0_100": None if fila["umbral"] is None else round(fila["umbral"] * 100),
                "marcada": fila["activada"],
            }
            for fila in caso.obtener_resultados_por_superclase()
        ],
        "edad": paciente.edad,
        "sexo": paciente.get_sexo_display() if paciente.sexo else None,
        "perfil": None,
    }

    perfil = PerfilCardiovascular.objects.filter(paciente=paciente).first()
    if perfil:
        contexto["perfil"] = {
            "imc": float(perfil.imc) if perfil.imc is not None else None,
            "presion_arterial_reportada": perfil.presion_arterial or None,
            "condiciones_diagnosticadas": [
                CONDICIONES_LEGIBLES.get(c, c) for c in perfil.condiciones_diagnosticadas or []
            ],
            "toma_medicamentos": _etiqueta(perfil, "toma_medicamentos"),
            "antecedentes_familiares_cardiovasculares": _etiqueta(perfil, "antecedentes_familiares"),
            "frutas_verduras_porciones_dia": _etiqueta(perfil, "frutas_verduras_dia"),
            "sal_o_procesados": _etiqueta(perfil, "sal_procesados"),
            "bebidas_azucaradas": _etiqueta(perfil, "bebidas_azucaradas"),
            "actividad_minutos_semana": _etiqueta(perfil, "actividad_min_semana"),
            "horas_sentado_dia": _etiqueta(perfil, "horas_sentado"),
            "horas_sueno_promedio": _etiqueta(perfil, "horas_sueno_promedio"),
            "estres_ultimas_dos_semanas": _etiqueta(perfil, "estres_dos_semanas"),
            "tabaquismo": _etiqueta(perfil, "tabaquismo"),
            "quiere_dejar_de_fumar": perfil.quiere_dejar_fumar,
            "alcohol_veces_semana": _etiqueta(perfil, "alcohol_semana"),
            "insuficiencia_cardiaca": perfil.insuficiencia_cardiaca,
            "enfermedad_renal": perfil.enfermedad_renal,
            "embarazo": perfil.embarazo,
        }
    return contexto


def _llamar_gemini(contexto: dict) -> RecomendacionIA:
    from google import genai
    from google.genai import errors, types

    cliente = genai.Client(
        api_key=settings.GEMINI_API_KEY,
        http_options=types.HttpOptions(
            timeout=TIMEOUT_MS, retry_options=types.HttpRetryOptions(attempts=2)
        ),
    )
    try:
        respuesta = cliente.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=(
                "Datos del participante y del resultado (JSON):\n"
                + json.dumps(contexto, ensure_ascii=False, indent=2)
            ),
            config=types.GenerateContentConfig(
                system_instruction=INSTRUCCIONES,
                temperature=0.4,
                response_mime_type="application/json",
                response_schema=RecomendacionIA,
            ),
        )
    except errors.APIError as exc:
        logger.warning("Gemini respondió con error %s: %s", exc.code, exc.message)
        raise ErrorRecomendacionIA("El servicio de IA no respondió correctamente.") from exc
    except Exception as exc:  # red caída, timeout, etc.
        logger.warning("No fue posible contactar a Gemini: %s", exc)
        raise ErrorRecomendacionIA("No fue posible contactar el servicio de IA.") from exc

    if not isinstance(respuesta.parsed, RecomendacionIA):
        raise ErrorRecomendacionIA("La IA devolvió una respuesta incompleta.")
    return respuesta.parsed


def generar_y_guardar(caso):
    """Pide la recomendación a Gemini y la guarda en el caso. Lanza ErrorRecomendacionIA."""
    resultado = _llamar_gemini(construir_contexto(caso))
    recomendaciones = [r.model_dump() for r in resultado.recomendaciones if r.titulo and r.texto][:4]
    if not resultado.resumen or not recomendaciones:
        raise ErrorRecomendacionIA("La IA devolvió una respuesta incompleta.")

    caso.recomendacion_ia = {"resumen": resultado.resumen, "recomendaciones": recomendaciones}
    caso.recomendacion_ia_modelo = settings.GEMINI_MODEL
    caso.recomendacion_ia_generada_en = timezone.now()
    caso.save(update_fields=["recomendacion_ia", "recomendacion_ia_modelo", "recomendacion_ia_generada_en"])
    return caso


def serializar(caso) -> dict:
    return {
        "recomendacion": caso.recomendacion_ia or None,
        "modelo": caso.recomendacion_ia_modelo or None,
        "generada_en": caso.recomendacion_ia_generada_en,
    }
