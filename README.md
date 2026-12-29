# Why does the first second of an EEG file read correctly, then fail?

Phanes Neurotechnology · Cortilume engineering note · Version 1.0 · 29 December 2026

A small, reproducible test of how to find a digital sample in a file containing two signals with different sampling rates. Both files contain generated numbers only. No patient data, recordings from hardware or Cortilume application code are included.

## Try it

Extract the files into one directory. Open a terminal there and run the check with Python 3. It uses the standard library and works offline.

```sh
python3 reproduce.py
```

On Windows, use `py -3 reproduce.py` if Python is installed through the Windows launcher. The script rebuilds both test files and the CSV in memory, compares them byte for byte with the bundled copies, then tests every ramp sample. To generate a fresh set of data in a new directory, run `python3 reproduce.py --write new_data`. The directory must not already exist.

| File | Bytes | Correct values with record boundaries | Correct values with a flat read |
| --- | ---: | ---: | ---: |
| ramp.edf | 5,120 | 2,048 of 2,048 | 256 of 2,048 |
| ramp.bdf | 7,296 | 2,048 of 2,048 | 256 of 2,048 |

The flat read is a deliberately incorrect comparison. It finds just 12.5% of the expected ramp values in each file. This percentage applies to these fixtures alone. It tells us nothing about the prevalence of errors in other readers.

## Layout and sample values

Both files begin with a 768-byte header. Eight records follow. Each spans one second and contains, in order, 256 samples of the ramp and 16 trigger values. All indices and file byte positions start at zero. The start date of 1 January 2000 is a placeholder.

| Signal | Samples per second | Digital values |
| --- | ---: | --- |
| Ramp in plain EDF | 256 | Sample n is n − 1,024 |
| Ramp in plain BDF | 256 | Sample n is 64 × (n − 1,024) |
| Status in both files | 16 | Trigger j is 10,000 + j for j from 0 to 127 |

The ramp uses signed little-endian integers, two bytes in EDF and three in BDF. The BDF scaling deliberately takes the ramp outside the signed 16-bit range. The final BDF signal places the trigger in the lower 16 bits of each word and sets the high status byte to zero. These are synthetic mixed-rate test files. Their rates and flags do not describe a particular acquisition device. The nominal calibration is one unit per digital count. Compare raw digital values before resampling, converting units, filtering or applying a reference.

## Find the first error

For ramp sample n in the range 0 through 2,047, let w be the number of bytes per sample. Each preceding complete record contributes 16 extra trigger words. Integer division is written as `//`.

```text
correct byte position = 768 + w * (n + 16 * (n // 256))
flat byte position    = 768 + w * n
```

For n = 256, the first sample of the second record, the flat read returns the first trigger value in each file.

| Format | Flat byte | Flat value | Correct byte | Expected ramp |
| --- | ---: | ---: | ---: | ---: |
| EDF | 1,280 | 10,000 | 1,312 | −768 |
| BDF | 1,536 | 10,000 | 1,584 | −49,152 |

The error persists after the trigger block. At n = 272, for example, the flat read returns ramp sample 256. Later ramp reads always lag behind the requested sample. The CSV also confirms that no trigger read happens to equal the ramp value expected at that particular index. All 1,792 positions after the first second disagree.

The 2,048 data rows in `expected.csv` give the sample index, record number and position within that record. For each format, `byte` and `expected` give the correct position and digital value. The `flat_byte` and `flat_value` columns describe the deliberate error. Try comparing your reader at samples 255, 256, 271, 272, 1,023, 1,024 and 2,047 before testing every row.

## Independent reader checks

The optional `validate.py` checks the two files with edfio and pyEDFlib. It compares complete reads and individual sample requests with independently constructed integer sequences. It also walks the payload sequentially to check the CSV byte positions. The script does not import the generator. A separate Python environment with the following packages is required only for this additional check.

```sh
python3 -m pip install edfio==0.4.18 pyEDFlib==0.1.42
python3 validate.py
```

In our run on Linux with Python 3.12.16 and NumPy 2.3.5, each library matched all 2,048 ramp samples and all 128 status values in each file. The CSV check passed. These checks cover the stated synthetic cases. They do not establish compliance for arbitrary files, performance on real recordings, application speed, or the behaviour of the Cortilume software itself. The code assumes these known files and is unsuitable for general file import.

## Sources and citation

- [European Data Format specification](https://www.edfplus.info/specs/edf.html)
- [BioSemi Data Format specification](https://www.biosemi.com/faq/file_format.htm)

Engineering note citation — Phanes Neurotechnology (2026). *Why does the first second of an EEG file read correctly, then fail?* Engineering note, version 1.0. https://phanesneuro.tech/research/edf-bdf-sample-offsets

## Dataset citation

Bradshaw-Williams, K. (2026). *Sample offsets across mixed-rate records in EDF and BDF: synthetic files and expected values* (Version 1.0) [Data set]. Phanes Neurotechnology. https://github.com/DivineCentipede/edf-bdf-sample-offsets

## Reuse and attribution

Copyright © 2026 Kahi Bradshaw-Williams.

* `reproduce.py`, `validate.py` — [BSD 3-Clause](LICENSE-BSD-3-Clause.txt).
* `expected.csv`, `ramp.bdf`, `ramp.edf`, `README.md`, `CITATION.cff`, `citation.bib`, `citation.ris` — [Creative Commons Attribution 4.0 International](LICENSE-CC-BY-4.0.txt), where rights apply.

The checksum manifest verifies the files. Licence texts retain their own terms.
See `CITATION.cff` for the dataset credit. The BibTeX and RIS files refer to the accompanying engineering note.

These permissions apply only to the listed files. The release contains no Phanes production software, proprietary hardware designs or patient recordings. It grants no permission to use Phanes branding to imply endorsement. The exercises do not establish clinical safety, efficacy or product performance.

## Research contributions

Kahi Bradshaw-Williams (Phanes Neurotechnology) designed the exercise, reviewed the materials, checked the results and interpreted their implications. OpenAI ChatGPT (Codex) assisted with drafting, writing Python code, preparing synthetic examples, packaging, and automated reproducibility checks. The procedures and assumptions above describe how the examples were generated. No clinical data were used.
