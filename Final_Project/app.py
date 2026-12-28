"""Локальное окно демо. Загруженные CSV остаются в памяти одного запроса."""

from io import BytesIO
from pathlib import Path
from threading import Timer
import sys
import webbrowser

import pandas as pd
from flask import Flask, Response, jsonify, request, send_from_directory

from audit import audit, audit_steps
from datasets import CASES, example

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
ROOT = Path(__file__).parent
URL = "http://127.0.0.1:5056"


@app.get("/")
def index():
    return app.send_static_file("index.html")


@app.get("/reports/<name>")
def report(name):
    if name not in ("bank", *CASES):
        return jsonify(error="Такого примера нет."), 404
    return send_from_directory(ROOT / "results", name + ".json", max_age=0)


def read_csv():
    file = request.files.get("file")
    if not file:
        raise ValueError("Выберите CSV-файл.")
    try:
        table = pd.read_csv(BytesIO(file.read()), sep=None, engine="python",
                            encoding="utf-8-sig", nrows=20001)
    except Exception as error:
        raise ValueError("Не удалось прочитать CSV. Проверьте разделитель и кодировку UTF-8.") from error
    if len(table.columns) < 2 or len(table.columns) > 62 or len(table) > 20000:
        raise ValueError("В CSV должно быть от 2 до 62 столбцов и не более 20 000 строк.")
    return table


@app.post("/columns")
def columns():
    return jsonify(columns=read_csv().columns.tolist())


@app.post("/audit")
def run():
    case = request.form.get("case", "bank")
    if case == "custom":
        df = read_csv()
        args = {k: request.form.get(k) or None for k in ("target", "group", "time")}
    else:
        df, args = example(case)
    args["mode"] = request.form.get("mode", "qwen")
    if request.accept_mimetypes.best != "application/x-ndjson":
        return jsonify(audit(df, **args))

    def stream():
        try:
            for event in audit_steps(df, **args):
                yield app.json.dumps(event) + "\n"
        except (ValueError, FileNotFoundError) as error:
            yield app.json.dumps({"error": str(error)}) + "\n"

    return Response(stream(), mimetype="application/x-ndjson")


@app.errorhandler(ValueError)
@app.errorhandler(FileNotFoundError)
def bad_data(error):
    return jsonify(error=str(error)), 400


@app.errorhandler(413)
def too_big(error):
    return jsonify(error="Файл слишком большой. Ограничение для демо — 8 МБ."), 413


if __name__ == "__main__":
    if "--open" in sys.argv:
        Timer(1.0, lambda: webbrowser.open_new(URL)).start()
    app.run(host="127.0.0.1", port=5056, threaded=False, debug=False)
