import os
from flask import Flask, render_template, request, redirect, url_for

app = Flask(__name__)

estudiantes = []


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
            "aprobado": False,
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
            "aprobado": True,
        }

    if promedio >= 4:
        rec = recuperacion if recuperacion is not None else 0.0
        nuevo_promedio = (promedio + rec) / 2
        if nuevo_promedio >= 7:
            estado = "Aprueba con recuperación"
            aprobado = True
        else:
            estado = "Reprueba tras recuperación"
            aprobado = False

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
        "aprobado": False,
    }


@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        nombre_apellido = request.form.get("nombre_apellido", "").strip()
        medio_ciclo = float(request.form.get("medio_ciclo", 0))
        fin_ciclo = float(request.form.get("fin_ciclo", 0))
        asistencia = float(request.form.get("asistencia", 0))
        rec_texto = request.form.get("recuperacion", "").strip()
        recuperacion = float(rec_texto) if rec_texto != "" else None

        if nombre_apellido:
            resultado = evaluar_estudiante(
                nombre_apellido, medio_ciclo, fin_ciclo, asistencia, recuperacion
            )
            estudiantes.append(resultado)

        return redirect(url_for("index"))

    total_estudiantes = len(estudiantes)
    aprobados = sum(1 for e in estudiantes if e["aprobado"])
    reprobados = total_estudiantes - aprobados

    return render_template(
        "index.html",
        estudiantes=estudiantes,
        total_estudiantes=total_estudiantes,
        aprobados=aprobados,
        reprobados=reprobados,
    )


@app.route("/limpiar", methods=["POST"])
def limpiar():
    estudiantes.clear()
    return redirect(url_for("index"))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
