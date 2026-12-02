"""Print content-free reports for synthetic EDF, WFDB and aECG inputs.

Run from the source checkout: python examples/multimodal/waveform_reports.py

Every input is built in memory and seeded with identifying-looking sentinels
(patient names, record names, annotation text). The printed JSON carries only
counts, statuses, codes, a digest and the readers' non-diagnostic notices; no
file is read or written and no network is used.
"""

import json
import struct

from openmed.multimodal.aecg import read_aecg
from openmed.multimodal.edf import EdfError, read_edf
from openmed.multimodal.wfdb import read_wfdb_record


def _field(value, width):
    encoded = str(value).encode("ascii")
    return encoded.ljust(width, b" ")


def synthetic_edf():
    """Return two one-second EDF+C records: one ECG lead plus annotations."""
    channels = (
        ("ECG II", "", "mV", -1, 1, -2, 2, "", 4, ""),
        ("EDF Annotations", "", "", -1, 1, -32768, 32767, "", 128, ""),
    )
    fixed = b"".join(
        _field(value, width)
        for value, width in zip(
            (
                "0",
                "SYNTHETIC_PATIENT Jane Example",
                "SYNTHETIC_RECORDING",
                "09.10.26",
                "12.34.56",
                256 * (len(channels) + 1),
                "EDF+C",
                2,
                1,
                len(channels),
            ),
            (8, 80, 80, 8, 8, 8, 44, 8, 8, 4),
            strict=True,
        )
    )
    header = fixed + b"".join(
        _field(channel[column], width)
        for column, width in enumerate((16, 80, 8, 8, 8, 8, 8, 80, 8, 32))
        for channel in channels
    )
    records = b""
    for onset, samples in (("+0", (-2, -1, 0, 2)), ("+1", (2, 0, -1, -2))):
        tal = (
            onset.encode()
            + b"\x14\x14\x00"
            + onset.encode()
            + b"\x15"
            + b"0.5\x14SYNTHETIC_ANNOTATION\x14\x00"
        )
        records += struct.pack("<4h", *samples) + tal.ljust(256, b"\x00")
    return header + records


def synthetic_wfdb():
    """Return a format-16 header, its signal bytes and MIT annotations."""
    header = (
        b"SYNTHETIC_RECORD_NAME 2 250 3 12:00:00 01/01/2000\n"
        b"/synthetic/private/signal.dat 16 200(17)/mV 12 0 -2048 -1 0 II\n"
        b"/synthetic/private/signal.dat 16 1000/uV 12 23 -1 -1 0 V1\n"
        b"# SYNTHETIC_COMMENT_NAME age=77 diagnosis=example-only\n"
    )
    # Interleaved frames: (-2048, -1), (2047, 0), (0, 0).
    signal = struct.pack("<6h", -2048, -1, 2047, 0, 0, 0)
    aux = b"SYNTHETIC_AUXILIARY_TEXT"
    annotations = (
        struct.pack("<H", 1 * 1024 + 0)
        + struct.pack("<H", 63 * 1024 + len(aux))
        + aux
        + struct.pack("<H", 1 * 1024 + 2)
        + b"\0\0"
    )
    return header, signal, annotations


def synthetic_aecg():
    """Return a one-series HL7 aECG document with sentinel demographics."""
    hl7 = 'codeSystem="2.16.840.1.113883.5.4"'
    mdc = 'codeSystem="2.16.840.1.113883.6.24"'
    lead = (
        '<component><sequence><code code="{code}" ' + mdc + "/>"
        '<value xsi:type="SLIST_PQ"><origin value="0" unit="uV"/>'
        '<scale value="2.5" unit="uV"/><digits>-2 0 4</digits></value>'
        "</sequence></component>"
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<AnnotatedECG xmlns="urn:hl7-org:v3" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        "<componentOf><timepointEvent><componentOf><subjectAssignment><subject>"
        '<trialSubject><id extension="SYNTHETIC-ID-0001"/>'
        "<subjectDemographicPerson><name>SYNTHETIC Patient</name>"
        '<birthTime value="19000101"/></subjectDemographicPerson></trialSubject>'
        "</subject></subjectAssignment></componentOf></timepointEvent></componentOf>"
        '<component><series><code code="RHYTHM" ' + hl7 + "/>"
        '<component><sequenceSet><component><sequence><code code="TIME_ABSOLUTE" '
        + hl7
        + '/><value xsi:type="GLIST_TS"><head value="20000101000000"/>'
        '<increment value="0.002" unit="s"/></value></sequence></component>'
        + lead.format(code="MDC_ECG_LEAD_I")
        + lead.format(code="MDC_ECG_LEAD_II")
        + "</sequenceSet></component><subjectOf><annotationSet><component>"
        "<annotation><text>SYNTHETIC-NOTE patient@example.invalid</text>"
        "</annotation></component></annotationSet></subjectOf>"
        "</series></component></AnnotatedECG>"
    ).encode("utf-8")


def build_reports():
    """Read each synthetic input and return only its content-free reports."""
    recording = read_edf(synthetic_edf())
    try:
        recording.reviewed(confirmed=False)
    except EdfError as error:
        refusal = error.code
    # Only an explicit human decision may authorize consequential handoff.
    reviewed = recording.reviewed(confirmed=True)
    header, signal, annotations = synthetic_wfdb()
    return {
        "edf": recording.report(),
        "edf_review": {
            "unconfirmed_refusal": refusal,
            "review_required": reviewed.report()["review_required"],
            "notice": reviewed.notice,
        },
        "wfdb": read_wfdb_record(header, [signal], annotations=annotations).report(),
        "aecg": read_aecg(synthetic_aecg()).report(),
    }


def main():
    """Print the reports as stable JSON."""
    print(json.dumps(build_reports(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
