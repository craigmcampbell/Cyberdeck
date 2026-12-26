"""Route only explicitly automated evaluations through the separate diagnostic queue."""
import sys

from cyberdeck_tools import cli


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] in (["evaluate"], ["results"]):
        if "--automated" in args:
            from .queue import execute
            return execute(args)
        if "-h" in args or "--help" in args:
            print("For unattended diagnostics and evidence replay, add --automated --help.")
    return cli.main(args)
