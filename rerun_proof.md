2026-12-04 07:41:55 INFO    seismicwatch                 run 20261204T074155Z | mode replay | as of 2026-12-04 | log /home/runner/work/seismicwatch/seismicwatch/logs/pipeline_20261204T074155Z.log
2026-12-04 07:41:57 INFO    seismicwatch                 staging: events {'raw_records': 2791, 'older_versions_removed': 32, 'staged_events': 2759} | places {'raw_records': 307102, 'not_populated_place': 75241, 'outside_region': 165987, 'duplicates_removed': 2997, 'staged_places': 62877, 'valid_places': 14932} | wikipedia {'raw_records': 100, 'duplicates_removed': 1, 'staged_rows': 99, 'valid_rows': 83}
2026-12-04 07:41:58 INFO    src.transform.enrich         join events -> nearest place (distance)       2,758 rows in,   2,758 out
2026-12-04 07:41:58 INFO    src.transform.enrich         join events -> nearest place (attributes)     2,758 rows in,   2,758 out, 0 without a match
2026-12-04 07:41:58 INFO    src.transform.enrich         join events -> exposure counts                2,758 rows in,   2,758 out
2026-12-04 07:41:58 INFO    src.transform.enrich         join events -> Wikipedia historical list      2,758 rows in,   2,758 out, 2,742 without a match
2026-12-04 07:41:58 INFO    src.transform.enrich         join events -> sequence (BR-7)                2,758 rows in,   2,758 out
2026-12-04 07:41:58 INFO    src.transform.enrich         BR-7: 2,758 earthquakes = 872 main shocks + 1,886 aftershocks; largest sequence 264 events (us7000pb82)
2026-12-04 07:41:58 INFO    src.transform.enrich         join exposure pairs -> places               151,879 rows in, 151,879 out
2026-12-04 07:41:58 INFO    src.transform.enrich         exposure: 151,879 earthquake-place pairs within 50 km
2026-12-04 07:41:58 INFO    src.quality.checks           test Q1  quarantine PASS event id and time not null
2026-12-04 07:41:58 INFO    src.quality.checks           test Q2  quarantine PASS event not deleted at the source
2026-12-04 07:41:58 INFO    src.quality.checks           test Q3  quarantine PASS magnitude not null and at least 4.0
2026-12-04 07:41:58 INFO    src.quality.checks           test Q4  quarantine PASS coordinates inside the study box, depth -5 to 700 km
2026-12-04 07:41:58 INFO    src.quality.checks           test Q5  quarantine PASS event time in the study period and not after the run date
2026-12-04 07:41:58 INFO    src.quality.checks           test Q6  quarantine PASS event type is earthquake
2026-12-04 07:41:58 WARNING src.quality.checks           test Q7  quarantine FAIL not a duplicate of another event (same earthquake under two ids) | 1 row(s) quarantined
2026-12-04 07:41:58 INFO    src.quality.checks           test P1  quarantine PASS place coordinates valid
2026-12-04 07:41:58 WARNING src.quality.checks           test K1  quarantine FAIL historical earthquake magnitude readable
2026-12-04 07:41:58 INFO    src.quality.checks           test S1  stop       PASS at least 1,000 valid earthquakes | 2,758 valid earthquakes
2026-12-04 07:41:58 INFO    src.quality.checks           test S2  stop       PASS no more than 1% fewer earthquakes than the warehouse holds | 2,758 now vs 2,758 loaded last time (an extract that silently returned less data must not replace good data)
2026-12-04 07:41:58 INFO    src.quality.checks           test S3  stop       PASS event_id unique and not null
2026-12-04 07:41:58 INFO    src.quality.checks           test S4  stop       PASS place_id unique and not null
2026-12-04 07:41:58 INFO    src.quality.checks           test W1  warn       PASS magnitude type in the accepted list
2026-12-04 07:41:58 INFO    src.quality.checks           test W2  warn       PASS review status is reviewed or automatic
2026-12-04 07:41:58 INFO    src.quality.checks           test W3  warn       PASS at most 10% of earthquakes farther than 100 km from any town | 128 (4.6%) at sea or remote
2026-12-04 07:41:58 WARNING src.quality.checks           test W5  warn       FAIL at most 50% of depths fixed at the 10 km default | 68% of depths are the USGS default: the depth classes are rough
2026-12-04 07:41:58 WARNING src.quality.checks           test W6  warn       FAIL USGS place text without lost characters ('?') | 298 place texts lost their accented letters at the source; the country comes from GeoNames, not from this text
2026-12-04 07:41:58 INFO    src.quality.checks           test W4  warn       PASS at least 50 dated historical earthquakes read from Wikipedia | 83 valid rows
2026-12-04 07:41:58 INFO    src.quality.checks           test S5  stop       PASS row accounting: raw = older versions + quarantined + loaded | 2,791 raw = 32 older versions + 1 quarantined + 2,758 loaded
2026-12-04 07:42:02 INFO    src.quality.checks           test R1  stop       PASS fact_earthquake.date_key exists in dim_date
2026-12-04 07:42:02 INFO    src.quality.checks           test R2  stop       PASS fact_earthquake.place_key exists in dim_place
2026-12-04 07:42:02 INFO    src.quality.checks           test R3  stop       PASS fact_earthquake.country_key exists in dim_country
2026-12-04 07:42:02 INFO    src.quality.checks           test R4  stop       PASS fact_earthquake.magnitude_band_key exists in dim_magnitude_band
2026-12-04 07:42:02 INFO    src.quality.checks           test R5  stop       PASS fact_earthquake.event_version_key is the current version in dim_event_version
2026-12-04 07:42:02 INFO    src.quality.checks           test R8  stop       PASS fact_earthquake.mainshock_id exists in dim_sequence, and every sequence's main shock is a main shock
2026-12-04 07:42:02 INFO    src.quality.checks           test R6  stop       PASS fact_place_exposure rows point to an earthquake and a place that exist
2026-12-04 07:42:02 INFO    src.quality.checks           test R7  stop       PASS SQLite foreign key check
2026-12-04 07:42:03 INFO    seismicwatch                 warehouse dim_date                3,673 rows  sha256 7ec0613c99d82345
2026-12-04 07:42:03 INFO    seismicwatch                 warehouse dim_country                21 rows  sha256 db74eca8ecae33d0
2026-12-04 07:42:03 INFO    seismicwatch                 warehouse dim_place              14,932 rows  sha256 bd89db16da7c50dd
2026-12-04 07:42:03 INFO    seismicwatch                 warehouse dim_magnitude_band          3 rows  sha256 d317f964ea96fd90
2026-12-04 07:42:03 INFO    seismicwatch                 warehouse dim_event_version       2,760 rows  sha256 6c776e92809ce60f
2026-12-04 07:42:03 INFO    seismicwatch                 warehouse dim_sequence              872 rows  sha256 2df7bd944da0e062
2026-12-04 07:42:03 INFO    seismicwatch                 warehouse fact_earthquake         2,758 rows  sha256 6c029e1f4429e009
2026-12-04 07:42:03 INFO    seismicwatch                 warehouse fact_place_exposure   151,879 rows  sha256 3a41afa84f2c0b64
2026-12-04 07:42:03 INFO    seismicwatch                 ROWS  raw USGS records 2,791 -> older versions 32 -> quarantined 1 -> loaded 2,758
2026-12-04 07:42:03 INFO    seismicwatch                 run 20261204T074155Z finished: success in 8 s, warehouse fingerprint e031f920ba8da086
2026-12-04 07:42:03 INFO    seismicwatch                 run 20261204T074203Z | mode replay | as of 2026-12-04 | log /home/runner/work/seismicwatch/seismicwatch/logs/pipeline_20261204T074203Z.log
2026-12-04 07:42:05 INFO    seismicwatch                 staging: events {'raw_records': 2791, 'older_versions_removed': 32, 'staged_events': 2759} | places {'raw_records': 307102, 'not_populated_place': 75241, 'outside_region': 165987, 'duplicates_removed': 2997, 'staged_places': 62877, 'valid_places': 14932} | wikipedia {'raw_records': 100, 'duplicates_removed': 1, 'staged_rows': 99, 'valid_rows': 83}
2026-12-04 07:42:06 INFO    src.transform.enrich         join events -> nearest place (distance)       2,758 rows in,   2,758 out
2026-12-04 07:42:06 INFO    src.transform.enrich         join events -> nearest place (attributes)     2,758 rows in,   2,758 out, 0 without a match
2026-12-04 07:42:06 INFO    src.transform.enrich         join events -> exposure counts                2,758 rows in,   2,758 out
2026-12-04 07:42:06 INFO    src.transform.enrich         join events -> Wikipedia historical list      2,758 rows in,   2,758 out, 2,742 without a match
2026-12-04 07:42:06 INFO    src.transform.enrich         join events -> sequence (BR-7)                2,758 rows in,   2,758 out
2026-12-04 07:42:06 INFO    src.transform.enrich         BR-7: 2,758 earthquakes = 872 main shocks + 1,886 aftershocks; largest sequence 264 events (us7000pb82)
2026-12-04 07:42:06 INFO    src.transform.enrich         join exposure pairs -> places               151,879 rows in, 151,879 out
2026-12-04 07:42:06 INFO    src.transform.enrich         exposure: 151,879 earthquake-place pairs within 50 km
2026-12-04 07:42:06 INFO    src.quality.checks           test Q1  quarantine PASS event id and time not null
2026-12-04 07:42:06 INFO    src.quality.checks           test Q2  quarantine PASS event not deleted at the source
2026-12-04 07:42:06 INFO    src.quality.checks           test Q3  quarantine PASS magnitude not null and at least 4.0
2026-12-04 07:42:06 INFO    src.quality.checks           test Q4  quarantine PASS coordinates inside the study box, depth -5 to 700 km
2026-12-04 07:42:06 INFO    src.quality.checks           test Q5  quarantine PASS event time in the study period and not after the run date
2026-12-04 07:42:06 INFO    src.quality.checks           test Q6  quarantine PASS event type is earthquake
2026-12-04 07:42:06 WARNING src.quality.checks           test Q7  quarantine FAIL not a duplicate of another event (same earthquake under two ids) | 1 row(s) quarantined
2026-12-04 07:42:06 INFO    src.quality.checks           test P1  quarantine PASS place coordinates valid
2026-12-04 07:42:06 WARNING src.quality.checks           test K1  quarantine FAIL historical earthquake magnitude readable
2026-12-04 07:42:06 INFO    src.quality.checks           test S1  stop       PASS at least 1,000 valid earthquakes | 2,758 valid earthquakes
2026-12-04 07:42:06 INFO    src.quality.checks           test S2  stop       PASS no more than 1% fewer earthquakes than the warehouse holds | 2,758 now vs 2,758 loaded last time (an extract that silently returned less data must not replace good data)
2026-12-04 07:42:06 INFO    src.quality.checks           test S3  stop       PASS event_id unique and not null
2026-12-04 07:42:06 INFO    src.quality.checks           test S4  stop       PASS place_id unique and not null
2026-12-04 07:42:06 INFO    src.quality.checks           test W1  warn       PASS magnitude type in the accepted list
2026-12-04 07:42:06 INFO    src.quality.checks           test W2  warn       PASS review status is reviewed or automatic
2026-12-04 07:42:06 INFO    src.quality.checks           test W3  warn       PASS at most 10% of earthquakes farther than 100 km from any town | 128 (4.6%) at sea or remote
2026-12-04 07:42:06 WARNING src.quality.checks           test W5  warn       FAIL at most 50% of depths fixed at the 10 km default | 68% of depths are the USGS default: the depth classes are rough
2026-12-04 07:42:06 WARNING src.quality.checks           test W6  warn       FAIL USGS place text without lost characters ('?') | 298 place texts lost their accented letters at the source; the country comes from GeoNames, not from this text
2026-12-04 07:42:06 INFO    src.quality.checks           test W4  warn       PASS at least 50 dated historical earthquakes read from Wikipedia | 83 valid rows
2026-12-04 07:42:06 INFO    src.quality.checks           test S5  stop       PASS row accounting: raw = older versions + quarantined + loaded | 2,791 raw = 32 older versions + 1 quarantined + 2,758 loaded
2026-12-04 07:42:10 INFO    src.quality.checks           test R1  stop       PASS fact_earthquake.date_key exists in dim_date
2026-12-04 07:42:10 INFO    src.quality.checks           test R2  stop       PASS fact_earthquake.place_key exists in dim_place
2026-12-04 07:42:10 INFO    src.quality.checks           test R3  stop       PASS fact_earthquake.country_key exists in dim_country
2026-12-04 07:42:10 INFO    src.quality.checks           test R4  stop       PASS fact_earthquake.magnitude_band_key exists in dim_magnitude_band
2026-12-04 07:42:10 INFO    src.quality.checks           test R5  stop       PASS fact_earthquake.event_version_key is the current version in dim_event_version
2026-12-04 07:42:10 INFO    src.quality.checks           test R8  stop       PASS fact_earthquake.mainshock_id exists in dim_sequence, and every sequence's main shock is a main shock
2026-12-04 07:42:10 INFO    src.quality.checks           test R6  stop       PASS fact_place_exposure rows point to an earthquake and a place that exist
2026-12-04 07:42:10 INFO    src.quality.checks           test R7  stop       PASS SQLite foreign key check
2026-12-04 07:42:11 INFO    seismicwatch                 warehouse dim_date                3,673 rows  sha256 7ec0613c99d82345
2026-12-04 07:42:11 INFO    seismicwatch                 warehouse dim_country                21 rows  sha256 db74eca8ecae33d0
2026-12-04 07:42:11 INFO    seismicwatch                 warehouse dim_place              14,932 rows  sha256 bd89db16da7c50dd
2026-12-04 07:42:11 INFO    seismicwatch                 warehouse dim_magnitude_band          3 rows  sha256 d317f964ea96fd90
2026-12-04 07:42:11 INFO    seismicwatch                 warehouse dim_event_version       2,760 rows  sha256 6c776e92809ce60f
2026-12-04 07:42:11 INFO    seismicwatch                 warehouse dim_sequence              872 rows  sha256 2df7bd944da0e062
2026-12-04 07:42:11 INFO    seismicwatch                 warehouse fact_earthquake         2,758 rows  sha256 6c029e1f4429e009
2026-12-04 07:42:11 INFO    seismicwatch                 warehouse fact_place_exposure   151,879 rows  sha256 3a41afa84f2c0b64
2026-12-04 07:42:11 INFO    seismicwatch                 ROWS  raw USGS records 2,791 -> older versions 32 -> quarantined 1 -> loaded 2,758
2026-12-04 07:42:11 INFO    seismicwatch                 run 20261204T074203Z finished: success in 8 s, warehouse fingerprint e031f920ba8da086

| table | rows | sha256 run 1 | sha256 run 2 | same |
|---|---:|---|---|---|
| dim_date | 3,673 | 7ec0613c99d82345 | 7ec0613c99d82345 | yes |
| dim_country | 21 | db74eca8ecae33d0 | db74eca8ecae33d0 | yes |
| dim_place | 14,932 | bd89db16da7c50dd | bd89db16da7c50dd | yes |
| dim_magnitude_band | 3 | d317f964ea96fd90 | d317f964ea96fd90 | yes |
| dim_event_version | 2,760 | 6c776e92809ce60f | 6c776e92809ce60f | yes |
| dim_sequence | 872 | 2df7bd944da0e062 | 2df7bd944da0e062 | yes |
| fact_earthquake | 2,758 | 6c029e1f4429e009 | 6c029e1f4429e009 | yes |
| fact_place_exposure | 151,879 | 3a41afa84f2c0b64 | 3a41afa84f2c0b64 | yes |

The second run produced exactly the same tables.
