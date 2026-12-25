# ECTO exposure microschema

`ecto_exposure.yaml` is a small LinkML schema for describing an exposure by its parts, with terms from ECTO. Import it into your own schema and use `EctoExposure` wherever you need an exposure.

## Using it

Import the schema and give one of your slots the range `EctoExposure`:

```yaml
imports:
  - linkml:types
  - ecto_exposure

classes:
  PatientExposureRecord:
    attributes:
      patient_id:
        range: uriorcurie
      condition_occurrence_id:
        range: uriorcurie
      exposure:
        range: EctoExposure
        inlined: true
```

Data then looks like this (ECTO has no term for "exposure to lead via injection", so it is described by its parts):

```yaml
patient_id: patient:123
condition_occurrence_id: occ:321
exposure:
  stressor:
    id: CHEBI:33585
    label: lead molecular entity
  route:
    id: ExO:0000060
    label: injection route
```

The full example is in `examples/patient_record/`.

## The parts of an exposure

| field | what it is | example |
|---|---|---|
| `stressor` | what the exposure is to | lead (CHEBI:33585), Escherichia coli (NCBITaxon:562), dust (ENVO:00002008), radiotherapy (MAXO) |
| `stressor.modifier` | a quality of the stressor | increased amount (PATO:0000470), decreased amount (PATO:0001997) |
| `route` | how it got in | ingestion (ExO:0000056), inhalation (ExO:0000057), injection (ExO:0000060), maternal (ExO:0000159) |
| `medium` | what contains the stressor when it reaches the exposed individual | liquid water (ENVO:00002006), water vapour (ENVO:01000266), air (ENVO:00002005), a food (FOODON) |
| `involvement` | whether the exposed individual took in the stressor themselves | active exposure (ECTO:0003018), passive exposure (ECTO:0003017) |
| `context` | the behaviour or activity the exposure came about through, a list | cigarette smoking behavior (NBO:0015007), occupation activity (OMRSE:00000285), mining (ENVO:01001437) |

Every field is a term (`context` a list of terms): `id` (required) and `label` (optional). Give at least a `stressor` or a `route`. Any combination is allowed.

`stressor`, `route` and `medium` are the parts in ECTO's general model of an exposure, which follows the Exposure Ontology (ExO). The stressor's `modifier`, `involvement` and `context` are not in that model. The microschema has them for ECTO terms that say more than stressor, route and medium:

- `modifier`: `exposure_to_change` and `exposure_to_change_medium`, e.g. "exposure to decreased air temperature" is stressor temperature of air (ENVO:09200001) with modifier decreased amount (PATO:0001997). It becomes 'MODIFIER and characteristic of some STRESSOR'. As in phenotype terms, the modifier does not say compared to what; see the comparators section of the [uPheno core concepts](https://obophenotype.github.io/upheno/reference/core-concepts/).
- `involvement`: active (ECTO:0003018) or passive exposure (ECTO:0003017), as in the consumption patterns. It goes into the expression as it is.
- `context`: a behaviour (NBO, e.g. smoking, drinking), an occupation activity (OMRSE:00000285), or a use of the environment such as mining (ENVO:01001437). Each becomes 'causally downstream of or within' (RO:0002427) some term. ECTO places the result under occupational exposure (ECTO:0003016) or exposure via consumption behavior (ECTO:0003022), so these are not values themselves. ECTO's "exposure to" classes are not allowed either: "exposure to cigarette smoking behavior" or "exposure to occupation" (ECTO:0001591) make the behaviour or the job the stressor.

  Prenatal (ECTO:0003019) and experimental exposure (ECTO:0003021) are not in the microschema: whether the exposed individual is an embryo or fetus, and whether the exposure is part of a study, go on the record that uses the exposure. The modelling was agreed in [#302](https://github.com/EnvironmentOntology/environmental-exposure-ontology/issues/302) and [#296](https://github.com/EnvironmentOntology/environmental-exposure-ontology/issues/296).

## Choosing terms

- **Stressor:** use the most specific term you know. If lead(2+) (CHEBI:49807) is what was measured, use it; it is grouped under lead molecular entity (CHEBI:33585) and so under "exposure to lead". A general term is fine when that is all you know: for Escherichia coli, the organism is enough, even if the actual stressor is one of its toxins.
- **Medium:** record only the last medium, the one that contains the stressor when it reaches the individual. Lead in water that is vaporised and inhaled is medium water vapour, route inhalation (see `examples/patient_record/lead_in_water_vapour.yaml`). Lead in water used to cook a food, or lead in ground cinnamon, is medium the food, route ingestion. Earlier steps (the water the food was cooked in) are not recorded.
- **Modifier:** give one when a quality of the stressor is what the exposure is to, such as decreased air temperature (see `examples/patient_record/cold_snap.yaml`). Most exposures have none. An amount or concentration goes on the record that uses the exposure.
- **Behaviours:** if you can name the substance, the substance is the stressor and the behaviour is the context.
  - A person smokes: stressor nicotine, route inhalation, involvement active exposure, context cigarette smoking behavior.
  - Someone smokes next to them: the same with involvement passive exposure (see `examples/patient_record/second_hand_smoke.yaml`).
  - A child grows up with a parent who smokes, and the exposure is to the behaviour itself, with or without the smoke: the stressor is the behaviour, no context.
- **Work:** the same as for behaviours. A miner inhales dust at work: stressor dust, route inhalation, context occupation activity and mining (see `examples/patient_record/miner_dust.yaml`). Occupation activity alone is enough when the kind of work is not known or not in ECTO. Give it even with the kind of work: in ENVO mining is not an occupation, so mining alone is not an occupational exposure. When the job itself is the stressor (exposure to occupation, ECTO:0001591), it goes in `stressor`.
- **Time:** when the exposure happened and for how long (acute or chronic, onset, duration) are not part of the exposure. Put them on the record that uses it, next to the `exposure` slot.

Terms must be in the ECTO release (see Validating and Terms ECTO does not have yet).

## Validating

Structure:

```bash
linkml-validate -s ecto_exposure.yaml -C EctoExposure data.yaml
```

Terms and labels, against an ECTO release:

```bash
linkml-term-validator validate-data -s ecto_exposure.yaml -t EctoExposure -a simpleobo:ecto.obo data.yaml
```

Use linkml-term-validator 0.4.5 or later. Version 0.4.1 ignores `-a` and rejects every term.

If you load data with the Python classes LinkML generates (`gen-python`), use linkml-runtime 1.11 or later. Version 1.10 fails on a `context` term without a `label`.

When the microschema is imported, run the same commands with your own schema and class (e.g. `-s patient_record.yaml -C PatientExposureRecord`). The term check rejects terms ECTO does not know, terms of the wrong kind (a chemical given as a route) and warns on wrong labels. Occupation activity (OMRSE:00000285) is only in ECTO from the first release after v2026-12-18.

## Terms ECTO does not have yet

To have a missing term added, open an issue on the [ECTO tracker](https://github.com/EnvironmentOntology/environmental-exposure-ontology/issues) with the term's CURIE and the field you need it for. It is in the first release after ECTO refreshes its imports.

CHEBI, NCIT and NCBITaxon terms come from slims (the [uPheno CHEBI slim](https://github.com/obophenotype/chebi_obo_slim), the NCIT OBO slim and NCBITaxon taxslim). A term missing from the slim has to be added there before ECTO can import it, for example lead arsenate (CHEBI:81881).

## For ECTO maintainers

`owl/ecto_exposure_owl.yaml` turns `EctoExposure` instances into OWL classes built like ECTO's DOSDP patterns, so a reasoner can place them in ECTO. `roundtrip.py` checks that every pattern row, written as an `EctoExposure`, comes out equivalent to its ECTO class, and shows where extra records fall. One row is not: ECTO:0300011, whose pattern wraps the role ([#289](https://github.com/EnvironmentOntology/environmental-exposure-ontology/issues/289)).

```bash
uv run src/schema/roundtrip.py --out /tmp/rt --extra src/schema/examples/patient_record/*.yaml
```

It reasons over the release (`ecto.owl`) by default. To check pattern changes before a release, run `make patterns` and add `--ontology src/ontology/ecto-edit.owl`.

Design and findings: `specs/2026-12-11-postcoordination-schema-design.md`.
