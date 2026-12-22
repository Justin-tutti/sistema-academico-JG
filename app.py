import os
from flask import Flask, render_template, request, redirect, url_for
import requests

app = Flask(__name__)

TURSO_URL = os.environ.get("TURSO_DATABASE_URL", "libsql://sistema-academicondj-justin-tutti.aws-sa-east-1.turso.io")
TURSO_TOKEN = os.environ.get("TURSO_AUTH_TOKEN", "eyJhbGciOiJFZERTQSIsInR5cCI6IkpXVCJ9.eyJhIjoicnciLCJpYXQiOjE3OTc5ODI2NDEsImlkIjoiMDFhMmEwMWQtMWQwMS03NWJjLWFlMmQtMTY3YmNmNzE3YThiIiwia2lkIjoiQ3cwMnhTazJHVkxSczZhNWVOa0R4d2xKc2NZS2oyR1JlWFVFb3lwZUM5ayIsInJpZCI6IjQ5ZWYzMDA1LTU2NjItNDk5Ny1iMTRkLWYxOTZhODM1OGJhMSJ9.TDoXLOu14Rh4q8Jmip3Igs67VkjeQp6ZJH9Ka1ONI39uihog1P3nNXjcCYJJznlhwnp1qaxbufaAyxF0A6INCg")


def _pipeline_url():
    base = TURSO_URL.strip()
    if base.startswith("libsql://"):
        base = "https://" + base[len("libsql://"):]
    base = base.rstrip("/")
    return f"{base}/v2/pipeline"


def ejecutar_sql(sql, args=None):
    payload = {
        "requests": [
            {
                "type": "execute",
                "stmt": {
                    "sql": sql,
                    "args": args or [],
                },
            },
            {"type": "close"},
        ]
    }
    headers = {
        "Authorization": f"Bearer {TURSO_TOKEN}",
        "Content-Type": "application/json",
    }
    resp = requests.post(_pipeline_url(), json=payload, headers=headers, timeout=20)
    resp.raise_for_status()
    data = resp.json()
    first = data["results"][0]
    if first.get("type") == "error":
        raise RuntimeError(first["error"].get("message", "Error SQL en Turso"))
    return first.get("response", {}).get("result")


def arg_text(val):
    return {"type": "text", "value": str(val)}


def arg_float(val):
    return {"type": "float", "value": float(val)}


def arg_int(val):
    return {"type": "integer", "value": int(val)}


def init_db():
    ejecutar_sql(
        """
        CREATE TABLE IF NOT EXISTS estudiantes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            medio_ciclo REAL NOT NULL,
            fin_ciclo REAL NOT NULL,
            asistencia REAL NOT NULL,
            promedio_inicial TEXT NOT NULL,
            recuperacion TEXT NOT NULL,
            promedio_final TEXT NOT NULL,
            estado TEXT NOT NULL,
            aprobado INTEGER NOT NULL
        )
        """
    )


def evaluar_estudiante(nombre_apellido, medio_ciclo, fin_ciclo, asistencia, recuperacion=None):
    if asistencia < 75:
        return {
            "nombre": nombre_apellido,
            "medio_ciclo": f"{medio_ciclo:.2f}",
            "fin_ciclo": f"{fin_ciclo:.2f}",
            "asistencia": f"{asistencia:.0f}%",
            "promedio_inicial": "-",
            "recuperacion": "-",
            "promedio_final": "-",
            "estado": "Reprueba por faltas",
            "aprobado": 0,
        }

    promedio = (medio_ciclo + fin_ciclo) / 2

    if promedio >= 7:
        return {
            "nombre": nombre_apellido,
            "medio_ciclo": f"{medio_ciclo:.2f}",
            "fin_ciclo": f"{fin_ciclo:.2f}",
            "asistencia": f"{asistencia:.0f}%",
            "promedio_inicial": f"{promedio:.2f}",
            "recuperacion": "-",
            "promedio_final": f"{promedio:.2f}",
            "estado": "Aprueba directamente",
            "aprobado": 1,
        }

    if promedio >= 4:
        rec = recuperacion if recuperacion is not None else 0.0
        nuevo_promedio = (promedio + rec) / 2
        aprobado = 1 if nuevo_promedio >= 7 else 0
        estado = "Aprueba con recuperación" if aprobado else "Reprueba tras recuperación"
        return {
            "nombre": nombre_apellido,
            "medio_ciclo": f"{medio_ciclo:.2f}",
            "fin_ciclo": f"{fin_ciclo:.2f}",
            "asistencia": f"{asistencia:.0f}%",
            "promedio_inicial": f"{promedio:.2f}",
            "recuperacion": f"{rec:.2f}",
            "promedio_final": f"{nuevo_promedio:.2f}",
            "estado": estado,
            "aprobado": aprobado,
        }

    return {
        "nombre": nombre_apellido,
        "medio_ciclo": f"{medio_ciclo:.2f}",
        "fin_ciclo": f"{fin_ciclo:.2f}",
        "asistencia": f"{asistencia:.0f}%",
        "promedio_inicial": f"{promedio:.2f}",
        "recuperacion": "-",
        "promedio_final": f"{promedio:.2f}",
        "estado": "Reprueba por notas",
        "aprobado": 0,
    }


def obtener_estudiantes():
    result = ejecutar_sql(
        """
        SELECT id, nombre, medio_ciclo, fin_ciclo, asistencia,
               promedio_inicial, recuperacion, promedio_final, estado, aprobado
        FROM estudiantes
        ORDER BY id DESC
        """
    )
    filas = []
    for row in result.get("rows", []):
        filas.append({
            "id": row[0]["value"],
            "nombre": row[1]["value"],
            "medio_ciclo": f"{float(row[2]['value']):.2f}",
            "fin_ciclo": f"{float(row[3]['value']):.2f}",
            "asistencia": f"{float(row[4]['value']):.0f}%",
            "promedio_inicial": row[5]["value"],
            "recuperacion": row[6]["value"],
            "promedio_final": row[7]["value"],
            "estado": row[8]["value"],
            "aprobado": int(row[9]["value"]) == 1,
        })
    return filas


@app.route("/", methods=["GET", "POST"])
def index():
    error = None
    try:
        init_db()
    except Exception as exc:
        error = f"Error conectando a Turso: {exc}"

    if request.method == "POST" and not error:
        nombre_apellido = request.form.get("nombre_apellido", "").strip()
        medio_ciclo = float(request.form.get("medio_ciclo", 0))
        fin_ciclo = float(request.form.get("fin_ciclo", 0))
        asistencia = float(request.form.get("asistencia", 0))
        rec_texto = request.form.get("recuperacion", "").strip()
        recuperacion = float(rec_texto) if rec_texto != "" else None

        if nombre_apellido:
            res = evaluar_estudiante(nombre_apellido, medio_ciclo, fin_ciclo, asistencia, recuperacion)
            try:
                ejecutar_sql(
                    """
                    INSERT INTO estudiantes (
                        nombre, medio_ciclo, fin_ciclo, asistencia,
                        promedio_inicial, recuperacion, promedio_final, estado, aprobado
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        arg_text(res["nombre"]),
                        arg_float(medio_ciclo),
                        arg_float(fin_ciclo),
                        arg_float(asistencia),
                        arg_text(res["promedio_inicial"]),
                        arg_text(res["recuperacion"]),
                        arg_text(res["promedio_final"]),
                        arg_text(res["estado"]),
                        arg_int(res["aprobado"]),
                    ],
                )
            except Exception as exc:
                error = f"Error al guardar en Turso: {exc}"
        return redirect(url_for("index"))

    estudiantes = []
    if not error:
        try:
            estudiantes = obtener_estudiantes()
        except Exception as exc:
            error = f"Error al leer desde Turso: {exc}"

    total_estudiantes = len(estudiantes)
    aprobados = sum(1 for e in estudiantes if e["aprobado"])
    reprobados = total_estudiantes - aprobados

    return render_template(
        "index.html",
        estudiantes=estudiantes,
        total_estudiantes=total_estudiantes,
        aprobados=aprobados,
        reprobados=reprobados,
        error=error,
    )


@app.route("/limpiar", methods=["POST"])
def limpiar():
    try:
        init_db()
        ejecutar_sql("DELETE FROM estudiantes")
    except Exception:
        pass
    return redirect(url_for("index"))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
