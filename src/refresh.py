"""Run collection, training and consistency checks as one logged refresh."""

import argparse
import json
import logging
import os
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

from .build import build
from .config import DB
from .data_collection import collect
from .validate import validate

LOG = logging.getLogger(__name__)
STATUS = DB.parent / "pipeline_status.json"


def status(state, stage):
    event = {"status": state, "stage": stage, "timestamp_utc": datetime.now(UTC).isoformat()}
    LOG.info(json.dumps(event))
    with NamedTemporaryFile(mode="w", dir=STATUS.parent, delete=False) as stream:
        json.dump(event, stream)
        path = Path(stream.name)
    path.replace(STATUS)


def refresh(force=False):
    lock = DB.parent / "refresh.lock"
    with lock.open("x") as stream:
        stream.write(str(os.getpid()))
    stage = "collection"
    try:
        status("running", stage)
        collect(force)
        stage = "build"
        status("running", stage)
        build()
        stage = "validation"
        validate()
        status("completed", stage)
    except Exception:
        status("failed", stage)
        raise
    finally:
        lock.unlink()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--force", action="store_true", help="Re-download the pinned national archive and ERA5 inputs"
    )
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    refresh(parser.parse_args().force)
