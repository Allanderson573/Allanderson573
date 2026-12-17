import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import aiosqlite
import database, helpdesk

class HelpdeskTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.path=Path(self.tmp.name)/"support.db"
        self.patches=[patch.object(database,"DB",self.path),patch.object(helpdesk,"DB",self.path)]
        for p in self.patches:p.start()
        self.env_patch = patch.dict("os.environ", {"DIRECTOR_USER_ID": "900"})
        self.env_patch.start()
        await database.init_db(); await helpdesk.init_helpdesk()
    async def asyncTearDown(self):
        for p in reversed(self.patches):p.stop()
        self.env_patch.stop()
        self.tmp.cleanup()
    async def test_private_ticket_lifecycle_and_owner_scope(self):
        tid=await helpdesk.open_ticket(1201,"account","Acesso à conta","Preciso de ajuda para entender meu extrato bancário.")
        row=await helpdesk.get_ticket(tid)
        self.assertEqual(row[1],1201); self.assertEqual(row[5],"open")
        with self.assertRaisesRegex(ValueError,"próprias"):
            await helpdesk.close_ticket(tid,1202)
        await helpdesk.answer_ticket(tid,900,"Os duendes verificaram seu registro e orientam consultar /statement.")
        self.assertEqual((await helpdesk.get_ticket(tid))[5],"answered")
        self.assertEqual((await helpdesk.my_tickets(1201))[0][4],"Os duendes verificaram seu registro e orientam consultar /statement.")
        await helpdesk.close_ticket(tid,1201)
        self.assertEqual((await helpdesk.get_ticket(tid))[5],"closed")
    async def test_service_layer_rejects_non_director_staff_actions(self):
        ticket=await helpdesk.open_ticket(1206,"account","Revisão de cadastro","Preciso de ajuda para entender meu cadastro bancário.")
        with self.assertRaisesRegex(ValueError,"exclusiva"):
            await helpdesk.answer_ticket(ticket,901,"Tentativa de resposta sem autorização da Diretoria.")
        with self.assertRaisesRegex(ValueError,"exclusiva"):
            await helpdesk.close_ticket(ticket,901,owner_only=True)

    async def test_open_ticket_limit_and_maintenance_guard(self):
        for n in range(3):
            await helpdesk.open_ticket(1203,"other",f"Assunto {n}","Preciso de orientação sobre os serviços bancários.")
        with self.assertRaisesRegex(ValueError,"três"):
            await helpdesk.open_ticket(1203,"other","Quarta solicitação","Preciso de orientação sobre os serviços bancários.")
        await database.set_module_enabled(900,"support",False,"Manutenção")
        with self.assertRaisesRegex(ValueError,"manutenção"):
            await helpdesk.open_ticket(1204,"other","Ajuda adicional","Preciso de orientação sobre os serviços bancários.")
    async def test_invalid_category_and_empty_content_are_rejected(self):
        with self.assertRaises(ValueError): await helpdesk.open_ticket(1205,"invalid","Assunto válido","Mensagem suficientemente longa para validação.")
        with self.assertRaises(ValueError): await helpdesk.open_ticket(1205,"other","oi","curta")
if __name__=="__main__":unittest.main()
