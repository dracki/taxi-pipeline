import logging
import sys
from datetime import date

from taxi import config, database, source
from taxi.transform import clean

log = logging.getLogger("taxi")


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            logging.FileHandler("taxi.log", encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )
    try:
        conn = database.connect()
        # python -m taxi.main 2026-10-05 reloads the given day
        if len(sys.argv) > 1:
            day = date.fromisoformat(sys.argv[1])
        else:
            day = database.next_day(conn, config.START_DATE)

        # stop if any file is missing, otherwise the watermark would skip this day
        files = [source.file_for(config.DATA_DIR, t, day) for t in source.PREFIXES]
        missing = [f.name for f in files if not f.exists()]
        if missing:
            log.warning("%s: missing files %s, nothing loaded", day, missing)
            return
        database.save_zones(conn, source.read_zones(config.DATA_DIR))
        raw = source.read_day(config.DATA_DIR, day)
        cleaned = clean(raw)
        database.save_bronze(conn, raw)
        database.save_silver(conn, cleaned, day)
        log.info("%s: read %d, rejected %d, saved %d",
                 day, len(raw), len(raw) - len(cleaned), len(cleaned))
    except Exception:
        log.exception("Load failed")
        sys.exit(1)


if __name__ == "__main__":
    main()