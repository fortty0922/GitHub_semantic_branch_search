import tomllib
from pathlib import Path

FILES = ("experiment", "domains", "topic_map", "awesome_lists", "control_terms")
CHECKED = ("experiment",)
DEFAULT_DIR = Path(__file__).resolve().parents[2] / "config"


class MissingConfigError(FileNotFoundError):
    pass


class IncompleteConfigError(KeyError):
    def __str__(self) -> str:
        return self.args[0]


def read(path: Path) -> dict:
    if not path.exists():
        raise MissingConfigError(
            f"{path} not found; copy {path.name}.example next to it (init.bat / init.sh does this)")
    with open(path, "rb") as f:
        return tomllib.load(f)


def missing_keys(expected: dict, actual: dict, prefix: str = "") -> list[str]:
    out = []
    for key, value in expected.items():
        name = f"{prefix}{key}"
        if key not in actual:
            out.append(name)
        elif isinstance(value, dict) and isinstance(actual[key], dict):
            out.extend(missing_keys(value, actual[key], f"{name}."))
    return out


def example_path(path: Path) -> Path | None:
    for candidate in (path.with_name(path.name + ".example"), DEFAULT_DIR / (path.name + ".example")):
        if candidate.exists():
            return candidate
    return None


def check_complete(path: Path, data: dict) -> None:
    example = example_path(path)
    if example is None:
        return
    missing = missing_keys(read(example), data)
    if missing:
        raise IncompleteConfigError(
            f"{path} lacks {', '.join(missing)}; copy them from {example} (newer stages add settings)")


def load(config_dir: str | Path = "config") -> dict:
    root = Path(config_dir)
    settings = {"config_dir": str(root)}
    for name in FILES:
        path = root / f"{name}.toml"
        settings[name] = read(path)
        if name in CHECKED:
            check_complete(path, settings[name])
    return settings
