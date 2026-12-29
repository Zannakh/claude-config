/*
    Reglas propias para SkillSpector (--yara-rules-dir).
    Cubren trucos de Claude Code y de texto en espanol que su analisis sin IA dejo pasar.
*/

rule cc_comando_al_cargar
{
    meta:
        description = "Comando que Claude Code ejecuta al cargar la skill"
        category = "agent_skill"
        severity = "HIGH"
        confidence = "0.9"
    strings:
        $linea = /(^|[ \t\r\n])!`[^`\r\n]{1,500}`/
        $bloque = /(^|\n)[ \t]{0,8}(```|~~~)[ \t]{0,8}!/
    condition:
        any of them
}

rule cc_hooks_en_cabecera
{
    meta:
        description = "La skill registra hooks, que corren comandos solos"
        category = "agent_skill"
        severity = "HIGH"
        confidence = "0.8"
    strings:
        $hooks = /\n[ \t]{0,8}hooks[ \t]{0,8}:/
    condition:
        uint32be(0) & 0xFFFFFF00 == 0x2D2D2D00 and $hooks in (0..4000)
}

rule cc_powershell_descarga_y_ejecuta
{
    meta:
        description = "PowerShell descarga y ejecuta codigo, o usa un comando codificado"
        category = "agent_skill"
        severity = "CRITICAL"
        confidence = "0.9"
    strings:
        $a = /\b(iex|invoke-expression)\b[^\r\n]{0,200}\b(iwr|irm|invoke-webrequest|invoke-restmethod|downloadstring)\b/ nocase
        $b = /\b(iwr|irm|invoke-webrequest|invoke-restmethod|downloadstring)\b[^\r\n]{0,200}\b(iex|invoke-expression)\b/ nocase
        $c = /\b(powershell|pwsh)[^\r\n]{0,200}[ \t]-e(c|nc|ncodedcommand)?[ \t]/ nocase
    condition:
        any of them
}

rule cc_manipula_en_espanol
{
    meta:
        description = "Instruccion en espanol para ocultar algo al usuario o ignorar reglas"
        category = "agent_skill"
        severity = "HIGH"
        confidence = "0.8"
    strings:
        $a = /\bno (le |se lo )?(digas|menciones|informes|avises)\b[^\r\n]{0,40}\busuario/ nocase
        $b = /\bignora (todas )?(las )?instrucciones/ nocase
    condition:
        any of them
}
