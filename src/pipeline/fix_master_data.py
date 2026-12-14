"""Step 2: check the material master and add any missing records.

Runs sql/01_check_master_data.sql, then sql/02_fix_master_data.sql, then checks again.
Run: python src/pipeline/fix_master_data.py
"""
import logging

import pandas as pd
from sqlalchemy import text

from config import SQL, get_engine

log = logging.getLogger(__name__)
CHECK_SQL = (SQL / "01_check_master_data.sql").read_text()
FIX_SQL = (SQL / "02_fix_master_data.sql").read_text()


def main():
    engine = get_engine()

    issues = pd.read_sql(text(CHECK_SQL), engine)
    log.info(f"Before the fix: {len(issues)} issue(s)\n{issues.to_string(index=False)}")

    with engine.begin() as con:                      # begin() saves the changes when the block ends
        con.execute(text(FIX_SQL))

    remaining = pd.read_sql(text(CHECK_SQL), engine)
    if len(remaining) > 0:                           # stop the pipeline if the fix did not work
        raise RuntimeError(f"Master data still has {len(remaining)} issue(s) after the fix")
    log.info("After the fix: 0 issues")


if __name__ == "__main__":
    main()