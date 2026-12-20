"""Pair the firmware with the local backend without putting the reader key in Git."""
import os
from pathlib import Path
import secrets

Import("env")

project = Path(env.subst("$PROJECT_DIR"))
key = os.getenv("CARD_READER_KEY")
if not key:
    key_file = project.parents[2] / "backend" / ".card-reader-key"
    if not key_file.exists():
        with key_file.open("x", encoding="ascii") as stream:
            stream.write(secrets.token_hex(32))
    key = key_file.read_text(encoding="ascii").strip()
if len(key) != 64 or any(ch not in "0123456789abcdefABCDEF" for ch in key):
    raise ValueError("CARD_READER_KEY must be 64 hex characters")

generated = project / ".pio" / "generated"
generated.mkdir(parents=True, exist_ok=True)
header = generated / "reader_key.h"
content = '#pragma once\n#define CARD_READER_KEY "' + key + '"\n'
if not header.exists() or header.read_text(encoding="ascii") != content:
    header.write_text(content, encoding="ascii")
env.Append(CPPPATH=[str(generated)])
