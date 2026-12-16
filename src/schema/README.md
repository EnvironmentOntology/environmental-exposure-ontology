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
| `route` | how it got in | ingestion (ExO:0000056), inhalation (ExO:0000057), injection (ExO:0000060), maternal (ExO:0000159) |
| `medium` | what contains the stressor when it reaches the exposed individual | liquid water (ENVO:00002006), water vapour (ENVO:01000266), air (ENVO:00002005), a food (FOODON) |
| `change` | a change in level of the stressor | increased amount (PATO:0000470), decreased amount (PATO:0001997) |
| `behavior` | a behaviour the stressor comes with | consumption of an addictive substance (NBO:0001884) |

Every field is a term: `id` (required) and `label` (optional). Give at least a `stressor` or a `route`. `change` and `behavior` need a `stressor` and cannot be used together. Any other combination is allowed.

`stressor`, `route` and `medium` are the parts in ECTO's general model of an exposure, which follows the Exposure Ontology (ExO). `change` and `behavior` are not in that model. They come from two groups of ECTO patterns, and the microschema has them so that those ECTO terms can be described by their parts too:

- `change`: `exposure_to_change` and `exposure_to_change_medium`, e.g. "exposure to increased salt". What the change is relative to is not defined ([#294](https://github.com/EnvironmentOntology/environmental-exposure-ontology/issues/294)).
- `behavior`: the `consumption_of_addictive_substance` patterns, e.g. "exposure to smoking nicotine". It is only for a substance taken in through a behaviour. When the exposure is to the behaviour itself, e.g. "exposure to tobacco smoking", the behaviour is the `stressor`.

This is a gap in the general model. Until it is settled, the two fields may change.

## Choosing terms

- **Stressor:** use the most specific term you know. If lead(2+) (CHEBI:49807) is what was measured, use it; it is grouped under lead molecular entity (CHEBI:33585) and so under "exposure to lead". A general term is fine when that is all you know: for Escherichia coli, the organism is enough, even if the actual stressor is one of its toxins.
- **Medium:** record only the last medium, the one that contains the stressor when it reaches the individual. Lead in water that is vaporised and inhaled is medium water vapour, route inhalation (see `examples/patient_record/lead_in_water_vapour.yaml`). Lead in water used to cook a food, or lead in ground cinnamon, is medium the food, route ingestion. Earlier steps (the water the food was cooked in) are not recorded.
- **Change:** leave it out unless the exposure is specifically to a raised or lowered level of the stressor. Most exposures have no change to speak of (lead has no safe level), or it is not known.
- **Time:** when the exposure happened and for how long (acute or chronic, onset, duration) are not part of the exposure. Put them on the record that uses it, next to the `exposure` slot.

Terms must be in the ECTO release (see Validating). Some terms you may want are not there yet, for example lead arsenate (CHEBI:81881) or a dermal route.

## Validating

Structure:

```bash
linkml-validate -s ecto_exposure.yaml -C EctoExposure data.yaml
```

Terms and labels, against an ECTO release:

```bash
linkml-term-validator validate-data -s ecto_exposure.yaml -t EctoExposure -a simpleobo:ecto.obo data.yaml
```

When the microschema is imported, run the same commands with your own schema and class (e.g. `-s patient_record.yaml -C PatientExposureRecord`). The term check rejects terms ECTO does not know, terms of the wrong kind (a chemical given as a route) and warns on wrong labels.

## For ECTO maintainers

`owl/ecto_exposure_owl.yaml` turns `EctoExposure` instances into OWL classes built like ECTO's DOSDP patterns, so a reasoner can place them in ECTO. `roundtrip.py` checks that every pattern row, written as an `EctoExposure`, comes out equivalent to its ECTO class, and shows where extra records fall:

```bash
uv run src/schema/roundtrip.py --out /tmp/rt --extra src/schema/examples/patient_record/*.yaml
```

It reasons over the release (`ecto.owl`) by default. To check pattern changes before a release, run `make patterns` and add `--ontology src/ontology/ecto-edit.owl`.

Design and findings: `specs/2026-12-11-postcoordination-schema-design.md`.
