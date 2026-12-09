import mimetypes
import time
from pathlib import Path

from app.db import (
    BudgetExceeded, check_budget, finish_job, get_conn, get_image_id,
    is_done, log_call, migrate, save_result, start_job, update_job,
)
from app.vision import tag_image

IMAGE_DIR = Path("data/images")
FLAG_BELOW = 0.7
EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def main():
    migrate()
    conn = get_conn()
    files = sorted(p for p in IMAGE_DIR.iterdir() if p.suffix.lower() in EXTS)
    todo = [p for p in files if not is_done(conn, p.name)]
    print(f"{len(files) - len(todo)} already done, {len(todo)} to tag")

    job_id = start_job(conn, "tag_images", len(todo))
    done = failed = 0
    try:
        for p in todo:
            check_budget(conn)
            mime = mimetypes.guess_type(p)[0] or "image/jpeg"
            try:
                tags, usage = tag_image(p.read_bytes(), mime)
                status = "flagged" if tags.confidence < FLAG_BELOW else "tagged"
                save_result(conn, p.name, status, tags=tags.model_dump(mode="json"))
                log_call(conn, "vision", get_image_id(conn, p.name), usage)
                done += 1
            except Exception as e:
                save_result(conn, p.name, "failed", error=str(e))
                status = "failed"
                failed += 1
            update_job(conn, job_id, done, failed)
            print(p.name, "->", status)
            time.sleep(4)  # stay under free-tier rate limits
    except BudgetExceeded as e:
        finish_job(conn, job_id, "stopped", str(e))
        print("STOPPED:", e)
    else:
        finish_job(conn, job_id, "done")
    conn.close()

if __name__ == "__main__":
    main()