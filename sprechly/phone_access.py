"""A second, encrypted server that lets a phone in the same network open the exercises.

It is off until it is switched on in Settings. The access code, the wrong attempts and the
sessions are kept in memory only, so switching it off or closing the app ends them all.
"""

import errno
import hmac
import ipaddress
import os
import secrets
import socket
import ssl
import struct
import sys
import time
from contextlib import suppress
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from http.server import ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer
from threading import Lock, Thread

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from sprechly import config
from sprechly.file_storage import write_file_atomic
from sprechly.qr_code import qr_modules, qr_path

# iPhones refuse certificates that are valid for more than 825 days (support.apple.com/103769).
CERTIFICATE_DAYS = 397
CODE_DIGITS = 8
SESSION_SECONDS = 12 * 60 * 60
WRONG_CODES_PER_ADDRESS = 5
WRONG_CODES_IN_TOTAL = 30
PAUSE_SECONDS = 5 * 60

PORT_COUNT = 10
# A port another program holds; WSAEACCES is a port Windows reserved.
PORT_TAKEN = {errno.EADDRINUSE, errno.EACCES, getattr(errno, "WSAEACCES", errno.EACCES)}
# A browser opens about six connections at a time.
CONNECTIONS_PER_ADDRESS = 32
CONNECTIONS_IN_TOTAL = 96
# How long the server waits for the next bytes, for a connection to pass the login, and for a whole request.
READ_SECONDS = 30
LOGIN_SECONDS = 20
REQUEST_SECONDS = 15 * 60


class PhoneAccessError(RuntimeError):
    """A message for the person in front of the computer."""


class WrongCode(Exception):
    """A message for the phone."""


class TooManyWrongCodes(WrongCode):
    """No code is checked for now, not even the right one."""


def _hardware_addresses():
    """The addresses of real network cards on Linux, which leaves out VPNs and containers."""
    if not sys.platform.startswith("linux"):
        return []
    import fcntl

    get_interface_address = 0x8915
    found = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        for _index, name in socket.if_nameindex():
            if Path("/sys/class/net", name, "device").exists():
                with suppress(OSError):
                    reply = fcntl.ioctl(probe, get_interface_address, struct.pack("256s", name.encode()))
                    found.append(socket.inet_ntoa(reply[20:24]))
    return found


def _main_address():
    """The address this computer uses towards other networks. Connecting UDP sends nothing."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe, suppress(OSError):
        probe.connect(("192.0.2.1", 9))
        return [probe.getsockname()[0]]
    return []


def _named_addresses():
    with suppress(OSError):
        return socket.gethostbyname_ex(socket.gethostname())[2]
    return []


def local_addresses():
    """This computer's own IPv4 addresses that a phone nearby can reach, the most likely one first."""
    main = _main_address()
    found = sorted(_hardware_addresses(), key=lambda address: address not in main) or [*main, *_named_addresses()]
    return [address for address in dict.fromkeys(found) if _in_local_network(ipaddress.ip_address(address))]


def _in_local_network(address):
    return not (address.is_global or address.is_loopback or address.is_link_local or address.is_unspecified)


def create_certificate(addresses, now):
    """A new private key and its self-signed certificate for these addresses, in one PEM text."""
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Sprechly")])
    # One day in the past, for a phone with a slow clock.
    start = now - timedelta(days=1)
    certificate = (
        x509.CertificateBuilder(issuer_name=name, subject_name=name, public_key=key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(start)
        .not_valid_after(start + timedelta(days=CERTIFICATE_DAYS))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .add_extension(x509.SubjectAlternativeName(
            [x509.IPAddress(ipaddress.ip_address(address)) for address in addresses]), critical=False)
        .sign(key, hashes.SHA256())
    )
    return key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption(),
    ) + certificate.public_bytes(serialization.Encoding.PEM)


def _server_context(path):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(path)
    return context


def _saved_context(path, addresses, now):
    """The saved certificate, or None when it is missing, damaged, expired or lacks one of the addresses."""
    try:
        certificate = x509.load_pem_x509_certificate(path.read_bytes())
        names = certificate.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        context = _server_context(path)
    except (OSError, ValueError, x509.ExtensionNotFound):
        return None
    covered = {str(address) for address in names.get_values_for_type(x509.IPAddress)}
    current = certificate.not_valid_before_utc <= now < certificate.not_valid_after_utc - timedelta(days=1)
    return context if current and covered.issuperset(addresses) else None


def certificate_context(addresses, now=None):
    """TLS settings with the saved certificate. It is kept as long as possible, because a phone
    asks again whether to trust the page after every new one."""
    now = now or datetime.now(timezone.utc)
    path = config.PHONE_CERTIFICATE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        path.parent.chmod(0o700)
        if path.exists():
            path.chmod(0o600)
    context = _saved_context(path, addresses, now)
    if context is None:
        write_file_atomic(path, create_certificate(addresses, now))
        context = _server_context(path)
    return context


class PhoneLogin:
    """The access code of one switch-on and the sessions of the phones that entered it."""

    def __init__(self, clock=time.time):
        self.code = f"{secrets.randbelow(10 ** CODE_DIGITS):0{CODE_DIGITS}d}"
        self._clock = clock
        self._lock = Lock()
        self._sessions = {}
        self._attempts = {}
        self._wrong_codes = 0

    @staticmethod
    def _key(token):
        # Only hashes are kept, so looking one up tells nothing about a real token.
        return sha256(token.encode("utf-8", "replace")).digest()

    @property
    def locked(self):
        return self._wrong_codes >= WRONG_CODES_IN_TOTAL

    def open_session(self, address, code, old_token=""):
        """Return the token of a new session, or raise WrongCode."""
        entered = "".join(character for character in code[:40] if character in "0123456789")
        now = self._clock()
        # Counted and compared under one lock, so many tries at once don't get past the limit.
        with self._lock:
            if self.locked:
                raise TooManyWrongCodes("Too many wrong codes. Turn phone access off and on again on your "
                                        "computer, then use the new code.")
            wrong, pause_end = self._attempts.get(address, (0, 0))
            if pause_end > now:
                raise TooManyWrongCodes("Too many wrong codes. Wait 5 minutes, then try again.")
            if not hmac.compare_digest(entered, self.code):
                self._wrong_codes += 1
                wrong += 1
                self._attempts[address] = (
                    (0, now + PAUSE_SECONDS) if wrong == WRONG_CODES_PER_ADDRESS else (wrong, 0))
                raise WrongCode("This code is not right. Check it on your computer.")
            self._attempts.pop(address, None)
            token = secrets.token_urlsafe(32)
            self._sessions.pop(self._key(old_token), None)
            self._sessions = {key: end for key, end in self._sessions.items() if end > now}
            self._sessions[self._key(token)] = now + SESSION_SECONDS
            return token

    def knows(self, token):
        return self._sessions.get(self._key(token), 0) > self._clock()

    def session_count(self):
        now = self._clock()
        with self._lock:
            return sum(end > now for end in self._sessions.values())


def _cut(connection):
    # Not SSLSocket.shutdown: it turns the encryption off, and another thread may still be sending.
    with suppress(OSError):
        socket.socket.shutdown(connection, socket.SHUT_RDWR)


class PhoneServer(ThreadingHTTPServer):
    """Only accepts connections in its main loop. Handshake, login and answers run in a thread
    per connection, and none of them can last forever or use up all connections."""

    request_queue_size = 128
    # On Windows this option would let another program share the port.
    allow_reuse_address = os.name != "nt"

    def __init__(self, address, handler_class, login, addresses, context):
        self.login = login
        self.addresses = addresses
        self.context = context
        self.language = "en"
        self._connections = {}
        self._connections_lock = Lock()
        self._stopped = False
        super().__init__(address, handler_class)

    def server_bind(self):
        # HTTPServer also looks up this computer's name, which can take seconds without internet.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def own_host(self, connection):
        """The only Host header that is right on this connection: the address it came in on."""
        address, port = connection.getsockname()[:2]
        return f"{address}:{port}"

    def verify_request(self, request, client_address):
        try:
            known = request.getsockname()[0] in self.addresses
        except OSError:
            return False
        with self._connections_lock:
            clients = [client for client, _end in self._connections.values()]
            if (not known or self._stopped or len(clients) >= CONNECTIONS_IN_TOTAL
                    or clients.count(client_address[0]) >= CONNECTIONS_PER_ADDRESS):
                return False
            self._connections[request] = client_address[0], time.monotonic() + LOGIN_SECONDS
        return True

    def finish_request(self, request, client_address):
        request.settimeout(READ_SECONDS)
        first = request.recv(1, socket.MSG_PEEK)
        if first != b"\x16":
            # No TLS: the address was opened without https://.
            if first:
                self._redirect_to_https(request)
            return
        connection = self.context.wrap_socket(request, server_side=True, do_handshake_on_connect=False)
        try:
            with self._connections_lock:
                if self._stopped:
                    return
                self._connections[connection] = self._connections.pop(request)
            connection.do_handshake()
            super().finish_request(connection, client_address)
        finally:
            self.close_request(connection)

    def _redirect_to_https(self, request):
        request.recv(65536)
        request.sendall((
            f"HTTP/1.1 307 Temporary Redirect\r\nLocation: https://{self.own_host(request)}/\r\n"
            "Content-Length: 0\r\nConnection: close\r\n\r\n"
        ).encode("ascii"))

    def allow_long_request(self, connection):
        """Called after the login: uploads, long answers and the check of a recording need more time."""
        with self._connections_lock:
            if connection in self._connections:
                client, _end = self._connections[connection]
                self._connections[connection] = client, time.monotonic() + REQUEST_SECONDS

    def close_request(self, request):
        with self._connections_lock:
            self._connections.pop(request, None)
        super().close_request(request)

    def service_actions(self):
        # Runs about twice a second between new connections.
        now = time.monotonic()
        with self._connections_lock:
            late = [connection for connection, (_client, end) in self._connections.items() if end <= now]
        for connection in late:
            _cut(connection)

    def handle_error(self, request, client_address):
        # Phones leave, sleep and lose the network all the time.
        if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError, ssl.SSLError)):
            super().handle_error(request, client_address)

    def stop(self):
        """Close every connection at once, then the port."""
        with self._connections_lock:
            self._stopped = True
            connections = list(self._connections)
        for connection in connections:
            _cut(connection)
        self.shutdown()
        self.server_close()


class PhoneAccess:
    """The switch in Settings. It starts off, and only the learner turns it on."""

    def __init__(self, handler_class):
        self._handler_class = handler_class
        self._lock = Lock()
        self._server = None

    def switch(self, enabled, language="en"):
        """A phone has no Settings, so it uses the language of the app on the computer."""
        with self._lock:
            if enabled:
                self._server = self._server or self._start()
                self._server.language = "de" if language == "de" else "en"
            elif self._server is not None:
                self._server.stop()
                self._server = None
            return self._status()

    def status(self):
        with self._lock:
            return self._status()

    @staticmethod
    def _addresses():
        return local_addresses() if config.PHONE_HOST == "0.0.0.0" else [config.PHONE_HOST]

    def _start(self):
        addresses = self._addresses()
        if not addresses:
            raise PhoneAccessError(
                "This computer is not in a network right now. Connect it to your Wi-Fi, then turn this on again.")
        try:
            context = certificate_context(addresses)
        except OSError as exc:
            raise PhoneAccessError(
                "Could not save the certificate for your phone. Check your free disk space.") from exc
        ports = range(config.PHONE_PORT, min(config.PHONE_PORT + PORT_COUNT, 65536))
        for port in ports:
            try:
                server = PhoneServer((config.PHONE_HOST, port), self._handler_class, PhoneLogin(), addresses, context)
            except OSError as exc:
                if exc.errno not in PORT_TAKEN:
                    raise PhoneAccessError(f"Phone access could not start on port {port}.") from exc
            else:
                Thread(target=server.serve_forever, daemon=True).start()
                return server
        raise PhoneAccessError(f"Ports {ports[0]} to {ports[-1]} are all used by other programs.")

    def _status(self):
        server = self._server
        if server is None:
            return {"enabled": False}
        self._follow_addresses(server)
        port = server.server_address[1]
        links = [f"https://{address}:{port}" for address in server.addresses]
        # The part after # stays on the phone: browsers never send it to a server.
        modules = qr_modules(f"{links[0]}/login#code={server.login.code}") if links else []
        return {
            "enabled": True,
            "language": server.language,
            "links": links,
            "port": port,
            "code": server.login.code,
            "locked": server.login.locked,
            "qr": {"size": len(modules), "path": qr_path(modules)},
            "phones": server.login.session_count(),
        }

    def _follow_addresses(self, server):
        """A laptop can change its network while the switch is on."""
        addresses = self._addresses()
        if addresses and not set(addresses) <= set(server.addresses):
            with suppress(OSError):
                server.context = certificate_context(addresses)
        server.addresses = addresses
