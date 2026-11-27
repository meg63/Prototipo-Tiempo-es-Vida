"""Orientaciones para el participante según el resultado del modelo ECG.

Textos generales y no diagnósticos, separados del banco oficial de 30 recomendaciones
(recommendations_data.py), que solo cubre hábitos. Están PENDIENTES DE VALIDACIÓN por
el equipo clínico: no definen urgencia ni prioridad (prioridad_ia sigue sin regla) y
solo dicen qué hacer con el resultado.

Selección:
- Superclases distintas de NORM marcadas -> una orientación por cada una + compartir
  el resultado con un profesional.
- Solo NORM marcada -> refuerzo de controles y hábitos.
- Ninguna marcada -> resultado no concluyente.
- Siempre, al final -> qué hacer ante síntomas de alarma.
"""

ESTADO_VALIDACION = "pendiente_validacion_clinica"

ORIENTACIONES_SUPERCLASE = {
    "MI": {
        "titulo": "Pida una valoración médica",
        "texto": (
            "El modelo marcó un patrón que se asocia a infarto. Solo un médico puede "
            "confirmarlo o descartarlo con su historia clínica y otros exámenes. "
            "Solicite una cita y lleve este resultado."
        ),
    },
    "STTC": {
        "titulo": "Consulte para interpretar los cambios ST/T",
        "texto": (
            "Los cambios en el segmento ST y la onda T pueden tener muchas causas, desde "
            "algunas sin importancia hasta otras que necesitan atención. Un médico debe "
            "interpretarlos junto con sus síntomas y antecedentes."
        ),
    },
    "CD": {
        "titulo": "Consulte por la alteración en la conducción",
        "texto": (
            "El modelo marcó una posible alteración en cómo viaja el impulso eléctrico del "
            "corazón. Su importancia varía de una persona a otra; un médico debe valorarla, "
            "en especial si ha sentido mareo, palpitaciones o desmayos."
        ),
    },
    "HYP": {
        "titulo": "Controle su presión arterial",
        "texto": (
            "Los patrones de hipertrofia se relacionan con frecuencia con la presión arterial "
            "alta. Consulte a su médico, mídase la presión en sus controles y siga las "
            "recomendaciones de alimentación con menos sal y de actividad física de la app."
        ),
    },
}

ORIENTACION_CONSULTA = {
    "codigo": "ECG-CONSULTA",
    "titulo": "Comparta este resultado con un profesional de salud",
    "texto": (
        "Lleve el código del caso y esta pantalla a su próxima cita. El profesional lo "
        "interpretará junto con su historia y, si hace falta, pedirá otros exámenes."
    ),
}

ORIENTACION_NORMAL = {
    "codigo": "ECG-NORM",
    "titulo": "Mantenga sus controles y hábitos",
    "texto": (
        "Que el modelo no marque alteraciones no reemplaza sus controles médicos. Siga con "
        "sus citas de rutina y con el registro diario de hábitos para recibir "
        "recomendaciones personalizadas."
    ),
}

ORIENTACION_NO_CONCLUYENTE = {
    "codigo": "ECG-NO-CONCLUYENTE",
    "titulo": "Resultado no concluyente",
    "texto": (
        "El modelo no se inclinó por ninguna categoría, así que este puntaje no permite "
        "sacar conclusiones. Si necesita una lectura del ECG, pídala a un profesional de salud."
    ),
}

ORIENTACION_SINTOMAS = {
    "codigo": "ECG-SINTOMAS",
    "tipo": "alerta",
    "titulo": "Si tiene síntomas, no espere",
    "texto": (
        "Si siente dolor o presión en el pecho, falta de aire repentina, palpitaciones "
        "fuertes o desmayo, llame al 123 o acuda a urgencias, sin importar este resultado."
    ),
}


def _item(base, *, tipo="orientacion", superclase=None):
    return {
        "codigo": base["codigo"],
        "tipo": base.get("tipo", tipo),
        "superclase": superclase,
        "titulo": base["titulo"],
        "texto": base["texto"],
        "estado_validacion": ESTADO_VALIDACION,
    }


def orientaciones_para(etiquetas):
    """Lista ordenada de orientaciones para las superclases que marcó el modelo."""
    marcadas = set(etiquetas or [])
    alteraciones = [c for c in ORIENTACIONES_SUPERCLASE if c in marcadas]

    if alteraciones:
        items = [
            _item({"codigo": f"ECG-{c}", **ORIENTACIONES_SUPERCLASE[c]}, superclase=c)
            for c in alteraciones
        ]
        items.append(_item(ORIENTACION_CONSULTA))
    elif "NORM" in marcadas:
        items = [_item(ORIENTACION_NORMAL, superclase="NORM")]
    else:
        items = [_item(ORIENTACION_NO_CONCLUYENTE)]

    items.append(_item(ORIENTACION_SINTOMAS))
    return items
