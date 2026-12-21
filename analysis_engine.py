"""Turn a small, validated analysis plan into parameterized, read-only SQL."""
import json
import os
import re
import time
import urllib.request
from dataclasses import asdict, dataclass

from demo import MONTHS, PROGRAMS, REGIONS, database

DIMENSIONS = ("period", "region", "program")
METRICS = {
    "people": "COUNT(DISTINCT person)",
    "households": "COUNT(DISTINCT household)",
    "credits": "CASE WHEN COUNT(*) = COUNT(credits) THEN SUM(credits) END",
}
EXAMPLES = (
    "Show monthly credits and households in 2025",
    "Compare people and households by region",
    "Break down credits by program in September",
    "Show monthly people for Atlas in the North",
)
MONTH_NAMES = "January February March April May June July August September October November December".split()


@dataclass(frozen=True)
class Plan:
    group: str = "period"
    metrics: tuple = ("credits", "households")
    program: str = ""
    region: str = ""
    month: str = ""

    def validate(self):
        if self.group not in DIMENSIONS or self.program not in ("", *PROGRAMS):
            raise ValueError
        if self.region not in ("", *REGIONS) or self.month not in ("", *MONTHS):
            raise ValueError
        if not isinstance(self.metrics, tuple) or not 1 <= len(self.metrics) <= len(METRICS):
            raise ValueError
        if not all(isinstance(m, str) and m in METRICS for m in self.metrics):
            raise ValueError
        if len(set(self.metrics)) != len(self.metrics):
            raise ValueError
        return self


def context(question, previous):
    if re.match(r"^(?:and |now |add |by |group |instead |what about |break (?:it|that) )",
                question.strip().lower()):
        return previous
    return None


def local_plan(question, previous=None):
    words = set(re.findall(r"[a-z]+|\d+", question.lower()))
    allowed = set(("show compare break down how many total amount of and by for in the at "
                   "group instead what about it that now add to please monthly month months "
                   "trend program programs region regions people participants households "
                   "credits 2025").split())
    allowed.update(x.lower() for x in (*PROGRAMS, *REGIONS, *MONTH_NAMES))
    if words - allowed:
        raise ValueError
    prior = context(question, previous)
    base = prior or Plan()

    def pick(options, default):
        hits = [x for x in options if x.lower() in words]
        if len(hits) > 1:
            raise ValueError
        return hits[0] if hits else default

    program = pick(PROGRAMS, base.program)
    region = pick(REGIONS, base.region)
    name = pick(MONTH_NAMES, "")
    month = MONTHS[MONTH_NAMES.index(name)] if name else base.month
    groups = [k for k, aliases in (
        ("period", {"monthly", "month", "months", "trend"}),
        ("region", {"region", "regions"}), ("program", {"program", "programs"})
    ) if words & aliases]
    if "participants" in words:
        words.add("people")
    metrics = tuple(m for m in METRICS if m in words)
    if len(groups) > 1 or not (metrics or prior):
        raise ValueError
    if "add" in words and prior:
        metrics = tuple(dict.fromkeys(prior.metrics + metrics))
    group = groups[0] if groups else base.group
    return Plan(group, metrics or base.metrics, program, region, month).validate()


def model_plan(question, previous=None):
    """Explicit opt-in. The provider sees text and public categories, never rows."""
    prior = context(question, previous)
    request = {
        "model": os.environ["GROQ_MODEL"], "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": (
                "Return only JSON with exactly these keys. group is period, region or program. "
                "metrics is a nonempty list from people, households, credits. "
                "program is Atlas, Beacon, Cedar or empty string. region is North, East, "
                "South, West or empty string. month is 2025-MM or empty string. "
                "Change only requested fields for follow-ups. Return {} if unsupported.")},
            {"role": "user", "content": json.dumps({
                "question": question, "prior": asdict(prior) if prior else None})},
        ],
    }
    req = urllib.request.Request("https://api.groq.com/openai/v1/chat/completions",
        data=json.dumps(request).encode(), headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + os.environ["GROQ_API_KEY"]})
    with urllib.request.urlopen(req, timeout=15) as response:
        data = json.load(response)
    obj = json.loads(data["choices"][0]["message"]["content"])
    if not isinstance(obj, dict) or set(obj) != set(asdict(Plan())) or not isinstance(obj["metrics"], list):
        raise ValueError
    obj["metrics"] = tuple(obj["metrics"])
    return Plan(**obj).validate()


def compile_query(plan, postgres=False):
    plan.validate()
    marker = "%s" if postgres else "?"
    filters = [(key, value) for key, value in (
        ("program", plan.program), ("region", plan.region), ("period", plan.month)) if value]
    where = " AND ".join(f"{k} = {marker}" for k, _ in filters)
    branches, args = [], []
    for table, fields in (("enrollment", {"people", "households"}), ("grants", {"credits"})):
        if not fields.intersection(plan.metrics):
            continue
        parts = [plan.group] + [
            f"{METRICS[m] if m in fields else 'NULL'} AS {m}" for m in plan.metrics]
        query = "SELECT " + ", ".join(parts) + "\nFROM " + table
        if where:
            query += "\nWHERE " + where
        branches.append(query + "\nGROUP BY " + plan.group)
        args.extend(v for _, v in filters)
    query = "\nUNION ALL\n".join(branches)
    if len(branches) > 1:
        # Each metric has one contributing row per group. Never join raw people to grants.
        columns = ", ".join(f"MAX({m}) AS {m}" for m in plan.metrics)
        query = (f"SELECT {plan.group}, {columns}\nFROM (\n{query}\n) AS summaries"
                 f"\nGROUP BY {plan.group}")
    return query + "\nORDER BY " + plan.group, args


def execute(plan, dsn=""):
    sql, args = compile_query(plan, bool(dsn))
    with database(dsn) as cur:
        cur.execute(("EXPLAIN " if dsn else "EXPLAIN QUERY PLAN ") + sql, args)
        steps = [row[-1] for row in cur.fetchall()]
        start = time.perf_counter()
        cur.execute(sql, args)
        rows = [dict(zip((plan.group, *plan.metrics), r)) for r in cur.fetchall()]
        elapsed = (time.perf_counter() - start) * 1000
    return rows, sql, args, steps, elapsed
