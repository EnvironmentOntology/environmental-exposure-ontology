#!/usr/bin/env python3
"""Round-trip test for the ECTO expression schema.

Expresses every row of every used DOSDP TSV as an ExposureExpression,
materialises the expressions with linkml-owl, reasons over ECTO plus the
expressions with ELK (ROBOT in the ODK image), and reports for each row
whether the expression is equivalent to the pre-coordinated ECTO class.

Extra expression files (e.g. examples/lead_via_injection.yaml) can be passed
with --extra; for those the inferred named superclasses are reported.

Usage (from the repository root):
    python3 src/schema/roundtrip.py --out /tmp/rt \
        --extra src/schema/examples/lead_via_injection.yaml

Needs uv (for linkml-owl) and docker (obolibrary/odkfull).
"""
import argparse
import collections
import csv
import hashlib
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
SCHEMA = os.path.join(HERE, "ecto_expression.yaml")
TSV_DIR = os.path.join(REPO, "src", "patterns", "data", "default")
EXPR_NS = "http://purl.obolibrary.org/obo/ecto/expression/"
INGESTION = "ExO:0000056"

# Patterns whose medium uses RO:0002243 instead of RO:0016004 (see
# EnvironmentOntology/environmental-exposure-ontology#286). Rows from these are
# expected NOT to be equivalent until the patterns are fixed.
MEDIUM_RO_0002243 = {"exposure_to_chemical_medium", "exposure_to_change_medium"}


def expression_for(pattern, row):
    """Map one TSV row to an expression dict (without id)."""
    def v(col):
        return (row.get(col) or "").strip() or None

    expr = {}
    if pattern.startswith("consumption_of_addictive_substance"):
        stressor = {"type": "BehaviorWithInput", "behavior": v("behavior")}
        if "by_role" in pattern:
            stressor["substance_role"] = v("stressor")
        else:
            stressor["substance"] = v("stressor")
        expr["stressor"] = stressor
    elif v("degree"):
        expr["stressor"] = {"type": "ChangeInLevel", "degree": v("degree"), "attribute": v("attribute")}
    elif v("stressor"):
        expr["stressor"] = {"type": "NamedStressor", "entity": v("stressor")}
    if v("route"):
        expr["route"] = v("route")
    if pattern == "food_ingestion":
        expr["route"] = INGESTION
    if v("medium"):
        expr["medium"] = v("medium")
    return expr


def canonical_id(expr):
    """Deterministic IRI from the normalised fillers."""
    s = expr.get("stressor") or {}
    parts = [f"{k}={s[k]}" for k in sorted(s)] + [f"route={expr.get('route')}", f"medium={expr.get('medium')}"]
    return "ecto_expr:" + hashlib.sha1("|".join(parts).encode()).hexdigest()[:16]


def yaml_scalar(x):
    return '"' + str(x).replace("\\", "\\\\").replace('"', '\\"') + '"'


def write_expressions(path, exprs):
    with open(path, "w") as f:
        f.write("expressions:\n")
        for e in exprs:
            f.write(f"  - id: {e['id']}\n")
            if e.get("label"):
                f.write(f"    label: {yaml_scalar(e['label'])}\n")
            if e.get("stressor"):
                f.write("    stressor:\n")
                for k, val in e["stressor"].items():
                    f.write(f"      {k}: {val}\n")
            for k in ("route", "medium"):
                if e.get(k):
                    f.write(f"    {k}: {e[k]}\n")


def run(cmd):
    print("+", " ".join(cmd), file=sys.stderr)
    subprocess.run(cmd, check=True)


def materialise(yaml_path, ofn_path):
    run(["uv", "run", "--no-project", "--python", "3.11",
         "--with", "linkml-owl", "--with", "linkml", "--with", "py-horned-owl<1",
         "linkml-data2owl", "-s", SCHEMA, "-C", "ExpressionCollection", yaml_path, "-o", ofn_path])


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


def reason(out_dir, ofn_files, image):
    for name, q in (("eq.sparql", SPARQL_EQ), ("sup.sparql", SPARQL_SUP)):
        with open(os.path.join(out_dir, name), "w") as f:
            f.write(q)
    inputs = []
    for p in ofn_files:
        inputs += ["-i", "/out/" + os.path.basename(p)]
    run(["docker", "run", "--rm", "-v", f"{REPO}:/repo:ro", "-v", f"{out_dir}:/out",
         "-e", "ROBOT_JAVA_ARGS=-Xmx12G", image,
         "robot", "merge", "-i", "/repo/ecto.owl", *inputs,
         "reason", "--reasoner", "ELK", "--equivalent-classes-allowed", "all",
         "--axiom-generators", "SubClass EquivalentClass",
         "--exclude-tautologies", "structural",
         "query", "--query", "/out/eq.sparql", "/out/eq.tsv",
         "--query", "/out/sup.sparql", "/out/sup.tsv"])


def read_tsv(path):
    with open(path) as f:
        rows = list(csv.reader(f, delimiter="\t"))
    return rows[1:]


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
    ids = set()
    with open(os.path.join(REPO, "ecto.obo")) as f:
        for line in f:
            if line.startswith("id: ECTO:"):
                ids.add(line[4:].strip())
    return ids


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True, help="output directory")
    ap.add_argument("--extra", nargs="*", default=[], help="extra expression YAML files to classify")
    ap.add_argument("--image", default="obolibrary/odkfull:v1.7")
    ap.add_argument("--skip-reason", action="store_true", help="only build the expression YAML")
    ap.add_argument("--report-only", action="store_true", help="reuse eq.tsv/sup.tsv from a previous run")
    args = ap.parse_args()
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)

    exprs, owner = [], collections.defaultdict(list)
    for fn in sorted(os.listdir(TSV_DIR)):
        if not fn.endswith(".tsv"):
            continue
        pattern = fn[:-4]
        with open(os.path.join(TSV_DIR, fn)) as f:
            for row in csv.DictReader(f, delimiter="\t"):
                e = expression_for(pattern, row)
                e["id"] = canonical_id(e)
                if e["id"] not in owner:
                    exprs.append(e)
                owner[e["id"]].append((pattern, row["defined_class"].strip(), row.get("defined_class_name", "").strip()))
    yaml_path = os.path.join(out, "roundtrip_expressions.yaml")
    write_expressions(yaml_path, exprs)
    print(f"{len(exprs)} distinct expressions from {sum(len(v) for v in owner.values())} rows -> {yaml_path}")
    if args.skip_reason:
        return

    if not args.report_only:
        ofns = [os.path.join(out, "roundtrip_expressions.ofn")]
        materialise(yaml_path, ofns[0])
        for i, extra in enumerate(args.extra):
            ofns.append(os.path.join(out, f"extra_{i}.ofn"))
            materialise(os.path.abspath(extra), ofns[-1])
        reason(out, ofns, args.image)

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

    labels = {}
    sup = collections.defaultdict(list)
    for r in read_tsv(os.path.join(out, "sup.tsv")):
        s = iri_to_curie(r[1])
        if len(r) > 2 and r[2]:
            labels[s] = r[2].strip('"').split('"@')[0]
        sup[iri_to_curie(r[0])].append(s)

    def named(c):
        """Show an expression class by the ECTO class it is equivalent to."""
        if c.startswith("ecto_expr:"):
            ecto = sorted(x for x in eq.get(c, ()) if not x.startswith("ecto_expr:"))
            if ecto:
                return " / ".join(f"{x} {labels.get(x, '')}".strip() for x in ecto)
            if c in owner:
                return f"{c} (= {owner[c][0][1]} {owner[c][0][2]}, not in release)"
        return f"{c} {labels.get(c, '')}".strip()

    released = released_classes()
    stats = collections.Counter()
    per_pattern = collections.defaultdict(collections.Counter)
    problems = []
    for eid, rows in owner.items():
        for pattern, cls, name in rows:
            if cls not in released:
                outcome = "not_in_release"
            elif cls in eq.get(eid, ()):
                outcome = "equivalent"
            elif pattern in MEDIUM_RO_0002243:
                outcome = "expected_mismatch_medium_relation"
            else:
                outcome = "NOT_EQUIVALENT"
                problems.append((pattern, cls, name, eid, sorted(eq.get(eid, ())), sup.get(eid, [])))
            stats[outcome] += 1
            per_pattern[pattern][outcome] += 1

    report = os.path.join(out, "report.md")
    with open(report, "w") as f:
        f.write("# Round-trip report\n\n")
        f.write("| pattern | " + " | ".join(sorted(stats)) + " |\n|---|" + "---|" * len(stats) + "\n")
        for p in sorted(per_pattern):
            f.write(f"| {p} | " + " | ".join(str(per_pattern[p][k]) for k in sorted(stats)) + " |\n")
        f.write("| **total** | " + " | ".join(str(stats[k]) for k in sorted(stats)) + " |\n\n")
        if problems:
            f.write("## Unexpected non-equivalences\n\n")
            for pattern, cls, name, eid, eqs, sups in problems:
                f.write(f"- {pattern}: {cls} {name} ({eid}); equivalents={eqs}; superclasses={[named(s) for s in sups]}\n")
            f.write("\n")
        if args.extra:
            f.write("## Extra expressions: inferred placement\n\n")
            extra_ids = (set(sup) | set(eq)) - set(owner)
            extra_ids = {e for e in extra_ids if e.startswith("ecto_expr:")}
            for eid in sorted(extra_ids):
                f.write(f"- {eid}\n")
                for s in sorted(x for x in eq.get(eid, ()) if not x.startswith("ecto_expr:")):
                    f.write(f"  - equivalent to {named(s)}\n")
                for s in sorted(set(named(x) for x in sup.get(eid, []))):
                    f.write(f"  - subclass of {s}\n")
    print(open(report).read())
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
