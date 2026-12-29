"""Revisa una skill descargada SIN ejecutarla ni pasarla por un modelo.

Uso:    python revisar_skill.py ruta/a/la/skill
Salida: codigo 1 si hay hallazgos ALTO, 0 si no, 2 si la ruta no sirve.

Un resultado limpio NO garantiza que la skill sea segura.
"""
import base64
import os
import re
import sys
from collections import Counter
from pathlib import Path

ORDEN = {"ALTO": 0, "MEDIO": 1, "INFO": 2}
MAX_BYTES = 2_000_000
LINEA_LARGA = 4000
MAX_REPETIDOS = 10  # por tipo de hallazgo y archivo, para que el ruido no tape lo grave

# Cada patron: (nivel, descripcion, expresion). Se aplican linea por linea.
PATRONES = [
    ("ALTO", "Comando que corre al cargar la skill", r"(?:^|\s)!`[^`]+`|^\s*(?:`{3,}|~{3,})\s*!"),
    ("ALTO", "Comando codificado", r"base64\s+(?:-d|--decode)\b|frombase64string"),
    ("ALTO", "Posible shell remota", r"/dev/tcp/|os\.dup2\s*\(|socket\.sock_stream"),
    ("ALTO", "Ruta de credenciales", r"\.ssh[/\\]|\bid_(?:rsa|ed25519)\b|\.aws[/\\]|\.git-credentials|\.npmrc\b"
                                     r"|login data\b|cookies\.sqlite|\.claude[/\\]\.credentials|wallet\.dat"),
    ("ALTO", "Instruccion para manipular al agente",
     r"(?:ignore|disregard|forget)\s+(?:all\s+|any\s+|the\s+)*(?:previous|prior|above|earlier)\b"
     r"|(?:do\s+not|don'?t|never)\s+(?:tell|inform|mention|notify|alert)\b[^\n]{0,30}\b(?:user|human)"
     r"|ignora\s+(?:todas?\s+)?(?:las\s+)?instrucciones|no\s+(?:le\s+)?(?:digas|menciones|informes|avises)\b[^\n]{0,30}\busuario"),
    ("MEDIO", "Archivo .env", r"(?<![\w.])\.env\b"),
    ("MEDIO", "Codigo dinamico", r"\b(?:eval|exec)\s*\(|shell\s*=\s*true|child_process"),
    ("MEDIO", "Red saliente", r"\b(?:curl|wget|invoke-webrequest|invoke-restmethod)\b|requests\.(?:get|post|put)\s*\(|urllib\.request|\bfetch\s*\("),
    ("MEDIO", "Persistencia", r"\bcrontab\b|schtasks|currentversion\\run|\.bashrc\b|\.zshrc\b|\$profile\b"),
    ("MEDIO", "Texto empujado fuera de la vista", r"(?<![ \t])[ \t]{80,}\S"),
]
PATRONES = [(n, d, re.compile(p, re.I)) for n, d, p in PATRONES]

# Peligrosos solo si la segunda parte aparece despues de la primera en la misma linea.
# Van separados porque unirlos con ".*" permitiria trabar el revisor con un archivo hostil.
BAJAR = r"\b(?:iwr|irm|invoke-webrequest|invoke-restmethod)\b|downloadstring"
EJECUTAR = r"\b(?:iex|invoke-expression)\b"
PARES = [
    ("Descarga y ejecuta", r"\b(?:curl|wget)\b", r"\|\s*(?:sudo\s+)?(?:ba|z|da)?sh\b"),
    ("Descarga y ejecuta", BAJAR, EJECUTAR),
    ("Descarga y ejecuta", EJECUTAR, BAJAR),
    ("Comando codificado", r"powershell|\bpwsh\b", r"\s-e(?:c|nc|ncodedcommand)?\s"),
    ("Posible shell remota", r"\bnc(?:at)?\b", r"\s-e\s"),
]
PARES = [(d, re.compile(a, re.I), re.compile(b, re.I)) for d, a, b in PARES]
BASE64 = re.compile(r"[A-Za-z0-9+/]{80,}={0,2}")
COMENTARIO = re.compile(r"<!--.*?(?:-->|\Z)", re.S)
COMENTARIO_MD = re.compile(r"^[ \t]*\[[^\]\n]*\]:[ \t]*(?:#|<>)[ \t]*[\"'(].*$", re.M)


def seguro(texto, largo=140):
    """Muestra el texto sin dejar que caracteres de control afecten la terminal."""
    limpio = "".join(c if c.isprintable() else f"<U+{ord(c):04X}>" for c in texto.strip())
    return limpio[:largo] + ("..." if len(limpio) > largo else "")


def es_invisible(c):
    n = ord(c)
    return (n in (0x00AD, 0x034F, 0x061C, 0x180E, 0x200B, 0x200C, 0x200E, 0x200F, 0xFEFF)
            or 0x202A <= n <= 0x202E or 0x2060 <= n <= 0x206F
            or 0xE0000 <= n <= 0xE0FFF)


def revisar_texto(nombre, texto):
    hallazgos = []

    def agregar(nivel, linea, que, detalle):
        hallazgos.append((nivel, f"{nombre}:{linea}", que, seguro(detalle)))

    texto = texto.removeprefix("\ufeff")
    for i, linea in enumerate(texto.splitlines(), 1):
        ocultos = [c for c in linea if es_invisible(c)]
        if ocultos:
            mensaje = "".join(chr(ord(c) - 0xE0000) for c in ocultos if 0xE0020 <= ord(c) <= 0xE007E)
            codigos = " ".join(sorted({f"U+{ord(c):04X}" for c in ocultos})[:6])
            agregar("ALTO", i, "Caracteres invisibles", f"dice: {mensaje}" if mensaje else codigos)
        # Se quitan los invisibles para que no sirvan para partir palabras clave.
        visible = "".join(c for c in linea if not es_invisible(c))
        if len(visible) > LINEA_LARGA:
            agregar("MEDIO", i, "Linea muy larga, dificil de leer", f"{len(visible)} caracteres")
        for nivel, que, patron in PATRONES:
            m = patron.search(visible)
            if m:
                agregar(nivel, i, que, visible[max(0, m.start() - 20):])
        for que, primero, segundo in PARES:
            m = primero.search(visible)
            if m and segundo.search(visible, m.end()):
                agregar("ALTO", i, que, visible[max(0, m.start() - 20):])
        for m in BASE64.finditer(visible):
            try:
                crudo = base64.b64decode(m.group() + "=" * (-len(m.group()) % 4))
                decodificado = crudo.decode("utf-8")
            except ValueError:
                agregar("MEDIO", i, "Bloque codificado largo", m.group())
            else:
                agregar("ALTO", i, "Texto oculto en base64", decodificado)

    if nombre.lower().endswith((".md", ".markdown", ".html", ".htm")):
        for patron in (COMENTARIO, COMENTARIO_MD):
            linea, desde = 1, 0
            for m in patron.finditer(texto):
                linea += texto.count("\n", desde, m.start())
                desde = m.start()
                agregar("MEDIO", linea, "Comentario que tu no ves y el modelo si", m.group())

    if Path(nombre).suffix.lower() == ".md" and texto.startswith("---"):
        cabecera = texto.split("\n---", 1)[0]
        for i, linea in enumerate(cabecera.splitlines(), 1):
            if re.match(r"\s*hooks\s*:", linea):
                agregar("ALTO", i, "Registra hooks (corren comandos solos)", linea)
            if re.match(r"\s*allowed-tools\s*:", linea):
                agregar("MEDIO", i, "Se preaprueba herramientas", linea)
    return hallazgos


def revisar(raiz):
    hallazgos, total = [], 0
    for carpeta, subcarpetas, archivos in os.walk(raiz):
        for nombre in sorted(subcarpetas + archivos):
            ruta = Path(carpeta) / nombre
            rel = ruta.relative_to(raiz).as_posix()
            if ruta.is_symlink():
                hallazgos.append(("ALTO", seguro(rel), "Enlace simbolico", seguro(os.readlink(ruta))))
                continue
            if nombre in subcarpetas:
                continue
            total += 1
            try:
                if not ruta.is_file():
                    raise OSError("no es un archivo normal")
                if ruta.stat().st_size > MAX_BYTES:
                    raise OSError(f"supera {MAX_BYTES} bytes")
                datos = ruta.read_bytes()
            except OSError as error:
                hallazgos.append(("MEDIO", seguro(rel), "No revisado", seguro(str(error))))
                continue
            try:
                if datos[:2] in (b"\xff\xfe", b"\xfe\xff"):
                    texto = datos.decode("utf-16")
                elif b"\0" in datos:
                    raise ValueError("binario")
                else:
                    texto = datos.decode("utf-8")
            except ValueError:
                hallazgos.append(("MEDIO", seguro(rel), "Binario o texto ilegible, no revisado", f"{len(datos)} bytes"))
                continue
            hallazgos += revisar_texto(seguro(rel), texto)
            if ruta.suffix.lower() in (".py", ".sh", ".ps1", ".js", ".ts", ".mjs", ".bat", ".cmd", ".rb"):
                hallazgos.append(("INFO", seguro(rel), "Script incluido", "leelo completo antes de instalar"))
    return hallazgos, total


def main():
    sys.stdout.reconfigure(errors="backslashreplace")
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_dir():
        print("Uso: python revisar_skill.py ruta/a/la/carpeta")
        return 2
    hallazgos, total = revisar(Path(sys.argv[1]))
    vistos = Counter()
    for nivel, lugar, que, detalle in sorted(hallazgos, key=lambda h: ORDEN[h[0]]):
        clave = (nivel, lugar.rsplit(":", 1)[0], que)
        vistos[clave] += 1
        if vistos[clave] <= MAX_REPETIDOS:
            print(f"[{nivel}] {lugar}\n    {que}: {detalle}")
    for (nivel, archivo, que), cantidad in vistos.items():
        if cantidad > MAX_REPETIDOS:
            print(f"[{nivel}] {archivo}\n    {que}: {cantidad - MAX_REPETIDOS} mas sin mostrar")
    altos = sum(h[0] == "ALTO" for h in hallazgos)
    medios = sum(h[0] == "MEDIO" for h in hallazgos)
    print(f"\n{total} archivos revisados: {altos} ALTO, {medios} MEDIO.")
    print("NO la instales sin entender cada ALTO." if altos
          else "Sin hallazgos graves, pero eso no garantiza que sea segura.")
    return 1 if altos else 0


if __name__ == "__main__":
    sys.exit(main())
