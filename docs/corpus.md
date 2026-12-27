# Recognition, fear and reassurance in six liturgical years

This offline study covers every date from 3 December 2023 through 1 December 2029.
It models scheduled exposure. Future years are computed. We have no attendance,
psychological or intention data. This is an exploratory comparison with multiple
unadjusted tests. It cannot establish a hidden purpose, historical continuity or
a psychological effect on listeners.

## Pilot

There are 2,191 dates, 13,191 citation forms including options, 9,050 selected
reading slots and 445 unique primary Gospel citation strings. All selected slots
resolved to at least some text in this edition. Each date has a first reading,
psalm and Gospel. The 300 Easter dates run from Easter Sunday through Pentecost.
The Triduum label here covers Thursday through Saturday.

| Measure | Observed | By slot, mean [central 95%] | Keeping Gospel repeats together |
|---|---:|---:|---:|
| Easter Gospel reassurance | 52 | 25.50 [17,35] | 23.00 [5,45] |
| Easter Gospel recognition scenes | 42 | 22.86 [15,31] | 25.63 [6,49] |
| Easter Gospel recognition words | 16 | 7.53 [3,13] | 8.17 [0,23] |
| Easter Gospel fear | 36 | 38.35 [28,49] | 39.86 [16,67] |
| Adjacent Gospel recognition scenes | 27 | 12.71 [7,20] | 15.80 [4,31] |
| Gospel fear followed next day by reassurance | 34 | 23.74 [15,33] | 22.09 [8,40] |
| Reverse direction | 33 | 23.68 [15,32] | 22.10 [8,40] |

Easter reassurance is the clearest signal across both controls. Repetition
accounts for considerable uncertainty in the recognition result. In particular,
John 20:16, Luke 24:31 and Luke 24:45 recur on successive days in Easter week.
The calendar repeats that triplet every year. In all selected readings combined,
125 dates with fear precede a date with reassurance, against 139.52 expected
by slot. The reverse occurs 146 times. The evidence does not support a general
next-day resolution of fear. Inside the 17 distinct Gospel citations with both
cues, fear appears first in 9, reassurance in 5 and both in the same verse in 3.
The exact verse-order control expects 6.4 fear-first passages (upper p=.105).

## Reproduce

Use a separate research environment with Python 3.12 and NumPy 2.3.5.
No runtime dependencies, cache reads, provider calls or deployment changes
are needed in the production service. From the repository root run

```sh
git clone https://github.com/jogomu/webc.git /tmp/webc
git -C /tmp/webc checkout 29216910fa074a34a845af74223f8d2cf747b2b3
python -m pip install numpy==2.3.5
PYTHONPATH=src python -m melquisedec.corpus tools/research/mx-2024-2029.tsv.gz /tmp/webc/source/usfm /tmp/research
diff tools/research/analysis.json /tmp/research/analysis.json
PYTHONPATH=src python -m unittest discover -s tests
```

The bundled snapshot is UTF-8 TSV compressed with gzip. To regenerate it on
Linux with texlua, use the pinned reference engine in an isolated checkout.

```sh
git clone https://github.com/mabbamOG/liturgical-companion.koplugin.git /tmp/companion
git -C /tmp/companion checkout 6aa7c84422bf10805d68b1ab1b69befcf467aa4e
script="$PWD/tools/research/export.lua"
(cd /tmp/companion && texlua "$script") > /tmp/references.tsv
gzip -dc tools/research/mx-2024-2029.tsv.gz | cmp - /tmp/references.tsv
```

## Provenance and coverage

- [Liturgical Companion](https://github.com/mabbamOG/liturgical-companion.koplugin/blob/6aa7c84422bf10805d68b1ab1b69befcf467aa4e/NOTICE)
  (© 2026 Liturgical Companion contributors, MIT engine) supplies calendar facts and citation assignments.
  Its MX overlay derives from romcal (MIT). Its citation chain uses USCCB and
  catholic-resources.org, then General Roman data from LiturgicalCalendarAPI
  (Apache 2.0), Italian data from [Giovanni Novelli, Parola Viva](https://parolaviva.art/opendata)
  (CC BY 4.0), and Spanish CEE references from dominicos.org. Dates, identifiers
  and citations were normalized and expanded into daily rows. No liturgical prose
  is bundled. These are computed research data, without CEM or diocesan validation.
- The primary series selects the first form of each slot for Mass of the day,
  evening on Holy Thursday, the Passion rite on Good Friday, Vigil on Holy
  Saturday and first Mass on All Souls. Memorials preferentially use temporal
  readings. Other supplied services and forms remain available in the TSV.
  Some acclamations, processional readings, local propers, refrain texts,
  short forms and alternatives are absent from the source. This is complete
  date coverage of one defined series, not a critical edition of the Missal.
- The patch column identifies 15 missing slots restored from the GR Palm Sunday
  entry, the [week 4](https://bible.usccb.org/bible/readings/020325.cfm)
  and [week 9](https://bible.usccb.org/bible/readings/060424.cfm) psalms and
  Ambo's 2026-11-21 Saturday week 33 II assignment (see project README).
- Text analysis uses the public-domain World English Bible Catholic edition,
  from [eBible.org via jogomu](https://github.com/jogomu/webc/tree/29216910fa074a34a845af74223f8d2cf747b2b3/source).
  Input digest covers the 73 concatenated USFM files sorted by name. Whole verses
  stand in for subverse selections. Numbered blanks are skipped. Address rules
  cover common differences including Psalm titles. Other differences may remain,
  especially in the Old Testament. A successful lookup cannot certify equivalence.
  No Scripture text is stored in the outputs.

## Operational definitions

Annotations retain the source columns, primary and mapped flags, first cue,
and semicolon-separated lectionary verse anchors for each feature. Use date,
service_id, position and form together as the row key. Inspect the scene catalog
in analysis.json. A positive scene marks inclusion of an anchor from a hand-picked
28-item Gospel inventory of identity, self-recognition and retrospective insight.
This is a pilot requiring independent blinded coding. The separate recognition
regex can include mundane recognition. Fear includes reverence, rhetorical
questions and anxiety. Reassurance includes peace greetings. Matched reassurance
phrases are masked before fear detection. Negation handling is approximate.

9,999 permutations per model use seed 314159. Each reading travels with all
its flags. The slot shuffle respects reading roles. The stricter shuffle also
preserves season and Sunday status. The sensitivity model permutes feature
vectors across distinct Gospel citation strings, retaining their occurrence
positions together. It allows total exposure to vary. Overlapping pericopes
and parallel narratives remain dependent. Adjacent means consecutive dates
without end-to-start wrapping. Day measures OR across primary slots. Upper-tail
Monte Carlo p uses (1 + draws at least as large)/(1 + draws). Intervals describe
randomized counts. The within-Gospel diagnostic independently randomizes verse
order in each distinct citation with both cues. It uses the exact distribution
of the first marked verse, keeping same-verse ties. See analysis.json for all
counts, controls, input digests and unadjusted probabilities.
