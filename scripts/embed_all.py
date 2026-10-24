import time

from app.db import get_conn, images_needing_vectors, log_call, migrate, save_vector
from app.embeddings import EMBED_MODEL, embed_text


def main():
    migrate()
    conn = get_conn()
    todo = images_needing_vectors(conn)
    print(len(todo), "images need vectors")

    for row in todo:
        # Subject + caption gives the embedding the specific name as well as the scene
        text = f"{row['subject']}. {row['caption']}"
        try:
            vec, usage = embed_text(text)
            save_vector(conn, row["id"], vec, EMBED_MODEL)
            log_call(conn, "embedding", row["id"], usage)
            print("embedded", row["filename"])
        except Exception as e:
            print("FAILED", row["filename"], e)
        time.sleep(1)

    conn.close()


if __name__ == "__main__":
    main()