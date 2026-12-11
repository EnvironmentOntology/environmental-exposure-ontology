# ECTO post-coordination schema - design

Date: 2026-12-11
Status: draft, implemented in `src/schema/`

## Intent

Applications that annotate exposures (EFO, cohort studies, exposome data) often need an exposure ECTO does not have as a named class, for example "exposure to lead via injection". Instead of requesting a new ECTO term for every combination, an application should be able to write the exposure inline as structured fillers. A tool then turns those fillers into exactly one OWL class expression, built the way ECTO's own DOSDP patterns build theirs. A reasoner then places it in the ECTO hierarchy: "lead via injection" lands under "exposure to lead" and "exposure via injection route", and is equivalent to the ECTO class if one exists.

The schema is derived from the DOSDP patterns ECTO actually uses, so an inline expression and a pre-coordinated ECTO class with the same fillers are logically equivalent.

## Goals

- One LinkML schema that validates inline exposure expressions and carries the mapping to OWL.
- Every used ECTO pattern is expressible, and its materialised expression is equivalent to the ECTO class.
- Any combination of stressor, route and medium is allowed, including ones no pattern covers.
- Fillers are checked against the ECTO release: the term must exist in ECTO's import closure and sit under an allowed root.

## Non-goals

- Generating labels or definitions for expressions. The application may supply a label.
- Minting ECTO IDs. Expressions get IRIs outside the ECTO namespace.
- Fixing the pattern defects found along the way (see Findings). Those are separate ECTO issues.

## Anti-goals

- An expression that validates but does not classify with ECTO, because it uses a relation or nesting ECTO does not use.
- A schema with one class per DOSDP pattern. That forces applications to pick a pattern and rules out combinations no pattern covers.

## Pattern analysis

28 patterns have TSV data under `src/patterns/data/default/`. `example`, `exposure_to_astronomical_body_part` and `exposure_to_behavior_route` have none and are ignored.

All 28 reduce to one shape:

```
'exposure event' (ExO:0000002)
  and [RO:0002309 has exposure stimulus some STRESSOR]
  and [RO:0002242 has exposure route some ROUTE]
  and [MEDIUM_RELATION some MEDIUM]
```

STRESSOR takes one of three forms:

| Form | OWL | Patterns |
|---|---|---|
| named | `S` | 23 single-filler patterns, plus their `_route`, `_medium` and `_medium_route` variants and `food_ingestion` |
| change in level | `DEGREE and (RO:0000052 some ATTRIBUTE)` | `exposure_to_change`, `exposure_to_change_medium` |
| behaviour with input | `BEHAVIOR and (RO:0002233 some SUBSTANCE)`, or `... (RO:0002233 some (RO:0000087 some ROLE))` | `consumption_of_addictive_substance`, `_route`, `_by_role_route` |

`exposure_by_route` has no stressor at all: `'exposure event' and (RO:0002242 some ROUTE)`. So the stressor is optional, but an expression needs at least a stressor or a route.

The named-stressor patterns differ only in which fillers they allow. Their logic is identical. The schema therefore has one `NamedStressor` with a union of allowed roots, not one class per category.

## Findings

1. **Medium relation.** `exposure_to_chemical_medium` and `exposure_to_change_medium` use RO:0002243 ("has exposure transport path"). `exposure_to_chemical_medium_route` uses RO:0016004 ("has exposure medium"). In the release, ECTO:0080003 "exposure to lead in water via ingestion" is not under ECTO:0090017 "exposure to lead in water". The schema uses RO:0016004. Until the two patterns are fixed, expressions with a medium will not be equivalent to classes from those two patterns. Tracked in #286. Pattern filler outliers (Findings 2 to 5) are in #288.
2. **Declared variable ranges do not match the fillers in use.** The ranges were derived from the release (`ecto.obo`, reasoned is_a closure) over all filler values:
   - `exposure_to_organism` declares OBI:0100026; all 291 fillers are NCBITaxon.
   - `exposure_to_chemical` declares CHEBI:24431; 505 of its 2802 fillers are CHEBI roles (CHEBI:50906), e.g. "antihypertensive agent". Same in `exposure_to_chemical_route` (63 of 487).
   - `consumption_*` declares GO:0007610; fillers are NBO (which sits under GO:0007610, so that is consistent).
   - `exposure_to_change` declares PATO:0001018 for the attribute; fillers are CHEBI (14), ENVO material (2) and PATO (6).
   - `exposure_to_medical_action` has 17 NCIT fillers next to the MAXO ones.
   - `exposure_to_diet` declares ONS:0000094; the fillers sit under FOODON:00002403.
3. **Fillers under no coherent root:** NCIT:C17009 Poverty, NCIT:C17468 Socioeconomic Factors, NCIT:C17604 Food Preparation, NCIT:C20188 Social Circumstances, NCIT:C75563 Unemployed (`exposure_to_behavior`); CHEBI:30212 photon (`exposure_to_chemical`); ENVO:01001862 Solar radiation, ENVO:02500026, ENVO:01000785 material extraction process (`exposure_to_environmentalprocess`); NCIT:C17054 Radioactivity, NCIT:C27851 HPV infection (`exposure_to_medical_action`); FOODON:03510048 high fiber food (`food_ingestion`).
4. **Fillers not in the release:** ExO:0000058 (`exposure_by_route`), FOODON:03401302 (`food_ingestion`).
5. **`consumption_of_addictive_substance_by_role_route.yaml`** has `pattern_name: consumption_of_addictive_substance_route`, a copy-paste duplicate.

## Approaches

- **A. LinkML schema with linkml-owl templates (chosen).** The schema carries an `owl.template` (Jinja, OWL functional syntax) on `ExposureExpression`. `linkml-data2owl` turns YAML or JSON expressions into OWL with no extra code. Validation and materialisation live in one file. The cost: nested templates are fiddly, and linkml-owl currently needs `py-horned-owl<1` (1.x renamed `PyIndexedOntology`).
- **B. Plain schema plus a Python materialiser.** Easier to read and test, but the mapping lives outside the schema and has to be ported to every non-Python consumer.
- **C. One LinkML class per DOSDP pattern.** Most faithful to the patterns, but rejected: it rules out combinations no pattern covers, which is the point of the work.

Nico picked "any combination". The build approach (A vs B) was not answered when work started. A was the recommendation, so it was implemented. Switching to B means replacing the template with a script; the classes stay as they are.

## Design

Files:

- `src/schema/ecto_expression.yaml` - the schema.
- `src/schema/examples/` - example expressions, including `lead_via_injection.yaml`.
- `src/schema/roundtrip.py` - test: expresses every row of every used TSV with the schema, materialises it, reasons over ECTO plus the expressions, and reports which come out equivalent to their ECTO class.

Classes:

- `ExpressionCollection` (tree root): `expressions` (list of `ExposureExpression`).
- `ExposureExpression`: `id` (required, IRI), `label` (optional), `stressor` (`Stressor`, inlined, optional), `route` (optional), `medium` (optional). Rule: stressor or route is required.
- `Stressor` (abstract, `type` designates the subclass):
  - `NamedStressor`: `entity`.
  - `ChangeInLevel`: `degree`, `attribute`.
  - `BehaviorWithInput`: `behavior`, plus exactly one of `substance` or `substance_role`.

OWL mapping (RO:0016004 for medium, everything else as the patterns have it):

```
EquivalentClasses(ID ObjectIntersectionOf(ExO:0000002
  [ObjectSomeValuesFrom(RO:0002309 STRESSOR_EXPR)]
  [ObjectSomeValuesFrom(RO:0002242 ROUTE)]
  [ObjectSomeValuesFrom(RO:0016004 MEDIUM)]))
```

Value sets are dynamic enums (`reachable_from` over `rdfs:subClassOf`, roots included). They are attached as LinkML `bindings` on the slot that holds the object: `ExpressionCollection.expressions` binds `route` and `medium`, and `ExposureExpression.stressor` binds each stressor field. The fields themselves stay `uriorcurie`. Two reasons: a dynamic enum as a direct slot range breaks the Python classes linkml-owl generates, and linkml-term-validator checks direct enum ranges only on the top-level object, while it checks bindings at every level. Stressor bindings are `OPTIONAL`, so a binding for a field the shape does not have is skipped. Required fields are enforced by the classes.

| Slot | Roots |
|---|---|
| `NamedStressor.entity` | CHEBI:24431, CHEBI:50906, NCBITaxon:1, BFO:0000040, BFO:0000015, BFO:0000020, NCIT:C43431, NCIT:C25193, GO:0007610 |
| `ChangeInLevel.degree` | PATO:0000001 |
| `ChangeInLevel.attribute` | CHEBI:24431, PATO:0000001, ENVO:00010483 |
| `BehaviorWithInput.behavior` | GO:0007610 |
| `BehaviorWithInput.substance` | CHEBI:24431, NCBITaxon:1, BFO:0000040 |
| `BehaviorWithInput.substance_role` | CHEBI:50906 |
| `route` | ExO:0000055 |
| `medium` | ENVO:00010483 |

The named-stressor roots are wide at the BFO level because the patterns' fillers are spread across ENVO material, system, construction, product, layer and geographic feature, and across ENVO process and MAXO. Narrower ENVO roots would reject fillers ECTO already uses.

Validation runs with `linkml-term-validator validate-data` against the ECTO release (OAK adapter on `ecto.obo`). Checking against ECTO, not the source ontologies, is deliberate: a reasoner can only place an expression whose fillers are in ECTO's import closure. A CHEBI term that ECTO does not import validates against CHEBI, but it classifies only as "exposure event and has exposure stimulus some <unknown class>".

Commands (from the repository root):

```
# structure (stressor-or-route rule, exactly one of substance/substance_role, known stressor shapes)
linkml-validate -s src/schema/ecto_expression.yaml -C ExpressionCollection data.yaml
# fillers against the ECTO release
linkml-term-validator validate-data -s src/schema/ecto_expression.yaml -t ExpressionCollection \
  --no-labels -a simpleobo:ecto.obo data.yaml
# OWL (needs py-horned-owl<1)
linkml-data2owl -s src/schema/ecto_expression.yaml -C ExpressionCollection data.yaml -o data.ofn
```

`src/schema/examples/invalid/` holds expressions that must fail each validator.

IRIs: the application supplies `id`. The recommended form is `http://purl.obolibrary.org/obo/ecto/expression/` plus a hash of the normalised fillers, so the same expression always gets the same IRI. `roundtrip.py` does it this way.

## Results (2026-12-11, against the v2026-07-28 release)

`roundtrip.py` expressed all 4497 TSV rows (4497 distinct expressions; no two ECTO classes share fillers):

- 4446 rows: the expression is equivalent to the ECTO class.
- 40 rows: not equivalent, all from `exposure_to_chemical_medium` and `exposure_to_change_medium` (RO:0002243, Finding 1). Expected.
- 11 rows: the ECTO class is newer than the release (`exposure_by_route` and a few others).
- 0 unexpected cases.

`linkml-validate` passes all 4497. `linkml-term-validator` passes 4483. The 14 failures are exactly the fillers in Findings 3 and 4, so the value sets accept everything else ECTO uses.

## Open

- Whether ECTO wants the value sets this wide (BFO-level roots for named stressors) or prefers to clean up the outlier fillers and narrow them.
- Where the schema should be published (w3id / PURL) for applications to import.
