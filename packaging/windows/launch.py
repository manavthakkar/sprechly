"""Start Sprechly from the Windows Start menu and open it in the browser."""
import errno
import http.client
import json
import os
import sys
import time
import traceback
import webbrowser
from pathlib import Path
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener

from sprechly import instance_lock
from sprechly.config import BROWSER_PORT_PATH, INSTANCE_LOCK_PATH, LIBRARY_DIR, LIBRARY_LOCK_PATH, STATS_PATH
from sprechly.file_storage import write_file_atomic

PORTS = range(8000, 8010)
# A port another program holds; WSAEACCES is a port Windows reserved.
PORT_TAKEN = {errno.EADDRINUSE, errno.EACCES, getattr(errno, "WSAEACCES", errno.EACCES)}


class NoRedirects(HTTPRedirectHandler):
    # The answer must come from the port asked, not a page it points to.
    def redirect_request(self, *_args):
        return None


def app_url(port):
    return f"http://127.0.0.1:{port}"


def same_path(a, b):
    return os.path.normcase(os.path.normpath(str(a))) == os.path.normcase(os.path.normpath(str(b)))


def serves_library(port, library_dir=LIBRARY_DIR, stats_path=STATS_PATH):
    """Whether the Sprechly on this port uses this library and data folder (stats stand
    for cards, writing and accounts too). Other programs can use the port."""
    try:
        with build_opener(ProxyHandler({}), NoRedirects).open(f"{app_url(port)}/api/status", timeout=5) as response:
            status = json.load(response)
        return same_path(status["library_dir"], library_dir) and same_path(status["stats_path"], stats_path)
    except (OSError, http.client.HTTPException, ValueError, AttributeError, TypeError, KeyError):
        return False


def running_port(path, seconds=60, is_ready=serves_library):
    """The port of the Sprechly that holds the lock, once it answers.
    Waits rather than start a second copy, which would overwrite this one's changes."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        port = instance_lock.read_port(path)
        if port and is_ready(port):
            return port
        time.sleep(0.5)
    return None


def port_order(preferred, ports=PORTS):
    """The usual port first: the browser keeps drafts and settings per port."""
    return [preferred] * (preferred in ports) + [port for port in ports if port != preferred]


def bind_server(make_server, ports):
    """Bind the first port another program does not use."""
    for port in ports:
        try:
            return make_server(port)
        except OSError as exc:
            if exc.errno not in PORT_TAKEN:
                raise
    raise RuntimeError(f"Ports {min(ports)} to {max(ports)} are all used by other programs.")


def bind_usual_port(make_server, path=BROWSER_PORT_PATH, ports=PORTS):
    """Bind the port Sprechly always uses, or another one while a program blocks it.
    Returns the server and the usual port."""
    preferred = instance_lock.read_port(path)
    httpd = bind_server(make_server, port_order(preferred, ports))
    if preferred not in ports:
        # Kept when another program blocks it for a while, so drafts return with it.
        preferred = httpd.server_address[1]
        write_file_atomic(path, str(preferred))
    return httpd, preferred


def main():
    locks, blocked = instance_lock.hold_all([INSTANCE_LOCK_PATH, LIBRARY_LOCK_PATH])
    if locks is None:
        port = running_port(blocked)
        if port is None:
            raise RuntimeError("Sprechly is already running but does not answer. Close its window and start it again.")
        webbrowser.open(app_url(port))
        return

    os.system("title Sprechly")
    print("Starting Sprechly. It opens in your browser.\n")
    print("Keep this window open while you use Sprechly. Close it to quit.\n")
    # Settings > Downloads runs the bundled uv, which builds the voice and translation on
    # this Python because the Visual C++ runtime they need is next to it.
    python_dir = Path(sys.executable).parent
    os.environ["PATH"] = os.pathsep.join([str(python_dir), str(python_dir / "Scripts"), os.environ["PATH"]])
    os.environ["UV_PYTHON_PREFERENCE"] = "only-system"
    # Compile while downloading, not when the first text is created.
    os.environ["UV_COMPILE_BYTECODE"] = "1"

    import server

    server.SprechlyHandler.log_request = lambda *args: None
    httpd, preferred = bind_usual_port(
        lambda port: server.SprechlyServer(("127.0.0.1", port), server.SprechlyHandler))
    port = httpd.server_address[1]
    if preferred in PORTS and port != preferred:
        print(f"Port {preferred} is used by another program, so Sprechly uses {port} this time.")
        print(f"Unsaved drafts from earlier show again when Sprechly is back on {preferred}.\n")
    # The page waits in the server's queue until it starts serving below.
    webbrowser.open(app_url(port))
    server.serve(httpd, locks)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except Exception:
        traceback.print_exc()
        input("\nSprechly could not start. Press Enter to close this window.")
        sys.exit(1)
