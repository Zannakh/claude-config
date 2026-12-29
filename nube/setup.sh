#!/bin/bash
# Pegar en el "setup script" de un entorno en la nube de Claude Code.
set -e
BASE=https://raw.githubusercontent.com/Zannakh/claude-config/main
mkdir -p ~/.claude/agents ~/claude-config/herramientas
curl -fsSL "$BASE/CLAUDE.md" -o ~/.claude/CLAUDE.md
for a in probador revisor; do
  curl -fsSL "$BASE/agents/$a.md" -o ~/.claude/agents/$a.md
done
curl -fsSL "$BASE/herramientas/revisar_skill.py" -o ~/claude-config/herramientas/revisar_skill.py
