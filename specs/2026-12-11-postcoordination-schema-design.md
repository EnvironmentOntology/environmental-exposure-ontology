# ECTO exposure microschema - design

Date: 2026-12-11 (revised the same day after review; `behavior` replaced by `context` on 2026-12-17)
Status: draft, implemented in `src/schema/` (PR #285, issue #287, PR #303)

## Intent

Applications that record exposures (EFO, cohort studies, exposome data, dismech) often need an exposure ECTO has no named term for, for example "exposure to lead via injection". They should be able to describe it inline, by its parts, inside their own data:

```yaml
patient_id: patient:123
condition_occurrence_id: occ:321
exposure:
  stressor: {id: CHEBI:33585, label: lead molecular entity}
  route: {id: ExO:0000060, label: injection route}
```

The `exposure` value is an instance of a small importable LinkML schema (a microschema). Separately, ECTO tooling can turn any such exposure into an OWL class built the way ECTO's DOSDP patterns build theirs, so a reasoner places it in ECTO: "lead via injection" falls under "exposure to lead" and "exposure via injection", and is equivalent to the ECTO class if one exists.

## Audience

The microschema is for data engineers and schema developers. Nothing in `ecto_exposure.yaml` or the README mentions OWL, materialisation or reasoning. The OWL mapping is a separate schema file for ECTO maintainers.

## Goals

- A microschema that other LinkML schemas import and use as the range of their own slot.
- Every used ECTO pattern is expressible, and the OWL built from it is equivalent to the ECTO class.
- Any combination of stressor (with or without a modifier), route, medium, involvement and context is allowed, including ones no pattern covers.
- Terms are checked against the ECTO release: the term must exist in ECTO's import closure and be of the right kind.

## Non-goals

- Generating labels or definitions.
- Minting ECTO IDs.
- Fixing the pattern defects found along the way (see Findings). Those are separate ECTO issues.

## Anti-goals

- OWL concepts in the user-facing schema.
- An exposure that validates but does not classify with ECTO, because the OWL layer uses a relation or nesting ECTO does not use.
- One class per DOSDP pattern. That forces users to pick a pattern and rules out combinations no pattern covers.

## Pattern analysis

28 patterns have TSV data under `src/patterns/data/default/`. `example`, `exposure_to_astronomical_body_part` and `exposure_to_behavior_route` have none and are ignored.

All 28 reduce to one shape:

```
'exposure event' (ExO:0000002)
  and [RO:0002309 has exposure stimulus some STIMULUS]
  and [RO:0002242 has exposure route some ROUTE]
  and [MEDIUM_RELATION some MEDIUM]
```

STIMULUS takes one of three forms:

| Form | OWL | Patterns |
|---|---|---|
| named | `S` | the single-filler patterns, their `_route`, `_medium` and `_medium_route` variants, `food_ingestion` |
| change in level | `DEGREE and (RO:0000052 some ATTRIBUTE)` | `exposure_to_change`, `exposure_to_change_medium` |
| behaviour with input | `BEHAVIOR and (RO:0002233 some SUBSTANCE)`, or `... (RO:0002233 some (RO:0000087 some ROLE))` | `consumption_of_addictive_substance`, `_route`, `_by_role_route` |

`exposure_by_route` has no stressor: `'exposure event' and (RO:0002242 some ROUTE)`.

The named-stressor patterns differ only in which fillers they allow; their logic is identical. The change and behaviour forms are a named stressor plus one qualifier. So the user-facing shape is flat: a stressor (with an optional `modifier` since 2026-12-22, `change` before) plus optional `route` and `medium`, and a `context` for the behaviours (see Behaviour as context) and for `occupational_exposure_to_material`, which was added later and has 'occupational exposure' as its genus.

## Findings

1. **Medium relation.** `exposure_to_chemical_medium` and `exposure_to_change_medium` use RO:0002243 ("has exposure transport path"); `exposure_to_chemical_medium_route` uses RO:0016004 ("has exposure medium"). In the release, ECTO:0080003 "exposure to lead in water via ingestion" is not under ECTO:0090017 "exposure to lead in water". The OWL layer uses RO:0016004. Fixed in #286: all three medium patterns now use RO:0016004, effective from the first release after v2026-07-28.
2. **Declared variable ranges do not match the fillers in use** (checked against the release `ecto.obo`, reasoned is_a closure):
   - `exposure_to_organism` declares OBI:0100026; all 291 fillers are NCBITaxon.
   - `exposure_to_chemical` declares CHEBI:24431; 505 of its 2802 fillers are CHEBI roles (CHEBI:50906), e.g. "antihypertensive agent". Same in `exposure_to_chemical_route` (63 of 487).
   - `exposure_to_change` declares PATO:0001018 for the attribute; fillers are CHEBI (14), ENVO material (2) and PATO (6).
   - `exposure_to_medical_action` has 17 NCIT fillers next to the MAXO ones.
   - `exposure_to_diet` declares ONS:0000094; the fillers sit under FOODON:00002403.
3. **Fillers under no coherent root:** NCIT:C17009 Poverty, NCIT:C17468 Socioeconomic Factors, NCIT:C17604 Food Preparation, NCIT:C20188 Social Circumstances, NCIT:C75563 Unemployed (`exposure_to_behavior`); CHEBI:30212 photon (`exposure_to_chemical`); ENVO:01001862 Solar radiation, ENVO:02500026, ENVO:01000785 material extraction process (`exposure_to_environmentalprocess`); NCIT:C17054 Radioactivity, NCIT:C27851 HPV infection (`exposure_to_medical_action`); FOODON:03510048 high fiber food (`food_ingestion`).
4. **Fillers not in the release:** ExO:0000058 (`exposure_by_route`), FOODON:03401302 (`food_ingestion`).
5. **`consumption_of_addictive_substance_by_role_route.yaml`** has `pattern_name: consumption_of_addictive_substance_route`, a copy-paste duplicate.
6. **Role wrapping.** `consumption_of_addictive_substance_by_role_route` (one row, ECTO:0300011) is the only pattern that wraps a CHEBI role as `RO:0000087 some ROLE`. Everywhere else (568 rows) ECTO puts the role directly where a chemical would go. The microschema follows the majority: a role is just a stressor. ECTO:0300011 is therefore not equivalent to its microschema form.

Findings 2 to 6 are in #288.

## Approaches

- **A. LinkML with linkml-owl templates (chosen).** `linkml-data2owl` turns exposures into OWL with no custom code. linkml-owl needs `py-horned-owl<1` (1.x renamed `PyIndexedOntology`) and does not follow schema imports, so the OWL layer is merged with `gen-linkml --mergeimports` before use.
- **B. Plain schema plus a Python materialiser.** The mapping would live in code instead of a schema.
- **C. One LinkML class per DOSDP pattern.** Rejected: rules out combinations no pattern covers.

Decisions by Nico: any combination is allowed; the user-facing schema contains no OWL; it is a microschema meant to be imported (e.g. into dismech) and used as the range of a slot such as `exposure`.

The first version (`ecto_expression.yaml`) had OWL in the user schema, a required IRI on every expression, a polymorphic `stressor` with a `type` designator (NamedStressor / ChangeInLevel / BehaviorWithInput) and bindings placed on a wrapper collection. It was replaced by the flat design below.

## Design

Files:

- `src/schema/ecto_exposure.yaml` - the microschema. No OWL.
- `src/schema/README.md` - user documentation.
- `src/schema/examples/patient_record/` - a schema that imports the microschema (`PatientExposureRecord` with `patient_id`, `condition_occurrence_id`, `exposure`) and records (lead via injection; lead in water vapour, inhaled; second-hand smoke; a miner inhaling dust; a cold snap).
- `src/schema/examples/invalid/` - exposures that must fail each validator.
- `src/schema/owl/ecto_exposure_owl.yaml` - the OWL layer (maintainers only).
- `src/schema/roundtrip.py` - the round-trip test.

Microschema:

- `EctoExposure`: `stressor` (an `EctoStressor`), `route`, `medium`, `involvement`, each an `EctoTerm` (inlined), and `context`, a list of `EctoTerm`. Rule: stressor or route required.
- `EctoStressor`: an `EctoTerm` with an optional `modifier` (an `EctoTerm`).
- `EctoTerm`: `id` (required CURIE), `label` (optional; checked against the ontology when given).
- Every element name starts with `Ecto`, because LinkML imports share one namespace and importing schemas define their own `Term` and `ExposureRouteEnum` (dismech defines both).
- No identifier and no tree root: an exposure is always a value inside someone else's record.

Value sets are dynamic enums (`reachable_from`, `rdfs:subClassOf`, roots included), attached as `bindings` (`binds_value_of: id`) on each `EctoExposure` slot. Because each term is an object, the bindings live inside the microschema and travel with it into any importing schema. linkml-term-validator checks bindings at every nesting level; direct enum ranges it checks only on the top-level object.

| Slot | Enum | Roots |
|---|---|---|
| `stressor` | `EctoStressorEnum` | CHEBI:24431, CHEBI:50906, NCBITaxon:1, BFO:0000040, BFO:0000015, BFO:0000020, PATO:0000001, NCIT:C43431, NCIT:C25193, GO:0007610 |
| `stressor.modifier` | `EctoModifierEnum` | PATO:0000001 |
| `route` | `EctoRouteEnum` | ExO:0000055 |
| `medium` | `EctoMediumEnum` | ENVO:00010483 |
| `involvement` | `EctoInvolvementEnum` | two listed ECTO classes: active ECTO:0003018, passive ECTO:0003017 |
| `context` | `EctoContextEnum` | NBO:0000313, OMRSE:00000285, ENVO:01001436 |

The stressor roots are wide (BFO level) because ECTO's fillers are spread across ENVO material, system, construction, product, layer and geographic feature, ENVO process and MAXO, PATO and ENVO qualities. Narrower roots would reject fillers ECTO already uses. The two involvement classes are listed instead of reached from the ontology, so that their subclasses ("exposure to cigarette smoking" is under active exposure) are not valid values.

The change attribute and behaviour input fillers all fall inside the same stressor value set, so one stressor slot covers all three stimulus forms. PATO:0000001 was added as a root on 2026-12-22: in ECTO it is not under BFO:0000020, so no PATO or ENVO quality (temperature of air, ENVO:09200001) was valid before, 30 pattern rows in all. 20 other pattern fillers are still outside the roots (NCIT Poverty, photon, weather and others; #288).

Validate against the ECTO release (`-a simpleobo:ecto.obo`), not the source ontologies: a reasoner can only place an exposure whose terms are in ECTO's import closure.

OWL layer: `EctoExposureClass` (is_a `EctoExposure`, adds `iri` and `class_label`) with an `owl.template`; `EctoExposureClassSet` as tree root. STIMULUS is the stressor; with a modifier it is `MODIFIER and (RO:0000052 some STRESSOR)`. Route uses RO:0002242, medium RO:0016004. `involvement` is one more conjunct as it is; each context value is `RO:0002427 some ACTIVITY`. IRIs are `http://purl.obolibrary.org/obo/ecto/expression/` plus a hash of the term IDs.

## Use in dismech

Tested on a copy of dismech's schema directory (dismech itself not changed):

1. Copy `ecto_exposure.yaml` next to `dismech.yaml` and add `- ecto_exposure` to its imports. (Once the microschema is published at a stable URL, import it by URL instead.)
2. Add a slot `exposure_expression` (range `EctoExposure`, inlined) to `ExposureDescriptor`, next to `term`: `term` for exposures ECTO has a term for, `exposure_expression` for the rest.

Results: SchemaView loads both without clashes; `gen-pydantic` generates `EctoExposure` and `EctoTerm`; `linkml-validate -C Environmental` passes an entry using `exposure_term.exposure_expression`; `linkml-term-validator` with the ECTO adapter passes it and rejects a wrong route at `exposure_term.exposure_expression.route`.

## Results

Against the v2026-07-28 release. `roundtrip.py` wrote all 4497 TSV rows as `EctoExposure` (4497 distinct; no two ECTO classes share their parts):

- 4445 rows: equivalent to the ECTO class.
- 40 rows: not equivalent, all from `exposure_to_chemical_medium` and `exposure_to_change_medium` (Finding 1). Expected.
- 1 row: ECTO:0300011, the role-wrapped pattern (Finding 6). Expected.
- 11 rows: the ECTO class is newer than the release.
- 0 unexpected cases.

`linkml-validate` passes all 4497. `linkml-term-validator` passes 4483; the 14 failures are exactly the fillers in Findings 3 and 4.

The two patient records: "lead via injection" falls under ECTO:9000945 "exposure to lead" and ECTO:0110003 "exposure via injection" (from `exposure_by_route`, newer than the release). "Increased salt in water" falls under ECTO:4000002 "exposure to increased salt", but not under ECTO:0400001 "exposure to increased salt in water" until #286 is fixed. (That example was replaced after review, see below.)

## Review of #285 (2026-12-14)

@caufieldjh reviewed after merge. Changes made in response:

- `medium` is defined as what contains the stressor when it reaches the exposed individual. Only that last medium is recorded; chains (lead in water used to cook a food) are out of scope. The OWL layer keeps RO:0016004 "has exposure medium".
- The "increased salt in water" example was replaced by "lead in water vapour, inhaled", one of the review's own cases. The meaning of `change` is as vague as ECTO's `exposure_to_change` classes; filed separately.
- README and field descriptions say to use the most specific stressor term known, to leave `change` out when there is no change or it is unknown, and that timing (acute or chronic, onset, duration) belongs on the record that uses the exposure, not in the microschema. ECTO classes have no duration, and dismech's `ExposureDescriptor` already has `onset` and `temporality`.
- Validating against the ECTO release rejects real terms ECTO does not import (lead arsenate, CHEBI:81881; no cinnamon term; no dermal route, #288). Filed as #295, see Term validation.

Also found: master added `occupational_exposure_to_material`, whose genus is ECTO:0003016 "occupational exposure" (a primitive subclass of 'exposure event'). The microschema could not express it at that point. Filed as #296; its rows are expressible with `context` (see below).

Round-trip on master's patterns (4536 rows) against the v2026-07-28 release: 4445 equivalent, 40 medium relation, 1 role wrapping, 3 not expressible, 47 newer than the release, 0 unexpected. "Lead in water vapour, inhaled" falls under "exposure to lead via inhalation" (ECTO:0900523, newer than the release).

## Medium relation fixed (#286, 2026-12-15)

`exposure_to_chemical_medium` and `exposure_to_change_medium` now use RO:0016004, as agreed on #286. In the reasoned edit file ECTO:0080003 "exposure to lead in water via ingestion" is under ECTO:0090017 "exposure to lead in water"; it is the only medium/route class with a medium-only counterpart. `roundtrip.py` gained `--ontology` to reason over `ecto-edit.owl` instead of the release. Against the edit file: 4532 of 4536 rows equivalent (the 40 medium rows and the 47 classes newer than the release included), 1 role wrapping, 3 not expressible, 0 unexpected. Against the v2026-07-28 release the 40 medium rows stay non-equivalent until the next release.

## Proposal for the gaps (2026-12-15)

Status: `context` is implemented in the microschema (2026-12-17), after the modelling of behaviours was agreed on #302. The ECTO patterns have changed as well. The other rows are proposed.

ECTO's general model of an exposure has a stressor, a route and a medium (after ExO). The first version of the microschema had two fields that are not in it (`change`, `behavior`), and some exposures could not be described at all.

| Gap | Proposal | Needs from ECTO |
|---|---|---|
| `behavior` | Done: dropped. A consumption behaviour is a value of the new `context` field. | Done: the `consumption_of_addictive_substance` patterns (#302) |
| `change` | Done: moved into the stressor as `modifier` | Which classes stay is #309 |
| Occupational, passive, active, prenatal and experimental exposures | Done: occupational from `context` (occupation activity), active and passive in `involvement`; prenatal and experimental left to the record | Done: new IDs (#299); occupational exposure defined with OMRSE:00000285 (#296) |
| Several stressors at once | Keep one stressor. Use the product or mixture as the stressor, or record one exposure per stressor | Components of products (#269) |
| Receptor, outcome, concentration, duration, frequency | Leave out. They belong on the record that uses the exposure | Nothing |

### Behaviour as context

"Nicotine through cigarette smoking" becomes:

```yaml
exposure:
  stressor: {id: CHEBI:18723, label: nicotine}
  route: {id: ExO:0000057, label: inhalation route}
  involvement: {id: ECTO:0003018, label: active exposure}
  context:
    - {id: NBO:0015007, label: cigarette smoking behavior}
```

Agreed on #302, three cases to tell apart:

1. A person smokes: exposed to nicotine via inhalation, actively. Smoking is the context.
2. Someone smokes next to them: exposed to nicotine via inhalation, passively. Smoking is the context.
3. A child grows up with a parent who smokes: exposed to the smoking behaviour itself, with or without the smoke. Smoking is the stressor, as in `exposure_to_behavior`.

In ECTO, the substance becomes the stimulus and the behaviour is attached with RO:0002427 "causally downstream of or within":

```
'exposure event' and 'active exposure'
  and 'has_exposure_stimulus' some SUBSTANCE
  and 'causally downstream of or within' some BEHAVIOR
```

The 14 terms of `consumption_of_addictive_substance` are about a person's own consumption, so they get 'active exposure'. The 11 maternal terms do not, and keep the maternal route.

The first version of this proposal made the behaviour a route. That was dropped because:

- It fits cases 1 and 2 equally well.
- 15 of the 25 rows use NBO:0001884 "consumption of an addictive substance", which does not say how the substance gets into the body.
- In the maternal terms the mother smokes or drinks, but the fetus is exposed.

The property chain of #46 (`has_exposure_stimulus` o `has_input` -> `has_exposure_stimulus`) was tested as well. It puts 24 of the 25 terms under the exposure to their substance without a pattern change, but keeps the behaviour as the stimulus and gives 32 other classes new parents. It can be decided separately.

Test: all 25 rows rewritten as above and classified with ELK over `ecto-edit.owl`, with the inhalation route added to cigarette smoking, cigar smoking and snuffing.

- None of the 25 ECTO classes is under an exposure to its substance today. All 25 rewritten classes are (or under its nearest parent, where ECTO has no class for the substance).
- The three classes with the inhalation route are under ECTO:0900393 "exposure to nicotine via inhalation".
- Case 2 is under ECTO:0900393 and not under "exposure to cigarette smoking". Without 'active exposure' it is under both.
- The maternal classes are no longer under the classes for own consumption. This is intended, the fetus does not smoke.
- "Heroin via maternal" is no longer under "opioid agent via maternal". The test used the role directly as the stressor, see Finding 6 and #289.

What it changes:

- `route` stays single-valued and keeps its values (ExO).
- ECTO:0003022 "exposure via consumption behavior" is defined with RO:0002427 instead of the stimulus. The 25 classes are no longer under ECTO:0003023 "exposure to behavioral process".
- A behaviour that is itself the exposure (violence, exercise, "exposure to tobacco smoking" ECTO:6000029) stays a stressor.

The microschema changed before the ECTO patterns (#302), so that nobody starts using `behavior`. Against releases up to v2026-12-18, `roundtrip.py` reports their rows as `expected_behavior_as_stimulus`.

### Change

`change` cannot become a route, and there is no single term for "a rise in methane in air" to use as the stressor. It is used by 62 ECTO pattern terms.

Decided (2026-12-22), replacing the question in #294 of what the change is relative to: ECTO keeps only the classes where the change itself is the stressor, such as a sudden drop in temperature or a rise in PM2.5. The stressor is the change event, so the reference level does not matter. Classes that describe a level instead (the nutrient classes, "in food" or not) or a state ("freezing water") do not fit and are fixed in a follow-up issue, which also settles how the change is modelled (the current degree terms are PATO "increased/decreased amount", which compare to normal). The field stays: it is the only way to tell "exposure to PM2.5" from "exposure to a rise in PM2.5".

Decided later the same day: `change` moves into the stressor as `stressor.modifier` (`EctoModifierEnum`, any PATO quality), after uPheno's modifier in phenotype terms. The OWL is unchanged: the modifier is a quality of the stressor, so it belongs on the stressor and not on the exposure. What the modifier is compared to is left open, as uPheno does with comparators (https://obophenotype.github.io/upheno/reference/core-concepts/); the value set is not narrowed.

### Context

An optional, multivalued field for the behaviour or activity the exposure came about through: behaviours (NBO:0000313 and below), occupation activity (OMRSE:00000285) and uses of the environment such as mining (ENVO:01001436 and below). In the OWL layer each value is `RO:0002427 some ACTIVITY`.

Decided (2026-12-22): context takes only these. A first version also took six ECTO classes (occupational, passive, active, prenatal, experimental, via consumption behavior), which mixed three different things in one field:

- Occupational (ECTO:0003016) and via consumption behavior (ECTO:0003022) are defined as `'exposure event' and RO:0002427 some ACTIVITY`, so they are two ways to say what the activity says. ECTO derives them from the activity.
- Active and passive (ECTO:0003018, ECTO:0003017) are primitive and say whether the exposed individual took in the stressor themselves, with or without a behaviour. They are the single-valued field `involvement`, one more conjunct in the OWL layer. Single-valued, so an exposure cannot be both.
- Prenatal and experimental (ECTO:0003019, ECTO:0003021) are about the exposed individual and the study. They are left to the record that uses the exposure, like the receptor. No pattern uses them.

ECTO's "exposure to" classes (ECTO:0001591 exposure to occupation, exposure to a behaviour) are not values either, because they make the behaviour or the job the stressor.

```yaml
exposure:
  stressor: {id: ENVO:02000107, label: grain dust}
  context:
    - {id: OMRSE:00000285, label: occupation activity}
```

The occupational example is the same logic as `occupational_exposure_to_material`, so its 3 rows, which the round trip had to skip before, are expressible (equivalent from the first release after v2026-12-18; against earlier releases the round trip reports them as `expected_occupational_undefined`). #296: occupational exposure is defined with RO:0002427 some OMRSE:00000285 'occupation activity', a process; NCIT:C25193 'Occupation' is a conceptual entity and does not fit the relation. OMRSE was excluded from the imports and is now an import.

Dietary exposure (ECTO:0003020) is not a value, because it is defined by the ingestion route.

### Involvement

Decided (2026-12-22): `involvement` stays an optional, single-valued enum (active ECTO:0003018, passive ECTO:0003017), with no default.

What it says: active exposure is defined as the exposure in which the receptor "intentionally seeks out, selects, or self-administers the exposure stressor". It is not a quality of the stressor (the smoker and the bystander inhale the same nicotine) and not a modifier of the route (both inhale). It relates the exposed individual to the activity in `context`: the receptor is the agent of the behaviour that brings the exposure about. In OWL that would be `RO:0002427 some (BEHAVIOR and has_agent some <the receptor of this exposure>)`, which a class expression cannot state, so the two ECTO classes are primitive and the microschema adds them as they are.

Options considered:

- Drop the field and leave active and passive to the record, like prenatal and experimental. It is about the receptor, which the microschema leaves out. Cost: the 14 own-consumption pattern rows, which carry 'active exposure' since #302, would no longer round-trip as equivalent, and the exposure alone could not tell own smoking from second-hand smoke.
- A boolean flag (`self_administered`). The same meaning and OWL as the enum, but tools read a missing boolean as false, so "not recorded" would turn into "passive".
- Keep the enum (chosen). It keeps the 14 rows equivalent and the own and second-hand smoking examples apart.

Leaving it out means not recorded, not "neither": every exposure is one or the other, and an expression without it is classified above both. For most stressors (lead in water, a cold snap) the question does not come up, so the field is mostly empty and matters for behaviours (smoking, drinking, drug use).

## Context implemented (2026-12-17)

`behavior` is replaced by `context`, with the new IDs from #299. Round trip against `ecto-edit.owl` (all 4536 rows):

- 4511 rows equivalent, including the 3 rows of `occupational_exposure_to_material`.
- 24 rows `expected_behavior_as_stimulus` and 1 row `expected_role_wrapping` (ECTO:0300011, which is also one of the behaviour rows): the 25 rows of the `consumption_of_addictive_substance` patterns, until #302 is done.
- 0 unexpected.

Second-hand smoke (`examples/patient_record/second_hand_smoke.yaml`) falls under ECTO:0003017 "passive exposure" and ECTO:0900393 "exposure to nicotine via inhalation".

The changed schema still imports into a copy of dismech's schema, and an entry with `context` passes both validators there.

Versions: linkml-term-validator 0.4.1 ignores `-a` (0.4.5 works), and linkml-runtime 1.10 cannot load a list of terms without labels (1.11 works).

## ECTO patterns changed (#302, 2026-12-17)

The three `consumption_of_addictive_substance` patterns have the substance as the stimulus and the behaviour attached with RO:0002427. Cigarette smoking, cigar smoking and snuffing moved to a new pattern, `consumption_of_addictive_substance_active_route`, with the inhalation route; NBO defines these behaviours as inhaling. NBO's definition of pipe smoking says "tasting or inhaling", so ECTO:0100010 has no route.

`consumption_of_addictive_substance_by_role_route` keeps its `has_role` wrap (#289), which also keeps "heroin via maternal" under "opioid agent via maternal".

Round trip against `ecto-edit.owl`: 4533 of 4534 rows equivalent, 1 role wrapping (ECTO:0300011), 0 unexpected. A cigarette smoker described in the microschema (nicotine, inhalation, active exposure, cigarette smoking) is equivalent to ECTO:0100003 "exposure to cigarette smoking".

"Exposure to hunting" (ECTO:6000030) is no longer under ECTO:0003022, because hunting is its stimulus and not its context.

## Term validation (#295, 2026-12-23)

Decided: terms stay checked against the ECTO release. Users ask for a missing term on the ECTO tracker, and ECTO adds it to the import seed (`src/ontology/imports/<ontology>_terms.txt`), which the merged import reads at the next refresh. The README says how. No schema change; either of the other options below can be added later.

The three examples from the review of #285, against v2026-12-18:

- ExO:0000058 absorption is in the release since the December import refresh (#288).
- FOODON:03301175 cinnamon is not. FoodOn is not a slim (ECTO mirrors the FOODON base of the full release), so it is added to `foodon_terms.txt` and comes in at the next refresh. It is under FOODON:00002403 food material, so under ENVO:00010483 and a valid `medium`.
- CHEBI:81881 lead arsenate is not, and it is not in the uPheno CHEBI slim (v2026-12-14) that ECTO mirrors either. It needs a line in the slim's `seed.txt` (obophenotype/chebi_obo_slim) first. NCIT (NCIT OBO slim, #291) and NCBITaxon (taxslim) work the same way.

Options considered:

- Validate against the source ontologies. Every real term passes, but the kind check depends on ECTO's merged hierarchy (PATO:0000001 is a stressor root because in ECTO it is not under BFO:0000020), so every enum would need roots per source ontology, and users would need an adapter for each, full CHEBI and NCBITaxon included. Exposures that pass would not classify until ECTO imports their terms.
- Both, with the ECTO check as a warning (a second binding with a lower `obligation_level`). The costs of the first, plus two checks. Not tested whether linkml-term-validator reports such a binding as a warning.

## Open

- Whether ECTO wants the stressor value set this wide or prefers to clean up the outlier fillers (#288) and narrow it.
- Where to publish the microschema (PURL or w3id) so applications can import it by URL.
