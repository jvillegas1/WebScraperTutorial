"""Init script y argumentos para reducir detección de automatización."""

STEALTH_INIT_SCRIPT = """
Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
Object.defineProperty(navigator, 'languages', {get: () => ['pt-BR', 'pt', 'en-US', 'en']});
Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
window.chrome = window.chrome || { runtime: {} };
"""

BROWSER_ARGS = (
    "--disable-blink-features=AutomationControlled",
    "--no-first-run",
    "--no-default-browser-check",
)


def resolve_user_data_dir(config_value) -> str | None:
    if config_value is None or config_value is False:
        return None
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    if config_value is True or config_value == "":
        return str(root / "data" / "playwright-imovelweb-edge")
    path = Path(str(config_value)).expanduser()
    if not path.is_absolute():
        path = root / path
    path.mkdir(parents=True, exist_ok=True)
    return str(path)