"""CLI de la AI Factory v1."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from . import agents
from .config import Config
from .loops import BuildLoop, ReviewLoop
from .ollama import MockClient, OllamaClient, OllamaError
from .project import safe_target, scaffold


def _make_client(args, config: Config):
    if getattr(args, "mock", False):
        return MockClient()
    return OllamaClient(
        base_url=config.base_url, timeout=config.ollama["timeout"],
        temperature=config.ollama["temperature"], num_ctx=config.ollama["num_ctx"],
    )


def _require_project(value: str) -> Path:
    project = Path(value).expanduser()
    if not project.is_dir():
        sys.exit(f"❌ No existe el proyecto: {project}")
    return project


def cmd_doctor(args) -> int:
    config = Config.load()
    client = OllamaClient(base_url=config.base_url)
    print(f"🐍 Python: {sys.version.split()[0]}")
    print(f"🔌 Ollama ({config.base_url}): {'✅ corriendo' if client.health() else '❌ no responde (ollama serve)'}")
    if client.health():
        models = client.list_models()
        print(f"🤖 Modelos: {', '.join(models) or '(ninguno)'}")
        print(f"   default: {'✅' if config.default_model in models else '⚠️  no descargado'} {config.default_model}")
        print(f"   fallback: {'✅' if config.ollama['fallback_model'] in models else '⚠️  no descargado'} {config.ollama['fallback_model']}")
    for tool in ("git", "gh", "uv", "pytest"):
        print(f"{'✅' if shutil.which(tool) else '⚠️ '} {tool}")
    return 0 if client.health() else 1


def cmd_models(args) -> int:
    try:
        models = _make_client(args, Config.load()).list_models()
    except OllamaError as exc:
        sys.exit(f"❌ {exc}")
    print("\n".join(models) or "(sin modelos)")
    return 0


def cmd_new(args) -> int:
    try:
        project = scaffold(args.name, args.type, Path(args.dir).expanduser())
    except (ValueError, FileExistsError) as exc:
        sys.exit(f"❌ {exc}")
    print(f"✅ Proyecto creado en {project}")
    print(f"   Próximo paso: factory build \"<tarea>\" --project {project}")
    return 0


def cmd_chat(args) -> int:
    config = Config.load()
    try:
        result = _make_client(args, config).chat(
            [{"role": "user", "content": args.prompt}], args.model or config.default_model)
    except OllamaError as exc:
        sys.exit(f"❌ {exc}")
    print(result.content)
    return 0


def _project_context(project: Path) -> str:
    """Lista breve de archivos del proyecto, para que la spec encaje en él."""
    names = sorted(
        str(p.relative_to(project)) for p in project.rglob("*")
        if p.is_file() and not set(p.parts) & {".git", ".factory", ".venv", "node_modules", "__pycache__", ".pytest_cache"}
    )
    return "\n".join(names[:80])


def cmd_spec(args) -> int:
    project = _require_project(args.project)
    target = safe_target(project, args.output)
    if target is None:
        sys.exit(f"❌ --output inválido (debe ser relativo, dentro del proyecto): {args.output}")
    config = Config.load()
    model = args.model or config.default_model
    print(f"📝 Generando spec en {project} (modelo: {model})…")
    try:
        spec = agents.specify(_make_client(args, config), model, args.task,
                              context=_project_context(project))
    except OllamaError as exc:
        sys.exit(f"❌ {exc}")
    if not spec:
        sys.exit("❌ El modelo devolvió una spec vacía.")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(spec + "\n")
    print(f"✅ Spec escrita en {target}")
    return 0


def cmd_build(args) -> int:
    project = _require_project(args.project)
    config = Config.load()
    loop = BuildLoop(_make_client(args, config), config, model=args.model)
    print(f"🏭 Build loop en {project} (modelo: {loop.model})")
    result = loop.run(args.task, project, max_iterations=args.max_iterations)
    print(f"\n{'✅ ÉXITO' if result.success else '❌ FALLÓ'} tras {result.iterations} iteración(es): {result.reason}")
    print(f"   Plan: {result.plan}")
    print(f"   Estado: {project / '.factory' / 'state.json'}")
    return 0 if result.success else 1


def cmd_review(args) -> int:
    project = _require_project(args.project)
    config = Config.load()
    review = ReviewLoop(_make_client(args, config), config, model=args.model).run(project)
    if review.ok:
        print("✅ Sin issues detectados.")
    else:
        print("⚠️ Issues encontrados:")
        for issue in review.issues:
            print(f"   - {issue}")
    return 0 if review.ok else 1


def cmd_status(args) -> int:
    state_file = _require_project(args.project) / ".factory" / "state.json"
    if not state_file.is_file():
        sys.exit("⚠️ Sin estado previo: todavía no se corrió un loop en este proyecto.")
    print(json.dumps(json.loads(state_file.read_text()), indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="factory", description="AI Factory v1 — fábrica local de proyectos de código")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("doctor", help="Chequea Ollama, modelos y herramientas").set_defaults(func=cmd_doctor)

    p = sub.add_parser("models", help="Lista modelos de Ollama")
    p.add_argument("--mock", action="store_true"); p.set_defaults(func=cmd_models)

    p = sub.add_parser("new", help="Crea un proyecto nuevo (scaffolding)")
    p.add_argument("name"); p.add_argument("--type", choices=["python", "node"], default="python")
    p.add_argument("--dir", default=".")
    p.set_defaults(func=cmd_new)

    p = sub.add_parser("chat", help="Pregunta simple al modelo local")
    p.add_argument("prompt"); p.add_argument("--model"); p.add_argument("--mock", action="store_true")
    p.set_defaults(func=cmd_chat)

    p = sub.add_parser("spec", help="Genera una SPEC.md sin escribir código")
    p.add_argument("task"); p.add_argument("--project", required=True)
    p.add_argument("--output", default="SPEC.md", help="Ruta relativa en el proyecto (default: SPEC.md)")
    p.add_argument("--model"); p.add_argument("--mock", action="store_true")
    p.set_defaults(func=cmd_spec)

    p = sub.add_parser("build", help="Corre el Build Loop sobre una tarea")
    p.add_argument("task"); p.add_argument("--project", required=True)
    p.add_argument("--model"); p.add_argument("--max-iterations", type=int)
    p.add_argument("--mock", action="store_true", help="Cliente determinista sin GPU")
    p.set_defaults(func=cmd_build)

    p = sub.add_parser("review", help="Revisa un proyecto sin modificarlo")
    p.add_argument("--project", required=True); p.add_argument("--model")
    p.add_argument("--mock", action="store_true"); p.set_defaults(func=cmd_review)

    p = sub.add_parser("status", help="Muestra .factory/state.json del proyecto")
    p.add_argument("--project", required=True); p.set_defaults(func=cmd_status)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
