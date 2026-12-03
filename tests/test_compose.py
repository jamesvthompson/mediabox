"""Validate the rendered Docker Compose model, including security boundaries."""
import json
import os
from pathlib import Path
import unittest


@unittest.skipUnless(os.environ.get('COMPOSE_MODEL'), 'needs docker compose config JSON')
class ComposeSecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.services = json.loads(Path(os.environ['COMPOSE_MODEL']).read_text())['services']

    def test_deluge_has_no_independent_network_or_privileges(self):
        d = self.services['deluge']
        self.assertEqual(d['network_mode'], 'service:gluetun')
        for key in ['networks', 'ports', 'dns', 'cap_add']:
            self.assertFalse(d.get(key), key)
        self.assertFalse(d.get('privileged', False))
        self.assertIn('NET_ADMIN', d['cap_drop'])
        self.assertIn('NET_RAW', d['cap_drop'])
        self.assertEqual(d['depends_on']['gluetun']['condition'], 'service_healthy')
        self.assertEqual(d['entrypoint'][1], '/opt/vpn-guard/deluge_entrypoint.py')

    def test_firewall_and_forwarding_cannot_be_disabled_by_env(self):
        g = self.services['gluetun']
        env = g['environment']
        self.assertEqual(env['FIREWALL'], 'on')
        self.assertEqual(env['VPN_PORT_FORWARDING'], 'on')
        self.assertEqual(env['HEALTH_SERVER_ADDRESS'], '127.0.0.1:9999')
        self.assertFalse(env.get('FIREWALL_OUTBOUND_SUBNETS'))
        self.assertEqual(str(g['sysctls']['net.ipv6.conf.all.disable_ipv6']), '1')
        self.assertEqual(str(g['sysctls']['net.ipv6.conf.default.disable_ipv6']), '1')

    def test_only_management_ports_are_published_on_specific_lan_ip(self):
        ports = self.services['gluetun']['ports']
        self.assertEqual({p['target'] for p in ports}, {8112, 58846})
        for port in ports:
            self.assertNotIn(port.get('host_ip'), [None, '', '0.0.0.0', '::'])

    def test_deluge_dns_uses_gluetun_and_scripts_are_readonly(self):
        mounts = {v['target']: v for v in self.services['deluge']['volumes']}
        for target in ['/opt/vpn-guard', '/etc/resolv.conf', '/gluetun-state', '/custom-services.d']:
            self.assertTrue(mounts[target]['read_only'], target)
        self.assertEqual(mounts['/data']['source'], mounts['/downloads']['source'])

    def test_independent_automatic_recreation_is_disabled(self):
        for name in ['gluetun', 'deluge']:
            self.assertEqual(
                self.services[name]['labels']['com.centurylinklabs.watchtower.enable'], 'false'
            )
