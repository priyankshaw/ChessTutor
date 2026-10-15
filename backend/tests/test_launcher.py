"""Starting ChessTutor must leave unrelated servers alive."""
import socket
import unittest
from unittest.mock import patch

import run


class LauncherTests(unittest.TestCase):
    def test_busy_port_keeps_existing_listener_alive(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.bind((run.HOST, 0))
            listener.listen()
            port = listener.getsockname()[1]
            with self.assertRaises(OSError):
                run.ensure_port_available(port)
            with patch.object(run, 'PORT', port), patch.object(run, 'ensure_frontend') as build, patch.object(run.threading, 'Thread') as browser, patch.object(run.uvicorn, 'run') as server:
                self.assertEqual(run.main(), 1)
            build.assert_not_called()
            browser.assert_not_called()
            server.assert_not_called()
            self.assertEqual(listener.getsockname(), (run.HOST, port))
            self.assertEqual(listener.getsockopt(socket.SOL_SOCKET, socket.SO_ACCEPTCONN), 1)
            with self.assertRaises(OSError):
                run.ensure_port_available(port)


if __name__ == '__main__':
    unittest.main()
