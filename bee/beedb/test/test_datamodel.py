"""Card 577: the data model in the docs (Mermaid ERD and ArchiMate file)
is made by manage.py datamodel and must match the Django models."""

import io
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from django.apps import apps
from django.core.management import call_command
from django.test import SimpleTestCase

from beedb.management.commands import datamodel

REPO = Path(__file__).resolve().parents[3]
ERD_PAGE = REPO / "docs" / "erd.md"
ARCHIMATE_FILE = REPO / "docs" / "dev" / "bee-db-data-model.xml"
NS = {
    "a": "http://www.opengroup.org/xsd/archimate/3.0/",
    "xsi": "http://www.w3.org/2001/XMLSchema-instance",
}
XSI_TYPE = "{http://www.w3.org/2001/XMLSchema-instance}type"
REGENERATE = (
    "The models changed: regenerate it (see docs/erd.md, 'Keeping it up to date')."
)


def _run(fmt):
    out = io.StringIO()
    call_command("datamodel", format=fmt, stdout=out)
    return out.getvalue()


class DataModelDocsTests(SimpleTestCase):
    def test_erd_page_matches_the_models(self):
        page = ERD_PAGE.read_text()
        m = re.search(r"``` mermaid\n(.*?)```", page, re.S)
        self.assertIsNotNone(m, "No mermaid block in docs/erd.md")
        self.assertEqual(m.group(1), _run("mermaid"), REGENERATE)  # type: ignore

    def test_archimate_file_matches_the_models(self):
        self.assertEqual(ARCHIMATE_FILE.read_text(), _run("archimate"), REGENERATE)

    def test_every_table_has_a_description(self):
        for model in datamodel.dataModels():
            with self.subTest(model=model.__name__):
                self.assertIn(model.__name__, datamodel.DESCRIPTIONS)


class MermaidTests(SimpleTestCase):
    def test_every_table_and_link(self):
        text = _run("mermaid")
        self.assertTrue(text.startswith("erDiagram\n"))
        for model in apps.get_app_config("beedb").get_models():
            self.assertIn(f"    {model.__name__.upper()} {{", text)
        self.assertIn('    USER ||--|| PROFILE : "user"', text)
        self.assertIn('    QUEEN |o--o{ QUEEN : "mother"', text)
        self.assertIn('    APIARY ||--o{ COLONY : "apiary"', text)
        self.assertIn("        int queen_id FK", text)
        self.assertIn("        int id PK", text)


class ArchimateTests(SimpleTestCase):
    def setUp(self):
        self.root = ET.fromstring(_run("archimate"))

    def _all(self, path):
        return self.root.findall(path, NS)

    def test_a_data_object_for_every_table(self):
        names = {
            e.find("a:name", NS).text  # type: ignore
            for e in self._all("a:elements/a:element")
            if e.get(XSI_TYPE) == "DataObject"
        }
        expected = {m.__name__ for m in datamodel.dataModels()}
        self.assertEqual(names, expected)

    def test_identifiers_unique_and_references_resolve(self):
        ids = [e.get("identifier") for e in self.root.iter() if e.get("identifier")]
        self.assertEqual(len(ids), len(set(ids)))
        elements = {e.get("identifier") for e in self._all("a:elements/a:element")}
        rels = self._all("a:relationships/a:relationship")
        for r in rels:
            self.assertIn(r.get("source"), elements)
            self.assertIn(r.get("target"), elements)
        view = self._all("a:views/a:diagrams/a:view")[0]
        nodes = {n.get("identifier") for n in view.findall("a:node", NS)}
        self.assertEqual(
            {n.get("elementRef") for n in view.findall("a:node", NS)}, elements
        )
        relIds = {r.get("identifier") for r in rels}
        conns = view.findall("a:connection", NS)
        self.assertEqual({c.get("relationshipRef") for c in conns}, relIds)
        for c in conns:
            self.assertIn(c.get("source"), nodes)
            self.assertIn(c.get("target"), nodes)

    def test_cascade_is_composition_from_the_parent(self):
        rel = self.root.find(
            "a:relationships/a:relationship[@identifier='id-rel-Colony-apiary']", NS
        )
        self.assertEqual(rel.get(XSI_TYPE), "Composition")  # type: ignore
        self.assertEqual(rel.get("source"), "id-Apiary")  # type: ignore
        self.assertEqual(rel.get("target"), "id-Colony")  # type: ignore

    def test_other_links_are_associations_from_the_holder(self):
        rel = self.root.find(
            "a:relationships/a:relationship[@identifier='id-rel-Queen-colony']", NS
        )
        self.assertEqual(rel.get(XSI_TYPE), "Association")  # type: ignore
        self.assertEqual(rel.get("isDirected"), "true")  # type: ignore
        self.assertEqual(rel.get("source"), "id-Queen")  # type: ignore
        self.assertEqual(rel.get("target"), "id-Colony")  # type: ignore

    def test_documentation_has_purpose_and_fields(self):
        doc = self.root.find(
            "a:elements/a:element[@identifier='id-Queen']/a:documentation", NS
        ).text  # type: ignore
        self.assertIn("A queen bee.", doc)
        self.assertIn("mother (link to Queen)", doc)
