# claude-config

Mi configuración de Claude Code: reglas globales, subagentes, permisos y un revisor de skills.

| Archivo | Para qué sirve |
|---|---|
| `CLAUDE.md` | Reglas globales |
| `settings.json` | Permisos y bloqueos |
| `agents/probador.md` | Subagente que ejecuta y comprueba cambios |
| `agents/revisor.md` | Subagente que busca errores y problemas de seguridad, sin editar |
| `herramientas/revisar_skill.py` | Revisa una skill descargada sin ejecutarla |
| `reglas/claude_code.yar` | Reglas propias para SkillSpector, de NVIDIA |
| `nube/setup.sh` | Carga las reglas, los subagentes y el revisor en la nube |

## Instalar en Windows

Si ya tienes `CLAUDE.md` o `settings.json` en `.claude`, combínalos antes: estos comandos los reemplazan.

```powershell
git clone -c core.autocrlf=false https://github.com/Zannakh/claude-config.git "$HOME\claude-config"
New-Item -ItemType Directory -Force "$HOME\.claude\agents" | Out-Null
Copy-Item "$HOME\claude-config\CLAUDE.md", "$HOME\claude-config\settings.json" "$HOME\.claude\"
Copy-Item "$HOME\claude-config\agents\*.md" "$HOME\.claude\agents\"
```

Para actualizar, ejecuta `git -C "$HOME\claude-config" pull` y repite los dos `Copy-Item`.

## Usar en la nube

Pega el contenido de `nube/setup.sh` en el setup script del entorno.

## Revisar una skill antes de instalarla

Requiere Python 3.9 o superior, sin dependencias.

```powershell
python "$HOME\claude-config\herramientas\revisar_skill.py" ruta\de\la\skill
```

ALTO significa "lee esa línea", no "es malware". Un resultado limpio **no garantiza** que sea segura: no detecta instrucciones maliciosas escritas en lenguaje normal. Lee siempre `SKILL.md` y los scripts.

### Segunda opinión con SkillSpector

[SkillSpector](https://github.com/NVIDIA/SkillSpector) analiza el flujo del código y las dependencias. Se usa con las reglas de este repo, sin modificarlo:

```powershell
uv tool install --python 3.13 git+https://github.com/NVIDIA/skillspector.git
skillspector scan ruta\de\la\skill --no-llm --yara-rules-dir "$HOME\claude-config\reglas"
```

Lee los hallazgos, no solo el veredicto: puede decir SAFE y aun así mostrar un hallazgo HIGH. Sin `--no-llm`, envía el contenido de los archivos al proveedor de IA configurado.

Pruebas: `python -m unittest discover pruebas`
