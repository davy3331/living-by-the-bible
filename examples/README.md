# Example sessions

The `scenario-A.txt` through `scenario-E.txt` files show the default offline Scripture readings. The corresponding `-full.txt` files show the complete analysis from `livingbible ask --full`. Both sets were generated on 2026-12-09 from the pinned corpus.

| File | Scenario |
|---|---|
| `scenario-A.txt` | Overwork, employer, health, and family |
| `scenario-B.txt` | Exodus 21:23–25 and Matthew 5:38–42 |
| `scenario-C.txt` | John 7:53–8:11 (textual criticism) |
| `scenario-D.txt` | Forgiveness, restitution, and revenge |
| `scenario-E.txt` | A modern choice without a direct rule |

After building the corpus, run this command from the project root to regenerate the files.

```sh
PYTHONPATH=src python3 - <<'PY'
from pathlib import Path
import subprocess
import sys

from tests.acceptance.test_scenarios import CASES

for scenario in "ABCDE":
    for suffix, flags in (("", []), ("-full", ["--full"])):
        report = subprocess.run([sys.executable, "-m", "livingbible", "ask", *flags],
                                input=CASES[scenario].encode("utf-8"), stdout=subprocess.PIPE, check=True)
        Path(f"examples/scenario-{scenario}{suffix}.txt").write_bytes(report.stdout)
PY
```

**License of these files.** The files quote original-language text from TAHOT (CC BY 4.0, STEPBible.org and Tyndale House Cambridge), SBLGNT (CC BY 4.0, Society of Biblical Literature and Logos Bible Software), and the Swete Septuagint digitization (CC BY-SA 4.0). Because they contain CC BY-SA 4.0 material, these example files are distributed under CC BY-SA 4.0. See `../NOTICE.md`.
