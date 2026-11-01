"""Open the window: ``python -m shironeko.gui`` -- through the launcher, which logs every start
and shows a failure that comes before the window can (C-17)."""

from shironeko.gui.launch import main

raise SystemExit(main())
