"""Reviewed exact public-domain edition; never authorize by ID alone."""
import hashlib
import json

SBLM_SOURCE = "https://ebible.org/find/details.php?id=spablm"
SBLM_ROWS = 38058
# Canonical ordered [book_id,chapter,verse,text] JSON lines, UTF-8.
# Publisher edition 2026-10-30, imported USFX SHA256
# 5fa19687446e45eec17282b5859cac25424bfe4b5f0e07bd9d8cce2027731dcf.
SBLM_DIGEST = "9b794d8525559fc95f5971e73b86fd2299ef62ad742d86a92d52a0c425d41e97"

def verified_editions(conn):
    row = conn.execute("SELECT source_url FROM translations WHERE id=?", ("spablm",)).fetchone()
    if row is None or row[0] != SBLM_SOURCE:
        return ()
    digest = hashlib.sha256()
    count = 0
    for row in conn.execute(
        "SELECT book_id,chapter,verse,text FROM verses WHERE translation_id=? ORDER BY book_id,chapter,verse",
        ("spablm",)
    ):
        count += 1
        if count > SBLM_ROWS:
            return ()
        digest.update(json.dumps(tuple(row), ensure_ascii=False, separators=(",", ":")).encode() + b"\n")
    return ("spablm",) if count == SBLM_ROWS and digest.hexdigest() == SBLM_DIGEST else ()
