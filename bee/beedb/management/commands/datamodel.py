"""Card 577: the bee-db data model, made from the Django models so it can't
drift from them.

    manage.py datamodel --format mermaid      # Mermaid erDiagram for docs/erd.md
    manage.py datamodel --format archimate    # ArchiMate Open Exchange Format

The ArchiMate file has a Data Object for each table, a composition where
deleting the parent deletes the child (on_delete=CASCADE), an association
for every other link, and one view with the tables laid out. It imports
into Archi (File > Import > Open Exchange XML Model).
"""

from xml.sax.saxutils import escape

from django.apps import apps
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import models

# What each table is for. Most model docstrings are Django's generated
# field lists, so these are the descriptions used in the ArchiMate model.
DESCRIPTIONS = {
    "User": "A beekeeper's login (Django's user). Every beekeeper's data "
    "hangs off their user.",
    "Profile": "A beekeeper's details and preferences: inspection periods, "
    "emails, queen tracking. Made automatically for every user.",
    "Apiary": "A site where a beekeeper keeps colonies, with its location. "
    "Current or retired.",
    "Colony": "A colony (hive) in an apiary. Current, dead, absconded, "
    "sold/given or combined.",
    "Inspection": "A colony inspection: numbers, eggs, varroa, weight, "
    "disease, temper, brood frames, queen seen. Gives the health score.",
    "Transfer": "Details of a colony coming from or going to another "
    "beekeeper, or a split.",
    "Queen": "A queen bee. Belongs to the beekeeper; colony is the colony "
    "she heads now. Only used when the beekeeper tracks queens.",
    "Audit": "The history of colony and queen events (split, combine, "
    "transfer, dead, queen introduced ...), by transaction code.",
    "Diary": "A reminder for a colony or apiary, with due and notified dates.",
    "Config": "Settings and last-run times for the background process.",
    "Message": "An email waiting for, or sent by, the background process.",
    "Feedback": "Feedback, bug reports and ideas from beekeepers, with the "
    "developer's replies.",
    "TreatmentType": "A varroa treatment product and how to use it.",
    "Treatment": "A treatment put into a colony, and when it came out.",
    "Extraction": "One honey harvest from an apiary: either a total for "
    "mixed honey, or each colony weighed.",
    "ExtractionColony": "A colony the honey in an extraction came from, "
    "with its weight when weighed separately.",
    "SizeChoice": "The wording for inspection numbers and weights, by "
    "colony size. Loaded from sizeChoice.json.",
    "Picture": "A photo of an apiary, colony or inspection, with its thumbnail.",
}

# The rows of the ArchiMate view, top to bottom.
LAYOUT = [
    ["User", "Profile", "Message", "Feedback"],
    ["Apiary", "Audit", "Diary", "Picture"],
    ["Colony", "Transfer", "Queen", "Extraction", "ExtractionColony"],
    ["Inspection", "Treatment", "TreatmentType"],
    ["Config", "SizeChoice"],
]

# Only the user fields bee-db uses.
USER_FIELDS = ["id", "username", "email", "first_name", "last_name", "is_staff"]

MERMAID_TYPES = {
    "AutoField": "int",
    "BigAutoField": "int",
    "IntegerField": "int",
    "PositiveSmallIntegerField": "int",
    "FloatField": "float",
    "DecimalField": "decimal",
    "BooleanField": "bool",
    "CharField": "string",
    "EmailField": "string",
    "TextField": "text",
    "DateField": "date",
    "DateTimeField": "datetime",
    "FileField": "file",
}

NODE_W, NODE_H, GAP_X, GAP_Y = 150, 60, 60, 70


def dataModels():
    """User, then every beedb model, in a fixed order."""
    beedb = list(apps.get_app_config("beedb").get_models())
    return [User] + sorted(beedb, key=lambda m: m.__name__)


def fields(model):
    """The model's concrete fields (just the used ones for User)."""
    found = [f for f in model._meta.get_fields() if f.concrete]
    if model is User:
        found = [f for f in found if f.name in USER_FIELDS]
    return found


def links(model):
    """(field, parent model) for each foreign key or one-to-one."""
    return [(f, f.related_model) for f in fields(model) if f.is_relation]


class Command(BaseCommand):
    help = "Print the data model as a Mermaid ERD or an ArchiMate model."

    def add_arguments(self, parser):
        parser.add_argument(
            "--format", choices=["mermaid", "archimate"], default="mermaid"
        )

    def handle(self, *args, **options):
        if options["format"] == "archimate":
            self.stdout.write(archimate(), ending="")
        else:
            self.stdout.write(mermaid(), ending="")


# --- Mermaid --------------------------------------------------------------


def _entity(model):
    return model.__name__.upper()


def mermaid():
    out = ["erDiagram"]
    for model in dataModels():
        for f, parent in links(model):
            left = "|o" if f.null else "||"
            right = "||" if f.one_to_one else "o{"
            out.append(
                f'    {_entity(parent)} {left}--{right} {_entity(model)} : "{f.name}"'
            )
    for model in dataModels():
        out.append(f"    {_entity(model)} {{")
        for f in fields(model):
            if f.is_relation:
                out.append(f"        int {f.attname} FK")
            else:
                kind = MERMAID_TYPES.get(f.get_internal_type(), "string")
                key = " PK" if f.primary_key else ""
                out.append(f"        {kind} {f.name}{key}")
        out.append("    }")
    return "\n".join(out) + "\n"


# --- ArchiMate ------------------------------------------------------------


def _x(text):
    return escape(text, {'"': "&quot;"})


def _fieldList(model):
    parts = []
    for f in fields(model):
        if f.is_relation:
            parts.append(f"{f.name} (link to {f.related_model.__name__})")
        else:
            parts.append(f.name)
    return ", ".join(parts)


def archimate():
    models_ = dataModels()
    names = {m.__name__ for m in models_}
    placed = [n for row in LAYOUT for n in row]
    # Anything not in LAYOUT gets a row of its own at the bottom.
    layout = LAYOUT + [[n for n in sorted(names) if n not in placed]]

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<model xmlns="http://www.opengroup.org/xsd/archimate/3.0/"',
        '       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"',
        '       xsi:schemaLocation="http://www.opengroup.org/xsd/archimate/3.0/ '
        'http://www.opengroup.org/xsd/archimate/3.1/archimate3_Diagram.xsd"',
        '       identifier="id-beedb-data-model">',
        '  <name xml:lang="en">Bee-db data model</name>',
        '  <documentation xml:lang="en">The tables of the bee-db beekeeping '
        "records system, made from its Django models by manage.py datamodel. "
        "Composition: deleting the parent deletes the child. Association: "
        "any other link, pointing from the table that holds the link."
        "</documentation>",
        "  <elements>",
    ]
    for model in models_:
        name = model.__name__
        doc = f"{DESCRIPTIONS.get(name, '')} Fields: {_fieldList(model)}."
        lines += [
            f'    <element identifier="id-{name}" xsi:type="DataObject">',
            f'      <name xml:lang="en">{name}</name>',
            f'      <documentation xml:lang="en">{_x(doc.strip())}</documentation>',
            "    </element>",
        ]
    lines.append("  </elements>")

    rels = []
    lines.append("  <relationships>")
    for model in models_:
        for f, parent in links(model):
            rid = f"id-rel-{model.__name__}-{f.name}"
            child, par = f"id-{model.__name__}", f"id-{parent.__name__}"
            if f.remote_field.on_delete is models.CASCADE:
                kind, src, tgt, extra = "Composition", par, child, ""
            else:
                kind, src, tgt, extra = "Association", child, par, ' isDirected="true"'
            rels.append((rid, src, tgt))
            lines += [
                f'    <relationship identifier="{rid}" source="{src}" '
                f'target="{tgt}" xsi:type="{kind}"{extra}>',
                f'      <name xml:lang="en">{f.name}</name>',
                "    </relationship>",
            ]
    lines.append("  </relationships>")

    lines += [
        "  <views>",
        "    <diagrams>",
        '      <view identifier="id-view-data-model" xsi:type="Diagram">',
        '        <name xml:lang="en">Bee-db data model</name>',
    ]
    for r, row in enumerate(layout):
        for c, name in enumerate(row):
            if name not in names:
                continue
            x = 20 + c * (NODE_W + GAP_X)
            y = 20 + r * (NODE_H + GAP_Y)
            lines.append(
                f'        <node identifier="id-node-{name}" elementRef="id-{name}" '
                f'xsi:type="Element" x="{x}" y="{y}" w="{NODE_W}" h="{NODE_H}"/>'
            )
    for rid, src, tgt in rels:
        lines.append(
            f'        <connection identifier="id-conn-{rid[7:]}" '
            f'relationshipRef="{rid}" xsi:type="Relationship" '
            f'source="id-node-{src[3:]}" target="id-node-{tgt[3:]}"/>'
        )
    lines += [
        "      </view>",
        "    </diagrams>",
        "  </views>",
        "</model>",
    ]
    return "\n".join(lines) + "\n"
