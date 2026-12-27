import sqlite3
import tempfile
from datetime import date
from http import HTTPStatus

from sprechly import backup
from sprechly.routes.request_guard import require_local_app_request


def download(handler):
    if not require_local_app_request(handler):
        return
    if handler.headers.get("Sec-Fetch-Site") in {"cross-site", "same-site"}:
        return handler.respond_json(HTTPStatus.FORBIDDEN, {"error": "Download from Sprechly settings."})
    # The system temp folder can be a small one in memory.
    with tempfile.TemporaryFile(dir=handler.app.STATS_PATH.parent) as stream:
        try:
            backup.export_backup(handler.app, stream)
        except backup.BackupError as exc:
            return handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        except (OSError, sqlite3.Error, ValueError, AttributeError, TypeError, RuntimeError, OverflowError):
            return handler.respond_json(HTTPStatus.BAD_REQUEST, {
                "error": "Could not back up your data. Check your saved files and free disk space.",
            })
        handler.send_response(HTTPStatus.OK)
        handler.send_header("Content-Type", "application/zip")
        handler.send_header("Content-Disposition", f'attachment; filename="sprechly-{date.today()}.zip"')
        handler.send_header("Content-Length", str(stream.tell()))
        handler.end_headers()
        stream.seek(0)
        handler.copyfile(stream, handler.wfile)


def restore(handler):
    if not require_local_app_request(handler):
        return
    if (handler.headers.get("Content-Type") != "application/zip"
            or handler.headers.get("X-Sprechly-Restore") != "replace"
            or handler.headers.get("Sec-Fetch-Site") in {"cross-site", "same-site"}):
        return handler.respond_json(HTTPStatus.FORBIDDEN, {"error": "Confirm the restore in Sprechly settings."})
    try:
        remaining = int(handler.headers.get("Content-Length", "0"))
        if remaining <= 0 or remaining > backup.MAX_BYTES:
            return handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": "Choose a ZIP file up to 32 GB."})
        with tempfile.TemporaryFile(dir=handler.app.STATS_PATH.parent) as stream:
            while remaining:
                chunk = handler.rfile.read(min(remaining, 1024 * 1024))
                if not chunk:
                    raise ValueError
                stream.write(chunk)
                remaining -= len(chunk)
            recovery, manual = backup.restore_backup(handler.app, stream)
    except BlockingIOError:
        return handler.respond_json(HTTPStatus.CONFLICT, {"error": "Finish other saves and imports, then try again."})
    except backup.RollbackError as exc:
        return handler.respond_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
    except backup.BackupError as exc:
        return handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
    except (ValueError, TypeError, AttributeError, RuntimeError):
        return handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": backup.INVALID})
    except (OSError, sqlite3.Error):
        # The old data is intact. Only a failed rollback returns 500.
        return handler.respond_json(HTTPStatus.SERVICE_UNAVAILABLE, {
            "error": "Could not restore your backup. Check your saved files and free disk space.",
        })
    handler.respond_json(HTTPStatus.OK, {
        "ok": True, "recovery_path": recovery, "manual_recovery_path": manual,
    })
