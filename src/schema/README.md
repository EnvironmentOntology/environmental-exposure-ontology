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
| `context` | how the exposure came about, a list | occupational exposure (ECTO:0003016), passive exposure (ECTO:0003017), cigarette smoking behavior (NBO:0015007) |

Every field is a term (`context` a list of terms): `id` (required) and `label` (optional). Give at least a `stressor` or a `route`. `change` needs a `stressor`. Any other combination is allowed.

`stressor`, `route` and `medium` are the parts in ECTO's general model of an exposure, which follows the Exposure Ontology (ExO). `change` and `context` are not in that model. The microschema has them for ECTO terms that say more than stressor, route and medium:

- `change`: `exposure_to_change` and `exposure_to_change_medium`, e.g. "exposure to increased salt". What the change is relative to is not defined ([#294](https://github.com/EnvironmentOntology/environmental-exposure-ontology/issues/294)).
- `context`: terms such as "occupational fume exposure" and "exposure to cigarette smoking". The values are five kinds of exposure (occupational ECTO:0003016, passive ECTO:0003017, active ECTO:0003018, prenatal ECTO:0003019, experimental ECTO:0003021) and the consumption behaviours in NBO, such as smoking and drinking. The modelling was agreed in [#302](https://github.com/EnvironmentOntology/environmental-exposure-ontology/issues/302).

## Choosing terms

- **Stressor:** use the most specific term you know. If lead(2+) (CHEBI:49807) is what was measured, use it; it is grouped under lead molecular entity (CHEBI:33585) and so under "exposure to lead". A general term is fine when that is all you know: for Escherichia coli, the organism is enough, even if the actual stressor is one of its toxins.
- **Medium:** record only the last medium, the one that contains the stressor when it reaches the individual. Lead in water that is vaporised and inhaled is medium water vapour, route inhalation (see `examples/patient_record/lead_in_water_vapour.yaml`). Lead in water used to cook a food, or lead in ground cinnamon, is medium the food, route ingestion. Earlier steps (the water the food was cooked in) are not recorded.
- **Change:** leave it out unless the exposure is specifically to a raised or lowered level of the stressor. Most exposures have no change to speak of (lead has no safe level), or it is not known.
- **Behaviours:** if you can name the substance, the substance is the stressor and the behaviour is the context.
  - A person smokes: stressor nicotine, route inhalation, context active exposure and cigarette smoking behavior.
  - Someone smokes next to them: the same with passive exposure (see `examples/patient_record/second_hand_smoke.yaml`).
  - A child grows up with a parent who smokes, and the exposure is to the behaviour itself, with or without the smoke: the stressor is the behaviour, no context.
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

Use linkml-term-validator 0.4.5 or later. Version 0.4.1 ignores `-a` and rejects every term.

If you load data with the Python classes LinkML generates (`gen-python`), use linkml-runtime 1.11 or later. Version 1.10 fails on a `context` term without a `label`.

When the microschema is imported, run the same commands with your own schema and class (e.g. `-s patient_record.yaml -C PatientExposureRecord`). The term check rejects terms ECTO does not know, terms of the wrong kind (a chemical given as a route) and warns on wrong labels. The labels of the five kinds of exposure are only checked from the first ECTO release after v2026-07-28, which is the first one to have them.

## For ECTO maintainers

`owl/ecto_exposure_owl.yaml` turns `EctoExposure` instances into OWL classes built like ECTO's DOSDP patterns, so a reasoner can place them in ECTO. `roundtrip.py` checks that every pattern row, written as an `EctoExposure`, comes out equivalent to its ECTO class, and shows where extra records fall. The rows of the `consumption_of_addictive_substance` patterns are not equivalent until those patterns change ([#302](https://github.com/EnvironmentOntology/environmental-exposure-ontology/issues/302)).

```bash
uv run src/schema/roundtrip.py --out /tmp/rt --extra src/schema/examples/patient_record/*.yaml
```

It reasons over the release (`ecto.owl`) by default. To check pattern changes before a release, run `make patterns` and add `--ontology src/ontology/ecto-edit.owl`.

Design and findings: `specs/2026-12-11-postcoordination-schema-design.md`.
