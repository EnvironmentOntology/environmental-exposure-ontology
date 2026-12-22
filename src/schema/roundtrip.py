#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml"]
# ///
"""Round-trip test for the ECTO exposure microschema (maintainers only).

Writes every row of every used DOSDP TSV as an EctoExposure, turns them into
OWL classes with the OWL layer (owl/ecto_exposure_owl.yaml, linkml-owl),
reasons over ECTO plus those classes with ELK (ROBOT in the ODK image), and
reports for each row whether the exposure is equivalent to the ECTO class.

Records that use the microschema (any YAML with an `exposure:` key, such as
examples/patient_record/*.yaml) can be passed with --extra; for those the
ECTO classes their exposure falls under are reported.

Usage (from the repository root):
    uv run src/schema/roundtrip.py --out /tmp/rt \
        --extra src/schema/examples/patient_record/*.yaml

By default it reasons over the release (ecto.owl). To test pattern changes
before a release, pass --ontology src/ontology/ecto-edit.owl (run
`make patterns` first); every row is then compared, none is skipped as newer
than the release, and only the role wrapping is accepted as a known
difference.

Needs uv (for linkml-owl) and docker (obolibrary/odkfull).
"""
import argparse
import collections
import csv
import hashlib
import os
import subprocess
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
OWL_SCHEMA = os.path.join(HERE, "owl", "ecto_exposure_owl.yaml")
TSV_DIR = os.path.join(REPO, "src", "patterns", "data", "default")
EXPR_NS = "http://purl.obolibrary.org/obo/ecto/expression/"
INGESTION = "ExO:0000056"
PARTS = ("stressor", "route", "medium", "involvement", "context")

# Patterns whose medium used RO:0002243 instead of RO:0016004 in releases up
# to v2026-07-28 (EnvironmentOntology/environmental-exposure-ontology#286,
# fixed in the patterns since). Against those releases their rows are not
# equivalent; against a later release they count as equivalent and this set
# can be removed.
MEDIUM_RO_0002243 = {"exposure_to_chemical_medium", "exposure_to_change_medium"}
# The only pattern that wraps a CHEBI role as (has_role some ROLE). Everywhere
# else ECTO uses roles directly as the stressor, and so does the microschema.
ROLE_WRAPPED = {"consumption_of_addictive_substance_by_role_route"}
# Patterns about a person's own consumption ('active exposure'). In the other
# consumption patterns the behaviour can be someone else's (maternal).
OWN_CONSUMPTION = {"consumption_of_addictive_substance",
                   "consumption_of_addictive_substance_active_route"}
# Patterns that had the behaviour as the stimulus, with the substance nested
# in it, in releases up to v2026-12-18
# (EnvironmentOntology/environmental-exposure-ontology#302, fixed in the
# patterns since). Against those releases their rows are not equivalent;
# against a later release they count as equivalent and this set can be removed.
BEHAVIOR_AS_STIMULUS = OWN_CONSUMPTION | {"consumption_of_addictive_substance_route"}
# ECTO:0003016 'occupational exposure' had no logical definition in releases
# up to v2026-12-18; since #296 it is defined by RO:0002427 some 'occupation
# activity', which is how the microschema writes it. Against those releases
# these rows are not equivalent; against a later release they count as
# equivalent and this set can be removed.
OCCUPATIONAL_UNDEFINED = {"occupational_exposure_to_material"}
OCCUPATION_ACTIVITY = "OMRSE:00000285"
ACTIVE = "ECTO:0003018"


def exposure_for(pattern, row):
    """Map one TSV row to an EctoExposure dict."""
    def term(col):
        v = (row.get(col) or "").strip()
        return {"id": v} if v else None

    e = {}
    if pattern.startswith("consumption_of_addictive_substance"):
        e["stressor"] = term("stressor")
        e["context"] = [term("behavior")]
        if pattern in OWN_CONSUMPTION:
            e["involvement"] = {"id": ACTIVE}
    elif pattern == "occupational_exposure_to_material":
        e["stressor"], e["context"] = term("material"), [{"id": OCCUPATION_ACTIVITY}]
    elif term("degree"):
        e["stressor"] = {**term("attribute"), "modifier": term("degree")}
    else:
        e["stressor"] = term("stressor")
    e["route"] = {"id": INGESTION} if pattern == "food_ingestion" else term("route")
    e["medium"] = term("medium")
    return {k: v for k, v in e.items() if v}


def canonical_iri(e):
    """Deterministic IRI from the term IDs."""
    def ids(v):
        if isinstance(v, list):
            return ",".join(sorted(t["id"] for t in v))
        return v["id"] + ("^" + v["modifier"]["id"] if v.get("modifier") else "")

    key = "|".join(f"{k}={ids(e[k]) if k in e else ''}" for k in PARTS)
    return "ecto_expr:" + hashlib.sha1(key.encode()).hexdigest()[:16]


def run(cmd):
    print("+", " ".join(cmd), file=sys.stderr)
    subprocess.run(cmd, check=True)


UV_OWL = ["uv", "run", "--no-project", "--python", "3.11",
          "--with", "linkml-owl", "--with", "linkml>=1.11", "--with", "linkml-runtime>=1.11",
          "--with", "py-horned-owl<1"]


def merged_owl_schema(out_dir):
    """linkml-owl does not follow imports, so hand it a merged schema."""
    path = os.path.join(out_dir, "ecto_exposure_owl.merged.yaml")
    print("+ gen-linkml --mergeimports", OWL_SCHEMA, file=sys.stderr)
    with open(path, "w") as f:
        subprocess.run(UV_OWL + ["gen-linkml", "--mergeimports", "--format", "yaml", OWL_SCHEMA], check=True, stdout=f)
    return path


def materialise(schema, classes, yaml_path, ofn_path):
    with open(yaml_path, "w") as f:
        yaml.safe_dump({"classes": classes}, f, sort_keys=False)
    run(UV_OWL + ["linkml-data2owl", "-s", schema, "-C", "EctoExposureClassSet", yaml_path, "-o", ofn_path])


SPARQL_EQ = """PREFIX owl: <http://www.w3.org/2002/07/owl#>
SELECT ?x ?y WHERE {
  { ?x owl:equivalentClass ?y } UNION { ?y owl:equivalentClass ?x }
  FILTER(isIRI(?x) && isIRI(?y))
  FILTER(STRSTARTS(STR(?x), "%s"))
}""" % EXPR_NS

SPARQL_SUP = """PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?x ?sup ?label WHERE {
  ?x rdfs:subClassOf ?sup .
  FILTER(isIRI(?sup))
  FILTER(STRSTARTS(STR(?x), "%s"))
  OPTIONAL { ?sup rdfs:label ?label }
}""" % EXPR_NS


def reason(out_dir, ofn_files, image, ontology):
    for name, q in (("eq.sparql", SPARQL_EQ), ("sup.sparql", SPARQL_SUP)):
        with open(os.path.join(out_dir, name), "w") as f:
            f.write(q)
    inputs = []
    for p in ofn_files:
        inputs += ["-i", "/out/" + os.path.basename(p)]
    run(["docker", "run", "--rm", "-v", f"{REPO}:/repo:ro", "-v", f"{out_dir}:/out",
         "-e", "ROBOT_JAVA_ARGS=-Xmx12G", image,
         "robot", "--catalog", "/repo/src/ontology/catalog-v001.xml",
         "merge", "-i", "/repo/" + ontology, *inputs,
         "reason", "--reasoner", "ELK", "--equivalent-classes-allowed", "all",
         "--axiom-generators", "SubClass EquivalentClass",
         "--exclude-tautologies", "structural",
         "query", "--query", "/out/eq.sparql", "/out/eq.tsv",
         "--query", "/out/sup.sparql", "/out/sup.tsv"])


def read_tsv(path):
    with open(path) as f:
        return list(csv.reader(f, delimiter="\t"))[1:]


def iri_to_curie(iri):
    iri = iri.strip("<>")
    if iri.startswith(EXPR_NS):
        return "ecto_expr:" + iri[len(EXPR_NS):]
    if iri.startswith("http://purl.obolibrary.org/obo/"):
        local = iri.rsplit("/", 1)[1]
        if "_" in local:
            pfx, rest = local.split("_", 1)
            return f"{pfx}:{rest}"
    return iri


def released_classes():
    with open(os.path.join(REPO, "ecto.obo")) as f:
        return {line[4:].strip() for line in f if line.startswith("id: ECTO:")}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True, help="output directory")
    ap.add_argument("--extra", nargs="*", default=[], help="records with an `exposure:` to classify")
    ap.add_argument("--image", default="obolibrary/odkfull:v1.7")
    ap.add_argument("--ontology", default="ecto.owl",
                    help="ontology to reason over, relative to the repository root (default: the release)")
    ap.add_argument("--report-only", action="store_true", help="reuse eq.tsv/sup.tsv from a previous run")
    args = ap.parse_args()
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)

    classes, owner = [], collections.defaultdict(list)
    for fn in sorted(os.listdir(TSV_DIR)):
        if not fn.endswith(".tsv"):
            continue
        pattern = fn[:-4]
        with open(os.path.join(TSV_DIR, fn)) as f:
            for row in csv.DictReader(f, delimiter="\t"):
                e = exposure_for(pattern, row)
                iri = canonical_iri(e)
                if iri not in owner:
                    classes.append({"iri": iri, **e})
                owner[iri].append((pattern, row["defined_class"].strip(), row.get("defined_class_name", "").strip()))
    print(f"{len(classes)} distinct exposures from {sum(len(v) for v in owner.values())} rows", file=sys.stderr)

    extras = {}
    for path in args.extra:
        with open(path) as f:
            e = yaml.safe_load(f)["exposure"]
        iri = "ecto_expr:example-" + os.path.splitext(os.path.basename(path))[0].replace("_", "-")
        extras[iri] = (path, {"iri": iri, "class_label": os.path.basename(path), **e})

    if not args.report_only:
        schema = merged_owl_schema(out)
        ofns = [os.path.join(out, "roundtrip.ofn")]
        materialise(schema, classes, os.path.join(out, "roundtrip.yaml"), ofns[0])
        if extras:
            ofns.append(os.path.join(out, "extra.ofn"))
            materialise(schema, [c for _, c in extras.values()], os.path.join(out, "extra.yaml"), ofns[-1])
        reason(out, ofns, args.image, args.ontology)

    # Equivalences come back as pairs (ROBOT may chain A=B, B=C); close them.
    parent = {}

    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for x, y in read_tsv(os.path.join(out, "eq.tsv")):
        parent[find(iri_to_curie(x))] = find(iri_to_curie(y))
    cliques = collections.defaultdict(set)
    for a in list(parent):
        cliques[find(a)].add(a)
    eq = {a: cliques[find(a)] - {a} for a in parent}

    labels, sup = {}, collections.defaultdict(list)
    for r in read_tsv(os.path.join(out, "sup.tsv")):
        s = iri_to_curie(r[1])
        if len(r) > 2 and r[2]:
            labels[s] = r[2].strip('"').split('"@')[0]
        sup[iri_to_curie(r[0])].append(s)

    released = released_classes() if args.ontology == "ecto.owl" else None

    def named(c):
        """Show a generated class by the ECTO class it is equivalent to."""
        if c.startswith("ecto_expr:"):
            ecto = sorted(x for x in eq.get(c, ()) if not x.startswith("ecto_expr:"))
            if ecto:
                return " / ".join(f"{x} {labels.get(x, '')}".strip() for x in ecto)
            if c in owner:
                note = ("newer than the release" if released is not None and owner[c][0][1] not in released
                        else "its row as written here, not equivalent to the ECTO class")
                return f"{owner[c][0][1]} {owner[c][0][2]} ({note})"
        return f"{c} {labels.get(c, '')}".strip()

    stats = collections.Counter()
    per_pattern = collections.defaultdict(collections.Counter)
    problems = []
    for iri, rows in owner.items():
        for pattern, cls, name in rows:
            if released is not None and cls not in released:
                outcome = "not_in_release"
            elif cls in eq.get(iri, ()):
                outcome = "equivalent"
            elif pattern in ROLE_WRAPPED:
                outcome = "expected_role_wrapping"
            # The other known cases only apply to older releases; against the
            # edit file these rows have to be equivalent.
            elif released is not None and pattern in MEDIUM_RO_0002243:
                outcome = "expected_medium_relation"
            elif released is not None and pattern in BEHAVIOR_AS_STIMULUS:
                outcome = "expected_behavior_as_stimulus"
            elif released is not None and pattern in OCCUPATIONAL_UNDEFINED:
                outcome = "expected_occupational_undefined"
            else:
                outcome = "UNEXPECTED"
                problems.append((pattern, cls, name, iri, sorted(eq.get(iri, ())), sup.get(iri, [])))
            stats[outcome] += 1
            per_pattern[pattern][outcome] += 1

    report = os.path.join(out, "report.md")
    with open(report, "w") as f:
        f.write("# Round-trip report\n\n")
        cols = sorted(stats)
        f.write("| pattern | " + " | ".join(cols) + " |\n|---|" + "---|" * len(cols) + "\n")
        for p in sorted(per_pattern):
            f.write(f"| {p} | " + " | ".join(str(per_pattern[p][k]) for k in cols) + " |\n")
        f.write("| **total** | " + " | ".join(str(stats[k]) for k in cols) + " |\n\n")
        if problems:
            f.write("## Unexpected non-equivalences\n\n")
            for pattern, cls, name, iri, eqs, sups in problems:
                f.write(f"- {pattern}: {cls} {name} ({iri}); equivalents={eqs}; superclasses={[named(s) for s in sups]}\n")
            f.write("\n")
        if extras:
            f.write("## Extra records: where their exposure falls in ECTO\n\n")
            for iri, (path, _) in sorted(extras.items()):
                f.write(f"- {os.path.relpath(path, REPO)}\n")
                for s in sorted(x for x in eq.get(iri, ()) if not x.startswith("ecto_expr:")):
                    f.write(f"  - same as {named(s)}\n")
                for s in sorted({named(x) for x in sup.get(iri, [])}):
                    f.write(f"  - under {s}\n")
    print(open(report).read())
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
