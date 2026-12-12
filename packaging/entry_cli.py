import sys

from docsorter.__main__ import main

sys.exit(main(sys.argv[1:] or ["--help"]))
