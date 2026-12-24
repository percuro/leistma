"""Reading the files banks hand out: CAMT (XML) and CSV. Pure functions, no database.

`read_file` finds out what a file is and returns a ParsedFile: bookings, lines that were left out
or could not be read (each with its line and a reason), and the balances the file names.
"""

from app.services.importing.camt import looks_like_xml, read_camt
from app.services.importing.csv_files import read_csv
from app.services.importing.types import Mapping, ParsedFile


def read_file(data: bytes, mapping: Mapping | None = None) -> ParsedFile:
    if looks_like_xml(data):
        return read_camt(data)
    return read_csv(data, mapping)
