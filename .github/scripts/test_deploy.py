import ftplib
import unittest
from unittest.mock import Mock, patch

import deploy


class TransferTest(unittest.TestCase):
    def test_upload_and_manifest_read_offer_control_session(self):
        context = Mock()
        client = deploy.DeploymentFTP(context=context)
        client.host = "ftp.example.org"
        client.sock = Mock()
        client.voidcmd = Mock()
        with self.assertRaises(RuntimeError):
            client.ntransfercmd("STOR test")
        client.prot_p()
        with patch.object(ftplib.FTP, "ntransfercmd", autospec=True, return_value=(Mock(), None)) as transfer:
            for command in ("STOR " + deploy.TEMP, "RETR " + deploy.STATE):
                client.ntransfercmd(command)
                transfer.assert_called_with(client, command, None)
                context.wrap_socket.assert_called_with(
                    transfer.return_value[0], server_hostname=client.host, session=client.sock.session
                )
