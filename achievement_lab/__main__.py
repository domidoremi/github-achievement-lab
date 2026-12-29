import sys

from .cli import main

# Keep Chinese text and JSON portable when Windows redirects stdout/stderr.
sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

raise SystemExit(main())
