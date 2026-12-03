import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import vpn_state as vpn


class VPNStateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.port = Path(self.tmp.name) / 'forwarded_port'
        self.port.write_text('47854')
        self.reply = MagicMock()
        self.reply.__enter__.return_value.status = 200

    def probe(self):
        return vpn.vpn_port()

    def test_no_tunnel_rejects_even_with_stale_valid_port(self):
        with patch.object(vpn, 'PORT_FILE', self.port), patch.object(
            vpn.socket, 'if_nametoindex', side_effect=OSError('no tunnel')
        ):
            with self.assertRaises(OSError):
                self.probe()

    def test_health_failure_rejects_even_with_tunnel_and_port(self):
        with patch.object(vpn, 'PORT_FILE', self.port), patch.object(
            vpn.socket, 'if_nametoindex', return_value=4
        ), patch.object(vpn, 'build_opener') as opener:
            opener.return_value.open.side_effect = OSError('health offline')
            with self.assertRaises(OSError):
                self.probe()

    def test_invalid_ports_rejected(self):
        with patch.object(vpn, 'PORT_FILE', self.port), patch.object(
            vpn.socket, 'if_nametoindex', return_value=4
        ), patch.object(vpn, 'build_opener') as opener:
            opener.return_value.open.return_value = self.reply
            for value in ['', '0', '65536', '-1', '80 81', 'not-ready', '１２']:
                with self.subTest(value=value):
                    self.port.write_text(value, encoding='utf-8')
                    with self.assertRaises(ValueError):
                        self.probe()

    def test_healthy_tunnel_with_valid_port(self):
        with patch.object(vpn, 'PORT_FILE', self.port), patch.object(
            vpn.socket, 'if_nametoindex', return_value=4
        ), patch.object(vpn, 'build_opener') as opener:
            opener.return_value.open.return_value = self.reply
            self.assertEqual(self.probe(), 47854)

    def test_config_preserves_metadata_and_download_paths(self):
        path = Path(self.tmp.name) / 'core.conf'
        version = {'file': 5, 'format': 1}
        path.write_text(json.dumps(version) + json.dumps({
            'download_location': '/data/incomplete', 'listen_interface': '',
            'outgoing_interface': '', 'upnp': True, 'natpmp': True,
        }))
        vpn.configure(path, 47854)
        actual_version, config = vpn.read_config(path)
        self.assertEqual(actual_version, version)
        self.assertEqual(config['download_location'], '/data/incomplete')
        self.assertEqual(config['outgoing_interface'], 'tun0')
        self.assertEqual(config['listen_interface'], 'tun0')
        self.assertEqual(config['listen_ports'], [47854, 47854])
        self.assertFalse(config['upnp'])
        self.assertFalse(config['natpmp'])
        self.assertFalse(config['lsd'])

    def test_invalid_config_does_not_get_overwritten(self):
        path = Path(self.tmp.name) / 'core.conf'
        path.write_text('corrupt config')
        with self.assertRaises(ValueError):
            vpn.configure(path, 47854)
        self.assertEqual(path.read_text(), 'corrupt config')

    def test_legacy_single_object_config(self):
        path = Path(self.tmp.name) / 'core.conf'
        path.write_text(json.dumps({'download_location': '/data'}))
        vpn.configure(path, 45000)
        self.assertEqual(vpn.read_config(path)[1]['listen_ports'], [45000, 45000])


if __name__ == '__main__':
    unittest.main()
