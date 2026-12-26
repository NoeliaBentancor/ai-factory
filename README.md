# 🏭 AI Factory — v1

Fábrica local de proyectos de código, impulsada por **Ollama** y loops de agentes.

El objetivo es simple: le das una tarea en lenguaje natural y la factory la
**planifica → implementa → testea → revisa → corrige** en un loop, hasta que
los tests pasan y el revisor no encuentra problemas (o hasta agotar las
iteraciones / detectar que quedó atascada).

Todo corre en tu máquina. Sin claves de API, sin nube. La única dependencia
de runtime es Python ≥ 3.11 (solo librería estándar).

> Probado en: macOS, Apple M4 Pro (48 GB), Ollama 0.40, modelo
> `muse-coder:latest` (32.5B). Funciona con cualquier modelo Ollama que
> sepa responder JSON.

---

## Arquitectura

```
                    ┌──────────────┐
   tarea (texto) ──▶│   PLANNER    │  descompone en subtareas
                    └──────┬───────┘
                           ▼
        ┌─────────────────────────────────────────┐
        │              BUILD LOOP                 │
        │                                         │
        │   ┌────────┐   ┌────────┐   ┌────────┐ │
        │   │ CODER  │──▶│ TESTER │──▶│ REVIEW │ │
        │   └────────┘   └────────┘   └────────┘ │
        │        ▲            │ pass + sin issues │
        │        └────────────┴── fail: feedback ─┘
        │        (max N iteraciones · anti-stuck)
        └──────────────────┬──────────────────────┘
                           ▼
                    proyecto en disco
                    + .factory/state.json
                    + .factory/log.jsonl
```

| Módulo | Qué hace |
|---|---|
| `factory/ollama.py` | Cliente OpenAI-compatible contra `http://localhost:11434/v1` + cliente **mock** determinista para tests/demo sin GPU |
| `factory/agents.py` | Prompts y roles: `Planner`, `Coder`, `Reviewer`; parseo robusto de JSON |
| `factory/loops.py` | El corazón: `BuildLoop`, `ReviewLoop`, detección de atascamiento, checkpoints |
| `factory/runner.py` | Ejecuta comandos de test de forma segura (lista, sin `shell=True`, con timeout) |
| `factory/project.py` | Scaffolding de proyectos `python` y `node` |
| `factory/cli.py` | CLI: `doctor`, `models`, `new`, `chat`, `build`, `review`, `status` |
| `config/default.json` | Modelo por defecto, fallbacks, timeouts, límites de loop |

## Quickstart

```bash
cd ~/ai-factory
make install          # uv sync (solo instala pytest para dev)

# 1. Verificá que Ollama y el modelo responden
make doctor

# 2. Probá un loop completo SIN modelo real (mock determinista)
make demo

# 3. Creá un proyecto y corré el loop real
uv run factory new mi-app --type python
uv run factory build "una app CLI que convierte Celsius a Fahrenheit, con tests" \
    --project ./mi-app --max-iterations 5
```

## Skills de Pi

Los flujos principales también son skills globales de Pi en
`~/.agents/skills/` (la CLI sigue siendo la implementación; los skills
solo la enrutan, con fallback nativo si `factory` no está disponible):

```text
/skill:spec   <idea>          # genera SPEC.md sin escribir código
/skill:loop   <tarea>         # Build Loop: plan → código → tests → review → fix
```

También se invocan solos cuando la tarea encaja (p. ej. "hacé un spec
de …", "construí … hasta que pasen los tests"). Fuera de Pi, usá
los comandos `factory spec` / `factory build` de abajo.

## Comandos

```bash
factory doctor                                   # salud: python, ollama, modelo, git/gh
factory models                                   # modelos instalados en Ollama
factory new <nombre> --type python|node          # scaffolding
factory chat "explicá en una frase qué es un loop" --model muse-coder:latest
factory build "<tarea>" --project DIR --max-iterations 5 [--mock] [--model M]
factory review --project DIR [--mock]            # solo revisa lo que ya existe
factory status --project DIR                     # último estado de .factory/state.json
```

## Los loops (v1)

1. **Plan Loop** — el planner descompone la tarea; si el JSON no parsea, se
   reintenta una vez y se sigue con la tarea cruda como única subtarea.
2. **Build Loop** — `coder → escribir archivos → correr tests → reviewer`.
   - Tests verdes + revisor sin issues → ✅ éxito.
   - Tests rojos o issues → el error se le pasa al coder como feedback y se
     repite.
   - Misma firma de error `max_same_error` veces seguidas → ❌ atascado
     (evita quemar contexto en bucles infinitos).
3. **Review Loop** — revisa el proyecto actual sin modificar nada; útil para
   auditar código existente generado a mano u otra herramienta.

Cada iteración queda registrada en `.factory/log.jsonl` y el estado final en
`.factory/state.json` (reanudable/inspectable a mano).

### Seguridad (v1)

- Solo escribe dentro del `--project` (bloquea `../`, rutas absolutas, `.env`,
  `.git/`).
- Los tests se corren como **lista de argumentos**, sin shell, con timeout.
- El loop solo ejecuta el comando de test detectado (`pytest`, `npm test`, …),
  nunca comandos arbitrarios del modelo.

## Configuración

- `config/default.json` — modelo por defecto, fallback, `num_ctx`, timeouts.
- Variables de entorno: `OLLAMA_BASE_URL`, `FACTORY_MODEL`.

## Roadmap

- [ ] v1.1 — reintentos con fallback a modelo secundario automático
- [ ] v1.2 — agentes en paralelo (coder + docs) y worktrees de git
- [ ] v2 — RAG sobre el repo + memoria persistente entre runs
- [ ] v2 — fine-tuning LoRA (MLX) con ejemplos aprobados por el reviewer

## Desarrollo

```bash
make test      # pytest (usa --mock: no necesita Ollama ni GPU)
```

Licencia: MIT.
