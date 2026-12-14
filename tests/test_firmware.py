"""Compile the reconstructed ESP32 sketch for the PC against Arduino/ESP32 stubs and run scripted scenarios.

This checks the firmware logic, HTTP responses, servo commands, alert rules and
notification URLs. It does NOT test the real board, servos, switches or WiFi.
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from urllib.parse import parse_qs, urlparse

import support  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SKETCH_DIR = os.path.join(ROOT, 'firmware', 'access_controller')
STUBS = os.path.join(HERE, 'firmware_stubs')
COMPILER = shutil.which('g++')

DOOR, WINDOW1, WINDOW2 = 6, 4, 5     # servo pins


def parse_output(text):
    out = {'resp': [], 'servo': [], 'urls': [], 'setup_urls': [], 'raw': text}
    for line in text.splitlines():
        if line.startswith('RESP '):
            fields = dict(re.findall(r'(\w+)=(\S*)', line.split(' body=')[0]))
            fields['body'] = line.split(' body=', 1)[1]
            out['resp'].append(fields)
        elif line.startswith('SERVO '):
            m = re.match(r'SERVO pin=(\d+) angle=(\d+)', line)
            out['servo'].append((int(m.group(1)), int(m.group(2))))
        elif line.startswith('SETUP_URL '):
            out['setup_urls'].append(line[len('SETUP_URL '):])
        elif line.startswith('URL '):
            out['urls'].append(line[4:])
        elif line.startswith('SERIAL='):
            out['serial'] = line[len('SERIAL='):]
        elif line.startswith('RESTARTS='):
            out['restarts'] = int(line.split('=')[1])
        elif line.startswith('AFTER_SETUP'):
            out['setup'] = dict(re.findall(r'(\w+)=(\d+)', line))
    return out


def message_of(url):
    return parse_qs(urlparse(url).query)['text'][0]


@unittest.skipUnless(COMPILER, 'g++ is not installed')
class FirmwareTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build_dir = tempfile.mkdtemp()
        cls.binary = os.path.join(cls.build_dir, 'firmware_harness')
        subprocess.run(
            [COMPILER, '-std=c++17', '-Wall', '-Wextra', '-Werror',
             f'-I{STUBS}', f'-I{SKETCH_DIR}', '-DFIRMWARE_INO="access_controller.ino"',
             os.path.join(STUBS, 'harness.cpp'), '-o', cls.binary],
            check=True, capture_output=True, text=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.build_dir, ignore_errors=True)

    def run_firmware(self, script='', **env):
        environment = dict(os.environ)
        environment['SCRIPT'] = script
        environment.update({k: str(v) for k, v in env.items()})
        result = subprocess.run([self.binary], env=environment, capture_output=True,
                                text=True, timeout=30, check=True)
        return parse_output(result.stdout)

    # ---- startup ----
    def test_switches_use_internal_pull_up_and_start_notification_is_sent(self):
        out = self.run_firmware()
        self.assertEqual(out['setup']['mode16'], '5')   # INPUT_PULLUP
        self.assertEqual(out['setup']['mode17'], '5')
        self.assertEqual(out['setup']['mode18'], '5')
        self.assertEqual([message_of(u) for u in out['setup_urls']], ['System active'])

    def test_startup_with_open_door_does_not_send_an_alert(self):
        out = self.run_firmware('loop 20', INITIAL_DOOR='open')
        self.assertEqual([message_of(u) for u in out['setup_urls']], ['System active'])

    def test_wifi_failure_restarts_after_20_attempts(self):
        out = self.run_firmware(WIFI_OK=0)
        self.assertGreaterEqual(out['restarts'], 1)
        self.assertGreaterEqual(int(out['setup']['wifi_polls']), 20)

    # ---- status ----
    def test_status_json_uses_the_protocol_the_desktop_app_expects(self):
        import json
        from smart_access_control.protocol import parse_status
        out = self.run_firmware('sensor door open;sensor w2 open;loop 20;get /estado')
        reply = out['resp'][0]
        self.assertEqual((reply['code'], reply['type'], reply['cors']), ('200', 'application/json', '*'))
        data = json.loads(reply['body'])
        self.assertEqual(set(data), {'puerta', 'ventana1', 'ventana2', 'ip'})
        self.assertEqual(parse_status(data),
                         {'door': True, 'window1': False, 'window2': True})

    def test_switch_logic_high_is_open_low_is_closed(self):
        import json
        out = self.run_firmware('get /estado;sensor w1 open;loop 20;get /estado;sensor w1 closed;loop 20;get /estado')
        states = [json.loads(r['body'])['ventana1'] for r in out['resp']]
        self.assertEqual(states, ['cerrada', 'abierta', 'cerrada'])

    def test_switch_bounce_shorter_than_debounce_is_ignored(self):
        import json
        out = self.run_firmware('sensor door open;loop 2;sensor door closed;loop 2;get /estado')
        self.assertEqual(json.loads(out['resp'][0]['body'])['puerta'], 'cerrada')
        self.assertEqual(len(out['urls']), 0)

    # ---- alerts ----
    def test_alert_only_when_the_door_opens_and_only_once(self):
        out = self.run_firmware('sensor door open;loop 30;loop 30;sensor door closed;loop 30')
        self.assertEqual([message_of(u) for u in out['urls']], ['ALERT: door OPEN detected'])

    def test_window_opening_does_not_send_an_alert(self):
        out = self.run_firmware('sensor w1 open;sensor w2 open;loop 30')
        self.assertEqual(out['urls'], [])

    def test_led_blinks_only_while_the_door_is_open(self):
        out = self.run_firmware('loop 50;show closed;sensor door open;loop 100;show open;'
                                'sensor door closed;loop 50;show after')
        shows = {l.split()[1]: l for l in out['raw'].splitlines() if l.startswith('SHOW')}
        toggles = lambda name: int(re.search(r'toggles=(\d+)', shows[name]).group(1))   # noqa: E731
        self.assertEqual(toggles('closed'), 0)
        self.assertGreaterEqual(toggles('open'), 3)
        self.assertIn('led=0', shows['after'])
        self.assertEqual(toggles('after') - toggles('open') <= 1, True)

    # ---- commands ----
    def test_door_and_window_commands_move_the_right_servo(self):
        out = self.run_firmware('post /puerta accion=abrir;post /puerta accion=cerrar;'
                                'post /ventana numero=1 accion=abrir;post /ventana numero=2 accion=cerrar')
        self.assertEqual([r['code'] for r in out['resp']], ['200'] * 4)
        self.assertEqual([r['body'] for r in out['resp']], ['OK'] * 4)
        self.assertEqual(out['servo'], [(DOOR, 90), (DOOR, 0), (WINDOW1, 90), (WINDOW2, 0)])

    def test_invalid_commands_return_400_and_move_nothing(self):
        out = self.run_firmware('post /puerta;post /puerta accion=xx;post /ventana accion=abrir;'
                                'post /ventana numero=3 accion=abrir;post /ventana numero=1 accion=zz')
        self.assertEqual([r['code'] for r in out['resp']], ['400'] * 5)
        self.assertEqual(out['servo'], [])
        import json
        for reply in out['resp']:
            self.assertEqual(reply['type'], 'application/json')
            self.assertIn('error', json.loads(reply['body']))

    def test_wrong_method_and_unknown_paths_return_404(self):
        out = self.run_firmware('get /puerta;post /estado;get /nada;notfound')
        self.assertEqual([r['code'] for r in out['resp']], ['404'] * 4)
        self.assertEqual(out['servo'], [])

    def test_commands_are_confirmed_by_notification(self):
        out = self.run_firmware('post /puerta accion=abrir;post /ventana numero=2 accion=cerrar')
        self.assertEqual([message_of(u) for u in out['urls']],
                         ['Command executed: opening door', 'Command executed: closing window 2'])

    def test_notification_url_is_encoded(self):
        out = self.run_firmware('post /puerta accion=abrir')
        url = out['urls'][0]
        self.assertTrue(url.startswith('https://api.callmebot.com/whatsapp.php?'))
        self.assertNotIn(' ', url)
        query = parse_qs(urlparse(url).query)
        self.assertEqual(query['phone'], ['+10000000000'])      # "+" must be sent as %2B
        self.assertIn('phone=%2B10000000000', url)

    def test_notifications_are_disabled_when_not_configured(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = os.path.join(tmp, 'harness_no_whatsapp')
            subprocess.run(
                [COMPILER, '-std=c++17', '-Wall', '-Wextra', '-Werror', '-DWHATSAPP_PHONE=""',
                 '-DWHATSAPP_API_KEY=""', f'-I{STUBS}', f'-I{SKETCH_DIR}',
                 '-DFIRMWARE_INO="access_controller.ino"',
                 os.path.join(STUBS, 'harness.cpp'), '-o', binary],
                check=True, capture_output=True, text=True)
            env = dict(os.environ, SCRIPT='sensor door open;loop 30;post /puerta accion=abrir')
            result = subprocess.run([binary], env=env, capture_output=True, text=True, check=True)
        out = parse_output(result.stdout)
        self.assertEqual(out['urls'], [])
        self.assertEqual(out['servo'], [(DOOR, 90)])           # the command still works

    # ---- serial commands ----
    def test_serial_commands_move_servos(self):
        out = self.run_firmware('serial pa;serial PC;serial v1a;serial v1c;serial v2a;serial v2c')
        self.assertEqual(out['servo'], [(DOOR, 90), (DOOR, 0), (WINDOW1, 90), (WINDOW1, 0),
                                        (WINDOW2, 90), (WINDOW2, 0)])

    def test_serial_status_help_and_unknown_command(self):
        out = self.run_firmware('serial estado;serial help;serial nonsense')
        self.assertIn('door: closed', out['serial'])
        self.assertIn('Commands:', out['serial'])
        self.assertIn('Unknown command', out['serial'])

    def test_self_test_moves_all_three_servos(self):
        out = self.run_firmware('serial test')
        self.assertEqual({pin for pin, _ in out['servo']}, {DOOR, WINDOW1, WINDOW2})

    # ---- hygiene ----
    def test_example_secrets_file_has_no_real_credentials(self):
        with open(os.path.join(SKETCH_DIR, 'secrets.example.h'), encoding='utf-8') as f:
            text = f.read()
        self.assertIn('YOUR_WIFI_NAME', text)
        self.assertRegex(text, r'#define WHATSAPP_PHONE\s+""')
        self.assertRegex(text, r'#define WHATSAPP_API_KEY\s+""')

    def test_sketch_declares_it_is_a_reconstruction_and_has_calibration_note(self):
        with open(os.path.join(SKETCH_DIR, 'access_controller.ino'), encoding='utf-8') as f:
            text = f.read()
        self.assertIn('reconstructed', text.lower())
        self.assertIn('CALIBRATE', text)


if __name__ == '__main__':
    unittest.main()
