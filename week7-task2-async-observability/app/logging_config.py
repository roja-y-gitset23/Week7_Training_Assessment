import json
import logging
import sys

_logger = logging.getLogger("app")
if not _logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(message)s"))
    _logger.addHandler(handler)
    _logger.setLevel(logging.INFO)
    _logger.propagate = False


def log_json(**fields):
    _logger.info(json.dumps(fields))