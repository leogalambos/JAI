# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise artifact content, publication integrity and strict native conversion."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '.ai/runtime/tools'))
import publication
import publication_integrity
import office_renderer


class PublicationPdfTests(unittest.TestCase):
    def setUp(self):
        self.model = {'title': 'Fixture <review>', 'artifact_id': 'FIXTURE-1',
            'owner': 'Fixture owner', 'audience': ['Fixture reviewer'], 'classification': 'Internal',
            'profile_id': 'fixture-profile', 'jai': {'intent_ref': 'intent:fixture',
                'semantic_snapshot_ref': 'snapshot:fixture', 'policy_ref': 'policy:fixture',
                'design_ref': 'design:fixture', 'realisation_ref': 'renderer:fixture', 'evidence_refs': []},
            'sections': [{'heading': 'Evidence', 'body': 'Substantive fixture content',
                          'bullets': ['One evidence item'], 'table': {'headers': ['Owner', 'State'],
                          'rows': [['Fixture owner', 'Pending']]}}]}
        self.theme = json.loads(publication.DEFAULT_THEME.read_text())

    def test_render_pdf_uses_actual_html_source_and_propagates_unavailable(self):
        model = {'title': 'Fixture', 'artifact_id': 'FIXTURE-1', 'owner': 'Fixture owner',
                 'audience': ['Fixture reviewer'], 'classification': 'Internal',
                 'sections': [{'heading': 'Evidence', 'body': 'Fixture content'}]}
        theme = json.loads(publication.DEFAULT_THEME.read_text())
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'report.pdf'
            with patch.object(office_renderer, 'html_pdf', side_effect=office_renderer.RendererUnavailable('fixture denial')) as convert:
                with self.assertRaisesRegex(RuntimeError, 'fixture denial'):
                    publication.render_pdf(model, target, theme)
                self.assertFalse(target.exists())
                self.assertEqual(Path(convert.call_args.args[0]).suffix, '.html')

    def test_semantic_hash_and_xml_safety_preserve_meaning(self):
        """Preserve UTF-8 identity and safe text in each XML representation."""
        first = publication.semantic_hash(self.model)
        self.assertEqual(first, publication.semantic_hash(dict(reversed(list(self.model.items())))))
        self.assertNotEqual(first, publication.semantic_hash(dict(self.model, owner='Different owner')))
        self.assertEqual(publication.clean_xml('a\x01b\t\n'), 'ab\t\n')
        self.assertEqual(publication.clean_xml(''), '')
        self.assertEqual(publication.esc('<&"'), '&lt;&amp;&quot;')
        self.assertIn(first, publication.markdown_text(self.model))
        self.assertEqual(publication.colname(0), '')
        self.assertEqual(publication.colname(26), 'Z')
        self.assertEqual(publication.colname(27), 'AA')
        self.assertNotIn('\x01', ElementTree.tostring(publication.docx_para('a\x01b', bold=True)).decode())

    def test_canonical_identity_and_json_rejection(self):
        """Bind both tools to the same sorted UTF-8 bytes and reject malformed input."""
        model = {'z': 'résumé', 'a': {'b': 1, 'a': True}}
        expected = '{"a":{"a":true,"b":1},"z":"résumé"}'.encode('utf-8')
        self.assertEqual(publication.canonical(model), expected)
        digest = hashlib.sha256(expected).hexdigest()
        self.assertEqual(publication_integrity.sha(model), digest)
        self.assertNotEqual(publication_integrity.sha(dict(model, z='resume')), digest)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'source.json'
            path.write_bytes(expected)
            self.assertEqual(publication.load_json(path), model)
            path.write_bytes(expected[:-1])
            with self.assertRaises(json.JSONDecodeError):
                publication.load_json(path)

    def test_integrity_rejects_changed_artifact_and_unresolved_mappings(self):
        """Check model and render pins independently, including missing claim and evidence IDs."""
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'draft.html'
            publication.render_html(self.model, target, self.theme)
            manifest = {'projection_hash': publication_integrity.sha(self.model),
                        'mandatory_coverage': 100,
                        'render': {'render_hash': hashlib.sha256(target.read_bytes()).hexdigest()}}
            self.assertEqual(publication_integrity.check(self.model, manifest, target), [])
            unpinned = dict(manifest, render={})
            self.assertEqual(publication_integrity.check(self.model, unpinned, target), ['render hash missing'])
            self.assertEqual(publication_integrity.check(self.model, unpinned), [])
            target.write_bytes(target.read_bytes() + b'altered')
            self.assertEqual(publication_integrity.check(self.model, manifest, target), ['render hash mismatch'])
            manifest['mappings'] = [{'source': 'claim:absent'}, {'source': 'evidence:absent'}]
            self.assertEqual(publication_integrity.check(dict(self.model, owner='Changed'), manifest), [
                'publication model does not match projection_hash',
                'mapped claim missing: claim:absent', 'mapped evidence missing: evidence:absent'])

    def test_xml_and_slide_preserve_literal_text(self):
        """Keep markup literal and preserve the order of slide text runs."""
        node = publication.xml('label', {'id': 'evidence'}, 'A\x01<&B')
        self.assertEqual(node.text, 'A<&B')
        self.assertEqual(node.attrib, {'id': 'evidence'})
        slide = publication.slide_xml('Title <one>', ['A & B', 'Second line'])
        self.assertEqual(list(ElementTree.fromstring(slide).itertext()), ['Title <one>', 'A & B', 'Second line'])

    def test_html_docx_and_workbook_retain_reader_content(self):
        """Read the actual document text and the ordered workbook rows."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            page = root / 'draft.html'
            publication.render_html(self.model, page, self.theme)
            html = page.read_text(encoding='utf-8')
            self.assertIn('<h1>Fixture &lt;review&gt;</h1>', html)
            self.assertIn('<td>Fixture owner</td><td>Pending</td>', html)
            self.assertIn(publication.semantic_hash(self.model), html)
            document = root / 'draft.docx'
            publication.render_docx(self.model, document, self.theme)
            with zipfile.ZipFile(document) as archive:
                body = ElementTree.fromstring(archive.read('word/document.xml'))
                text = list(body.itertext())
            self.assertIn('Substantive fixture content', text)
            self.assertIn('• One evidence item', text)
            self.assertEqual(text[-5:-1], ['Owner', 'State', 'Fixture owner', 'Pending'])
            self.assertIn(publication.semantic_hash(self.model), text[-1])
            workbook = root / 'draft.xlsx'
            publication.render_xlsx(self.model, workbook, self.theme)
            with zipfile.ZipFile(workbook) as archive:
                content = ElementTree.fromstring(archive.read('xl/worksheets/sheet2.xml'))
                table = ElementTree.fromstring(archive.read('xl/worksheets/sheet3.xml'))
            self.assertEqual(list(content.itertext()), [
                'Section', 'Content', 'Evidence', 'Substantive fixture content', 'Evidence', 'One evidence item'])
            self.assertEqual(list(table.itertext()), ['Owner', 'State', 'Fixture owner', 'Pending'])

    def test_svg_renders_semantic_prose_as_visible_text(self):
        """Keep mandatory prose visible in the drawing and inside its viewport."""
        self.model['semantic_units'] = {'finding': 'Substantive fixture content'}
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'draft.svg'
            publication.render_svg(self.model, target, self.theme)
            graphic = ElementTree.parse(target).getroot()
            labels = graphic.findall('{http://www.w3.org/2000/svg}text')
            self.assertIn('Substantive fixture content', [label.text for label in labels])
            self.assertLess(max(float(label.attrib['y']) for label in labels), int(graphic.attrib['height']))

    def test_workbook_keeps_all_tables_with_valid_distinct_sheet_names(self):
        """Preserve duplicate, reserved and unsafe headings without invalid workbook names."""
        headings = ['Summary', 'summary', 'Content 4', "A/B:*?[x]\\", "'Quoted'", 'History',
                    'Same prefix ' * 4 + 'one', 'Same prefix ' * 4 + 'two']
        self.model['sections'] = [
            {'heading': heading, 'body': 'Notes', 'table': {'headers': ['Code'], 'rows': [[str(index)]]}}
            for index, heading in enumerate(headings)]
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'draft.xlsx'
            publication.render_xlsx(self.model, target, self.theme)
            with zipfile.ZipFile(target) as book:
                root = ElementTree.fromstring(book.read('xl/workbook.xml'))
                names = [entry.attrib['name'] for entry in root.findall('.//{*}sheet')]
                self.assertEqual(len(names), 1 + 2 * len(headings))
                self.assertEqual(len({name.casefold() for name in names}), len(names))
                for index, name in enumerate(names):
                    self.assertTrue(0 < len(name) <= 31)
                    self.assertNotRegex(name, r"[:\\/?*\[\]]|^'|'$")
                    self.assertNotEqual(name.casefold(), 'history')
                    if index and index % 2 == 0:
                        sheet = ElementTree.fromstring(book.read(f'xl/worksheets/sheet{index + 1}.xml'))
                        self.assertEqual(list(sheet.itertext()), ['Code', str(index // 2 - 1)])

    def test_svg_preserves_every_diagram_and_distinct_arrow_targets(self):
        """Keep both diagrams visible and their SVG marker references unambiguous."""
        self.model['semantic_units'] = {'finding': 'Evidence after both diagrams'}
        self.model['sections'] = [
            {'heading': title, 'diagram': {'title': title,
                'nodes': [{'id': 'a', 'label': title + ' input'}, {'id': 'b', 'label': title + ' output'}],
                'edges': [{'from': 'a', 'to': 'b'}]}}
            for title in ('First', 'Second')]
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'draft.svg'
            publication.render_svg(self.model, target, self.theme)
            root = ElementTree.parse(target).getroot()
            text = list(root.itertext())
            self.assertIn('First input', text)
            self.assertIn('Second output', text)
            self.assertEqual(len(root.findall('.//{*}line')), 2)
            ids = [node.attrib['id'] for node in root.iter() if 'id' in node.attrib]
            self.assertEqual(len(set(ids)), len(ids))
            self.assertGreaterEqual(int(root.attrib['height']), 800)
            panels = root.findall('{*}svg')
            self.assertEqual([int(panel.attrib['y']) for panel in panels], [0, 400])
            for panel in panels:
                marker = panel.find('.//{*}marker').attrib['id']
                self.assertEqual(panel.find('{*}line').attrib['marker-end'], f'url(#{marker})')
            self.assertTrue(all(int(label.attrib['y']) > 800 for label in root.findall('{*}text')))
            original = target.read_bytes()
            self.model['sections'][1]['diagram']['edges'][0]['to'] = 'missing'
            with self.assertRaises(ValueError):
                publication.render_svg(self.model, target, self.theme)
            self.assertEqual(target.read_bytes(), original)

    def test_lineage_diagram_validation_and_real_native_outputs(self):
        self.assertEqual(publication.validate_native_jai(self.model), [])
        self.assertTrue(publication.validate_native_jai({}))
        wrong = dict(self.model, jai={'evidence_refs': 'wrong'})
        self.assertTrue(publication.validate_native_jai(wrong))
        diagram = {'title': 'Fixture flow', 'nodes': [{'id': 'one', 'label': 'Source'},
                    {'id': 'two', 'label': 'Evidence'}], 'edges': [{'from': 'one', 'to': 'two'}]}
        self.assertEqual(publication.validate_diagram(diagram), [])
        self.assertEqual(publication.diagram_lines(None),[])
        self.assertIn('one: Source',publication.diagram_lines(diagram))
        with self.assertRaises(ValueError):publication.diagram_lines({'nodes':[]})
        self.assertTrue(publication.validate_diagram({'title': 'Invalid', 'nodes': [], 'edges': [{'from': 'missing', 'to': 'missing'}]}))
        self.assertTrue(publication.validate_diagram({'title': 'Duplicate', 'nodes': [{'id': 'a', 'label': 'A'}, {'id': 'a', 'label': 'Other'}]}))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            outputs = [('html', publication.render_html), ('docx', publication.render_docx),
                       ('xlsx', publication.render_xlsx), ('svg', publication.render_svg)]
            for suffix, render in outputs:
                path = root / ('source.' + suffix)
                render(self.model, path, self.theme)
                self.assertGreater(path.stat().st_size, 100)
                self.assertEqual(publication.qa_file(path, self.theme)[0], [])
            with zipfile.ZipFile(root / 'source.docx') as archive:
                self.assertIn(publication.semantic_hash(self.model), archive.read('word/document.xml').decode())
            with zipfile.ZipFile(root / 'source.xlsx') as archive:
                self.assertTrue(any(name.startswith('xl/worksheets/') for name in archive.namelist()))
            svg = root / 'diagram.svg'
            publication.render_svg_diagram(diagram, svg, self.theme)
            ElementTree.parse(svg)
            with self.assertRaises(ValueError): publication.render_svg_diagram({}, svg, self.theme)
            ElementTree.fromstring(publication.slide_xml('Fixture title', ['One line', 'Boundary line']))
            self.assertEqual(publication.qa_file(root / 'missing.html', self.theme)[0], ['file missing'])
            broken = root / 'broken.docx'; broken.write_bytes(b'not a zip')
            self.assertTrue(publication.qa_file(broken, self.theme)[0])

    def test_presentation_preserves_all_lines_and_escapes_title(self):
        """Long sections must keep their content on continuation slides."""
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'draft.pptx'
            lines = [f'Checkpoint {number}' for number in range(13)]
            self.model['sections'] = [{'heading': 'Checks', 'bullets': lines}]
            publication.render_pptx(self.model, output, self.theme)
            with zipfile.ZipFile(output) as archive:
                slides = [ElementTree.fromstring(archive.read(f'ppt/slides/slide{i}.xml'))
                          for i in (1, 2, 3)]
            text = [' '.join(slide.itertext()) for slide in slides]
            self.assertIn('Fixture <review>', text[0])
            self.assertIn('Checks (continued)', text[2])
            for line in lines:
                self.assertEqual(sum(value == '• ' + line for slide in slides for value in slide.itertext()), 1)

    def test_verified_render_and_selftest_do_not_bypass_missing_evidence_or_renderer(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'draft.html'
            with self.assertRaises((ValueError, KeyError)):
                publication.render_verified(self.model, {}, directory, 'html', output, self.theme)
            self.assertFalse(output.exists())
        with patch.object(office_renderer, 'html_pdf', side_effect=office_renderer.RendererUnavailable('fixture unavailable')):
            with self.assertRaisesRegex(RuntimeError, 'fixture unavailable'): publication.self_test()


if __name__ == '__main__':
    unittest.main()
