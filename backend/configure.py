import argparse
import json
import sys
from pathlib import Path

from .modules.configuration import inspect_device, start_lab, validate_configuration
from .modules.topology import MANIFEST_PATH, ConfigurationError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validează și inspectează configurația laboratorului NetLab.")
    parser.add_argument("--manifest", type=Path, default=MANIFEST_PATH, help="Cale către manifestul JSON.")
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("validate", help="Validează manifestul și compară cu Compose.")
    commands.add_parser("inspect", help="Compară configurația așteptată cu cea din containere.")
    start = commands.add_parser("start", help="Validează configurația și pornește laboratorul.")
    start.add_argument("--build", action="store_true", help="Construiește imaginile înainte de pornire.")
    args = parser.parse_args(argv)

    try:
        if args.action == "start":
            start_lab(args.manifest, build=args.build)
            print("Configurația este validă. Laboratorul NetLab este pornit.")
            return 0
        topology = validate_configuration(args.manifest)
        if args.action == "validate":
            print(f"Configurație validă: {len(topology.nodes)} noduri, {len(topology.links)} legături, "
                  f"{len(topology.devices)} containere și {len(topology.subnets)} rețele.")
            return 0
        devices = [inspect_device(topology, node) for node in topology.devices]
        matches = not any(device["differences"] for device in devices)
        print(json.dumps({"matches": matches, "devices": devices}, ensure_ascii=False, indent=2))
        return 0 if matches else 1
    except ConfigurationError as exc:
        print(f"Eroare NetLab: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
