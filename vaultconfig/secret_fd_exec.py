"""Internal helper that maps inherited descriptors before replacing itself."""

from __future__ import annotations

import os
import sys


def _close(descriptor: int) -> None:
    try:
        os.close(descriptor)
    except OSError:
        pass


def _map_descriptors(mappings: list[tuple[int, int]]) -> None:
    targets = {target for _, target in mappings}
    staged: list[tuple[int, int]] = []
    skipped: list[int] = []
    try:
        for source, target in mappings:
            while True:
                duplicate = os.dup(source)
                if duplicate not in targets:
                    staged.append((duplicate, target))
                    break
                skipped.append(duplicate)
        for descriptor in skipped:
            _close(descriptor)
        for source, target in staged:
            os.dup2(source, target)
    except OSError:
        for descriptor, _ in staged:
            _close(descriptor)
        for descriptor in skipped:
            _close(descriptor)
        raise

    for descriptor, _ in staged:
        _close(descriptor)
    for source, _ in mappings:
        if source not in targets:
            _close(source)


def main() -> None:
    arguments = sys.argv[1:]
    mappings: list[tuple[int, int]] = []
    while arguments and arguments[0] == "--map":
        if len(arguments) < 2 or ":" not in arguments[1]:
            os._exit(126)
        source_text, target_text = arguments[1].split(":", 1)
        try:
            mappings.append((int(source_text), int(target_text)))
        except ValueError:
            os._exit(126)
        arguments = arguments[2:]

    if not arguments or arguments[0] != "--" or len(arguments) == 1:
        os._exit(126)
    command = arguments[1:]

    try:
        _map_descriptors(mappings)
        os.execvpe(command[0], command, os.environ)
    except OSError:
        os.write(2, b"secret child command could not be started\n")
        os._exit(126)


if __name__ == "__main__":
    main()
