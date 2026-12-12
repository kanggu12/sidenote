"""The certificates an https request of this server's own is checked against: the system's.

Python looks for them in a file where its own build keeps one. The app's Python was built on another machine, and on a Mac
that file is not there: every request through urllib failed its check, so no new release was ever noticed and the plan's
usage stayed empty. truststore asks the system itself (macOS's and Windows' stores, a company's own certificates among
them, and on Linux the distribution's file wherever it is), as httpx2 does for the other requests."""
from __future__ import annotations

import ssl


def context() -> ssl.SSLContext:
    try:
        import truststore
    except ImportError:          # a checkout without the server's packages (./sidenote's own tools): Python's way
        return ssl.create_default_context()
    return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
