"""Optional cross-check with two external reader libraries, separate from reproduce.py."""
from csv import DictReader
from pathlib import Path
import edfio
import pyedflib

HERE = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check(fmt, rows):
    path = HERE / ("ramp." + fmt)
    edf = (edfio.read_edf if fmt == "edf" else edfio.read_bdf)(path)
    require(edf.labels == ("Ramp", "Status") and edf.duration == 8, "Unexpected labels or duration")
    require(edf.bytes_in_header_record == 768 and edf.num_data_records == 8, "Unexpected layout")
    ramp = list(range(-1024, 1024)) if fmt == "edf" else list(range(-65536, 65536, 64))
    status = list(range(10000, 10128))
    with pyedflib.EdfReader(str(path)) as reader:
        require(reader.getSignalLabels() == ["Ramp", "Status"], "Unexpected signal order")
        require(reader.getFileDuration() == 8, "Unexpected duration")
        for index, (hz, expected) in enumerate([(256, ramp), (16, status)]):
            signal = edf.signals[index]
            require(reader.getSampleFrequency(index) == signal.sampling_frequency == hz, "Unexpected rate")
            require(reader.readSignal(index, digital=True).tolist() == expected, "pyEDFlib full read")
            require(signal.digital.tolist() == expected, "edfio full read")
            for i, value in enumerate(expected):
                a = reader.readSignal(index, start=i, n=1, digital=True)
                b = signal.get_digital_slice(i / hz, (i + 1) / hz)
                require(a.tolist() == b.tolist() == [value], f"{fmt} channel {index}, sample {i}")

    # A separate, sequential walk of the payload checks every byte position in the CSV.
    width = 2 if fmt == "edf" else 3
    pos = 768
    words = []
    positions = []
    payload = path.read_bytes()
    for record in range(8):
        for count, is_ramp in [(256, True), (16, False)]:
            for _ in range(count):
                if is_ramp:
                    positions.append(pos)
                words.append(int.from_bytes(payload[pos:pos + width], "little", signed=True))
                pos += width
    require(pos == len(payload), "File length mismatch")
    for n, row in enumerate(rows):
        require((row["sample"], row["record"], row["index_in_record"]) ==
                (n, n // 256, n % 256), f"Unexpected CSV index at {n}")
        expected_values = (positions[n], ramp[n], 768 + width * n, words[n])
        values = tuple(row[fmt + "_" + k] for k in ("byte", "expected", "flat_byte", "flat_value"))
        require(values == expected_values, f"CSV mismatch at {fmt} sample {n}")
    matches = sum(u == v for u, v in zip(words, ramp))
    require(matches == 256, "Unexpected flat-read count")
    print(f"{fmt} | each reader matched 2048 ramp and 128 status samples | CSV agrees")


if __name__ == "__main__":
    print("edfio", edfio.__version__, "| pyEDFlib", pyedflib.__version__)
    with (HERE / "expected.csv").open(newline="", encoding="ascii") as table:
        entries = [{k: int(v) for k, v in row.items()} for row in DictReader(table)]
    require(len(entries) == 2048, "Expected 2048 rows")
    for name in ("edf", "bdf"):
        check(name, entries)
