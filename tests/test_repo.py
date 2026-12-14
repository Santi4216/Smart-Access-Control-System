"""Repository hygiene: no personal data or credentials, English documentation, links that exist."""
import os
import re
import unittest

import support  # noqa: F401

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEXT_EXTENSIONS = ('.py', '.md', '.ino', '.h', '.yml', '.txt', '.cpp')
SKIP_DIRS = {'.git', '__pycache__'}
SPANISH_ALLOWED = {'README.md', os.path.join('smart_access_control', 'protocol.py'),
                   os.path.join('docs', 'PROTOCOL.md')}


def project_files():
    for folder, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            if name.endswith(TEXT_EXTENSIONS):
                path = os.path.join(folder, name)
                yield os.path.relpath(path, ROOT), path


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


class RepositoryTests(unittest.TestCase):
    def test_no_email_addresses_or_institutional_codes(self):
        pattern = re.compile(r'[\w.+-]+@[\w-]+\.[\w.-]+')
        for rel, path in project_files():
            if rel.startswith('tests'):
                continue
            allowed = {'support@callmebot.com'}
            found = [m for m in pattern.findall(read(path)) if m not in allowed]
            self.assertEqual(found, [], rel)

    def test_no_hardcoded_wifi_or_api_credentials(self):
        for rel, path in project_files():
            if rel.startswith('tests') or rel.endswith('secrets.example.h'):
                continue
            text = read(path)
            self.assertNotRegex(text, r'WiFi\.begin\(\s*"', rel)
            self.assertNotRegex(text, r'(?i)(ssid|password|apikey|api_key)\s*=\s*"[^"\s]+"', rel)
            self.assertNotRegex(text, r'#define\s+(WIFI_SSID|WIFI_PASSWORD|WHATSAPP_API_KEY)\s+"[^"]+"', rel)

    def test_secrets_file_is_ignored_by_git(self):
        ignore = read(os.path.join(ROOT, '.gitignore'))
        self.assertIn('secrets.h', ignore)
        self.assertIn('config.json', ignore)
        self.assertFalse(os.path.exists(os.path.join(ROOT, 'firmware', 'access_controller', 'secrets.h')))

    def test_sources_and_docs_are_in_english(self):
        spanish = re.compile(r'\b(puerta|ventana|abierta|cerrada|conectado|desconectado|estado|'
                             r'sensor de|ajustes|configuraci[oó]n|alarma|casa)\b', re.IGNORECASE)
        for rel, path in project_files():
            if rel.startswith('tests') or rel in SPANISH_ALLOWED or rel == 'CHANGELOG.md':
                continue
            if rel.endswith('access_controller.ino'):
                continue   # the protocol strings of the device are Spanish on purpose
            self.assertIsNone(spanish.search(read(path)), rel)

    def test_no_emojis_in_code_or_docs(self):
        emoji = re.compile(r'[\U0001F300-\U0001FAFF\u2600-\u27BF]')
        for rel, path in project_files():
            self.assertIsNone(emoji.search(read(path)), rel)

    def test_relative_links_in_markdown_exist(self):
        link = re.compile(r'\]\((?!https?://|#|mailto:)([^)\s]+)\)')
        for rel, path in project_files():
            if not rel.endswith('.md'):
                continue
            for target in link.findall(read(path)):
                target = target.split('#')[0]
                full = os.path.normpath(os.path.join(os.path.dirname(path), target))
                self.assertTrue(os.path.exists(full), f'{rel} links to missing {target}')

    def test_requirements_are_used(self):
        requirements = read(os.path.join(ROOT, 'requirements.txt')).lower()
        self.assertIn('pyqt5', requirements)
        self.assertIn('requests', requirements)
        self.assertNotIn('dotenv', requirements)


if __name__ == '__main__':
    unittest.main()
