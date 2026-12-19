# Log level for project loggers (Eca, FractalCountTriangle): DEBUG | INFO | WARNING ...
export LOG_LEVEL=DEBUG

rm *.png
poetry run python  src/app_mm.py

# Read the binary seed files exported by the web app (/get_init_state) with the existing Eca loaders.
# Layout: [4B LE cell count][np.packbits(cells)] + optional [JSON config][4B LE length][b"ECAMETA1"]
poetry run python - init_state_*.bin <<'EOF'
import sys
sys.path.insert(0, "src")
import ca_class

for path in sys.argv[1:]:
    payload, meta = ca_class.Eca.read_file(path)
    eca = ca_class.Eca.from_file(path)          # checks the stored seed hash, if any
    meta = meta or {}
    print(f"{path}: cells={len(eca.init_state)} header={int.from_bytes(payload[:4], 'little')} "
          f"hash={eca.init_state_hash()} rule={meta.get('rule_number', 'n/a')} "
          f"evolutions={meta.get('evolutions', 'n/a')} trailer={'yes' if meta else 'no'}")
EOF

poetry run python  src/app_fra_tcount.py 2&> test-fra-count.log

open *.png