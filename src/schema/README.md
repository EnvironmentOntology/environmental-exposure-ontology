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
| `medium` | what it came in | liquid water (ENVO:00002006), air (ENVO:00002005), a food (FOODON) |
| `change` | a change in level of the stressor | increased amount (PATO:0000470), decreased amount (PATO:0001997) |
| `behavior` | a behaviour the stressor comes with | consumption of an addictive substance (NBO:0001884) |

Every field is a term: `id` (required) and `label` (optional). Give at least a `stressor` or a `route`. `change` and `behavior` need a `stressor` and cannot be used together. Any other combination is allowed.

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

Design and findings: `specs/2026-12-11-postcoordination-schema-design.md`.
