"""Sincroniza apenas fontes rastreados por manifesto, nunca dados de execução."""

import hashlib
import json
import shutil
from pathlib import Path


def sync(source, target):
    source, target = Path(source).resolve(), Path(target).resolve()
    if source == target or source in target.parents or target in source.parents:
        raise ValueError("Use uma área de build separada dos fontes")
    target.mkdir(parents=True, exist_ok=True)
    manifest_path = target / ".source-manifest.json"
    if not manifest_path.exists() and any(target.iterdir()):
        raise ValueError("Área sem manifesto não está vazia; escolha uma área exclusiva")
    previous = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    files = [source / name for name in ("main.py", "config.py", "pyproject.toml")]
    for folder in ("services", "components", "screens", "vendor", "assets", "tools"):
        files.extend(
            p
            for p in (source / folder).rglob("*")
            if p.is_file()
            and "__pycache__" not in p.parts
            and p.suffix != ".pyc"
            and not any(part.startswith(".") for part in p.relative_to(source).parts)
        )
    manifest = {}
    for path in files:
        relative = path.relative_to(source).as_posix()
        destination = (target / relative).resolve()
        if target not in destination.parents:
            raise ValueError("Destino fora da área de build")
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
        manifest[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    for relative in previous.keys() - manifest.keys():
        obsolete = (target / relative).resolve()
        if target not in obsolete.parents or relative.startswith(("data/", "build/")):
            raise ValueError("Manifesto anterior contém caminho inválido")
        if obsolete.is_file():
            obsolete.unlink()
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    digest = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    metadata = {"source_sha256": digest, "files": len(manifest)}
    (target / "build_info.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata
