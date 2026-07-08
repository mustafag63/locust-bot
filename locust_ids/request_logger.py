"""HTTP-request-level navigation log for the KS comparison in http_level_comparison.py.

Equivalent of the ground-truth session_log.csv in MixedTrafficRunner.java, but
per-request rather than per-session: every simulated navigation is logged with
its persona and session id so the comparison script can reconstruct
inter-navigation gaps without needing a PCAP capture.
"""
import csv
import os
import threading

from locust import events

DEFAULT_LOG_PATH = os.environ.get(
    "LOCUST_NAV_LOG", os.path.join(os.path.dirname(os.path.abspath(__file__)), "nav_log.csv")
)

_lock = threading.Lock()
_file = None
_writer = None


_HEADER = ["timestamp", "persona", "session_id", "name", "response_time_ms", "exception", "is_session_start"]


def _open_writer(path: str):
    global _file, _writer
    is_new = not os.path.exists(path) or os.path.getsize(path) == 0
    _file = open(path, "a", newline="")
    _writer = csv.writer(_file)
    if is_new:
        _writer.writerow(_HEADER)
        _file.flush()


def _on_request(request_type, name, response_time, response_length, exception, context, start_time=None, **kwargs):
    persona = context.get("persona")
    session_id = context.get("session_id")
    if persona is None or session_id is None:
        return
    with _lock:
        _writer.writerow([
            f"{start_time:.6f}" if start_time is not None else "",
            persona, session_id, name,
            f"{response_time:.3f}" if response_time is not None else "",
            "1" if exception else "",
            "1" if context.get("is_session_start") else "",
        ])
        _file.flush()


def register(path: str = DEFAULT_LOG_PATH):
    _open_writer(path)
    events.request.add_listener(_on_request)
