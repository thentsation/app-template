"""Checagens de sanidade no projeto recem-criado (roda dentro da pasta dele).

Falha com exit 1 se faltar arquivo, se sobrar marcacao do Jinja ou se algum
YAML/TOML nao for parseavel.
"""

import shutil
import sys
from pathlib import Path

MODE = '{{ cookiecutter.platform_mode }}'
LANGUAGE = '{{ cookiecutter.language }}'

# Os arquivos de cada linguagem; os da outra sao removidos depois da geracao.
PYTHON_ONLY = [
    'config',
    'pyproject.toml',
    'pytest.ini',
    'src/__init__.py',
    'src/config.py',
    'src/main.py',
    'src/models.py',
    'src/routes',
    'tests',
]
TELVAX_ONLY = ['telvax.toml', 'src/main.tvx', 'src/main_test.tvx']
# Variantes do Telvax que tomam o lugar do arquivo do Python.
TELVAX_VARIANTS = {
    'docker/Dockerfile.telvax': 'docker/Dockerfile',
    'Makefile.telvax': 'Makefile',
    '.pre-commit-config.telvax.yaml': '.pre-commit-config.yaml',
}

COMMON_FILES = [
    '.dockerignore',
    '.env.example',
    '.gitignore',
    '.pre-commit-config.yaml',
    'CHANGELOG.md',
    'Jenkinsfile',
    'Makefile',
    'README.md',
    'README.pt-br.md',
    'docker-compose.yml',
    'docker/Dockerfile',
    'renovate.json',
]
PYTHON_FILES = [
    'config/requirements-dev.txt',
    'config/requirements.lock',
    'config/requirements.txt',
    'pyproject.toml',
    'pytest.ini',
    'src/__init__.py',
    'src/config.py',
    'src/main.py',
    'src/models.py',
    'src/routes/__init__.py',
    'src/routes/meta.py',
    'tests/conftest.py',
    'tests/test_config.py',
    'tests/test_main.py',
]
TELVAX_FILES = ['telvax.toml', 'src/main.tvx', 'src/main_test.tvx']
EXPECTED_FILES = COMMON_FILES + (TELVAX_FILES if LANGUAGE == 'telvax' else PYTHON_FILES)

# Nenhum arquivo gerado pode ter marcacao do Jinja sobrando.
SKIP_RENDER_CHECK: set[str] = set()
# Montado por concatenacao para o proprio hook nao ser interpretado pelo Jinja.
JINJA_MARKERS = tuple('{' + c for c in ('{', '%', '#'))


def project_files(root: Path) -> list[Path]:
    return [p for p in root.rglob('*') if p.is_file() and '.git' not in p.parts]


def check_rendered(root: Path) -> list[str]:
    errors = []
    for path in project_files(root):
        rel = path.relative_to(root).as_posix()
        if rel in SKIP_RENDER_CHECK:
            continue
        try:
            text = path.read_text(encoding='utf-8')
        except UnicodeDecodeError:
            continue
        for marker in JINJA_MARKERS:
            if marker in text:
                errors.append(f'marcacao {marker!r} sobrando em {rel}')
    return errors


def check_parseable(root: Path) -> list[str]:
    errors = []
    try:
        import yaml
    except ImportError:
        print('aviso: PyYAML indisponivel, YAML nao validado', file=sys.stderr)
    else:
        for path in project_files(root):
            if path.suffix in ('.yml', '.yaml'):
                try:
                    yaml.safe_load(path.read_text(encoding='utf-8'))
                except yaml.YAMLError as exc:
                    errors.append(f'YAML invalido em {path.relative_to(root)}: {exc}')

    try:
        import tomllib
    except ImportError:
        print('aviso: tomllib indisponivel, pyproject.toml nao validado', file=sys.stderr)
    else:
        toml_file = 'telvax.toml' if LANGUAGE == 'telvax' else 'pyproject.toml'
        try:
            tomllib.loads((root / toml_file).read_text(encoding='utf-8'))
        except (OSError, tomllib.TOMLDecodeError) as exc:
            errors.append(f'{toml_file} invalido: {exc}')
    return errors


def remove(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def apply_language(root: Path) -> None:
    if LANGUAGE == 'telvax':
        for name in PYTHON_ONLY:
            remove(root / name)
        for variant, target in TELVAX_VARIANTS.items():
            (root / variant).replace(root / target)
    else:
        for name in TELVAX_ONLY + list(TELVAX_VARIANTS):
            remove(root / name)


def apply_mode(root: Path) -> None:
    # O CLI do Jenkins (scripts/platform.sh) so existe para tenants.
    if MODE != 'tenant':
        cli = root / 'scripts' / 'platform.sh'
        cli.unlink(missing_ok=True)
        if cli.parent.is_dir() and not any(cli.parent.iterdir()):
            cli.parent.rmdir()
    else:
        (root / 'scripts' / 'platform.sh').chmod(0o755)


def check_identity(root: Path) -> list[str]:
    compose = (root / 'docker-compose.yml').read_text(encoding='utf-8')
    slug = '{{ cookiecutter.project_slug }}'
    if f'container_name: {slug}\n' not in compose:
        return [f'docker-compose.yml sem container_name: {slug}']
    return []


def main() -> int:
    root = Path.cwd()
    apply_language(root)
    apply_mode(root)
    expected = EXPECTED_FILES + (['scripts/platform.sh'] if MODE == 'tenant' else [])
    errors = [f'arquivo esperado ausente: {name}' for name in expected if not (root / name).is_file()]
    if not errors:
        errors = check_rendered(root) + check_parseable(root) + check_identity(root)
    for error in errors:
        print(f'ERRO: {error}', file=sys.stderr)
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
