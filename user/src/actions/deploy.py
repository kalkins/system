import logging
from pathlib import Path
from typing import Dict, Set

from config import AppConfig, CommandsConfig
from package import Package, PackageDependencies
from props import AppProperties
from utils import get_packages, run_command
from package import PackageDeploymentDetails

logger = logging.getLogger(__file__)


def _install_dependencies(
    props: AppProperties,
    config: AppConfig,
    package: Package,
    details: PackageDeploymentDetails,
) -> None:
    if not props.steps.install:
        logger.debug("Skipping installation of dependencies")
        return

    dependency_sources: PackageDependencies | None = (
        details.dependencies.get(config.distro) if details.dependencies else None
    )

    if not dependency_sources:
        return

    commands_config = config.commands or CommandsConfig.default()
    command_variants = commands_config.install.get(config.distro)

    if not command_variants:
        logger.warning(
            "Package %s has dependencies, but no install command is configured for distro %s",
            package.name,
            config.distro,
        )
        return

    for source, dependencies in dependency_sources.items():
        command = command_variants.sources.get(source)

        if not command:
            logger.warning(
                "Package %s has dependencies in source '%s', but no install command is configured for that source",
                package.name,
                source,
            )
            return

        logger.debug("Installing packages for %s", package.name)
        run_command(
            command=command.command,
            args=[*command.args, *dependencies],
            sudo=command.sudo,
            dry_run=props.dry_run,
        )


def _run_extra_setup(props: AppProperties, package: Package) -> None:
    if not props.steps.extra_setup:
        logger.debug("Skipping extra setup")
        return

    if package.has_makefile:
        logger.debug("Running make")
        run_command("make", ["-C", package.path], dry_run=props.dry_run)

    if package.has_submodules:
        logger.debug("Initializing submodules")
        run_command(
            "git",
            ["submodule", "update", "--init", "--recursive", package.path],
            dry_run=props.dry_run,
        )


def _folded_symlink(path: Path, packages_dir: Path) -> Path | None:
    """Return the first existing component of path that is a symlink into
    the packages dir, i.e. a directory stow has folded."""
    packages_dir = packages_dir.resolve()

    for component in [path, *path.parents]:
        if component.is_symlink() and component.resolve().is_relative_to(
            packages_dir
        ):
            return component

    return None


def _create_directories(
    props: AppProperties, package: Package, details: PackageDeploymentDetails
) -> None:
    if not props.steps.deploy:
        logger.debug("Skipping directory creation")
        return

    for directory in details.directories:
        # Creating it through a folded symlink would put it in the repo
        if folded := _folded_symlink(directory.path, package.path.parent):
            logger.warning(
                "Not creating %s: %s is a symlink into the packages dir, so stow "
                "has folded it. Move anything in it that does not belong in the "
                "repo out, replace the symlink with a real directory, and deploy "
                "again",
                directory.path,
                folded,
            )
            continue

        run_command("mkdir", ["-p", directory.path], dry_run=props.dry_run)

        if directory.mode is not None:
            run_command(
                "chmod", [f"{directory.mode:o}", directory.path], dry_run=props.dry_run
            )


def _deploy_dotfiles(
    props: AppProperties, package: Package, details: PackageDeploymentDetails
) -> None:
    if not props.steps.deploy:
        logger.debug("Skipping dotfiles deployment")
        return

    if details.dotfiles_dir is None:
        return

    dotfiles_path = package.path / details.dotfiles_dir

    if dotfiles_path.exists():
        logger.debug("Deploying dotfiles")
        run_command(
            "stow",
            [
                "-R",
                "-d",
                package.path,
                "-t",
                details.target_dir,
                details.dotfiles_dir,
            ],
            dry_run=props.dry_run,
        )


def _undeploy_dotfiles(
    props: AppProperties,
    package: Package,
    details: PackageDeploymentDetails,
) -> None:
    if not props.steps.undeploy:
        logger.debug("Skipping unlinking dotfiles")
        return

    if details.dotfiles_dir is None:
        return

    dotfiles_path = package.path / details.dotfiles_dir

    if dotfiles_path.exists():
        logger.debug("Unlinking dotfiles")
        run_command(
            "stow",
            [
                "-D",
                "-d",
                package.path,
                "-t",
                details.target_dir,
                details.dotfiles_dir,
            ],
            dry_run=props.dry_run,
        )


def _deploy_variants[K](
    props: AppProperties,
    config: AppConfig,
    package: Package,
    variants: Dict[K, PackageDeploymentDetails],
    active: Set[K],
) -> None:
    for key, details in variants.items():
        print()
        if key in active:
            print(f"Deploying {package.name} - {key}")
            _install_dependencies(props, config, package, details)
            _create_directories(props, package, details)
            _deploy_dotfiles(props, package, details)
        else:
            print(f"Removing {package.name} - {key}")
            _undeploy_dotfiles(props, package, details)


def deploy(props: AppProperties, config: AppConfig) -> None:
    all_packages = get_packages(props.packages_dir)

    selected_packages = [p for p in all_packages if p.name in config.selected_packages]

    deselected_packages = [
        p for p in all_packages if p.name not in config.selected_packages
    ]

    for package in deselected_packages:
        print()
        print(f"Removing {package.name}")
        _undeploy_dotfiles(props, package, package.common_deployment)

        for variants in [package.tagged_deployment, package.os_deployment]:
            for key, details in variants.items():
                print(f"Removing {package.name} - {key}")
                _undeploy_dotfiles(props, package, details)

    for package in selected_packages:
        print()
        print(f"Deploying {package.name}")
        _install_dependencies(props, config, package, package.common_deployment)
        _run_extra_setup(props, package)
        _create_directories(props, package, package.common_deployment)
        _deploy_dotfiles(props, package, package.common_deployment)

        _deploy_variants(
            props, config, package, package.tagged_deployment, config.tags
        )
        _deploy_variants(
            props, config, package, package.os_deployment, {config.distro.os}
        )
