import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / 'skills' / 'japanese-ui-polish' / 'scripts' / 'compare-snapshots.py'


def report():
    return {
        'schema': 'japanese-ui-polish/1',
        'page': {'path': '/booking', 'title': '予約', 'viewport': {'width': 390, 'height': 844}},
        'coverage': {'truncated': False, 'fontStatus': 'loaded', 'documentState': 'complete', 'limitations': []},
        'findings': [],
        'snapshot': {
            'text': 'ふじた工房 初回3,980円（税込） 満足度98% 修理を予約する',
            'links': [{'href': '/terms', 'text': '利用規約'}, {'href': '/terms', 'text': '規約'}],
            'forms': [{'action': '/api/book', 'method': 'post', 'controls': [
                {'name': 'email', 'type': 'email', 'required': True, 'disabled': False, 'label': 'メール'},
                {'name': 'name', 'type': 'text', 'required': True, 'disabled': False, 'label': '氏名'},
            ]}],
        },
    }


class CompareTests(unittest.TestCase):
    def run_compare(self, before=None, after=None, protect=None, invalid_json=False,
                    io_encoding=None, json_output=True):
        before = report() if before is None else before
        after = copy.deepcopy(before) if after is None else after
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            paths = [folder / 'before.json', folder / 'after.json']
            paths[0].write_text(json.dumps(before, ensure_ascii=False), encoding='utf-8')
            paths[1].write_text('{' if invalid_json else json.dumps(after, ensure_ascii=False), encoding='utf-8')
            args = [sys.executable, str(SCRIPT), *(str(path) for path in paths)]
            if json_output:
                args.append('--json')
            if protect is not None:
                protected_file = folder / 'protect.json'
                protected_file.write_text(json.dumps(protect, ensure_ascii=False), encoding='utf-8')
                paths.append(protected_file)
                args += ['--protect', str(protected_file)]
            inputs_before = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
            script_before = hashlib.sha256(SCRIPT.read_bytes()).hexdigest()
            environment = os.environ.copy()
            if io_encoding is not None:
                environment['PYTHONIOENCODING'] = io_encoding
            run = subprocess.run(args, text=True, encoding='utf-8', capture_output=True,
                                 timeout=10, env=environment)
            self.assertEqual(inputs_before, {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths})
            self.assertEqual(script_before, hashlib.sha256(SCRIPT.read_bytes()).hexdigest())
            return run, json.loads(run.stdout) if json_output and run.stdout else None

    def test_protected_facts_preserved_during_copy_and_form_reordering(self):
        before = report()
        after = copy.deepcopy(before)
        after['snapshot']['text'] = 'ふじた工房 初回3,980円（税込） 満足度98% 空き日程を見る'
        after['snapshot']['forms'][0]['controls'].reverse()
        after['snapshot']['forms'][0]['controls'][0]['label'] = 'お名前'
        after['snapshot']['links'] = [{'href': '/terms', 'text': '規約を読む'}]
        run, result = self.run_compare(before, after, ['ふじた工房', '3,980円（税込）', '満足度98%'])
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(result['protected_text']['missing'], [])
        self.assertEqual(len(result['protected_text']['retained']), 3)
        self.assertFalse(any(result['review'].values()))

    def test_changed_price_is_reported_without_claiming_fraud(self):
        before = report()
        after = copy.deepcopy(before)
        after['snapshot']['text'] = after['snapshot']['text'].replace('3,980円', '4,980円')
        run, result = self.run_compare(before, after, ['3,980円（税込）'])
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(result['protected_text']['missing'], ['3,980円（税込）'])
        self.assertEqual(result['review']['numeric_text_removed'], ['3,980円'])
        self.assertEqual(result['review']['numeric_text_added'], ['4,980円'])

    def test_fact_absent_in_baseline_cannot_be_reported_as_retained(self):
        run, result = self.run_compare(protect=['国内実績10,000件'])
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(result['protected_text']['baseline_missing'], ['国内実績10,000件'])
        self.assertEqual(result['protected_text']['retained'], [])
        self.assertEqual(result['protected_text']['missing'], [])
        self.assertIn('保存は確認できません', result['summary'])

    def test_lost_form_and_target_are_review_items(self):
        before = report()
        after = copy.deepcopy(before)
        after['snapshot']['links'] = []
        after['snapshot']['forms'] = []
        run, result = self.run_compare(before, after)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(result['review']['link_targets_removed'], ['/terms'])
        self.assertEqual(len(result['review']['forms_removed']), 1)
        self.assertIn('クリック処理', ' '.join(result['limits']))

    def test_changed_required_field_is_recorded(self):
        before = report()
        after = copy.deepcopy(before)
        after['snapshot']['forms'][0]['controls'][0]['required'] = False
        run, result = self.run_compare(before, after)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertTrue(result['review']['forms_removed'])
        self.assertTrue(result['review']['forms_added'])

    def test_different_viewport_and_route_are_not_comparable(self):
        for change in ('viewport', 'path'):
            with self.subTest(change=change):
                before = report()
                after = copy.deepcopy(before)
                if change == 'viewport':
                    after['page']['viewport']['width'] = 1440
                else:
                    after['page']['path'] = '/confirmation'
                run, result = self.run_compare(before, after, ['3,980円（税込）'])
                self.assertEqual(run.returncode, 2)
                self.assertFalse(result['comparable'])
                self.assertEqual(result['protected_text']['status'], 'not-checked')
                self.assertEqual(result['protected_text']['retained'], [])

    def test_unknown_schema_is_not_interpreted(self):
        before = report()
        after = {'schema': 'some-other-tool/2', 'coverage': {'limitations': None}}
        run, result = self.run_compare(before, after)
        self.assertEqual(run.returncode, 2)
        self.assertFalse(result['comparable'])

    def test_truncated_capture_is_explicitly_partial(self):
        before = report()
        after = copy.deepcopy(before)
        after['coverage']['truncated'] = True
        run, result = self.run_compare(before, after)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertTrue(result['coverage']['partial'])
        self.assertIn('部分的', result['summary'])

    def test_loading_fonts_are_explicitly_partial(self):
        before = report()
        after = copy.deepcopy(before)
        after['coverage']['fontStatus'] = 'loading'
        run, result = self.run_compare(before, after)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertTrue(result['coverage']['partial'])
        self.assertTrue(any('フォントの読み込み' in note['reason'] for note in result['coverage']['notes']))

    def test_document_still_loading_is_explicitly_partial(self):
        before = report()
        before['coverage']['documentState'] = 'interactive'
        after = report()
        run, result = self.run_compare(before, after)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertTrue(result['coverage']['partial'])
        self.assertTrue(any('ページの読み込み' in note['reason'] for note in result['coverage']['notes']))

    def test_standard_limitations_do_not_prevent_comparison(self):
        before = report()
        before['coverage']['limitations'] = ['iframe/shadowは対象外です。']
        run, result = self.run_compare(before)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertTrue(result['comparable'])
        self.assertFalse(result['coverage']['partial'])
        self.assertIn('登場回数', ' '.join(result['limits']))
        self.assertIn('各ボタン', ' '.join(result['limits']))

    def test_invalid_json_and_protection_input_have_clear_errors(self):
        run, result = self.run_compare(invalid_json=True)
        self.assertEqual(run.returncode, 2)
        self.assertIsNone(result)
        self.assertIn('after.json', run.stderr)
        self.assertNotIn('Traceback', run.stderr)
        run, result = self.run_compare(protect=[''])
        self.assertEqual(run.returncode, 2)
        self.assertIsNone(result)
        self.assertNotIn('Traceback', run.stderr)

    def test_json_and_text_output_are_utf8_under_non_utf8_environment(self):
        for codec in ('ascii', 'cp1252'):
            for json_output in (True, False):
                with self.subTest(codec=codec, json_output=json_output):
                    run, result = self.run_compare(protect=['ふじた工房'], io_encoding=codec,
                                                   json_output=json_output)
                    self.assertEqual(run.returncode, 0, run.stderr)
                    self.assertNotIn('UnicodeEncodeError', run.stderr)
                    if json_output:
                        self.assertEqual(result['protected_text']['retained'], ['ふじた工房'])
                    else:
                        self.assertIn('保護文字列', run.stdout)
                        self.assertIn('残存 1', run.stdout)

    def test_cli_errors_are_utf8_under_non_utf8_environment(self):
        for codec in ('ascii', 'cp1252'):
            with self.subTest(codec=codec):
                run, result = self.run_compare(protect=[''], io_encoding=codec)
                self.assertEqual(run.returncode, 2)
                self.assertIsNone(result)
                self.assertIn('空でない文字列', run.stderr)
                self.assertNotIn('UnicodeEncodeError', run.stderr)
                self.assertNotIn('Traceback', run.stderr)


if __name__ == '__main__':
    unittest.main(verbosity=2)
