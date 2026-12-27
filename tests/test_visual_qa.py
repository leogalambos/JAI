# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Transparent SVGs are judged as visible paper pixels without relaxed thresholds."""
from pathlib import Path
import sys
import tempfile
import unittest
import io
import contextlib
from unittest.mock import patch
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '.ai/runtime/tools'))
import visual_qa


class VisualQaTests(unittest.TestCase):
    def test_seed_pixels_and_findings_preserve_critical_warning_distinction(self):
        """Check generated raster bytes and severity at the visual QA boundary."""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'seed.png'
            visual_qa.make_seed(path, 'blank', valid=False)
            self.assertEqual(visual_qa.image_findings(path), [
                ('blank', 'critical', 'page is empty or nearly empty')])
            visual_qa.make_seed(path, 'excessive-density', valid=False)
            with Image.open(path) as image:
                self.assertEqual(image.size, (450, 600))
                self.assertEqual(image.getpixel((40, 0)), (0, 0, 0))
                self.assertEqual(image.getpixel((40, 4)), (255, 255, 255))
            findings = visual_qa.image_findings(path)
            self.assertIn(('excessive-density', 'warning'), [(code, severity) for code, severity, _ in findings])
            self.assertNotIn('blank', [code for code, _, _ in findings])

    def test_transparent_paper_canvas_does_not_create_false_edge_clipping(self):
        with tempfile.TemporaryDirectory() as directory:
            image = Image.new('RGBA', (800, 600), (0, 0, 0, 0))
            draw = ImageDraw.Draw(image)
            draw.rectangle((40, 100, 760, 550), outline='black', width=3)
            draw.text((40, 60), 'Architecture evidence', fill='black')
            path = Path(directory) / 'transparent.png'; image.save(path)
            self.assertFalse(any(severity == 'critical' for _, severity, _ in visual_qa.image_findings(path)))

    def test_transparent_blank_is_blank_and_real_opaque_clipping_stays_critical(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'blank.png'
            Image.new('RGBA', (800, 600), (0, 0, 0, 0)).save(path)
            self.assertIn('blank', {code for code, _, _ in visual_qa.image_findings(path)})
            visual_qa.make_seed(path, 'edge-clipping', False)
            self.assertIn('edge-clipping', {code for code, _, _ in visual_qa.image_findings(path)})

    def test_explicit_renderer_command_reports_success_and_failure(self):
        result = visual_qa.run([sys.executable, '-c', 'print("fixture")'])
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), 'fixture')
        self.assertEqual(visual_qa.run([sys.executable, '-c', 'raise SystemExit(7)']).returncode, 7)
        with self.assertRaises(OSError): visual_qa.run(['/missing/fixture-renderer'])

    def test_source_checks_native_svg_and_failed_pdf_are_visible(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            svg = root / 'good.svg'
            svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="800" height="600"><text x="40" y="70">Architecture</text><rect x="40" y="100" width="700" height="450" fill="none" stroke="black"/></svg>')
            self.assertEqual(visual_qa.source_findings(svg), [])
            pages = visual_qa.render_to_images(svg, root / 'pages')
            self.assertTrue(pages[0].is_file())
            self.assertFalse(any(severity == 'critical' for _, severity, _ in visual_qa.qa(svg, root / 'kept')))
            html = root / 'bad.html'; html.write_text('<p>Missing controls</p>')
            self.assertIn('document-control', {code for code, _, _ in visual_qa.source_findings(html)})
            text = root / 'unsupported.txt'; text.write_text('fixture')
            with self.assertRaises(ValueError): visual_qa.render_to_images(text, root / 'unsupported')
            self.assertEqual(visual_qa.qa(text)[0][:2], ('render-failed', 'critical'))
            self.assertIn('render-failed', {code for code, _, _ in visual_qa.qa(text)})
            with self.assertRaises(RuntimeError): visual_qa.pdf_pages(root / 'missing.pdf', root / 'missing-pages')

    def test_native_render_failure_keeps_selftest_nonpassing(self):
        from office_renderer import RendererUnavailable
        sources=[]
        def unavailable(source,*args,**kwargs):
            sources.append(Path(source).read_text())
            raise RendererUnavailable('fixture prerequisite denied')
        with patch.object(visual_qa, 'html_pdf', side_effect=unavailable), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(visual_qa.self_test(), 1)
        self.assertEqual(len(sources),1)
        self.assertIn('Decision scope',sources[0])
        self.assertIn('Options and evidence',sources[0])
        self.assertIn('<table',sources[0])
        self.assertIn('iterations=3 distinct_fixture_definitions=3', output.getvalue())
        self.assertIn('valid=1 blank=1 edge-clipping=1', output.getvalue())
        self.assertIn('not independent samples or real-world accuracy', output.getvalue())
        self.assertIn('FAIL html-render', output.getvalue())
        self.assertIn('PASS svg-render', output.getvalue())


class VisualSmokeIterationEquivalenceTests(unittest.TestCase):
    def test_all_fixed_fixture_classifications_preserve_legacy_threshold_verdicts(self):
        import itertools
        for valid_critical, blank_critical, clipping_critical in itertools.product((False, True), repeat=3):
            with self.subTest(valid=valid_critical, blank=blank_critical, clipping=clipping_critical):
                classified = []
                def findings(path):
                    classified.append(Path(path).name)
                    critical = valid_critical if Path(path).name.startswith('valid-') else (blank_critical if Path(path).name == 'defect-0.png' else clipping_critical)
                    return [('fixture', 'critical', 'controlled classifier')] if critical else []
                with patch.object(visual_qa, 'image_findings', side_effect=findings), patch.object(visual_qa, 'qa', return_value=[]) as native_checks, contextlib.redirect_stdout(io.StringIO()) as output:
                    result = visual_qa.self_test()
                # Legacy weights: 120 identical valid, 60 blank and 60 clipping.
                legacy_recall = (60 * blank_critical + 60 * clipping_critical) / 120
                legacy_fpr = float(valid_critical)
                expected = legacy_recall >= .95 and legacy_fpr <= .10
                self.assertEqual(result, 0 if expected else 1)
                self.assertEqual(classified, ['valid-0.png', 'defect-0.png', 'defect-1.png'])
                self.assertIn(('PASS' if legacy_recall >= .95 else 'FAIL') + ' critical-defect-recall>=95%', output.getvalue())
                self.assertIn(('PASS' if legacy_fpr <= .10 else 'FAIL') + ' false-positive<=10%', output.getvalue())
                self.assertEqual([Path(call.args[0]).suffix for call in native_checks.call_args_list], ['.html', '.svg'])


if __name__ == '__main__':
    unittest.main()
