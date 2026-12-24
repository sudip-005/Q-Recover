# Phase 1 experiment protocol

## Acceptance test

1. Generate a 128 × 96 RGB noise image using Python Random seed 42. Encode once at quality 90 as a baseline JPEG. Keep the original outside the volume.
2. Format a new 32 MiB temporary file with mkntfs using 4096-byte clusters. Copy the JPEG to /photo.jpg using ntfscp. Mark the image read-only and take a full snapshot after setup.
3. Run the CLI in a separate process with only the image path, internal filename and output path as arguments. Use the unnamed NTFS stream. Copy the encoded bytes without re-encoding.
4. Require equality between the original, the exported file and the reported raw source slice. Verify dimensions and both SHA-256 digests independently. Require that attempts to reuse the source or output filename fail and that the entire volume still equals its snapshot.

Reject the run on any failed assertion. The marker checks require SOF0, one scan and a terminal EOI. Pillow must decode the image. Some damaged streams can still decode. The independent byte comparison is decisive.

## Scope

Use only authorized test data. This pilot assumes a trusted, stationary NTFS volume image with an allocated, uncompressed, unencrypted, non-resident file in one contiguous run up to 64 MiB. Exclude partitioned disks, physical devices, progressive encodings, trailing payloads and missing headers. This is a controlled reader, not a general validator for hostile images.

## Scoring for later phases

Freeze eligibility and ground truth before recovery. Include baseline JPEGs with surviving headers. Group related photos, camera bursts and their derivative volumes in one split. Keep hashes, original lengths and byte maps outside the recovery process. Deduplicate originals by SHA-256 and verify matches byte for byte.

| Measure | Rule |
|---|---|
| Exact recovery | Count distinct byte-identical targets divided by fully surviving targets. Also report exact matches over all targets. Repeated exports earn no extra credit. |
| False complete rate | Wrong complete outputs divided by all complete outputs. Every incorrect claim counts, including a decodable mix of photos. |
| Coverage | Distinct targets receiving a complete claim divided by all targets. With no claims, coverage is zero and false complete rate is undefined. |
| Missing fragments | Report incomplete targets called complete over all incomplete targets. For partial outputs, count correctly placed surviving bytes over all surviving bytes using the hidden map. |
| Efficiency | Record wall seconds per GiB, peak RAM and exact recoveries per minute. Use paired resampling by independent image. |

Report empty denominators as undefined. Keep partial outputs and abstentions separate. Never fill missing bytes with generated content. Tune for at most 1% false complete claims on validation and lock the threshold before testing. One intact fixture cannot estimate that rate.

## First passing run

Linux x86_64, AMD EPYC 9V74, 9 logical CPUs, 10,206,448 KiB reported memory. Python 3.12.16, pytest 9.2.0, Pillow 13.0.0, libjpeg-turbo 3.2.0, dissect.ntfs 3.16, dissect.cstruct 4.7, dissect.util 3.24 and mkntfs 2022.10.3.

- All eight tests passed. The recovered 11,648 bytes began at volume offset 18,874,368.
- Original and exported JPEG SHA-256 was `e61135a83c533ca59f8af2a281652e1ab53d221280ef7ec6dd29dbc5e40ae69b`.
- Volume SHA-256 before and after was `cc59f21406cf5aaaf98d418cb057f48876a30a0fe5339af721d0f7bec10fc559`.

Fresh NTFS metadata can change the volume hash between runs. Compare within a run. Codec changes may also affect encoding. The test always compares against that run's original.
