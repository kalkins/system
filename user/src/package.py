import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Self, Set

import yaml
from config import OS, Distro, DistroSpecific, PackageSource, SystemTag

logger = logging.getLogger(__file__)

_settings_file_names = [
    "settings.yml",
    "settings.yaml",
]


PackageDependencies = Dict[PackageSource, Set[str]]


@dataclass
class PackageDependencyVariants(DistroSpecific[PackageDependencies]):
    @classmethod
    def parse(cls, data: Any) -> Self:
        if not isinstance(data, dict):
            raise ValueError(
                f"Cannot parse '{data}' to PackageDependencies. Only dictionaries are supported"
            )

        default: Set[str] = data.get("default", set())
        overrides: Dict[Distro, PackageDependencies] = {}

        # The keys for the distros are at the same level as 'common',
        # so we have to search for them
        for key in data.keys() - {"default"}:
            if distro := Distro.parse(key):
                overrides[distro] = {
                    k: set([str(x) for x in v]) for k, v in data[key].items()
                }
            else:
                logger.warning("Unknown distro '%s'", key)

        return cls(default, overrides)


@dataclass
class PackageDirectory:
    """A directory to create before stowing.

    Stow folds a target directory that does not exist yet into a single
    symlink to the package, so anything a program later writes there (state,
    caches, sockets) lands in this repo. Creating the directory first makes
    stow link the files inside it one by one instead.
    """

    path: Path
    mode: int | None

    @classmethod
    def parse(cls, data: Any, target_dir: Path) -> Self:
        if isinstance(data, str):
            raw_path, raw_mode = data, None
        elif isinstance(data, dict) and "path" in data:
            raw_path, raw_mode = data["path"], data.get("mode")
        else:
            raise ValueError(
                f"Cannot parse '{data}' to a directory. Use a path, or a dictionary with 'path' and optionally 'mode'"
            )

        # A bare YAML number is ambiguous: 700 is decimal and 0700 is octal
        # 448, so neither means what it looks like. Require a quoted string.
        if raw_mode is not None and not isinstance(raw_mode, str):
            raise ValueError(
                f"The mode of directory '{raw_path}' must be a quoted octal string such as \"700\", not {raw_mode!r}"
            )

        try:
            mode = int(raw_mode, 8) if raw_mode is not None else None
        except ValueError:
            raise ValueError(
                f"The mode of directory '{raw_path}' is not an octal number: '{raw_mode}'"
            ) from None

        # Relative paths are relative to the stow target, like the dotfiles
        path = Path(str(raw_path)).expanduser()
        return cls(path=path if path.is_absolute() else target_dir / path, mode=mode)


@dataclass
class PackageDeploymentDetails:
    dependencies: PackageDependencyVariants | None
    # None means there is nothing to stow, as in a variant that only adds
    # dependencies or directories
    dotfiles_dir: str | None
    target_dir: Path
    directories: List[PackageDirectory]

    @classmethod
    def parse(cls, data: Any, default_dotfiles_dir: str | None) -> Self:
        if not isinstance(data, dict):
            raise ValueError(
                f"Cannot parse '{data}' to Package. Only dictionaries are supported"
            )

        dependencies = (
            PackageDependencyVariants.parse(data["dependencies"])
            if "dependencies" in data
            else None
        )

        target_dir = Path(data.get("target_dir", Path.home())).expanduser()

        return cls(
            dependencies=dependencies,
            dotfiles_dir=data.get("dotfiles_dir") or default_dotfiles_dir,
            target_dir=target_dir,
            directories=[
                PackageDirectory.parse(entry, target_dir)
                for entry in data.get("directories") or []
            ],
        )


@dataclass
class Package:
    name: str
    path: Path
    enabled_default: bool
    distros: Set[Distro]
    has_makefile: bool
    has_submodules: bool
    common_deployment: PackageDeploymentDetails
    tagged_deployment: Dict[SystemTag, PackageDeploymentDetails]
    os_deployment: Dict[OS, PackageDeploymentDetails]

    def __str__(self):
        return self.name

    def __hash__(self):
        return hash(self.path)

    @classmethod
    def parse(cls, path: Path, data: Any) -> Self:
        if not isinstance(data, dict):
            raise ValueError(
                f"Cannot parse '{data}' to Package. Only dictionaries are supported"
            )

        distros: Set[Distro]

        if distro_names := data.get("distros"):
            distros = set()

            for name in distro_names:
                if distro := Distro.parse(name):
                    distros.add(distro)
                else:
                    logger.warning("Unknown distro '%s'", name)
        else:
            distros = set(Distro)

        return cls(
            name=data.get("name", path.name),
            path=path,
            enabled_default=data.get("enabled_default", False),
            distros=distros,
            has_makefile=data.get("make", False),
            has_submodules=data.get("submodules", False),
            common_deployment=PackageDeploymentDetails.parse(data, "dotfiles"),
            # Variants stow nothing unless they name a dotfiles_dir. Defaulting
            # to "dotfiles" here would make a variant that only lists
            # directories restow the common dir, and unstow it on every other
            # tag or OS.
            tagged_deployment={
                SystemTag.parse_require(tag): PackageDeploymentDetails.parse(
                    data["tags"][tag], None
                )
                for tag in data.get("tags", [])
            },
            os_deployment={
                OS.parse_require(os): PackageDeploymentDetails.parse(
                    data["os"][os], None
                )
                for os in data.get("os", [])
            },
        )

    @classmethod
    def load(cls, dir: Path) -> Self:
        for alt_settings_path in _settings_file_names:
            settings_path = dir / alt_settings_path

            if settings_path.exists():
                with settings_path.open("r") as f:
                    settings = yaml.safe_load(f) or {}
                    break
        else:
            logger.debug("Could not find settings file for %s", dir.name)
            settings = {}

        return cls.parse(dir, settings)
